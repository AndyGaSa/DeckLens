"""Experimental two-scale reader for illustrated digital result posters.

No post IDs, placement labels, tournament names, card codes or reference
lists participate. Until independent validation, return diagnostics only.
"""
from collections import Counter

import cv2 as cv
import numpy as np


def panel_bounds(image):
    if image.ndim != 3 or image.shape[2] != 3:
        return None
    h,w=image.shape[:2]
    if min(h,w)<440 or not 1.18<=w/h<=2.25:
        return None
    reduced=cv.resize(image,(256,144),interpolation=cv.INTER_AREA)
    b,g,r=np.moveaxis(reduced.astype(np.int16),-1,0)
    # Detect a light inset and a contrasting field, not a particular color
    # of frame, typeface or dimensions of a source publication.
    light=((b>=160)&(g>=180)&(r>=182)&(abs(r-b)<96)).astype(np.uint8)
    light=cv.morphologyEx(light,cv.MORPH_CLOSE,np.ones((9,9),np.uint8))
    _,_,stats,_=cv.connectedComponentsWithStats(light)
    plausible=[]
    for x,y,a,c,area in stats[1:]:
        if not (102<=x<=168 and 65<=a<=133 and 8<=y<=41 and 68<=c<=127 and x+a>=211 and y+c<=142):
            continue
        if area/(a*c)<.47:
            continue
        outside=reduced[10:132,:x-5]
        if (cv.cvtColor(outside,cv.COLOR_BGR2GRAY)<125).mean()<.54:
            continue
        plausible.append((float(area),x,y,a,c))
    if len(plausible)!=1:
        return None
    _,x,y,a,c=plausible[0]
    return (round((x-2)*w/256),round((y-1)*h/144),min(w,round((x+a+2)*w/256)),
            min(h,round((y+c+1)*h/144)))


def infer(image, base, cards, scan_region, read_quantities=None):
    """Project a verified two-scale read without touching the result rows."""
    box=panel_bounds(image)
    if box is None:
        return {"state":"unmatched_layout","proposed_counts":{}}
    x0,y0,x1,y1=box
    right=image[y0:y1,x0:x1]
    left=image[:image.shape[0]*9//10,:x0]
    panel=scan_region(right,"digital")
    # Require a sizeable tile grid and one unambiguous separately visible
    # leader; never insert the expected leader or guess a deck size.
    tiles=[(j,r) for j,r in enumerate(panel.get("items",[]))
           if not r.get("excluded") and cards.get(r["id"],{}).get("kind") in {"Character","Event","Stage"}]
    if len(tiles)<8 or len({r["id"] for _,r in tiles})!=len(tiles):
        return {"state":"weak_panel","proposed_counts":{},"tiles":len(tiles)}
    qr=read_quantities(right,panel,cards) if read_quantities else {}
    projections=qr.get("projection",{})
    leadership=scan_region(left,"photo")
    leaders=[r for r in leadership.get("items",[]) if not r.get("excluded")
             and cards.get(r["id"],{}).get("kind")=="Leader" and (r.get("matches") or 0)>=10]
    if len(leaders)!=1:
        return {"state":"no_unique_visible_leader","tiles":len(tiles),"proposed_counts":{}}
    proposed=Counter({r["id"]:r["qty"] for _,r in tiles})
    # Adapter contract: code -> final count, explicitly evidenced by the
    # quantity reader. Ignore any new identity not already in the panel.
    for code,qty in projections.items():
        if code in proposed and isinstance(qty,int) and qty>0:
            from deck_rules import allowed_copies
            if qty<=allowed_copies(code):
                proposed[code]=qty
    proposed[leaders[0]["id"]]=1
    strong={r["id"] for r in base.get("items",[]) if not r.get("excluded") and (r.get("matches") or 0)>=14}
    if strong-set(proposed):
        return {"state":"conflicting_strong_base","tiles":len(tiles),"proposed_counts":{}}
    return {"state":"projected","tiles":len(tiles),"layout":qr.get("layout"),
            "quantity_evidence":len(projections),"proposed_counts":dict(proposed)}
