"""Private offline replay of named, verified development inputs only."""
import argparse, hashlib, json, os, sys, tempfile
from pathlib import Path
CODES={
'h04':{'OP18-088'},'h07':{'EB05-033'},'h15':{'ST32-002'},'h21':{'ST25-004'},'h23':{'OP09-060'},
'h26':{'OP13-001'},'known-development-12':{'OP18-060'},'known-development-13':{'OP17-062'}}
FLAGS={'DECKLENS_STABLE_SPAN_RETRY_V51':'1','DECKLENS_DIGITAL_QUANTITY_V7':'candidate',
'DECKLENS_DIGITAL_QUANTITY_V8':'shadow','DECKLENS_DIGITAL_PROMO_V8':'shadow'}
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def trace(frame, cv, vision, geometry, sink, codes):
    events, actual, quantities = [], [], []
    def hook(stage, row):
        if stage in ("candidate_region","final","geometry_search") or row.get("key","").split("_")[0] in codes:
            events.append(dict(row,stage=stage))
    token = sink.set(hook)
    originals = {k:getattr(cv,k) for k in ('estimateAffinePartial2D','estimateAffine2D')}
    def wrap(name):
        base = originals[name]
        def observe(src,target,*args,**kwargs):
            result=base(src,target,*args,**kwargs)
            caller=sys._getframe(1)
            if caller.f_code is geometry.locate.__code__:
                d=caller.f_locals
                if d.get("key","").split("_")[0] in codes:
                    mask=result[1]; h,w=d["im"].shape[:2]
                    nrm=(target/[w*d["scale"],h*d["scale"]]).round(6)
                    actual.append(dict(key=d["key"], pass_scale=d["enhance"], transform=name,
                        source=src.round(2).tolist(), target=nrm.tolist(),
                        accepted=mask.ravel().astype(int).tolist() if mask is not None else None))
            return result
        return observe
    original_copies=vision.copies
    def copies(im,q,code,*args,**kwargs):
        result=original_copies(im,q,code,*args,**kwargs)
        if code in codes and isinstance(result,(int,float)):
            h,w=im.shape[:2];quantities.append(dict(code=code, options={k:v for k,v in kwargs.items() if isinstance(v,(int,bool))},
                value=int(result), quad=(q/[w,h]).round(6).tolist()))
        return result
    try:
        for k in originals: setattr(cv,k,wrap(k))
        vision.copies=copies
        result=vision.analyze(frame)
        return result,events,actual,quantities
    finally:
        vision.copies=original_copies
        for k,f in originals.items(): setattr(cv,k,f)
        sink.reset(token)
def run(args):
    import cv2 as cv
    import numpy as np
    cv.setNumThreads(2)
    for k in list(os.environ):
        if k.startswith("DECKLENS_"): del os.environ[k]
    os.environ.update(FLAGS)
    sys.path.insert(0,str(args.engine))
    import vision
    import geometry
    from omission_trace import sink
    bank={x["alias"]:x for x in json.loads(args.manifest.read_text()) if x["alias"] in CODES and "development" in x["slice"]}
    old_main=json.loads(args.historical_main.read_text())
    if set(old_main)!={"h04","h07","h15","h21","h23"} or any(Path(str(v)).name!=v for v in old_main.values()):
        raise SystemExit("unexpected V7 development main input")
    args.out.mkdir(exist_ok=True,parents=True,mode=0o700)
    with tempfile.TemporaryDirectory() as isolated:
        cwd=Path.cwd()
        try:
            os.chdir(isolated); Path("cache").symlink_to(args.cache,target_is_directory=True)
            index={str(k) for k in np.load("cache/index.npz")["keys"]}
            geo={str(k) for k in np.load("cache/points.npz")["keys"]}
            for alias in args.only or CODES:
                codes=CODES[alias]
                print(alias,flush=True)
                payload={"slice":bank[alias]["slice"],"codes":sorted(codes),"photo":[],
                    "catalog":{c:{"recognition_keys":sorted(k for k in index if k.split("_")[0]==c),
                    "geometry_keys":sorted(k for k in geo if k.split("_")[0]==c)} for c in codes}}
                oldhash=digest(args.historical_images/old_main[alias]) if alias in old_main else None
                for photo in bank[alias]["images"]:
                    p=args.images/photo["file"]
                    if digest(p)!=photo["sha256"]: raise SystemExit("image hash mismatch")
                    frame=cv.imread(str(p))
                    if frame is None: raise ValueError(f"{alias}: unreadable image")
                    a,e,f,q=trace(frame,cv,vision,geometry,sink,codes)
                    payload["photo"].append(dict(file=photo["file"],sha256=photo["sha256"], matches_v7_main=oldhash==photo["sha256"],
                       size=list(frame.shape[:2]), mode=a["mode"],rotation=a.get("rotation",0),events=e,affine=f,quantity=q,items=a["items"]))
                if alias in old_main and sum(p["matches_v7_main"] for p in payload["photo"])!=1:
                    raise SystemExit(f"{alias}: V7 main bytes not found")
                (args.out/(alias+".private.json")).write_text(json.dumps(payload,ensure_ascii=False,default=lambda v:v.item())+"\n")
        finally: os.chdir(cwd)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","cache","manifest","images","historical-images","historical-main","out"):
        p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--only",nargs="*",choices=tuple(CODES))
    run(p.parse_args())
