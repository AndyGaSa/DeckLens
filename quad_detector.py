"""Code-independent, bounded proposals for physical card faces."""
import cv2 as cv
import numpy as np


def order_quad(points):
    q = np.asarray(points, np.float32).reshape(4, 2)
    c = q.mean(axis=0)
    q = q[np.argsort(np.arctan2(q[:, 1]-c[1], q[:, 0]-c[0]))]
    side = np.linalg.norm(np.roll(q, -1, axis=0)-q, axis=1)
    # First edge is the shorter side; start at the upper copy of that edge.
    offset = int((side[1]+side[3]) < (side[0]+side[2]))
    candidates = (offset, offset+2)
    i = min(candidates, key=lambda a: (q[a, 1]+q[(a+1)%4, 1], q[a, 0]))
    return np.roll(q, -i, axis=0)


def intersection(a, b):
    area, _ = cv.intersectConvexConvex(np.asarray(a,np.float32),np.asarray(b,np.float32))
    return max(0,area)


def border_support(q, distances, radius=2.5):
    support=[]
    h,w=distances.shape
    factors=np.linspace(.09,.91,36)
    for a,b in zip(q,np.roll(q,-1,axis=0)):
        samples=np.rint(a+factors[:,None]*(b-a)).astype(int)
        x,y=samples.T
        valid=(x>=0)&(x<w)&(y>=0)&(y<h)
        support.append(float(((distances[y[valid],x[valid]]<=radius).sum())/len(factors)))
    return support


def detect_quads(frame, *, limit=24):
    h,w = frame.shape[:2]
    if min(h,w)<64 or limit<=0:
        return []
    scale=min(1.,1400/max(h,w))
    im=cv.resize(frame,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA) if scale<1 else frame
    hh,ww=im.shape[:2]
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY) if im.ndim==3 else im
    gray=cv.GaussianBlur(gray,(3,3),0)
    edge=cv.Canny(gray,45,115)
    if im.ndim==3:
        # Saturated borders can have equal brightness across different colors.
        lab=cv.cvtColor(im,cv.COLOR_BGR2LAB)
        for channel in (1,2):
            edge |= cv.Canny(cv.GaussianBlur(lab[:,:,channel],(3,3),0),30,80)
    distances=cv.distanceTransform(255-edge,cv.DIST_L2,3)
    proposals=[]
    for source,raster in (("contour",edge),("closed_border",cv.morphologyEx(
        edge,cv.MORPH_CLOSE,np.ones((3,3),np.uint8)))):
        contours,_=cv.findContours(raster,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)
        for c in sorted(contours,key=cv.contourArea,reverse=True)[:500]:
            if not (0.0014*hh*ww <= cv.contourArea(c) <= .55*hh*ww):
                continue
            peri=cv.arcLength(c,True)
            for epsilon in (.017,.026,.037):
                poly=cv.approxPolyDP(c,peri*epsilon,True)
                if len(poly)!=4 or not cv.isContourConvex(poly):
                    continue
                q=order_quad(poly)
                diff=np.roll(q,-1,axis=0)-q
                lengths=np.linalg.norm(diff,axis=1)
                if min(lengths)<max(27,.033*max(hh,ww)):
                    continue
                aspect=(lengths[0]+lengths[2])/(lengths[1]+lengths[3])
                if not .59<=aspect<=.85 or min(lengths[0],lengths[2])/max(lengths[0],lengths[2])<.70 or min(lengths[1],lengths[3])/max(lengths[1],lengths[3])<.70:
                    continue
                unit=diff/lengths[:,None]
                if max(abs(np.sum(unit*np.roll(unit,-1,axis=0),axis=1)))>.36:
                    continue
                support=border_support(q,distances)
                if min(support)<.56 or np.mean(support)<.76:
                    continue
                proposals.append((float(np.mean(support))-.12*abs(.714-aspect),q/scale,source,support,aspect))
                break
    result=[]
    for score,q,source,support,aspect in sorted(proposals,key=lambda x:-x[0]):
        area=cv.contourArea(q)
        if any(intersection(q,p["quad"])>=.72*min(area,cv.contourArea(p["quad"])) for p in result):
            continue
        result.append(dict(quad=q,source=source,score=round(float(score),4),
                           support=[round(s,3) for s in support],aspect=round(float(aspect),3)))
        if len(result)>=limit:
            break
    return result
