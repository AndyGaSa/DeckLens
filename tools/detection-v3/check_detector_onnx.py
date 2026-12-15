"""Offline geometry-free CPU smoke; not accuracy or native parity."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import resource
import time

import numpy as np


def probe(path, size, threads, runs):
    import onnx
    import onnxruntime as rt
    onnx.checker.check_model(str(path))
    options = rt.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    model = rt.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    x = model.get_inputs()
    shape = [1, 3, size, size]
    if len(x)!=1 or x[0].shape!=shape or x[0].type!="tensor(float)":
        raise ValueError(f"Unexpected detector input: {[(item.type,item.shape) for item in x]}")
    arr = np.random.default_rng(1987).random(shape, dtype=np.float32)
    measurements=[]
    for i in range(3+runs):
        t=time.perf_counter()
        values=model.run(None,{x[0].name:arr})
        dt=time.perf_counter()-t
        if not values or any(not v.size or not np.isfinite(v).all() for v in values):
            raise ValueError("Nonfinite or empty detector outputs")
        if i>=3:
            measurements.append(dt*1000)
    return dict(graph_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                graph_bytes=path.stat().st_size, architecture=platform.machine(),
                ort_version=rt.__version__, provider=model.get_providers(),
                threads=threads, runs=runs, shapes=[list(v.shape) for v in values],
                graph_latency_ms_median=float(np.median(measurements)),
                graph_latency_ms_p95=float(np.percentile(measurements,95)),
                unix_peak_rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph", type=Path)
    p.add_argument("--size",type=int,choices=(320,416),required=True)
    p.add_argument("--threads",type=int,default=2)
    p.add_argument("--runs",type=int,default=30)
    a=p.parse_args()
    if min(a.threads,a.runs)<1:p.error("threads and runs must be positive")
    print(json.dumps(probe(a.graph,a.size,a.threads,a.runs),indent=2))
