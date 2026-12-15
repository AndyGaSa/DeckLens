"""Small five-class grayscale badge CNN. No implicit loading or scan mutation."""
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

LABELS=("reject","1","2","3","4")
SIDE=24
FILTERS=8
INPUT_VERSION="digit-badge-v7.1"


def prepare(gray):
    g=np.asarray(gray)
    if g.ndim!=2 or min(g.shape)<5 or max(g.shape)/min(g.shape)>3 or not np.isfinite(g).all():
        return None
    g=np.clip(g,0,255).astype(np.uint8)
    ratio=SIDE/max(g.shape)
    h,w=(round(n*ratio) for n in g.shape)
    resized=cv.resize(g,(w,h),interpolation=cv.INTER_AREA if ratio<=1 else cv.INTER_LINEAR)
    bg=np.median(np.concatenate([g[0],g[-1],g[:,0],g[:,-1]]))
    canvas=np.full((SIDE,SIDE),bg,np.float32)
    y,x=(SIDE-h)//2,(SIDE-w)//2
    canvas[y:y+h,x:x+w]=resized
    return (canvas-127.5)/127.5


def windows(X):
    # valid 4x4 convolution, stride 2. Pool complete 2x2 cells only.
    v=sliding_window_view(X,(4,4),axis=(1,2))[:,::2,::2][:,:10,:10]
    return np.ascontiguousarray(v.reshape(len(X),100,16))


def softmax(Z):
    e=np.exp(Z-Z.max(1,keepdims=True))
    return e/e.sum(1,keepdims=True)


def forward(W,model,ret=False):
    a=W@model["conv"]+model["bias"]
    p=np.maximum(a,0).reshape(len(W),5,2,5,2,FILTERS).mean((2,4)).reshape(len(W),-1)
    probs=softmax(p@model["head"]+model["out"])
    return (a,p,probs) if ret else probs


def load(path):
    doc=json.loads(Path(path).read_text())
    if doc.get("input_version")!=INPUT_VERSION or doc.get("labels")!=list(LABELS):
        raise ValueError("unrecognized OCR artifact version")
    model={k:np.asarray(doc["model"][k],dtype=np.float32) for k in ("conv","bias","head","out")}
    sizes={"conv":(16,FILTERS),"bias":(FILTERS,),"head":(25*FILTERS,5),"out":(5,)}
    if any(v.shape!=sizes[k] or not np.isfinite(v).all() for k,v in model.items()):
        raise ValueError("invalid OCR weights")
    threshold=float(doc["threshold"]); margin=float(doc["margin"])
    if not .5<=threshold<=1 or not 0<=margin<=1:
        raise ValueError("invalid abstention policy")
    return dict(model=model,threshold=threshold,margin=margin,blocked=doc.get("validation_blocked") is True)


def predict(roi_gray, model):
    X=prepare(roi_gray)
    if X is None:
        return dict(probabilities=None,quantity=None,reason="unsupported_roi")
    p=forward(windows(X[None]),model["model"])[0]
    if model.get("blocked"):
        return dict(probabilities=[float(z) for z in p],quantity=None,reason="validation_blocked")
    rank=np.argsort(p)
    top,second=rank[-1],rank[-2]
    confident=p[top]>=model["threshold"] and p[top]-p[second]>=model["margin"]
    return dict(probabilities=[float(z) for z in p],quantity=int(top) if top and confident else None,
                reason="digit" if top and confident else "negative" if top==0 else "low_confidence")
