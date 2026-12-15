"""Experimental physical stack evidence; never infer counts from deck totals."""
from collections import Counter, defaultdict
from time import perf_counter
import os

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from quad_detector import intersection

DIRECTIONS={"left":(-1,0),"right":(1,0),"up":(0,-1),"down":(0,1)}
W,H,M=146,204,120
TARGET=np.float32([[M,M],[M+W,M],[M+W,M+H],[M,M+H]])


def normalize(gray, q):
    if q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
        return None
    h,w=gray.shape
    sides=np.linalg.norm(q-np.roll(q,1,axis=0),axis=1)
    if min(sides)<24 or (q<0).any() or (q>[w-1,h-1]).any():
        return None
    pts=cv.getPerspectiveTransform(q,TARGET)
    shape=(W+2*M,H+2*M)
    tile=cv.warpPerspective(gray,pts,shape)
    valid=cv.warpPerspective(np.ones(gray.shape,np.uint8),pts,shape,flags=cv.INTER_NEAREST)
    coverage=float(valid.mean())
    if not valid[M:M+H,M:M+W].all():
        return None
    return tile,valid,coverage


def rect(data, box, dx=0, dy=0):
    x,y,a,b=box
    return data[y+dy:y+dy+b,x+dx:x+dx+a]


def ncc_curve(tile, valid, box, dx, dy):
    # One template search over an aligned strip, equivalent to comparing
    # every offset independently without entering OpenCV per pixel shift.
    x,y,a,b=box
    ref=tile[y:y+b,x:x+a]
    if ref.std()<9 or not valid[y:y+b,x:x+a].all():
        return np.full(113,-1.,np.float32)
    ox=x+min(0,112*dx)
    oy=y+min(0,112*dy)
    search=tile[oy:oy+b+112*abs(dy),ox:ox+a+112*abs(dx)]
    mask=valid[oy:oy+b+112*abs(dy),ox:ox+a+112*abs(dx)]
    vals=cv.matchTemplate(search,ref,cv.TM_CCOEFF_NORMED).ravel()
    axis=0 if dx else 1
    patch=a if dx else b
    summed=[]
    for data in (mask,search,np.float32(search)**2):
        prefix=np.r_[0.,np.cumsum(data.sum(axis=axis),dtype=float)]
        summed.append(prefix[patch:]-prefix[:-patch])
    mass,first,second=summed
    area=a*b
    variance=second/area-(first/area)**2
    vals[(mass!=area)|(variance<81)]=-1
    return vals[::-1] if dx<0 or dy<0 else vals


def periodic_peaks(curve, threshold, max_count=4):
    local=[]
    for i in range(10, len(curve)-3):
        v=curve[i]
        if v>=threshold and v>max(curve[i-3:i]) and v>=max(curve[i+1:i+4]):
            local.append(i)
    choices=[]
    for start in range(10,41):
        chain=[]
        for k in range(1,5):
            loc=[i for i in local if abs(i-k*start)<=max(2,round(.13*start))]
            if not loc:
                break
            chain.append(max(loc,key=curve.__getitem__))
        if chain and len(set(chain))==len(chain):
            choices.append(chain)
    if not choices:
        return None
    run=max(choices,key=lambda a:(len(a), min(curve[i] for i in a)))
    if len(run)>=max_count:
        return None
    return {"quantity":1+len(run),"offsets":run,"quality":round(float(min(curve[i] for i in run)),3)}


def stack_signals(tile, valid, enabled):
    # Three broad segments reject short foil glints and isolated text strokes.
    edge={}
    if "B" in enabled:
        for axis in (0,1):
            edge[axis]=np.abs(cv.Sobel(tile,cv.CV_32F,int(axis==0),int(axis==1),ksize=3))
    symbols=[(M+3,M+3,19,19)]
    result={}
    for name,(dx,dy) in DIRECTIONS.items():
        methods={}
        if "B" in enabled:
            axis=0 if dx else 1
            g=edge[axis] if dx else edge[axis].T
            v=valid if dx else valid.T
            base=M+(W if dx>0 else H if dy>0 else 0)
            span=H if dx else W
            sign=dx or dy
            positions=base+sign*np.arange(113)
            strip=slice(M+8,M+span-8)
            ix=positions[:,None]+np.arange(-1,2)
            points=g[strip,ix].max(axis=2)>72
            good=v[strip,ix].all(axis=2)
            curve=np.min([part.mean(axis=0) for part in np.array_split(points&good,3)],axis=0)
            methods["B"]=periodic_peaks(curve,.62)
        if "C" in enabled:
            if dx:
                x=M+5 if dx<0 else M+W-13
                strips=[(x,M+p,8,32) for p in (33,86,143)]
            else:
                y=M+4 if dy<0 else M+H-12
                strips=[(M+p,y,30,8) for p in (16,57,99)]
            curves=np.array([ncc_curve(tile,valid,box,dx,dy) for box in strips])
            pair_count=(curves>-1).sum(axis=0)
            curve=np.where(pair_count==3,np.median(curves,axis=0),
                           np.where(pair_count==2,np.where(curves>-1,curves,0).sum(axis=0)/2,-1.))
            methods["C"]=periodic_peaks(curve,.77)
        if "D" in enabled:
            box=symbols[0]
            methods["D"]=periodic_peaks(ncc_curve(tile,valid,box,dx,dy),.87)
        result[name]=methods
    return result


