"""Private V8 comparison: immutable legacy counts, ordinal and MobileNetV3-Small shadows."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import resource
import re
import sys
import time

import cv2 as cv
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tools/recognition-v6/phase4"))
from ordinal_stack import admit, fit, probabilities, region_hash, group_marks
from quantity_model_v2 import features

RNG=82
MIN_GROUPS=5
THRESHOLD=.70
MARGIN=.15
ARCHES=("ordinal","mobilenetv3_small")
CODE=re.compile(r"[A-Z0-9]+-[0-9]+\Z")
DIGEST=re.compile(r"[0-9a-f]{64}\Z")
OPAQUE=re.compile(r"[A-Za-z0-9_-]{1,100}\Z")
SCHEMA=1


def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def eligible(rows,ledger,withdrawals,split):
    events={}
    decks={}
    for row in rows:
        for field, groups in (("event_group",events),("deck_group",decks)):
            value=row.get(field)
            if not isinstance(value,str) or not OPAQUE.fullmatch(value):
                raise ValueError(f"{field} must be an opaque identifier")
            if groups.setdefault(value,row["partition"])!=row["partition"]:
                raise ValueError(f"{field} crosses partitions")
    accepted, exclusions=admit(rows,ledger,withdrawals,split)
    curated=[]
    for r in accepted:
        if r["event_group"] in withdrawals or r["deck_group"] in withdrawals:
            exclusions["withdrawn"]=exclusions.get("withdrawn",0)+1
        elif (ledger[r["consent_ref"]].get("opt_in") is not True
              or ledger[r["consent_ref"]].get("active") is not True):
            exclusions["no_active_affirmative_permission"]=exclusions.get("no_active_affirmative_permission",0)+1
        elif (r.get("layout") not in ("individual","stack","single","horizontal","vertical","mixed","separated")
              or any(not isinstance(r.get(k),str) or not OPAQUE.fullmatch(r[k])
                     for k in ("reviewer_ref","review_evidence_ref"))):
            exclusions["uncertain_region"]=exclusions.get("uncertain_region",0)+1
        elif not isinstance(r.get("card_code"),str) or not CODE.fullmatch(r["card_code"]):
            raise ValueError("invalid verified playable card code")
        else:curated.append(r)
    return sorted(curated,key=lambda r:r["id"]),exclusions


def summary(rows,exclusions):
    strata=[]
    for qty in range(1,5):
        relevant=[r for r in rows if r["copies"]==qty]
        strata.append(dict(qty=qty,regions=len(relevant),
            photos=len({r["photo_group"] for r in relevant}),events=len({r["event_group"] for r in relevant})))
    return dict(eligible_regions=len(rows),exclusions=exclusions,strata=strata)


def training_groups(rows):
    return sorted(set(group_marks(rows))|{hashlib.sha256(f"{k}:{r[k]}".encode()).hexdigest()
                                         for r in rows for k in ("event_group","deck_group")})


def read_patch(row,media):
    file=media/(row["sha256"]+".jpg")
    if file.is_symlink() or sha(file)!=row["sha256"]:raise ValueError("JPEG receipt mismatch")
    im=cv.imread(str(file),cv.IMREAD_GRAYSCALE)
    if im is None:raise ValueError("unreadable canonical grayscale JPEG")
    q=np.float32(row["quad"])*np.float32(im.shape[::-1])
    if cv.contourArea(q)<100:raise ValueError("unsupported physical geometry")
    dst=np.float32([[.323,.294],[.765,.294],[.765,.824],[.323,.824]])*64
    transform=cv.getPerspectiveTransform(q,dst)
    return cv.warpPerspective(im,transform,(64,64))


def ordinal_features(p):
    return features(cv.resize(p,(34,34),interpolation=cv.INTER_AREA))


def mobile_net():
    # Optional CPU dependencies are not imported for inventory or ordinal-only use.
    try:
        import torch
        from torchvision.models import mobilenet_v3_small
    except (ImportError,RuntimeError) as err:
        raise RuntimeError("Optional matching CPU torch/torchvision are required for MobileNet") from err
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(RNG)
    return torch, mobilenet_v3_small(weights=None,num_classes=4)


def mobile_input(torch,images):
    x=torch.from_numpy(np.asarray(images)).float()/127.5-1
    return x[:,None].repeat(1,3,1,1)


def fit_mobile(patches,truth,epochs):
    torch,net=mobile_net()
    optimizer=torch.optim.AdamW(net.parameters(),lr=.002)
    X,Y=mobile_input(torch,patches),torch.from_numpy(truth.astype("int64"))-1
    rand=torch.Generator().manual_seed(RNG)
    net.train()
    for _ in range(epochs):
        for take in torch.randperm(len(Y),generator=rand).split(32):
            if len(take)<2:continue
            optimizer.zero_grad(set_to_none=True)
            loss=torch.nn.functional.cross_entropy(net(X[take]),Y[take])
            loss.backward();optimizer.step()
    return torch,net.eval()


def mobile_onnx(torch,net,path):
    x=torch.zeros((1,3,64,64))
    torch.onnx.export(net.eval(),x,str(path),input_names=["roi"],output_names=["logits"],
                      opset_version=17,dynamo=False)
    # Check artifact with the CPU inference path before recording a real model.
    baseline=net(x).detach().numpy()
    cvnet=cv.dnn.readNetFromONNX(str(path))
    cvnet.setInput(x.numpy())
    delta=float(np.max(np.abs(baseline-cvnet.forward())))
    if delta>1e-4:raise ValueError("MobileNet ONNX CPU parity failed")
    return delta


def pick(p):
    p=np.asarray(p,dtype=float)
    if p.shape!=(4,) or not np.isfinite(p).all():return None
    order=np.argsort(p)
    a,b=order[-1],order[-2]
    return int(a)+1 if p[a]>=THRESHOLD and p[a]-p[b]>=MARGIN else None


def pair(rows, legacy):
    for k in ("engine_sha256","index_sha256"):
        if not isinstance(legacy.get(k),str) or not DIGEST.fullmatch(legacy[k]):
            raise ValueError("frozen legacy engine/index required")
    out={}
    for r in rows:
        v=legacy.get("regions",{}).get(r["id"])
        if v is None:continue
        if v.get("region_sha256")!=region_hash(r):raise ValueError("legacy region digest mismatch")
        if type(v.get("qty")) is int and v["qty"] in (1,2,3,4) and v.get("card_code")==r["card_code"]:
            out[r["id"]]=(r,v["qty"])
    return out


def score(rows, legacy, predictions, timings):
    paired=pair(rows,legacy)
    # A missing model decision is fallback; never alter copy totals elsewhere.
    accepted={i:p for i,p in predictions.items() if i in paired and p in (1,2,3,4)}
    truth,base,shade=[],[],[]
    for i,(r,qty) in paired.items():
        truth.append(r["copies"]);base.append(qty);shade.append(accepted.get(i,qty))
    y,b,s=map(np.asarray,(truth,base,shade))
    matrix=lambda q:[[int(np.sum((y==i)&(q==j))) for j in range(1,5)] for i in range(1,5)]
    out=dict(eligible_regions=len(rows),paired_regions=len(paired),unpaired=len(rows)-len(paired),
        abstentions=len(paired)-len(accepted),baseline_confusion=matrix(b),shadow_confusion=matrix(s),
        baseline_exact_count=int(np.sum(y==b)),shadow_exact_count=int(np.sum(y==s)),
        baseline_mae=float(np.mean(abs(y-b))) if len(y) else None,
        shadow_mae=float(np.mean(abs(y-s))) if len(y) else None,
        improved=int(np.sum(abs(y-s)<abs(y-b))),regressed=int(np.sum(abs(y-s)>abs(y-b))))
    by_deck={}
    for r in rows:by_deck.setdefault(r["deck_group"],set()).add(r["id"])
    deck_scores=[]
    for deck,receipt in legacy.get("decks",{}).items():
        ids=by_deck.get(deck,set())
        if not ids or not receipt.get("reference_is_complete") is True:continue
        # The independent receipt declares all supported paired regions of the
        # complete deck, and lists *all* codes including non-modelled tiles.
        if set(receipt.get("paired_ids",[]))!=ids or not ids<=paired.keys():continue
        observed=Counter(receipt["baseline_counts"])
        accounted=Counter()
        for i in ids:
            row,before=paired[i]
            accounted[row["card_code"]]+=before
        if any(observed[k]<qty for k,qty in accounted.items()):
            raise ValueError("paired rectangles exceed legacy full deck baseline")
        projected=observed.copy()
        for i in ids:
            row,before=paired[i]
            projected[row["card_code"]]+=accepted.get(i,before)-before
        expected=Counter(receipt["expected_counts"])
        deck_scores.append((observed==expected,projected==expected))
    out.update(full_decks=len(deck_scores),baseline_exact_decks=sum(a for a,b in deck_scores),
               shadow_exact_decks=sum(b for a,b in deck_scores),
               exact_decks_lost=sum(a and not b for a,b in deck_scores),
               model_cpu_ms_median=float(np.median(timings)) if timings else None,
               model_cpu_ms_p95=float(np.quantile(timings,.95)) if timings else None)
    return out


def run_eval(args, rows):
    if not args.models or not args.legacy:
        raise ValueError("evaluate requires --models and --legacy")
    model_path=args.models/"models.json"
    frozen=json.loads(model_path.read_text())
    if (frozen.get("schema")!=SCHEMA or frozen.get("partition")!="development"
            or frozen.get("training_scope")!="authorized-real-physical-only"
            or frozen.get("abstention") != [THRESHOLD,MARGIN]):
        raise ValueError("ineligible or incompatible model receipt")
    if frozen.get("withdrawals_sha256")!=sha(args.withdrawals):
        raise ValueError("withdrawal ledger changed; review and retrain before evaluation")
    if set(training_groups(rows)) & set(frozen["group_marks"]):
        raise ValueError("evaluation leaks a training group")
    legacy=json.loads(args.legacy.read_text())
    paired=pair(rows,legacy)
    if not paired:
        raise ValueError("no eligible evaluation regions with identical legacy pairing")
    model_reports={}
    for arch in args.arches:
        receipt=frozen["models"][arch]
        artifact=args.models/receipt["filename"]
        if sha(artifact)!=receipt["sha256"]:raise ValueError("frozen weights drift")
        if arch=="ordinal":
            weights=json.loads(artifact.read_text())
            def predict(p):return probabilities(ordinal_features(p)[None],weights)[0]
        else:
            net=cv.dnn.readNetFromONNX(str(artifact))
            def predict(p):
                x=np.repeat((p.astype("f")/127.5-1)[None,None],3,1)
                net.setInput(x)
                scores=net.forward()[0]
                e=np.exp(scores-max(scores))
                return e/e.sum()
        claims={};times=[]
        for i,(r,_) in paired.items():
            p=read_patch(r,args.media)
            then=time.process_time_ns()
            claims[i]=pick(predict(p))
            times.append((time.process_time_ns()-then)/1e6)
        model_reports[arch]=score(rows,legacy,claims,times)
    return dict(models=model_reports,legacy_receipt_sha256=sha(args.legacy),
                weights_receipt_sha256=sha(model_path),engine_sha256=legacy["engine_sha256"],
                index_sha256=legacy["index_sha256"])


def run_train(args, rows, info):
    if not args.models:
        raise ValueError("train requires new private --models directory")
    if min((s["photos"] for s in info["strata"]))<MIN_GROUPS or min(
            s["events"] for s in info["strata"])<2:
        raise ValueError("insufficient authorized development: >=5 source photos and >=2 events per quantity")
    if "mobilenetv3_small" in args.arches:
        # Probe both optional dependencies before accessing any image.
        import importlib.util
        mobile_net()
        if importlib.util.find_spec("onnx") is None:
            raise RuntimeError("Optional onnx is required for MobileNet artifact export")
    patches=[read_patch(r,args.media) for r in rows]
    truth=np.array([r["copies"] for r in rows])
    args.models.mkdir(mode=0o700,exist_ok=False)
    started=time.perf_counter()
    files={}
    for arch in args.arches:
        if arch=="ordinal":
            artifact=args.models/"ordinal.json"
            artifact.write_text(json.dumps(fit(np.asarray([ordinal_features(p) for p in patches]),truth)))
            parity=None
        else:
            artifact=args.models/"mobilenetv3_small.onnx"
            torch,net=fit_mobile(patches,truth,epochs=15)
            parity=mobile_onnx(torch,net,artifact)
        files[arch]=dict(filename=artifact.name,sha256=sha(artifact),size_bytes=artifact.stat().st_size,
                         max_onnx_cpu_abs_diff=parity)
    receipt=dict(schema=SCHEMA,partition="development",training_scope="authorized-real-physical-only",
                 abstention=[THRESHOLD,MARGIN],group_marks=training_groups(rows),models=files,
                 annotations_sha256=sha(args.annotations),withdrawals_sha256=sha(args.withdrawals))
    (args.models/"models.json").write_text(json.dumps(receipt,indent=2))
    return dict(models=files,training_wall_sec=round(time.perf_counter()-started,3))


def require_balanced_training(development,evaluation):
    a=Counter(r["copies"] for r in development)
    b=Counter(r["copies"] for r in evaluation)
    if any(a[k]<100 or b[k]<25 for k in range(1,5)):
        raise ValueError("insufficient authorized balance: need 100 development and 25 evaluation regions per quantity")


def verified_input(args):
    proof=json.loads(args.admission_receipt.read_text())
    payload={k:sha(getattr(args,k)) for k in ("annotations","consents","withdrawals")}
    if proof.get("schema")!="v8-admission-handoff-1" or proof.get("sha256")!=payload:
        raise ValueError("Phase 3 admission, current permission or withdrawals changed; run admission again")
    rows=json.loads(args.annotations.read_text())
    if not isinstance(rows,list) or len(rows)!=proof.get("eligible"):
        raise ValueError("Expected the bound approved.private.json array")
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("inventory","train","evaluate"))
    for name in ("annotations","consents","withdrawals","media","output","admission-receipt"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--legacy",type=Path)
    parser.add_argument("--arches",nargs="+",choices=ARCHES,default=list(ARCHES))
    args=parser.parse_args()
    cv.setNumThreads(1)
    rows=verified_input(args)
    ledger=json.loads(args.consents.read_text())
    withdrawn=set(json.loads(args.withdrawals.read_text()))
    chosen="evaluation" if args.action=="evaluate" else "development"
    accepted,excluded=eligible(rows,ledger,withdrawn,chosen)
    info=summary(accepted,excluded)
    payload=dict(info,action=args.action,partition=chosen,platform=platform.machine(),
                 python=platform.python_version(),opencv=cv.__version__,numpy=np.__version__)
    if args.action=="train":
        evaluation,_=eligible(rows,ledger,withdrawn,"evaluation")
        require_balanced_training(accepted,evaluation)
        payload.update(run_train(args,accepted,info))
    elif args.action=="evaluate":
        payload.update(run_eval(args,accepted))
    payload["peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with args.output.open("x") as f:json.dump(payload,f,indent=2)


if __name__=="__main__":main()
