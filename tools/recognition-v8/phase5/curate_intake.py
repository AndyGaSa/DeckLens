"""Admit new real originals, deduplicate against the 53, and seal new groups.

The metadata assembly is private. Only the aggregate receipt belongs in Git.
No scanner runs here, and registered lists never become training labels.
"""
import argparse
from collections import Counter
import itertools
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image, ImageOps

from benchmark import read, sha, write

CODE = re.compile(r"[A-Z0-9]+-\d{3}")
POST = re.compile(r"(?:x|twitter)\.com/[^/]+/status/(\d{10,22})")


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC",s).casefold() if c.isalnum())


def sig(expected):
    return tuple(sorted(expected.items()))


def dhash(path):
    with Image.open(path) as im:
        pic=ImageOps.exif_transpose(im).convert("L").resize((17,8),Image.Resampling.LANCZOS)
        vals=list(pic.get_flattened_data() if hasattr(pic,"get_flattened_data") else pic.getdata())
    return sum(int(vals[i*17+j]>vals[i*17+j+1])<<(16*i+j) for i in range(8) for j in range(16))


def fingerprints(cfg):
    roots=set(cfg["known_sha256"]); post_ids=set(cfg["known_posts"]); tags=set(cfg["known_groups"])
    signatures={sig(r["expected"]) for r in cfg["known_labels"]}
    old=[]
    for r in cfg["known_images"]:
        f=Path(r["path"])
        if sha(f)!=r["sha256"]:
            raise ValueError("Incumbent media commitment mismatch")
        if r["sha256"] not in roots:
            raise ValueError("Incumbent media absent from digest inventory")
        old.append(dhash(f))
    return roots,post_ids,tags,signatures,old


def curate(cfg):
    old_hashes,known_posts,old_tags,old_sigs,old_dhash=fingerprints(cfg)
    accepted=[]; rejected=Counter(); new_sha=set(); new_sigs=set(); near=[]
    for source in cfg["sources"]:
        for r in read(Path(source["manifest"])):
            digest=r["image_sha256"]; group_tags=set(r["variant_groups"])
            player=norm(r.get("player",""))
            if player:
                group_tags.add("player:"+player)
            for alias in r.get("player_aliases",[]):
                if norm(alias):group_tags.add("player:"+norm(alias))
            post=POST.search(r["url"])
            expected=r["expected"]
            d=r.get("domain")
            fn=Path(r["image"])
            if (fn.parts!=(fn.name,) or not player or not any(g.startswith("event:") for g in group_tags)
                or d not in {"digital","photo"}
                or sum(expected.values())!=51 or any(not CODE.fullmatch(k) or type(v) is not int or v<1 for k,v in expected.items())
                or not source["registration_confirmed"] or r.get("rendered_from_list")
                or not post or not (r.get("reference_sha256") or r.get("source_sha256"))):
                rejected["incomplete_or_unverified"]+=1
                continue
            path=Path(source["photos"])/fn
            if sha(path)!=digest:
                raise ValueError("New image commitment mismatch")
            s=sig(expected)
            fp=dhash(path)
            if digest in old_hashes|new_sha:
                rejected["same_image"]+=1
            elif post[1] in known_posts:
                rejected["same_incumbent_publication"]+=1
            elif s in old_sigs|new_sigs:
                rejected["same_list_counted_once"]+=1
            elif any((a^fp).bit_count()<=5 for a in itertools.chain(old_dhash,near)):
                rejected["perceptual_near_review"]+=1
            else:
                new_sigs.add(s);new_sha.add(digest);near.append(fp)
                exposed=source["exposed"] or r.get("benchmark_scope")=="development" or bool(group_tags&old_tags)
                accepted.append(dict(row=r,path=path,tags=group_tags,source=source["name"],exposed=exposed))
    # One connected component stays together even through transitive
    # participant or variant chains between events.
    groups=[]
    for idx,entry in enumerate(accepted):
        merged=[i for i,(tags,_) in enumerate(groups) if tags&entry["tags"]]
        labels=set(entry["tags"]); members=[idx]
        for j in reversed(merged):
            tags,others=groups.pop(j)
            labels|=tags;members+=others
        groups.append((labels,members))
    for _,members in groups:
        exposed=any(accepted[i]["exposed"] for i in members)
        for i in members:
            accepted[i]["slice"]="new_development" if exposed else "new_independent_reserved"
    return accepted,rejected,len(groups)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--private-config",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    cfg=read(a.private_config); rows,rejected,groups=curate(cfg)
    a.out.mkdir(mode=0o700,parents=False,exist_ok=False)
    images=a.out/"images"; images.mkdir(mode=0o700)
    by_slice={}
    for i,entry in enumerate(rows,1):
        r=entry["row"]; key=entry["slice"]; shots,labels=by_slice.setdefault(key,([],{}))
        alias=f"add-{i:03d}";fn=alias+entry["path"].suffix.lower()
        shutil.copyfile(entry["path"],images/fn)
        shots.append(dict(alias=alias,slice=key+"_"+r["domain"],images=[dict(file=fn,sha256=r["image_sha256"])]))
        labels[alias]=dict(expected=r["expected"])
    aggregate={}
    for k,(man,labels) in by_slice.items():
        mf=a.out/(k+"-images.json"); lab=a.out/(k+"-labels.private.json")
        write(mf,man);write(lab,labels)
        aggregate[k]=dict(cases=len(man),image_manifest_sha256=sha(mf),label_commitment_sha256=sha(lab),
                          by_domain=dict(Counter(r["slice"].rsplit("_",1)[1] for r in man)))
    write(a.out/"intake-receipt.json",dict(incumbent_cases=len(cfg["known_labels"]),new=len(rows),
        total=len(cfg["known_labels"])+len(rows),new_components=groups,
        count_scope="Genuine public originals plus independently verified public registrations; all QA-only, no invented renders.",
        source_groups=dict(Counter(r["source"] for r in rows)),rejected=dict(rejected),slices=aggregate,
        no_scans_executed=True,training_allowed=False))
