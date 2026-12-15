"""Fresh three-arm benchmark after a seven-case preview; keep output private."""
import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

from gate import HISTORICAL_MANIFEST_SHA256


def worker(config, out, subset):
    repo=Path(config["repo"]).resolve(strict=True)
    lib=repo/"tools"/"recognition-v2"
    sys.path.insert(0,str(lib))
    spec=importlib.util.spec_from_file_location("frozen_bench",lib/"bench.py")
    bench=importlib.util.module_from_spec(spec); spec.loader.exec_module(bench)
    manifest, cache, photos, lock=(Path(config[x]).resolve(strict=True) for x in ("manifest","cache","photos","lock"))
    import hashlib
    if hashlib.sha256(manifest.read_bytes()).hexdigest()!=HISTORICAL_MANIFEST_SHA256:
        raise ValueError("Not the historical frozen manifest; refusing to load images")
    archived=json.loads(lock.read_bytes())
    if archived!=bench.lock_inputs(manifest,cache,photos,allow_missing=False):
        raise ValueError("Frozen lock differs before scanner execution")
    if subset:
        original=bench.validate_manifest
        def filtered(*args, **kwargs):
            result=original(*args,**kwargs)
            if len(result)!=34 or any(r["split"]!="development" for i,r in enumerate(result,1) if i in subset):
                raise ValueError("Unexpected frozen subset")
            return [r for i,r in enumerate(result,1) if i in subset]
        bench.validate_manifest=filtered
    bench.worker(repo,cache,photos,manifest,archived,"all",Path(out),trace=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--changes", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--preview-only", action="store_true")
    p.add_argument("--reuse-preview", type=Path,
                   help="Skip the repeated warm-up scans using existing same-lock seven-case previews")
    p.add_argument("--acknowledge-quiet-cpu", action="store_true",
                   help="Operator confirms no competing benchmark processes for full benchmark")
    a=p.parse_args()
    if not a.preview_only and not a.acknowledge_quiet_cpu:
        p.error("Full benchmark requires an operator quiet-CPU check")
    config=json.loads(a.config.read_bytes())
    if list(config)!=["base","corrected","candidate"]:
        p.error("Configuration must contain the three named arms in order")
    with a.changes.open(newline="") as src:
        seven=sorted({int(x["case"].removeprefix("case-")) for x in csv.DictReader(src)})
    if len(seven)!=7:
        p.error("Expected seven V5 changed cases")
    if a.preview_only and a.reuse_preview:
        p.error("--preview-only and --reuse-preview are mutually exclusive")
    preview_digests={}
    if a.reuse_preview:
        for name,c in config.items():
            prior=(a.reuse_preview/f"preview-{name}.json").read_bytes()
            parsed=json.loads(prior)
            if parsed["lock"]!=json.loads(Path(c["lock"]).read_bytes()) or len(parsed["results"])!=7:
                raise ValueError(f"{name}: incompatible prior seven-case preview")
            import hashlib
            preview_digests[name]=hashlib.sha256(prior).hexdigest()
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    import hashlib
    import platform
    digests={}; meta={}
    sidecar=config["candidate"].get("flags",{}).get("DECKLENS_ADDITIVE_SIFT_V51_INDEX")
    sidehash=config["candidate"].get("sidecar_sha256")
    if sidecar and hashlib.sha256(Path(sidecar).read_bytes()).hexdigest()!=sidehash:
        raise ValueError("Sidecar digest mismatch before evaluation")
    phases=("preview",) if a.preview_only else (("full",) if a.reuse_preview else ("preview","full"))
    for phase in phases:
        for name,c in config.items():
            repo=Path(c["repo"])
            branch=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
            if branch!=c["commit"] or subprocess.check_output(["git","-C",str(repo),"status","--porcelain"],text=True).strip():
                raise ValueError(f"{name}: experiment needs a clean pinned checkout")
            settings=c.get("flags",{})
            if any(not x.startswith("DECKLENS_") for x in settings):
                raise ValueError("Only scanner flags permitted")
            env={**{k:os.environ[k] for k in ("PATH","HOME") if k in os.environ},
                 "PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":"0","OPENBLAS_NUM_THREADS":"1",
                 "OMP_THREAD_LIMIT":"1","MKL_NUM_THREADS":"1",**settings}
            out=a.out.resolve()/f"{phase}-{name}.json"
            subprocess.run([sys.executable,str(Path(__file__).resolve()),"_worker",json.dumps(c),str(out),
                            json.dumps(seven if phase=="preview" else [])],env=env,check=True)
            if phase=="preview":
                preview_digests[name]=hashlib.sha256(out.read_bytes()).hexdigest()
            if phase=="full":
                digests[name]=hashlib.sha256(out.read_bytes()).hexdigest()
                meta[name]=dict(commit=branch,flags={k:(Path(v).name if k.endswith("_INDEX") else v) for k,v in sorted(settings.items())})
    if sidecar and hashlib.sha256(Path(sidecar).read_bytes()).hexdigest()!=sidehash:
        raise ValueError("Sidecar digest mismatch after evaluation")
    if not a.preview_only:
        (a.out/"performance-receipt.json").write_text(json.dumps(
            dict(trace_sha256=digests,serialized=True,no_competing_scans=True,
                 preview_trace_sha256=preview_digests,candidate_sidecar_sha256=sidehash,architecture=platform.machine(),python=platform.python_version(),arms=meta),indent=2))


if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="_worker":
        worker(json.loads(sys.argv[2]),sys.argv[3],json.loads(sys.argv[4]))
    else:
        main()
