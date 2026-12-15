"""Private opt-in training intake, fail closed. No upload, inference or training."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from PIL import Image, ImageOps

SCOPE="decklens-local-training"
ID=re.compile("[A-Za-z0-9_-]{1,100}")
DIGEST=re.compile("[a-f0-9]{64}")
CODE=re.compile("[A-Z0-9]+-[0-9]{3}")
GROUP_KEYS=("event_group","deck_group","photo_group","player_group","variant_group")
FLAG_SET={"glare","mixed_print","separated","overlap","sleeve","rotated","foil"}
TARGET=500
TRAIN_COUNTS={q:100 for q in range(1,5)}
EVAL_COUNTS={q:25 for q in range(1,5)}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def asset(root, name):
    item=root/name
    if item.is_symlink() or not item.is_file():
        raise ValueError("missing or symlinked private evidence")
    return item


def token(x):
    return isinstance(x,str) and ID.fullmatch(x) is not None


def hex256(x):
    return isinstance(x,str) and DIGEST.fullmatch(x) is not None


def verified_receipt(ref, proof, hashes):
    return (token(ref) and hex256(hashes) and digest(asset(proof,ref+".receipt"))==hashes)


def rect(q):
    return (min(x for x,y in q),min(y for x,y in q),max(x for x,y in q),max(y for x,y in q))


def quad_shape(q):
    if (not isinstance(q,list) or len(q)!=4 or any(not isinstance(p,list) or len(p)!=2 for p in q)
        or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for p in q for x in p)):
        raise ValueError("invalid coordinates")
    for a,b,c in zip(q, q[1:]+q[:1],q[2:]+q[:2]):
        if (b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])<=1e-8:
            raise ValueError("quad must be strictly convex clockwise")
    if min(range(4),key=lambda i: sum(q[i]))!=0:
        raise ValueError("first corner is not the top-left")


def box_iou(a,b):
    x,y,u,v=a;z,w,s,t=b
    i=max(0,min(u,s)-max(x,z))*max(0,min(v,t)-max(y,w))
    denom=(u-x)*(v-y)+(s-z)*(t-w)-i
    return i/denom if denom else 0.


def photo_read(media,sha):
    path=asset(media,sha+".jpg")
    if digest(path)!=sha:
        raise ValueError("private photo hash mismatch")
    with Image.open(path) as im:
        if im.format!="JPEG" or im.getexif():
            raise ValueError("expected oriented EXIF-free JPEG")
        small=ImageOps.grayscale(im).resize((17,8),Image.Resampling.LANCZOS)
        vals=tuple(small.get_flattened_data() if hasattr(small,"get_flattened_data") else small.getdata())
    result=0
    for i,x in enumerate(vals):
        if i%17!=16:
            result=(result<<1)|(x>vals[i+1])
    return result


def admit(rows, consents, reviews, withdrawals, veto, media, proof, near_review=None, veto_groups=None):
    """Eligibility comes from private grant and visual review receipts, not from photo metadata alone."""
    near_review=near_review or {}
    veto_groups=veto_groups or {}
    seen_rows=set();reasons=Counter()
    admitted=[]; past=defaultdict(list); images={}; eligibility={}
    for row in rows:
        # Never inspect reserved labels/pixels. Only opaque identity routing metadata.
        if (row.get("partition")=="reserved" or row.get("sha256") in veto
                or any(row.get(k) in veto_groups.get(k,()) for k in GROUP_KEYS)):
            reasons["reserved_closed"]+=1; continue
        identifiers=[row.get(x) for x in GROUP_KEYS+("id","consent_ref")]
        sha=row.get("sha256")
        if not hex256(sha) or any(not token(x) for x in identifiers):
            raise ValueError("missing or invalid opaque routing ID")
        if withdrawals.intersection([sha,*identifiers]):
            reasons["withdrawn"]+=1;continue
        if row.get("partition") not in ("unassigned","development","evaluation"):
            raise ValueError("invalid partition")
        if row["id"] in seen_rows:
            raise ValueError("duplicate annotation ID")
        seen_rows.add(row["id"])
        c=consents.get(row["consent_ref"],{})
        if not (c.get("scope")==SCOPE and c.get("sha256")==sha and c.get("authority_confirmed") is True
                and c.get("opt_in") is True and c.get("active") is True
                and token(c.get("provenance_ref")) and hex256(c.get("evidence_sha256"))):
            reasons["no_active_affirmative_permission"]+=1;continue
        try:
            if not verified_receipt(c["provenance_ref"],proof,c["evidence_sha256"]):
                raise ValueError("consent evidence digest mismatch")
        except (ValueError,OSError):
            reasons["consent_evidence_unavailable_or_mismatched"]+=1;continue
        r=reviews.get(row["id"],{})
        verified_fields=hashlib.sha256(json.dumps({k:row.get(k) for k in ("id","sha256","card_code","copies","quad","layout","ambiguity")},
                                          sort_keys=True,separators=(",",":")).encode()).hexdigest()
        if not (row.get("origin")=="real" and row.get("checked_visual") is True and row.get("stack_kind")=="physical"
                and r.get("checked_visual") is True and r.get("annotation_sha256")==verified_fields
                and token(r.get("reviewer_ref")) and token(row.get("annotator_ref"))
                and r["reviewer_ref"]!=row["annotator_ref"] and r.get("reviewer_ref")==row.get("reviewer_ref")
                and r.get("evidence_ref")==row.get("review_evidence_ref")):
            reasons["no_independent_visual_review"]+=1;continue
        try:
            if not verified_receipt(r.get("evidence_ref"),proof,r.get("evidence_sha256")):
                raise ValueError("visual evidence digest mismatch")
        except (ValueError,OSError):
            reasons["review_evidence_unavailable_or_mismatched"]+=1;continue
        if row.get("ambiguity")!="none":
            reasons["ambiguous_visual_count"]+=1;continue
        copies=row.get("copies")
        if type(copies) is not int or copies<1:
            raise ValueError("invalid copy quantity")
        if copies>4:
            reasons["greater_than_four_QA_only"]+=1;continue
        if not CODE.fullmatch(row.get("card_code","")) or row.get("layout") not in ("individual","stack","separated"):
            raise ValueError("invalid verified code/layout")
        if row["layout"]=="individual" and copies!=1:
            raise ValueError("an individual region cannot be assigned multiple unseen copies")
        flags=row.get("flags",[])
        if not isinstance(flags,list) or any(not isinstance(x,str) or x not in FLAG_SET for x in flags):
            raise ValueError("invalid appearance flags")
        quad_shape(row.get("quad"))
        if sha not in images:
            fp=photo_read(media,sha)
            candidates=[s for s,p in images.items() if (p^fp).bit_count()<=5]
            eligibility[sha]=not any(near_review.get(":".join(sorted((sha,s))))!="distinct_originals" for s in candidates)
            images[sha]=fp
        if not eligibility[sha]:
            reasons["near_photo_requires_review"]+=1;continue
        previous=[a for a in past[sha] if box_iou(rect(a["quad"]),rect(row["quad"]))>=.82]
        if previous:
            if any((a["copies"],a["card_code"])!=(copies,row["card_code"]) for a in previous):
                raise ValueError("conflicting duplicate-region verification")
            reasons["duplicate_region"]+=1;continue
        past[sha].append(row)
        admitted.append(dict(row,flags=flags))
    return admitted,reasons


def pack(rows,seed):
    """Components plus deterministic split; fixed assignments are never silently moved."""
    pools=[]
    for i,row in enumerate(rows):
        tags={(k,row[k]) for k in GROUP_KEYS}
        tags.add(("same_bytes",row["sha256"]))
        union={i}; matches=[p for p in pools if p[0]&tags]
        for p in matches:
            tags|=p[0];union|=p[1];pools.remove(p)
        pools.append((tags,union))
    seen={"development":Counter(),"evaluation":Counter()}
    assigned={}; pending=[]
    for tags,indices in pools:
        parts={rows[i]["partition"] for i in indices}-{"unassigned"}
        if len(parts)>1:
            raise ValueError("group leakage between development and evaluation")
        c=Counter(rows[i]["copies"] for i in indices)
        key=hashlib.sha256((seed+"\0"+repr(sorted(tags))).encode()).hexdigest()
        if parts:
            split=parts.pop()
            seen[split].update(c)
            assigned.update({i:split for i in indices})
        else:
            pending.append((key,indices,c))
    full=Counter(r["copies"] for r in rows)
    # Reserve about 20% within each observed class (or the final minimum target
    # once >=500). Entire connected groups stay together; not outcome based.
    min_eval={q:min(EVAL_COUNTS[q],math.ceil(full[q]*.20)) for q in full}
    # Stable greedy improvement based on annotation counts only (never model
    # outputs). Prefer groups that leave observed classes for development and
    # avoid evaluating a large mixed event if small disjoint events suffice.
    remaining=dict((key,(indices,c)) for key,indices,c in pending)
    while remaining:
        scored=[]
        for key,(indices,c) in remaining.items():
            gain=sum(min(c[q],max(0,min_eval[q]-seen["evaluation"][q])) for q in c)
            if not gain:
                continue
            overshoot=sum(c.values())-gain
            would_starve=sum(max(0,min(TRAIN_COUNTS[q],full[q]-min_eval[q])-
                                 (full[q]-seen["evaluation"][q]-n)) for q,n in c.items())
            scored.append((would_starve,overshoot,-gain,key))
        if not scored:
            break
        _,_,_,key=min(scored)
        indices,c=remaining.pop(key)
        seen["evaluation"].update(c)
        assigned.update({i:"evaluation" for i in indices})
    for indices,c in remaining.values():
        seen["development"].update(c)
        assigned.update({i:"development" for i in indices})
    return [dict(row,partition=assigned[i]) for i,row in enumerate(rows)], len(pools)


def metrics(rows, components, reasons, qa, seed):
    cohorts={}
    for part in ("development","evaluation"):
        selected=[r for r in rows if r["partition"]==part]
        cohorts[part]=dict(stacks=len(selected),photos=len({r["sha256"] for r in selected}),
                           events=len({r["event_group"] for r in selected}),
                           count_class={str(k):sum(r["copies"]==k for r in selected) for k in range(1,5)},
                           flags=dict(Counter(f for r in selected for f in r["flags"])),
                           layout=dict(Counter(r["layout"] for r in selected)))
    gaps={}
    for part,quotas in (("development",TRAIN_COUNTS),("evaluation",EVAL_COUNTS)):
        gaps[part]={str(k):max(0,v-cohorts[part]["count_class"][str(k)]) for k,v in quotas.items()}
    return dict(training_performed=False,qa_only_prior={"v7_verified_stacks":qa["main_deck_regions"],"photos":qa["photos"],
                "events":qa["event_groups"],"permitted_for_training":False},allowed_real_stacks=len(rows),
                groups=components,by_partition=cohorts,target_stacks=TARGET,quotas={"development":TRAIN_COUNTS,"evaluation":EVAL_COUNTS},
                deficits=gaps,remaining_total=max(0,TARGET-len(rows)),
                meets_numeric_gate=len(rows)>=TARGET and not any(g for p in gaps.values() for g in p.values()),
                rejects_by_reason=dict(reasons),group_seed=seed,
                guardrails="No protected media read. Development/evaluation fully group-disjoint. Not model authorization.")


def read(path,default):
    return default if path is None else json.loads(path.read_bytes())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("annotations","consents","reviews","withdrawals","veto","media","evidence","near-reviewed","v7-qa-receipt","out"):
        p.add_argument("--"+n,type=Path,required=n in ("v7-qa-receipt","out"))
    p.add_argument("--veto-groups",type=Path)
    p.add_argument("--seed",default="decklens-v8-stacks-v1")
    a=p.parse_args()
    rows=read(a.annotations,[])
    if rows and not all((a.consents,a.reviews,a.withdrawals,a.veto,a.media,a.evidence)):
        p.error("Nonempty intake needs consent/review proof, withdrawals and protected hashes")
    admitted,reasons=admit(rows,read(a.consents,{}),read(a.reviews,{}),set(read(a.withdrawals,[])),
                           set(read(a.veto,[])),a.media,a.evidence,read(a.near_reviewed,{}),read(a.veto_groups,{}))
    split,n=pack(admitted,a.seed)
    out=a.out;out.mkdir(mode=0o700,parents=True,exist_ok=False)
    for name,value in (("aggregate.json",metrics(split,n,reasons,read(a.v7_qa_receipt,{}),a.seed)),
                       ("approved.private.json",split)):
        f=out/name;f.write_text(json.dumps(value,indent=2)+"\n");f.chmod(0o600)
    handoff=out/"handoff.private.json"
    files={"annotations":out/"approved.private.json","consents":a.consents,
           "withdrawals":a.withdrawals}
    commitments={k:digest(f) for k,f in files.items() if f is not None}
    handoff.write_text(json.dumps({"schema":"v8-admission-handoff-1","eligible":len(split),
                                   "sha256":commitments},indent=2)+"\n")
    handoff.chmod(0o600)
    print("Approved training-eligible stacks:",len(split))


if __name__=="__main__":
    main()
