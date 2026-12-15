"""Offline diagnostic evidence for a candidate card; never called by the live scanner.

The evidence is an independent trace of the pixels, not a reconstruction of
the internal votes of a particular scanner version.
"""
import cv2 as cv
import numpy as np


def describe_region(frame, item):
    raw = item.get("quad")
    if raw is None:
        return None
    h, w = frame.shape[:2]
    q = np.asarray(raw, dtype=np.float32)
    if q.shape != (4, 2) or not np.isfinite(q).all():
        return None
    q = q * np.array([w, h], dtype=np.float32)
    if abs(cv.contourArea(q)) < 100 or not cv.isContourConvex(q):
        return None
    target = np.float32([[80,80],[200,80],[200,248],[80,248]])
    mat = cv.getPerspectiveTransform(q, target)
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    tile = cv.warpPerspective(gray, mat, (280,328))
    # Coverage mask keeps a clipped/out-of-frame edge from voting.
    mask = cv.warpPerspective(np.full(gray.shape, 255, np.uint8), mat, (280,328))
    gx = np.abs(cv.Sobel(tile, cv.CV_32F, 1, 0, ksize=3, scale=.25))
    gy = np.abs(cv.Sobel(tile, cv.CV_32F, 0, 1, ksize=3, scale=.25))

    def edge(patches, valid):
        bands = np.array_split(patches, 4)
        checks = np.array_split(valid, 4)
        support = np.stack([
            np.quantile(np.where(m > 252, g, 0), .40, axis=0)
            for g,m in zip(bands, checks)
        ])
        continuity = np.mean(np.stack([np.mean(m > 252, axis=0) for m in checks]),axis=0)
        return [[i+1, round(float(x),1), round(float(continuity[i]),3)]
                for i,x in enumerate(np.mean(support,axis=0))
                if x >= 8 and continuity[i] >= .75
                and x >= np.mean(support,axis=0)[max(i-3,0):i+4].max()]

    def icon(dx,dy):
        ref = tile[85:106,84:105]
        if ref.std() < 8 or mask[85:106,84:105].min() < 250:
            return []
        obs = []
        for off in range(7,70):
            ncc = []
            for nudge in range(-4,5,2):
                x = 84 + dx*off + dy*nudge
                y = 85 + dy*off + dx*nudge
                if mask[y:y+21,x:x+21].min() < 250:
                    continue
                patch=tile[y:y+21,x:x+21]
                ncc.append(float(cv.matchTemplate(patch,ref,cv.TM_CCOEFF_NORMED)[0,0]))
            obs.append(max(ncc,default=-1))
        return [[i+7,round(x,3)] for i,x in enumerate(obs)
                if x >= .4 and x >= max(obs[max(0,i-3):i+4])]

    return {
        "coordinates":q.tolist(),
        "geometric_matches":item.get("matches"),
        "regional_score":item.get("regionalScore"),
        "confidence_is_calibrated":False,
        "edges": {
            "left":edge(gx[90:240,8:80][:,::-1],mask[90:240,8:80][:,::-1]),
            "right":edge(gx[90:240,201:273],mask[90:240,201:273]),
            "up":edge(gy[8:80,90:190][::-1,:].T,mask[8:80,90:190][::-1,:].T),
            "down":edge(gy[249:321,90:190].T,mask[249:321,90:190].T),
        },
        "cost_icon": {name:icon(dx,dy) for name,dx,dy in
                      [("left",-1,0),("right",1,0),("up",0,-1),("down",0,1)]},
        "reason":item.get("reason"),
    }
