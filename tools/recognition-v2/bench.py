"""Freeze and compare public DeckLens recognition data offline (no FastAPI/learning)."""
import argparse
from collections import Counter
import functools
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import tempfile
import time

SCHEMA = 1
SPLITS = ("development", "validation", "test")
ASSETS = ("catalog.json", "model.onnx", "index.npz", "local.ivf", "points.npz")
OPTIONAL_ASSETS = ("cards", "regional-v1")
URL = re.compile(r"https://(?:x|twitter)\.com/[A-Za-z0-9_]{1,15}/status/(\d{10,22})(?:/photo/[1-4])?")
PHOTO = re.compile(r"(\d{10,22})-[0-3]\.(?:jpg|jpeg|png|webp)")
CODE = re.compile(r"[A-Z0-9]{1,12}-\d{3}")
BASE_SETTINGS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "PYTHONHASHSEED",
)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as file:
        name = file.name
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")
    os.replace(name, path)


def group_name(value):
    return "".join(str(value).casefold().split())


def validate_manifest(rows, hashes=None):
    """Fail closed on reused players, photo/post variants and identical image bytes."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Manifest must be a nonempty list")
    seen_ids, groups = set(), {}
    for row in rows:
        ident = row["id"]
        match = URL.fullmatch(row["url"])
        if ident in seen_ids or not match or row.get("licence") != "public-post-reference":
            raise ValueError(f"duplicate id or non-public source: {ident}")
        seen_ids.add(ident)
        if row["split"] not in SPLITS or not group_name(row.get("player", "")):
            raise ValueError(f"split/player missing: {ident}")
        if row.get("exposed", False) and row["split"] != "development":
            raise ValueError(f"previously exposed labels cannot be held out: {ident}")
        truth = row["expected"]
        if (not truth or sum(truth.values()) != 51 or any(
                not CODE.fullmatch(k) or type(v) is not int or v < 1 for k,v in truth.items())):
            raise ValueError(f"invalid 50+leader reference: {ident}")
        tags = [("player",group_name(row["player"])), ("post",match[1])]
        for fn in (row["image"], row.get("leader_image")):
            if not fn:
                continue
            if not PHOTO.fullmatch(fn) or PHOTO.fullmatch(fn)[1] != match[1]:
                raise ValueError(f"unsafe or wrong-post filename: {fn}")
            tags.append(("filename",fn))
            if hashes and fn in hashes:
                tags.append(("image-bytes",hashes[fn]))
        variants = row.get("variant_groups", [])
        if not isinstance(variants, list) or any(not group_name(x) for x in variants):
            raise ValueError(f"missing variant group: {ident}")
        tags.extend(("variant",group_name(x)) for x in variants)
        for tag in tags:
            old = groups.setdefault(tag, row["split"])
            if old != row["split"]:
                raise ValueError(f"cross-split leakage by {tag[0]}: {ident}")
    return rows


def asset_paths(cache):
    cache = Path(cache)
    for name in ASSETS:
        path = cache / name
        if not path.is_file() or path.stat().st_size <= 0:
            raise ValueError(f"missing required full index asset: {name}")
        yield path
    for name in OPTIONAL_ASSETS:
        directory = cache / name
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                yield path


def lock_inputs(manifest, cache, photos, *, allow_missing=False):
    rows = validate_manifest(read(manifest))
    image_paths = {fn for row in rows for fn in (row["image"],row.get("leader_image")) if fn}
    available = {fn:sha(photos / fn) for fn in sorted(image_paths) if (photos / fn).is_file()}
    missing = sorted(image_paths - available.keys())
    if missing and not allow_missing:
        raise ValueError("missing public photos: " + ", ".join(missing))
    validate_manifest(rows, available)
    assets = {str(p.relative_to(cache)):sha(p) for p in asset_paths(cache)}
    return {"schema": SCHEMA, "manifest_sha256": sha(manifest), "assets": assets,
            "images": available, "missing_images": missing}


def verify_inputs(expected, manifest, cache, photos):
    actual = lock_inputs(manifest, cache, photos, allow_missing=bool(expected["missing_images"]))
    if actual != expected:
        raise ValueError("frozen input hashes differ (manifest, catalog/index/artwork, or photos)")


def rev(repo):
    result = subprocess.run(["git","-C",str(repo),"rev-parse","HEAD"],capture_output=True,text=True)
    if result.returncode:
        return None
    diff = subprocess.run(["git","-C",str(repo),"status","--porcelain"],capture_output=True,text=True,check=True)
    if diff.stdout:
        raise ValueError(f"checkout is not clean: {repo}; commit candidate first for reproducibility")
    return result.stdout.strip()


def errors(before, after):
    return {k:[before.get(k,0),after.get(k,0)] for k in sorted(before.keys() | after.keys())
            if before.get(k,0) != after.get(k,0)}


def counts(items):
    result = Counter()
    for c in items:
        if not c.get("excluded"):
            result[c["id"]] += int(c["qty"])
    return result


def numeric(value):
    if hasattr(value,"item"):
        return numeric(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value,(tuple,list)):
        return [numeric(x) for x in value]
    if value is None or isinstance(value,(int,float,str,bool)):
        return value
    return None


def scanner_trace(vision, np, stack, stages):
    """Record actual estimator calls, including null/abstention results; no ground truth."""
    def install(module, name, items_index=None, is_estimator=False):
        fn = getattr(module,name,None)
        if not callable(fn):
            return
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            result = fn(*args,**kwargs)
            if is_estimator and len(stack)<4096 and len(args)>=2:
                frame, quad = args[:2]
                if getattr(quad,"shape",None)==(4,2) and frame.ndim>=2:
                    coords = (quad/np.float32(frame.shape[1::-1])).tolist()
                    if np.isfinite(coords).all():
                        stack.append({"method":name,"result":numeric(result),
                                      "quad":coords,"frame_shape":list(frame.shape[:2]),
                                      "code":args[2] if name=="copies" and len(args)>2 else None,
                                      "probe":[k for k in ("recheck","verify_horizontal","right_probe","verify_second") if kwargs.get(k)]})
            elif len(stages)<128:
                value = result if isinstance(result,dict) and "items" in result else (
                    args[items_index] if items_index is not None and len(args)>items_index else [])
                items = value.get("items",[]) if isinstance(value,dict) else value
                if isinstance(items,list):
                    stages.append({"method":name,"counts":dict(counts(items))})
            return result
        setattr(module,name,wrapper)
    for n in ("copies","badge","large_badge","die","recover_die","vertical_stack"):
        install(vision,n,is_estimator=True)
    for n in ("_analyze","_scan_with_refinement","finish_scan"):
        install(vision,n)
    for module_name, names in {
        "print_runs":[("evidence",None,True),("narrow_run",None,True),("check_print_runs",1,False)],
        "regional":[("recover",1,False)], "refine":[("refine",1,False)],
        "right_stacks":[("check_right_stacks",1,False)],
        "repeated":[("recover_visible_copies",1,False)], "glare":[("recover_gaps",1,False),("recover_ends",1,False)],
    }.items():
        try:
            module=importlib.import_module(module_name)
        except ModuleNotFoundError as e:
            if e.name==module_name:
                continue
            raise
        for name,index,is_estimator in names:
            install(module,name,index,is_estimator)


def worker(repo, cache, photos, manifest, lock, split, out, *, trace):
    import cv2 as cv
    import numpy as np
    # Optionally use the same diagnostics implementation for both checkouts. It
    # never controls scanner decisions and receives no truth labels.
    try:
        # Keep the instrument independent from modules in the evaluated version.
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        from recognition_evidence import describe_region
    except ModuleNotFoundError as e:
        if e.name!="recognition_evidence":
            raise
        describe_region=None
    finally:
        sys.path.pop(0)
    sys.path.insert(0,str(repo))
    with tempfile.TemporaryDirectory(prefix="decklens-bench-") as temp:
        runtime = Path(temp)
        for asset in lock["assets"]:
            path=runtime/"cache"/asset
            path.parent.mkdir(parents=True,exist_ok=True)
            path.symlink_to(cache/asset)
        old=Path.cwd()
        os.chdir(runtime)
        try:
            import vision
            stack, stages = [], []
            if trace:
                scanner_trace(vision,np,stack,stages)
            catalogue = vision.catalog()
            results=[]
            worker_started=time.monotonic()
            selected = [r for r in validate_manifest(read(manifest),lock["images"])
                        if split == "all" or split == r["split"]]
            for i, row in enumerate(selected, 1):
                print(f"{out.stem}: {i}/{len(selected)}", file=sys.stderr, flush=True)
                start=time.monotonic()
                filenames=[fn for fn in (row["image"],row.get("leader_image")) if fn]
                report = {"id":row["id"], "image":row["image"], "split":row["split"]}
                if any(fn not in lock["images"] for fn in filenames):
                    results.append(dict(report,status="missing_frozen_image"))
                    continue
                stack.clear()
                stages.clear()
                try:
                    image=cv.imread(str(photos/row["image"]))
                    if image is None:
                        results.append(dict(report,status="unreadable_image"))
                        continue
                    result=vision.analyze(image)
                    items=result["items"]
                    if row.get("leader_image") and not any(
                        catalogue.get(c["id"],{}).get("kind")=="Leader" and not c.get("excluded") for c in items
                    ):
                        alternate=cv.imread(str(photos/row["leader_image"]))
                        if alternate is None:
                            results.append(dict(report,status="unreadable_leader_image"))
                            continue
                        for item in vision.analyze(alternate)["items"]:
                            if catalogue.get(item["id"],{}).get("kind")=="Leader" and not item.get("excluded"):
                                items.append(dict(item,quad=None,reason="Segunda imagen",review=True))
                                break
                    elapsed=time.monotonic()-start
                    actual=counts(items)
                    truth=row["expected"]
                    by_code={}
                    oriented=(cv.cvtColor(np.ascontiguousarray(np.rot90(image,-result["rotation"])),
                                          cv.COLOR_BGR2GRAY) if trace and describe_region is not None else None)
                    for item in items:
                        evidence=None
                        diagnostic_error=None
                        if trace and describe_region is not None and item.get("quad") is not None:
                            try:
                                evidence=describe_region(oriented,item)
                            except (ArithmeticError, ValueError, cv.error) as error:
                                # Diagnostic problems must not alter evaluation accuracy.
                                diagnostic_error=type(error).__name__
                        rec={k:item.get(k) for k in ("id","qty","quad","key","excluded","matches","review","reason",
                                                    "rawQty","priorQty","regionalScore","die","quantityV2","physicalV4","digitalMultiplierV4")}
                        rec["decision_reason"]=item.get("reason") or "base_scanner_no_explicit_reason"
                        rec["edge_and_cost_evidence"]=evidence
                        if diagnostic_error:
                            rec["diagnostic_error"]=diagnostic_error
                        by_code.setdefault(item["id"],[]).append(rec)
                    per_code=[{"expected_code":k if k in truth else None,
                               "detected_code":k if actual[k]>0 else None,
                               "expected_quantity":truth.get(k,0), "detected_quantity":actual[k],
                               "regions":by_code.get(k,[]),
                               "stage_quantities": [{"method":event["method"],"quantity":event["counts"].get(k,0)}
                                                    for event in stages]} for k in sorted(actual.keys() | truth.keys() | by_code.keys())]
                    results.append(dict(report,status="scanned",mode=result["mode"],
                        rotation=result["rotation"],seconds=elapsed,expected=truth,detected=dict(actual),
                        differences=errors(actual,truth),per_code=per_code,estimator_calls=stack[:],
                        **({k:result[k] for k in ("quadV3","quadV3Meta","physicalV4Meta") if k in result})))
                except Exception as e:
                    # Expose class only: exception text could contain environment paths.
                    results.append(dict(report,status="scanner_error",error_type=type(e).__name__,
                                        seconds=time.monotonic()-start))
            usage=resource.getrusage(resource.RUSAGE_SELF)
            children=resource.getrusage(resource.RUSAGE_CHILDREN)
        finally:
            os.chdir(old)
    write(out,{"schema":SCHEMA,"lock":lock,"opencv":cv.__version__, "numpy":np.__version__,
               "measurements":{"process_user_seconds":usage.ru_utime,"process_system_seconds":usage.ru_stime,
                               "process_peak_rss_kib":usage.ru_maxrss,
                               "child_peak_rss_kib":children.ru_maxrss,
                               "child_user_seconds":children.ru_utime,"child_system_seconds":children.ru_stime,
                               "wall_seconds_including_diagnostics":time.monotonic()-worker_started,
                               "frozen_asset_bytes":sum((cache/p).stat().st_size for p in lock["assets"]),
                               "frozen_photo_bytes":sum((photos/p).stat().st_size for p in lock["images"])},
               "diagnostics_enabled":trace,"results":results})


def score(doc):
    output = {}
    for split in SPLITS:
        rows=[r for r in doc["results"] if r["split"]==split]
        matrix, labels, problems = Counter(), Counter(), Counter()
        for r in rows:
            labels[r["status"]]+=1
            if r["status"]!="scanned":
                continue
            for card in r["per_code"]:
                expected, detected = card["expected_quantity"],card["detected_quantity"]
                matrix[f"{expected},{detected}"]+=1
                if expected!=detected:
                    problems["missing_code" if detected==0 else "extra_code" if expected==0 else "wrong_quantity"]+=1
        output[split]={"submitted":len(rows),"status":dict(labels),
                       "exact":sum(r["status"]=="scanned" and not r["differences"] for r in rows),
                       "error_categories":dict(problems),"quantity_confusion":dict(sorted(matrix.items()))}
    return output


def compare_pair(before,after):
    if before["lock"] != after["lock"] or (before["opencv"],before["numpy"]) != (after["opencv"],after["numpy"]):
        raise ValueError("variants do not share frozen inputs and dependency versions")
    a,b=({r["id"]:r for r in q["results"]} for q in (before,after))
    if a.keys()!=b.keys():
        raise ValueError("variants evaluated different row IDs")
    changes=[]
    for ident,r in a.items():
        s=b[ident]
        if (r["status"],r.get("differences")) != (s["status"],s.get("differences")):
            changes.append({"id":ident,"before_status":r["status"],"after_status":s["status"],
                            "before":r.get("differences"),"after":s.get("differences")})
    return {"before":score(before),"after":score(after),"changes":changes,
            "before_resources":before["measurements"],"after_resources":after["measurements"]}


def settings(values):
    out={}
    for v in values:
        name, sep, value=v.partition("=")
        if not sep or not re.fullmatch(r"DECKLENS_[A-Z0-9_]+",name):
            raise ValueError("settings must have form DECKLENS_NAME=value")
        out[name]=str(absolute(value)) if name=="DECKLENS_COUNT_V2_WEIGHTS" else value
    return out


def describe_settings(config):
    report=dict(config)
    name="DECKLENS_COUNT_V2_WEIGHTS"
    if name in config:
        path=Path(config[name])
        if not path.is_file():
            raise ValueError("specified quantity weights are missing")
        report[name]={"filename":path.name,"sha256":sha(path),"size_bytes":path.stat().st_size}
    return report


def run_pair(a):
    expected=read(a.lock)
    verify_inputs(expected,a.manifest,a.cache,a.photos)
    commits=[rev(a.baseline),rev(a.candidate)]
    if not all(commits):
        raise ValueError("both variants must be committed Git checkouts")
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    base_environment={k:v for k,v in os.environ.items() if not k.startswith("DECKLENS_")}
    base_environment.update(dict(zip(BASE_SETTINGS,("1","1","1","0"))))
    configs = {role:settings(values) for role,values in
               (("before",a.baseline_setting),("after",a.candidate_setting))}
    signatures = {role:describe_settings(config) for role,config in configs.items()}
    for role, repo in (("before",a.baseline),("after",a.candidate)):
        destination=out/(role+".json")
        env=base_environment | configs[role]
        cmd=[sys.executable,str(Path(__file__).resolve()),"_worker",
            *map(str,(repo,a.cache,a.photos,a.manifest,a.lock,a.split,destination))]
        if a.trace:
            cmd.append("--trace")
        subprocess.run(cmd,env=env,check=True,timeout=a.timeout)
        verify_inputs(expected,a.manifest,a.cache,a.photos)
        if any(describe_settings(config)!=signatures[role] for role,config in configs.items()):
            raise ValueError("quantity model changed during comparison")
    before,after=(read(out/(role+".json")) for role in ("before","after"))
    summary=compare_pair(before,after)
    summary.update(baseline_commit=commits[0], candidate_commit=commits[1],
                   feature_settings=signatures,
                   cached_local_index=True)
    write(out/"comparison.json",summary)
    print(json.dumps({k:summary[k] for k in ("before","after")},ensure_ascii=False))


def absolute(value):
    return Path(value).resolve()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="cmd",required=True)
    for action in ("freeze","compare"):
        p=sub.add_parser(action)
        for k in ("manifest","cache","photos","lock"):
            p.add_argument("--"+k,type=absolute,required=True)
        if action=="freeze":
            p.add_argument("--allow-missing",action="store_true")
        else:
            for k in ("baseline","candidate","out"):
                p.add_argument("--"+k,type=absolute,required=True)
            for k in ("baseline","candidate"):
                p.add_argument("--"+k+"-setting", action="append",default=[])
            p.add_argument("--split",choices=(*SPLITS,"all"),default="all")
            p.add_argument("--trace",action="store_true")
            p.add_argument("--timeout",type=int,default=5400,help="Seconds per version")
    p=sub.add_parser("_worker",help=argparse.SUPPRESS)
    for k in ("repo","cache","photos","manifest","lock"):
        p.add_argument(k,type=absolute)
    p.add_argument("split",choices=(*SPLITS,"all"))
    p.add_argument("out",type=absolute)
    p.add_argument("--trace",action="store_true")
    args=parser.parse_args()
    if args.cmd=="freeze":
        info=lock_inputs(args.manifest,args.cache,args.photos,allow_missing=args.allow_missing)
        write(args.lock,info)
        print(f"frozen assets={len(info['assets'])} images={len(info['images'])} missing={len(info['missing_images'])}")
    elif args.cmd=="compare":
        run_pair(args)
    else:
        worker(args.repo,args.cache,args.photos,args.manifest,read(args.lock),args.split,args.out,trace=args.trace)


if __name__=="__main__":
    main()
