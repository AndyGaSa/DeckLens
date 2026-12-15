"""Generate and fit a CPU badge CNN only from synthetic images."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont, __version__ as pillow_version

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from digit_cnn_v7 import FILTERS, INPUT_VERSION, LABELS, forward, prepare, windows

FONT_GROUPS={
    "train":("truetype/dejavu/DejaVuSans-Bold.ttf","truetype/liberation/LiberationMono-Regular.ttf",
             "truetype/open-sans/OpenSans-Regular.ttf","opentype/urw-base35/NimbusRoman-Regular.otf"),
    "validation":("truetype/artifacts/ibm-plex-sans/IBMPlexSans_400Regular.ttf",),
    "test":("truetype/artifacts/cormorant-garamond/CormorantGaramond_400Regular.ttf",
            "truetype/artifacts/dm-sans/DMSans_700Bold.ttf",
            "truetype/artifacts/work-sans/WorkSans_700Bold.ttf")
}
STYLES={
    "train":("disk","rect","bare"),
    "validation":("soft-edged","outline"),
    "test":("capsule","off-axis","outline-inverted"),
}


@lru_cache(maxsize=256)
def font(path,size):
    return ImageFont.truetype(path,size)


def render(rng,f,style,y):
    side=64
    bg,fg=(int(v) for v in (rng.integers(10,110),rng.integers(153,253)))
    if rng.random()<.42:bg,fg=fg,bg
    trans=(np.linspace(-1,1,side)[None,:]*rng.uniform(-30,30)+
           np.linspace(-1,1,side)[:,None]*rng.uniform(-20,20))
    outside=int(np.clip(bg+rng.normal(0,55),0,255))
    if style=="bare":outside=bg
    a=np.uint8(np.clip(outside+trans+rng.normal(0,rng.uniform(0,12),(side,side)),0,255))
    p=Image.fromarray(a)
    d=ImageDraw.Draw(p)
    jx,jy=(int(v) for v in rng.integers(-4,5,2))
    bounds=(5+jx,5+jy,58+jx,58+jy)
    if style=="disk":d.ellipse(bounds,fill=bg)
    elif style=="rect":d.rectangle(bounds,fill=bg)
    elif style=="capsule":d.rounded_rectangle((2+jx,10+jy,61+jx,53+jy),radius=16,fill=bg)
    elif style=="off-axis":d.ellipse((9+jx,2+jy,55+jx,61+jy),fill=bg);jx+=2
    elif style in ("outline","outline-inverted"):
        d.rounded_rectangle(bounds,radius=8,fill=bg,outline=fg,width=1 if style=="outline" else 3)
    elif style=="soft-edged":d.rounded_rectangle(bounds,radius=11,fill=bg)
    label=str(y) if y else str(rng.choice(["","0","5","6","7","8","9","x","A","B","S","#","-","++","12","24","!","?"]))
    face=font(str(f),int(rng.integers(24,46)))
    if label:
        x0,y0,x1,y1=d.textbbox((0,0),label,font=face)
        if x1-x0>54:
            face=font(str(f),max(15,int(face.size*54/(x1-x0))))
            x0,y0,x1,y1=d.textbbox((0,0),label,font=face)
        d.text((side/2+jx-(x1+x0)/2,side/2+jy-(y1+y0)/2),label,font=face,fill=fg)
    elif not y and rng.random()<.5:
        for i in range(int(rng.integers(1,6))):
            start=tuple(map(int,rng.integers(10,55,2)));end=tuple(map(int,rng.integers(10,55,2)))
            d.line([start,end],fill=fg,width=int(rng.integers(1,3)))
    arr=np.asarray(p)
    if rng.random()<.7:
        angle=rng.uniform(-14,14) if style=="off-axis" else rng.uniform(-9,9)
        arr=cv.warpAffine(arr,cv.getRotationMatrix2D((32,32),angle,1),(64,64),
                          borderMode=cv.BORDER_REFLECT_101)
    lo=int(rng.integers(10,61)); hi=int(np.clip(lo+rng.integers(-7,8),8,64))
    arr=cv.resize(arr,(lo,hi),interpolation=cv.INTER_AREA)
    if rng.random()<.45:arr=cv.GaussianBlur(arr,(3,3),float(rng.uniform(.25,.85)))
    q=int(rng.integers(34,100))
    ok,bits=cv.imencode(".jpg",arr,[cv.IMWRITE_JPEG_QUALITY,q])
    if not ok:raise RuntimeError("image encoding failed")
    return prepare(cv.imdecode(bits,cv.IMREAD_GRAYSCALE))


def dataset(n, split, fonts, seed):
    rng=np.random.default_rng(seed)
    xs=[];labels=[];by=[]
    for i in range(n):
        y=i%5
        f=fonts[int(rng.integers(len(fonts)))]; st=str(rng.choice(STYLES[split]))
        xs.append(render(rng,f,st,y));labels.append(y);by.append((f.name,st))
    return windows(np.asarray(xs)),np.asarray(labels),by


def train(W,y,epochs,seed):
    rng=np.random.default_rng(seed)
    model={"conv":rng.normal(0,.15,(16,FILTERS)).astype("f"),"bias":np.full(FILTERS,.03,"f"),
           "head":rng.normal(0,.06,(25*FILTERS,5)).astype("f"),"out":np.zeros(5,"f")}
    m={k:np.zeros_like(v) for k,v in model.items()};v={k:np.zeros_like(a) for k,a in model.items()}
    t=0
    for _ in range(epochs):
        order=rng.permutation(len(W))
        for i in range(0,len(order),96):
            ids=order[i:i+96]
            a,p,P=forward(W[ids],model,True)
            P[np.arange(len(ids)),y[ids]]-=1
            P/=len(ids)
            z=(P@model["head"].T).reshape(len(ids),5,1,5,1,FILTERS)
            G=(z.repeat(2,2).repeat(2,4).reshape(a.shape)*.25)*(a>0)
            grads={"head":p.T@P,"out":P.sum(0),"bias":G.sum((0,1)),
                   "conv":W[ids].reshape(-1,16).T@G.reshape(-1,FILTERS)}
            t+=1
            for k,g in grads.items():
                m[k]=.9*m[k]+.1*g;v[k]=.999*v[k]+.001*g*g
                model[k]-=.004*(m[k]/(1-.9**t))/(np.sqrt(v[k]/(1-.999**t))+1e-8)
    return model


def decision(P,threshold,margin):
    idx=np.argsort(P,axis=1)
    top=P[np.arange(len(P)),idx[:,-1]]
    margin_score=top-P[np.arange(len(P)),idx[:,-2]]
    return np.where((top>=threshold)&(margin_score>=margin),idx[:,-1],0)


def report(P,y,threshold,margin,*,blocked=False):
    raw=P.argmax(1)
    pred=np.zeros(len(y),dtype=int) if blocked else decision(P,threshold,margin)
    positives=y!=0; neg=~positives
    return dict(n=len(y), raw_accuracy=round(float(np.mean(P.argmax(1)==y)),5),
                raw_confusion=[[int(np.sum((y==i)&(raw==j))) for j in range(5)] for i in range(5)],
                confusion=[[int(np.sum((y==i)&(pred==j))) for j in range(5)] for i in range(5)],
                digit_reads_correct=int(np.sum(positives&(pred==y))),
                digit_reads_wrong=int(np.sum(positives&(pred!=y)&(pred!=0))),
                digit_abstentions=int(np.sum(positives&(pred==0))),
                negative_false_reads=int(np.sum(neg&(pred!=0))))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--font-root",type=Path,default=Path("/usr/share/fonts"))
    p.add_argument("--font-map",type=Path,help="JSON map split -> list of distinct family paths relative to root")
    p.add_argument("--seed",type=int,default=71)
    p.add_argument("--sizes",type=int,nargs=3,default=(14000,2500,3500))
    p.add_argument("--epochs",type=int,default=18)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.mkdir(exist_ok=False)
    mapping=json.loads(args.font_map.read_text()) if args.font_map else FONT_GROUPS
    docs={}; fonts={}
    for split in FONT_GROUPS:
        files=[args.font_root/p for p in mapping[split]]
        fonts[split]=files
        docs[split]=[dict(filename=p.name,family=font(str(p),36).getname()[0],sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
    fam=[{x["family"] for x in docs[s]} for s in FONT_GROUPS]
    if len(set.union(*fam)) != sum(map(len,fam)):raise ValueError("font family leakage")
    t=time.perf_counter()
    sets={s:dataset(n,s,fonts[s],args.seed+1000*i) for i,(s,n) in enumerate(zip(FONT_GROUPS,args.sizes))}
    model=train(*sets["train"][:2],args.epochs,args.seed)
    W,y,_=sets["validation"]
    valid=forward(W,model)
    controls=[(th,mar,report(valid,y,th,mar)) for th in (.55,.60,.65,.70,.75,.80,.85,.90,.95)
              for mar in (.10,.18,.25,.35)]
    # Validation only: prioritize <=1% false reads of negatives, <=1% wrong digits.
    budget=[c for c in controls if c[2]["negative_false_reads"]<=np.sum(y==0)*.01 and
            c[2]["digit_reads_wrong"]<=np.sum(y!=0)*.01]
    th,mar,_=max(budget,key=lambda c:(c[2]["digit_reads_correct"],c[0],c[1])) if budget else (1.,1.,{})
    weights=args.out/"digit_cnn_v7.json"
    weights.write_text(json.dumps(dict(input_version=INPUT_VERSION,labels=LABELS,threshold=th,margin=mar,
        scheme="synthetic-only, experimental shadow",validation_blocked=not bool(budget),model={k:v.tolist() for k,v in model.items()}),separators=(",",":"))+"\n")
    output={"seed":args.seed,"epochs":args.epochs,"fonts":docs,"styles":STYLES,"labels":LABELS,
        "threshold":th,"margin":mar,"fallback_full_abstention":not bool(budget),
        "architecture":"24x24; Conv4x4 stride2 with 8 channels + ReLU + avgpool + linear 5-way",
        "dimensions":{k:list(v.shape) for k,v in model.items()},
        "versions":{"python":platform.python_version(),"numpy":np.__version__,"opencv":cv.__version__,
                    "pillow":pillow_version,"arch":platform.machine()},
        "weights_sha256":hashlib.sha256(weights.read_bytes()).hexdigest(),"weights_bytes":weights.stat().st_size,
        "training_wall_sec":round(time.perf_counter()-t,3),
        "rss_peak_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "dataset_disk_bytes":0,
        "metrics":{},"held_out_strata":{},
        "validation_sweep":[dict(threshold=a,margin=b,false_reads=c["negative_false_reads"],
                                 wrong_digits=c["digit_reads_wrong"],correct_digits=c["digit_reads_correct"])
                            for a,b,c in controls]}
    for split,(W,y,groups) in sets.items():
        P=forward(W,model)
        output["metrics"][split]=report(P,y,th,mar,blocked=not bool(budget))
        if split=="test":
            for group in sorted(set(groups)):
                mask=np.array([v==group for v in groups])
                output["held_out_strata"]["/".join(group)]=report(P[mask],y[mask],th,mar,blocked=not bool(budget))
    (args.out/"digit_cnn_report.json").write_text(json.dumps(output,indent=2)+"\n")

if __name__=="__main__":main()
