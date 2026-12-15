"""Model graph smoke only: random initialization and zero input, never a trained score."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import setuptools  # shim used by pinned YOLOX profiling deps on Python 3.12
import sys
import time

import numpy as np
import torch

def model(kind,path):
    sys.path.insert(0,str(path))
    if kind=="yolox":
        from yolox.exp import get_exp
        p=path/"exps/default/yolox_nano.py"
        e=get_exp(str(p),None)
        e.num_classes=1
        native=e.get_model()
        native.head.decode_in_inference=False
        return native,416
    # The pinned NanoDet logger imports the older alias; this entry point
    # only calls model.forward, not Lightning training or logging.
    import pytorch_lightning.loggers as lightlog
    if not hasattr(lightlog,"LightningLoggerBase"):
        lightlog.LightningLoggerBase=lightlog.Logger
        import pytorch_lightning.loggers.base as legacy_log
        from pytorch_lightning.loggers.logger import rank_zero_experiment
        legacy_log.rank_zero_experiment=rank_zero_experiment
    from nanodet.model.arch import build_model
    from nanodet.util import cfg,load_config
    load_config(cfg,str(path/"config/nanodet-plus-m_320.yml"))
    cfg.defrost()
    cfg.model.arch.backbone.pretrain=False
    cfg.model.arch.head.num_classes=1
    cfg.model.arch.aux_head.num_classes=1
    cfg.freeze()
    return build_model(cfg.model),320


def run(kind,upstream,out):
    import onnx
    import onnxruntime as rt
    torch.manual_seed(1987)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    m,size=model(kind,upstream)
    m.eval()
    out.mkdir(parents=True,exist_ok=True)
    artifact=out/(kind+"-random-test-only.onnx")
    if artifact.exists():raise FileExistsError(artifact)
    x=torch.zeros((1,3,size,size))
    with torch.no_grad():
        raw=m(x)
        assert torch.isfinite(raw).all()
        torch.onnx.export(m,x,artifact,opset_version=11,input_names=["image"],output_names=["raw"],
                          do_constant_folding=True,dynamo=False)
    onnx.checker.check_model(str(artifact))
    opt=rt.SessionOptions()
    opt.intra_op_num_threads=2
    opt.inter_op_num_threads=1
    session=rt.InferenceSession(str(artifact),sess_options=opt,providers=["CPUExecutionProvider"])
    feeds={"image":x.numpy()}
    for _ in range(3):y,=session.run(None,feeds)
    duration=[]
    for _ in range(8):
        t=time.perf_counter(); y,=session.run(None,feeds); duration.append(1000*(time.perf_counter()-t))
    if not np.isfinite(y).all():raise ValueError("nonfinite ONNX graph")
    return dict(model=kind,mode="random_weights_zero_input_graph_only_not_accuracy",size=size,
                torch=torch.__version__,onnx=onnx.__version__,ort=rt.__version__,
                pytorch_shape=list(raw.shape),onnx_shape=list(y.shape),params=sum(p.numel() for p in m.parameters()),
                hash=hashlib.sha256(artifact.read_bytes()).hexdigest(),onnx_bytes=artifact.stat().st_size,
                median_onnx_ms_x86=statistics.median(duration),threads=2)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",choices=("yolox","nanodet"),required=True)
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=run(a.model,a.upstream.resolve(),a.out.resolve())
    (a.out/(a.model+"-smoke.json")).write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
