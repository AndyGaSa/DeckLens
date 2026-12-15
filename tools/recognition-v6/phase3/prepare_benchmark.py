"""Private genuine-deck intake; lock grouped blind split before any predictions."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

from PIL import Image, ImageOps

CARD = re.compile(r"[A-Z0-9]+-\d{3}")
EXCLUDED_PRIOR_POSTS=frozenset({"x:2127114237482828104","x:2129926925384900873"})
EXCLUDED_PRIOR_SHA=frozenset({
    "a479eb1167fe57192cbcfc38b66c179c41e2e99b24b33f4fd81a420e20be6e17",
    "03f6a4c0882d5dc4ca56e0fd97432b3993403f3dbb2ddbcb4a3e560fa5acd10c"})
EXCLUDED_PRIOR_PLAYERS=frozenset({"ninja1k","ninja1k1","yvesmangano","nuewbii","ngzhengweigerrard"})
HIST_SHA = "4294e7c60f7900458fa911766e137d7dc021c1499b60484d238ad7bb8604a848"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm(val):
    return re.sub(r"[\W_]+","",unicodedata.normalize("NFKC",val).casefold())


def post(url):
    u=urlsplit(url)
    if u.scheme!="https" or not u.hostname or u.username or u.password:
        raise ValueError("Expected public HTTPS provenance")
    m=re.search(r"/status/(\d+)",u.path)
    if (u.hostname or "").lower() in {"x.com","twitter.com","www.x.com","www.twitter.com"} and m:
        return "x:"+m[1]
    return u.hostname.lower()+u.path.rstrip("/")


def digest_image(path, claimed=None):
    data=sha(path)
    if claimed and data!=claimed:
        raise ValueError("Original photo digest mismatch")
    with Image.open(path) as im:
        pic=ImageOps.exif_transpose(im).convert("L").resize((17,8),Image.Resampling.LANCZOS)
        vals=list(pic.getdata())
    h=0
    for i in range(8):
        for j in range(16):
            p=i*17+j
            h=(h<<1)|(vals[p]>vals[p+1])
    return data,h


def load(j):
    return json.loads(j.read_bytes())


def identity(row):
    player=row.get("player") or row.get("player_group")
    if not isinstance(player,str) or not norm(player):
        raise ValueError("Missing player identity")
    return set(filter(None,map(norm,[player,*row.get("player_aliases",[])])))


def signature(row):
    return hashlib.sha256(json.dumps(row["expected"],sort_keys=True).encode()).hexdigest()


def image_path(row, root):
    name=row["image"]
    if Path(name).parts!=(name,) or not name.lower().endswith((".jpg",".jpeg",".png",".webp")):
        raise ValueError("Unsafe image basename")
    return root/name


def prepare(historical, history_root, incoming, seed, review, *, supplemental=False, editorial=False, quarantine=()):
    oldids=set(); oldposts=set(); olddigests=set(); oldgroups=set(); fingerprints={}; player_lists=set()
    for row in historical:
        p=image_path(row,history_root)
        dig,h=digest_image(p,row.get("image_sha256"))
        oldids.add(row["id"]); oldposts.add(post(row["url"])); olddigests.add(dig)
        oldgroups.update(["player:"+x for x in identity(row)])
        oldgroups.add("list:"+signature(row))
        player_lists.update((name,signature(row)) for name in identity(row))
        oldgroups.update(["variant:"+norm(x) for x in row.get("variant_groups",[])])
        fingerprints[dig]=h
    quarantine_players=set()
    quarantine_variants=set()
    quarantine_sources=set()
    quarantine_decks=set()
    for row in quarantine:
        quarantine_players.update(identity(row))
        quarantine_variants.update(norm(x) for x in row.get("variant_groups",[]))
        quarantine_sources.add(post(row["source"]))
        quarantine_decks.add(tuple(sorted(row["expected"].items())))
    rows=[]; rejections=Counter(); vimages=set(); cases=set(); vposts=set()
    def add_reject(cause):
        rejections[cause]+=1
    for row,root in sorted(incoming,key=lambda x:(x[0]["id"],x[0]["image"])):
        try:
            code=row["expected"]
            image=image_path(row,root)
            if not isinstance(code,dict) or any(not CARD.fullmatch(k) or type(v) is not int or v<1 for k,v in code.items()) or sum(code.values())!=51:
                raise ValueError("Invalid registered 50+leader deck")
            if row["domain"] not in ("photo","digital") or row["visibility"] not in ("visible","registered_only"):
                raise ValueError("Unknown input domain/visibility")
            if not supplemental and post(row["url"])==post(row["source"]):
                raise ValueError("Source must be independent of image publication")
            rendered=row.get("source_kind")=="rendered" and row.get("rendered_from_list") is True
            if (not row.get("image_sha256") or rendered!=supplemental
                or (not supplemental and (row.get("synthetic") or row.get("rendered_from_list")))):
                raise ValueError("Wrong provenance mode or missing media digest")
            editorial_record=row.get("source_tier")=="editorial_linked_source"
            if editorial_record!=editorial:
                raise ValueError("Editorial lineage must be staged separately")
            variants=row["variant_groups"]
            if not isinstance(variants,list) or not variants or any(not isinstance(x,str) or not norm(x) for x in variants):
                raise ValueError("Need declared variant groups")
            groups={"player:"+x for x in identity(row)}|{"variant:"+norm(x) for x in variants}|{"list:"+signature(row)}
            deck_keys={(name,signature(row)) for name in identity(row)}
            link=("rendered:"+row["id"]) if supplemental else post(row["url"])
            if (post(row["url"]) in EXCLUDED_PRIOR_POSTS or row["image_sha256"] in EXCLUDED_PRIOR_SHA or
                identity(row)&EXCLUDED_PRIOR_PLAYERS):
                add_reject("prior_reservation_excluded");continue
            if supplemental and (identity(row)&quarantine_players or
               {norm(x) for x in variants}&quarantine_variants or
               post(row["source"]) in quarantine_sources or
               tuple(sorted(code.items())) in quarantine_decks):
                add_reject("supplemental_overlap_with_genuine_intake");continue
            media_hash,fp=digest_image(image,row["image_sha256"])
        except (ValueError,OSError,KeyError,TypeError):
            add_reject("missing_invalid_media_or_provenance");continue
        if row["id"] in oldids|cases or str(media_hash) in olddigests|vimages or link in oldposts|vposts:
            add_reject("hard_duplicate_post_or_image");continue
        if deck_keys & player_lists:
            add_reject("same_player_and_registered_list");continue
        near=[dig for dig,h in fingerprints.items() if (h^fp).bit_count()<=5]
        pairs={":".join(sorted((media_hash,dig))) for dig in near}
        if any(review.get(pair)!="distinct_originals" for pair in pairs):
            add_reject("near_duplicate_requires_review");continue
        rows.append(dict(row,image_sha256=media_hash,src=image, groups=groups))
        cases.add(row["id"]);vimages.add(media_hash);vposts.add(link);fingerprints[media_hash]=fp;player_lists.update(deck_keys)
    # Merge transitive groups over player aliases, deck/event variant aliases.
    components=[]
    for i,r in enumerate(rows):
        own=r["groups"]; matches=[x for x in components if x["groups"]&own]
        component={"rows":{i},"groups":set(own)}
        for m in matches:
            component["rows"].update(m["rows"]);component["groups"].update(m["groups"]);components.remove(m)
        components.append(component)
    free=[g for g in components if not g["groups"]&oldgroups]
    free.sort(key=lambda g:hashlib.sha256((seed+"\0"+"\0".join(sorted(rows[i]["image_sha256"] for i in g["rows"]))).encode()).digest())
    blind=set(); min_blind=(len(rows)+4)//5
    for g in free:
        if len(blind)>=min_blind:
            break
        blind.update(g["rows"])
    if len(blind)<min_blind:
        raise ValueError("Cannot reserve at least 20% without historical identity leakage")
    for i,row in enumerate(rows):
        row["part"]="blind" if i in blind else "new_development"
    return rows,rejections,len(components)


def write(p,x):
    p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+"\n")
    p.chmod(0o600)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,required=True)
    p.add_argument("--history-images",type=Path,required=True)
    p.add_argument("--intake",nargs=2,action="append",default=[],metavar=("JSON","IMAGE_DIRECTORY"))
    p.add_argument("--near-reviewed",type=Path)
    p.add_argument("--seed",default="decklens-v6-genuine-benchmark-1")
    g=p.add_mutually_exclusive_group()
    g.add_argument("--supplemental-rendered",action="store_true")
    g.add_argument("--editorial-reviewed",action="store_true")
    p.add_argument("--quarantine-genuine",type=Path,action="append",default=[])
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if sha(a.historical)!=HIST_SHA:
        raise ValueError("Use exact 34 existing historical cases; no reservations")
    if a.supplemental_rendered and not a.quarantine_genuine:
        p.error("Render staging requires genuine intake inventories for quarantine")
    historical=load(a.historical)
    incoming=[(row,Path(root)) for j,root in a.intake for row in load(Path(j))]
    rows,rej,groups=prepare(historical,a.history_images,incoming,a.seed,
                            load(a.near_reviewed) if a.near_reviewed else {},
                            supplemental=a.supplemental_rendered, editorial=a.editorial_reviewed,
                            quarantine=[r for p in a.quarantine_genuine for r in load(p)])
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    images=a.out/"input-images";images.mkdir(mode=0o700)
    for i,r in enumerate(rows,1):
        r["alias"]=f"new-{i:03}"
        r["src"].resolve(strict=True)
        suffix=r["src"].suffix.lower()
        (images/(r["alias"]+suffix)).symlink_to(r["src"].resolve(strict=True))
        r["staged"]=r["alias"]+suffix
    for scope in ("new_development","blind"):
        chosen=[r for r in rows if r["part"]==scope]
        # Export no URL, player, labels or registration references to inference.
        write(a.out/(scope+"-images.json"),[{k:r[k] for k in ("alias","staged","image_sha256","domain")} for r in chosen])
        write(a.out/(scope+"-labels.private.json"),[{k:r[k] for k in ("alias","expected","visibility","source","url")} for r in chosen])
    report={"scope":"Historical 34 retained separately; new intake only; no scanner evaluated.",
            "history_sha256":HIST_SHA,"seed":a.seed,"historical":len(historical),"verified_new":len(rows),
            "total":len(historical)+len(rows),"blind_new":sum(r["part"]=="blind" for r in rows),
            "group_components":groups,"rejected":dict(rej),"by_domain":dict(Counter(r["domain"] for r in rows)),
            "clears_50_total":len(historical)+len(rows)>=50,
            "clears_50_new":len(rows)>=50,"clears_100_total":len(historical)+len(rows)>=100}
    if a.supplemental_rendered:
        report.update(scope="Supplemental renders only; NOT genuine originals or evidence of real-world photo performance.",
                      supplemental_rendered=len(rows), verified_new=0,total=len(historical),clears_50_total=False,
                      clears_50_new=False,clears_100_total=False)
    if a.editorial_reviewed:
        report.update(scope="Editorial linked-source diagnostics only; not independently registered.",
                      editorial_original_photos=len(rows),verified_new=0,total=len(historical),
                      clears_50_total=False,clears_50_new=False,clears_100_total=False)
    report["by_visibility"]=dict(Counter(r["visibility"] for r in rows))
    report["by_source_tier"]=dict(Counter(r.get("source_tier") or
        ("independently_crosschecked_structured_list" if r.get("registration_cross_reference") else
         r.get("reference_kind") or "not_declared") for r in rows))
    report["input_locks"]={f.stem:sha(f) for f in a.out.glob("*-images.json")}
    report["sealed_label_locks"]={f.stem:sha(f) for f in a.out.glob("*-labels.private.json")}
    write(a.out/"summary.json",report)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
