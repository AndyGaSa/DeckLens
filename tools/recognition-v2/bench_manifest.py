"""Recover the public historical development set from the existing QA branches."""
import argparse
import json
from pathlib import Path
import sys

from bench import URL, validate_manifest, write


def post_ids(path):
    posts={}
    for line in Path(path).read_text().splitlines():
        url=line.strip()
        match=URL.fullmatch(url)
        if not match or match[1] in posts:
            raise ValueError(f"invalid or repeated QA link: {url}")
        posts[match[1]]=url
    if len(posts)!=147:
        raise ValueError(f"legacy launch batch must retain 147 unique posts, got {len(posts)}")
    return posts


def build(repo, qa, additional=None, provenance=None):
    sys.path.insert(0,str(repo))
    from examples import examples

    rows=[]
    def add(pid, index, url, player, expected, source, variant="", extra=None):
        rows.append({"id":f"{pid}/{index}/{variant or 'main'}", "url":url,
                     "image":f"{pid}-{index}.jpg",
                     "leader_image":f"{pid}-{extra}.jpg" if extra is not None else None,
                     "split":"development","exposed":True,"variant_groups":[f"xpost:{pid}"],
                     "licence":"public-post-reference","player":player,"source":source,
                     "variant":variant,"expected":expected})
    for d in examples():
        add(d["id"],d["index"],d["url"],d["author"],d["deck"],"examples.py",d["variant"],d["extra"])
    posts=post_ids(qa/"links.txt")
    source=json.loads((qa/"reference_sources.json").read_text())
    for file, truth in json.loads((qa/"references.json").read_text()).items():
        pid,index=Path(file).stem.rsplit("-",1)
        record=source[file]
        add(pid,int(index),record.get("photo_post") or posts[pid],record["player"],truth,record)
    if additional and provenance:
        origins=json.loads(provenance.read_text())
        for file, truth in json.loads(additional.read_text()).items():
            pid,index=Path(file).stem.rsplit("-",1)
            url, reference, mode=origins[file]
            player=url.split("/")[3]
            add(pid,int(index),url,player,truth,{"reference":reference,"mode":mode})
    return validate_manifest(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[2])
    p.add_argument("--qa",type=Path,required=True)
    p.add_argument("--additional",type=Path)
    p.add_argument("--provenance",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if bool(a.additional)!=bool(a.provenance):
        p.error("--additional and --provenance must be supplied together")
    rows=build(a.repo.resolve(),a.qa,a.additional,a.provenance)
    write(a.out,rows)
    print(f"{len(rows)} public historical development cases; not a blind test")