def group_signal(group, size):
    polygons=[]
    for row in group:
        q=np.float32(row["quad"])*size
        if q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
            return {"gate":"unusable_geometry"}
        polygons.append(q)
    if len(group)<2:
        return {"gate":"single_region"}
    overlap=[]
    eligible=defaultdict(list)
    for i,q in enumerate(polygons):
        for j,r in enumerate(polygons[i+1:],i+1):
            area_q,area_r=cv.contourArea(q),cv.contourArea(r)
            ratio=intersection(q,r)/max(1.,min(area_q,area_r))
            same_pose=(min(area_q,area_r)>=.83*max(area_q,area_r) and
                np.linalg.norm(q.mean(0)-r.mean(0)) <= .12*np.sqrt(min(area_q,area_r)) and
                np.max(np.linalg.norm(q-r,axis=1)) <= .22*np.sqrt(min(area_q,area_r)))
            left,right=group[i],group[j]
            same_reading=(left.get("key") and left["key"]==right.get("key")
                          and left["qty"]==right["qty"]
                          and 1<=left["qty"] and
                          min(left.get("matches",0),right.get("matches",0))>=7
                          and not any(x.get("die") or x.get("rawQty") is not None
                                      for x in (left,right)))
            duplicate=bool(ratio>=.86 and same_pose and same_reading)
            overlap.append({"regions":[i,j],"fraction":round(ratio,3),"duplicate":duplicate})
            if duplicate:
                eligible[i].append(j)
                eligible[j].append(i)
    pairs=[]
    for i,neighbors in eligible.items():
        if len(neighbors)!=1:
            continue
        j=neighbors[0]
        if i>=j or eligible[j]!=[i]:
            continue
        # Reject the pair if a third region has non-trivial overlap with either
        # member; never use transitive merging to erase an adjacent stack.
        if any(set(p["regions"]) != {i,j} and set(p["regions"])&{i,j}
               and p["fraction"]>.10 for p in overlap):
            continue
        keep=max((i,j),key=lambda k:(not group[k].get("review",True),group[k].get("matches",0),-k))
        pairs.append({"keep":keep,"drop":j if keep==i else i})
    gate="possible_duplicate" if any(p["fraction"]>=.55 for p in overlap) else (
         "separated_regions" if all(p["fraction"]<=.05 for p in overlap) else "ambiguous_overlap")
    agg=sum(x["qty"] for x in group)-sum(group[p["drop"]]["qty"] for p in pairs)
    return {"gate":gate,"pairs":overlap,"duplicate_pairs":pairs,
            "observed_group_total":sum(x["qty"] for x in group),
            "deduplicated_group_total":agg if pairs or gate=="separated_regions" else None}



def vote(directions, enabled="BCD"):
    """Fuse measured signals without recomputing pixels or reading ground truth."""
    candidates=[]
    for name,evidence in directions.items():
        methods={k:v for k,v in evidence.items() if k in enabled}
        strong=[x for x in methods.values() if x]
        if len(strong)<2 or len({x["quantity"] for x in strong})!=1:
            continue
        count=strong[0]["quantity"]
        if any(max(abs(a-b) for a,b in zip(strong[0]["offsets"],x["offsets"]))>5 for x in strong[1:]):
            continue
        if methods.get("B") and (methods.get("C") or methods.get("D")):
            candidates.append((name,count))
    return candidates[0] if len(candidates)==1 else None


def apply_physical(im, scan, catalog, *, mode=None, signals=None, oriented=False):
    """Attach observations to a scan. Pass oriented=True for an already rotated frame."""
    mode=mode if mode is not None else os.getenv("DECKLENS_PHYSICAL_V4","off")
    signals=signals if signals is not None else os.getenv("DECKLENS_PHYSICAL_V4_SIGNALS","ABCDE")
    enabled=set(signals.upper())&set("ABCDE")
    if mode not in {"shadow","fuse"} or not enabled or scan["mode"]!="photo":
        return scan
    started=perf_counter()
    gray=cv.cvtColor(np.ascontiguousarray(im if oriented else np.rot90(im,-scan["rotation"])),cv.COLOR_BGR2GRAY)
    size=np.array(gray.shape[::-1],np.float32)
    groups=defaultdict(list)
    active_by_code=Counter(row["id"] for row in scan["items"] if not row.get("excluded"))
    for row in scan["items"]:
        if not row.get("excluded") and row.get("quad") is not None:
            groups[row["id"]].append(row)
    for code,group in groups.items():
        if catalog.get(code,{}).get("kind") not in {"Character","Stage","Event"}:
            continue
        grouped=group_signal(group,size) if "E" in enabled else None
        for row in group:
            baseline=row["qty"]
            if row.get("die") or baseline<1:
                continue
            q=np.float32(row["quad"])*size
            norm=normalize(gray,q) if enabled & set("ABCD") else None
            audit={"baseline":baseline}
            row["physicalV4"]=audit
            if grouped is not None:
                audit["E"]=grouped
            if "A" in enabled:
                audit["A"]={"valid":norm is not None,
                            "frame_coverage":round(norm[2],3) if norm is not None else None}
            if norm is None or not enabled & set("BCD"):
                audit["decision"]="unavailable_stack_signals"
                continue
            dirs=stack_signals(norm[0],norm[1],enabled)
            audit["directions"]=dirs
            candidate=vote(dirs, enabled)
            if candidate is None:
                audit["decision"]="ambiguous_or_insufficient"
                continue
            direction, proposed=candidate
            audit.update(proposed=proposed,direction=direction,decision="shadow")
            if mode=="fuse":
                if (active_by_code[code]==1 and proposed==baseline+1 and proposed<=allowed_copies(code)
                    and row.get("matches",0)>=7 and row.get("rawQty") is None
                    and {"A","B","E"} <= enabled):
                    row.update(qty=proposed,review=True,reason="V4: bordes y repetición concordantes")
                    audit["decision"]="fused"
                else:
                    audit["decision"]="guarded_abstention"
    scan["physicalV4Meta"]={"seconds":perf_counter()-started,"mode":mode,"signals":"".join(sorted(enabled))}
    return scan
