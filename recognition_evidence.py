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
    # Compute the visible footprint in the tiny diagnostic plane. Avoid
    # allocating/warping a full-resolution mask for each detected card.
    boundary = cv.perspectiveTransform(
        np.float32([[[0,0],[w-1,0],[w-1,h-1],[0,h-1]]]), mat
    )[0]
    if np.isfinite(boundary).all() and np.abs(boundary).max() < 5000 and cv.isContourConvex(boundary):
        mask = np.zeros(tile.shape, np.uint8)
        cv.fillConvexPoly(mask, np.round(boundary).astype(np.int32), 255)
    else:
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
        average = support.mean(axis=0)
        return [[i+1, round(float(x),1), round(float(continuity[i]),3)]
                for i,x in enumerate(average)
                if x >= 8 and continuity[i] >= .75
                and x >= average[max(i-3,0):i+4].max()]

    def icon(dx,dy):
        ref = tile[85:106,84:105]
        if ref.std() < 8 or mask[85:106,84:105].min() < 250:
            return []
        xs = [84 + dx * off + dy * nudge for off in (7,69) for nudge in (-4,4)]
        ys = [85 + dy * off + dx * nudge for off in (7,69) for nudge in (-4,4)]
        l,r,t,b = min(xs),max(xs)+21,min(ys),max(ys)+21
        patches = tile[t:b,l:r]
        valid = (mask[t:b,l:r] > 250).astype(np.float32)
        complete = cv.matchTemplate(valid,np.ones((21,21),np.float32),cv.TM_CCORR) > 440.5
        match = cv.matchTemplate(patches, ref, cv.TM_CCOEFF_NORMED)
        match[~complete] = -1
        obs = match[::2,:].max(axis=0) if dx else match[:,::2].max(axis=1)
        if dx + dy < 0:
            obs = obs[::-1]
        return [[i+7,round(float(x),3)] for i,x in enumerate(obs)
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
