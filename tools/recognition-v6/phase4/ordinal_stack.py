"""Private, explicitly consented physical-stack train/evaluate CLI; not used by scanner."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

import cv2 as cv
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from quantity_model_v2 import crop_gray, features, FEATURE_VERSION

SCOPE="decklens-local-training"
MIN_PHOTOS_PER_CLASS=5
CONFIDENCE=.70
MARGIN=.15
HEX=re.compile(r"[0-9a-f]{64}\Z")
ID=re.compile(r"[A-Za-z0-9_-]{1,100}\Z")
PARTS={"development","evaluation","reserved"}


def admit(rows, consents, withdrawals, selected):
    if selected not in ("development","evaluation"):
        raise ValueError("reserved partitions cannot be opened")
    by_group={}
    seen=set()
    seen_regions={}
    admitted=[]
    dropped=Counter()
    for r in rows:
        try:
            part=r["partition"]
            ids=[r[k] for k in ("id","photo_group","player_group","variant_group","consent_ref")]
            sha=r["sha256"]
            if part not in PARTS or not all(isinstance(s,str) and ID.fullmatch(s) for s in ids):
                raise ValueError("invalid groups")
            if not isinstance(sha,str) or not HEX.fullmatch(sha) or ids[0] in seen:
                raise ValueError("invalid or duplicate annotation")
            seen.add(ids[0])
            # Check opaque group identity only; sealed rows never have their labels or pixels inspected.
            for k,value in zip(("photo","player","variant","sha"),(*ids[1:4],sha)):
                if by_group.setdefault((k,value),part) != part:
                    raise ValueError("cross-partition image/player/variant")
            if part != selected:
                continue
            if withdrawals.intersection([*ids,sha]):
                dropped["withdrawn"]+=1
                continue
            receipt=consents.get(ids[4],{})
            if (receipt.get("scope") != SCOPE or receipt.get("sha256") != sha
                    or receipt.get("authority_confirmed") is not True
                    or not isinstance(receipt.get("provenance_ref"),str)
                    or not ID.fullmatch(receipt["provenance_ref"])
                    or r.get("origin")!="real" or r.get("checked_visual") is not True):
                dropped["no_documented_permission_or_review"]+=1
                continue
            if r.get("ambiguity") != "none" or r.get("stack_kind") != "physical":
                dropped["unsupported_or_ambiguous"]+=1
                continue
            n=r["copies"]
            if type(n) is not int or n not in (1,2,3,4):
                dropped["outside_1_to_4"]+=1
                continue
            q=np.asarray(r["quad"],np.float32)
            if (q.shape!=(4,2) or not np.isfinite(q).all() or np.any(q<0) or np.any(q>1)
                    or not cv.isContourConvex(q) or cv.contourArea(q,oriented=True)<=0):
                raise ValueError("invalid clockwise normalized front-face quad")
            pos=(sha,tuple(sorted(map(tuple,q.tolist()))))
            if pos in seen_regions:
                if n != seen_regions[pos]:
                    raise ValueError("contradictory region labels")
                dropped["duplicate_region"]+=1
                continue
            seen_regions[pos]=n
            admitted.append(r)
        except (KeyError,TypeError) as err:
            raise ValueError("malformed annotation record") from err
    return admitted,dict(dropped)


def features_from_media(admitted,media):
    xs=[]
    for r in admitted:
        path=media/(r["sha256"]+".jpg")
        if path.is_symlink():raise ValueError("expected private canonical JPEG")
        data=path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=r["sha256"]:
            raise ValueError("media digest mismatch")
        im=cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_GRAYSCALE)
        if im is None:raise ValueError("JPEG decode failed")
        patch=crop_gray(im,np.float32(r["quad"])*np.float32(im.shape[::-1]))
        if patch is None:raise ValueError("unsupported physical stack geometry")
        xs.append(features(patch))
    return np.asarray(xs)


def sigmoid(z):
    return 1/(1+np.exp(-np.clip(z,-35,35)))


def probabilities(X,model):
    score=((X-model["mean"])/model["scale"]) @ model["w"]
    c=sigmoid(score[:,None]-model["cuts"])
    return np.column_stack((1-c[:,0],c[:,0]-c[:,1],c[:,1]-c[:,2],c[:,2]))


def fit(X,y):
    # Proportional odds model: one shared visual direction, three ordered cuts.
    mean=X.mean(0); scale=np.maximum(X.std(0),.015)
    z=(X-mean)/scale
    w=np.zeros(X.shape[1])
    cuts=np.array([-1.,0.,1.])
    targets=y[:,None]>np.arange(1,4)
    for i in range(500):
        err=sigmoid((z@w)[:,None]-cuts)-targets
        step=.10/(1+i/300)
        w-=step*(z.T@err.mean(1)/len(y)+.03*w)
        cuts+=step*err.mean(0)
        cuts=np.maximum.accumulate(cuts-np.arange(3)*.06)+np.arange(3)*.06
    return {k:v.tolist() for k,v in dict(mean=mean,scale=scale,w=w,cuts=cuts).items()}


def evaluate(P,y,base):
    rank=np.argsort(P,axis=1)
    top=rank[:,-1]
    accept=(P[np.arange(len(y)),top]>=CONFIDENCE)&(
        P[np.arange(len(y)),top]-P[np.arange(len(y)),rank[:,-2]]>=MARGIN)
    shadow=np.where(accept,top+1,base)
    matrix=lambda values:[[int(np.sum((y==a)&(values==b))) for b in range(1,5)] for a in range(1,5)]
    return dict(paired_regions=len(y), abstentions=int(np.sum(~accept)),
        baseline_mae=float(np.mean(abs(base-y))),candidate_mae=float(np.mean(abs(shadow-y))),
        baseline_exact=int(np.sum(base==y)),candidate_exact=int(np.sum(shadow==y)),
        improved=int(np.sum(abs(shadow-y)<abs(base-y))),regressed=int(np.sum(abs(shadow-y)>abs(base-y))),
        baseline_matrix=matrix(base),candidate_matrix=matrix(shadow),
        note="fixed abstention criteria; fallback to paired legacy; not a deployment decision")


def region_hash(row):
    """Can be created by an independent region scorer without reading labels."""
    payload = [row["sha256"], np.asarray(row["quad"], dtype=float).tolist()]
    return hashlib.sha256(json.dumps(payload,separators=(",",":")).encode()).hexdigest()


def pair_legacy(accepted, by_id):
    paired = []
    for row in accepted:
        baseline = by_id.get(row["id"])
        if not isinstance(baseline,dict):
            continue
        if baseline.get("region_sha256") != region_hash(row):
            raise ValueError("legacy region digest mismatch")
        if type(baseline.get("qty")) is int and baseline["qty"] in (1,2,3,4):
            paired.append((row,baseline["qty"]))
    return paired


def group_marks(rows):
    return sorted({hashlib.sha256(f"{k}:{r[k]}".encode()).hexdigest()
                   for r in rows for k in ("sha256","player_group","photo_group","variant_group")})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("inventory","train","evaluate"))
    for arg in ("annotations","consents","withdrawals","media","output"):
        p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--model",type=Path)
    p.add_argument("--legacy",type=Path,help="frozen blind legacy quantities keyed by annotation ID")
    a=p.parse_args()
    rows=[json.loads(line) for line in a.annotations.read_text().splitlines() if line.strip()]
    consent=json.loads(a.consents.read_text())
    withdrawn=set(json.loads(a.withdrawals.read_text()))
    chosen="evaluation" if a.action=="evaluate" else "development"
    accepted,dropped=admit(rows,consent,withdrawn,chosen)
    per_class={str(i): len({r["photo_group"] for r in accepted if r["copies"]==i}) for i in range(1,5)}
    report=dict(partition=chosen,eligible_regions=len(accepted),distinct_photo_groups_per_class=per_class,
                exclusions=dropped,minimum_photo_groups_per_train_class=MIN_PHOTOS_PER_CLASS)
    if a.action=="train":
        if min(per_class.values())<MIN_PHOTOS_PER_CLASS:
            p.exit(2,"Insufficient eligible development photos; no fit or weights written.\n")
        accepted.sort(key=lambda r:r["id"])
        X=features_from_media(accepted,a.media)
        y=np.array([r["copies"] for r in accepted])
        report.update(model=fit(X,y),feature_version=FEATURE_VERSION,training_group_hashes=group_marks(accepted),
                      training_annotations_sha256=hashlib.sha256(a.annotations.read_bytes()).hexdigest())
    if a.action=="evaluate":
        if not a.model or not a.legacy:p.error("evaluate requires --model and --legacy")
        fit_doc=json.loads(a.model.read_text())
        if fit_doc.get("partition")!="development" or fit_doc.get("feature_version")!=FEATURE_VERSION:
            raise ValueError("not a compatible development-only model")
        if set(group_marks(accepted)) & set(fit_doc["training_group_hashes"]):
            raise ValueError("evaluation source overlaps training")
        legacy=json.loads(a.legacy.read_text())
        if not HEX.fullmatch(legacy.get("engine_sha256","")) or not HEX.fullmatch(legacy.get("index_sha256","")):
            raise ValueError("legacy baseline must declare frozen engine and index")
        by_id=legacy["quantities"]
        pairs=pair_legacy(accepted,by_id)
        paired=[r for r,_ in pairs]
        report["no_paired_legacy"]=len(accepted)-len(paired)
        if not paired:p.exit(2,"No authorised evaluation regions with a supported paired baseline.\n")
        X=features_from_media(paired,a.media)
        y=np.array([r["copies"] for r in paired])
        base=np.array([n for _,n in pairs])
        report.update(evaluate(probabilities(X,fit_doc["model"]),y,base))
        report.update(legacy_engine_sha256=legacy["engine_sha256"],legacy_index_sha256=legacy["index_sha256"],
                      model_sha256=hashlib.sha256(a.model.read_bytes()).hexdigest())
    with a.output.open("x") as fp:json.dump(report,fp,indent=2)


if __name__=="__main__":
    main()
