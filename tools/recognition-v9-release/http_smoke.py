"""POST the exact production upload route via ASGI in a disposable local runtime."""
import argparse
import asyncio
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter
import resource

GEOMETRY="DECKLENS_STABLE_SPAN_RETRY_V51"
DIGITAL=("DECKLENS_DIGITAL_QUANTITY_V7","DECKLENS_DIGITAL_QUANTITY_V8")
PHYSICAL=("DECKLENS_PHYSICAL_V9","DECKLENS_ROLE_V9","DECKLENS_LOCAL_OMISSION_V9")
NAMES=(GEOMETRY,)+DIGITAL+PHYSICAL
ARMS={
  "off":{},
  "unknown":{n:"unexpected" for n in NAMES},
  "shadow":{n:"shadow" for n in (*DIGITAL,*PHYSICAL)},
  "combined":{GEOMETRY:"1",**{n:"candidate" for n in (*DIGITAL,*PHYSICAL)}},
}

async def post(app, raw):
    head=b'--decklens-local\r\nContent-Disposition: form-data; name="file"; filename="deck.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'
    body=head+raw+b'\r\n--decklens-local--\r\n'
    scope={"type":"http","asgi":{"version":"3.0"},"http_version":"1.1","method":"POST",
        "scheme":"http","path":"/api/scan","root_path":"","query_string":b"mode=auto",
        "headers":[(b"host",b"isolated.local"),(b"content-type",b"multipart/form-data; boundary=decklens-local"),
                   (b"content-length",str(len(body)).encode())],"client":("127.0.0.1",1),"server":("isolated.local",80)}
    sent=[]
    async def send(message): sent.append(message)
    first=True
    async def receive():
        nonlocal first
        if not first: return {"type":"http.disconnect"}
        first=False
        return {"type":"http.request","body":body,"more_body":False}
    await app(scope,receive,send)
    status=next(x["status"] for x in sent if x["type"]=="http.response.start")
    return status,json.loads(b"".join(x["body"] for x in sent if x["type"]=="http.response.body"))

def summarize(payload):
    counts=Counter()
    for item in payload.get("items",[]):
        if not item.get("excluded"): counts[item["id"]]+=item["qty"]
    ignoring={"digitalQuantityV7","digitalQuantityV8","physicalV9","visibleLeaderV9","localOmissionV9","visibleLeaderV9Error"}
    def strip(x):
        if isinstance(x,dict): return {k:strip(v) for k,v in x.items() if k not in ignoring and k!="ticket"}
        if isinstance(x,list): return [strip(y) for y in x]
        return x
    bare=hashlib.sha256(json.dumps(strip(payload),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    diagnostic=any(k in payload for k in ignoring) or any(set(item)&ignoring for item in payload.get("items",[]))
    return dict(counts=dict(counts), bare_payload_sha256=bare, diagnostics=diagnostic)

def main(p):
    raw_manifest=p.manifest.read_bytes()
    if hashlib.sha256(raw_manifest).hexdigest()!=p.manifest_sha256:
        raise SystemExit("Known-bank manifest hash mismatch")
    rows=json.loads(raw_manifest)
    matches=[r for r in rows if r["alias"] in p.only]
    if len(matches)!=len(set(p.only)) or len(rows)!=53:
        raise SystemExit("Require the known 53 and explicitly selected aliases")
    if any(not (r["slice"] in {"development_digital","development_photo","historical34_development"}) for r in matches):
        raise SystemExit("HTTP smoke only accepts development cases")
    sys.path.insert(0,str(p.repo))
    for k in list(os.environ):
        if k.startswith("DECKLENS_"): del os.environ[k]
    with tempfile.TemporaryDirectory(prefix="v9-release-http-") as tmp:
        runtime=Path(tmp); os.chdir(runtime)
        (runtime/"static").symlink_to(p.repo/"static")
        (runtime/"cache").mkdir()
        for asset in ("index.npz","points.npz","local.ivf","catalog.json","cards","model.onnx","regional-v1"):
            (runtime/"cache"/asset).symlink_to(p.cache/asset)
        # ASGI request routing exercises the real upload handler; lifespan
        # deliberately isn't invoked, so idle trainers cannot start or fetch.
        from app import app
        results=[]
        for r in matches:
            image=r["images"][0]
            leaf=Path(image["file"])
            if leaf.name!=image["file"]: raise ValueError("outside image directory")
            raw=(p.images/leaf).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=image["sha256"]: raise ValueError("image hash mismatch")
            for arm in p.arm:
                for k in NAMES: os.environ.pop(k,None)
                os.environ.update(ARMS[arm])
                t=perf_counter()
                status,payload=asyncio.run(post(app,raw))
                result=dict(alias=r["alias"],arm=arm,status=status,seconds=round(perf_counter()-t,4),**summarize(payload))
                results.append(result)
                print(arm,r["alias"],status,flush=True)
        invalid,_=asyncio.run(post(app,b"synthetic invalid image"))
        if any(x["status"]!=200 for x in results) or invalid!=422: raise SystemExit("Unexpected endpoint status")
        with os.fdopen(os.open(p.out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f: json.dump({"invalid_status":invalid,"rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                             "results":results},f,indent=2)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","cache","manifest","images","out"): p.add_argument("--"+n,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--manifest-sha256",default="36b91e60319460364094e2545e3ce0e412a7b49ca19202fec5d21449d0b31961")
    p.add_argument("--arm",nargs="+",choices=tuple(ARMS),required=True)
    p.add_argument("--only",nargs="+",required=True)
    main(p.parse_args())
