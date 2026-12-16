"""Rebuild from development metadata at 08ba1a7, never from scanner outputs."""
import json
from pathlib import Path
import subprocess

def read(path):
    return subprocess.check_output(["git","show",f"08ba1a7b037f2fb4165d3a505a95e3ceb0651f70:tools/{path}"],text=True)

def build():
    index = {x["id"]:x for x in map(json.loads,read("launch-qa/results.jsonl").splitlines()) if x.get("hashes")}
    records = []
    for row in json.loads(read("recognition-v2/bench-public-development.json")):
        src = row["source"]
        if row["split"] != "development" or not row["exposed"] or not isinstance(src,dict):
            continue
        if src.get("mode") == "digital":
            continue
        pid = row["image"].split("-")[0]
        if row["image"] != pid+"-0.jpg" or row["leader_image"] or sum(row["expected"].values()) != 51:
            raise ValueError(row["image"])
        records.append(dict(url=row["url"].split("/photo/")[0],sha256=index[pid]["hashes"][0],
                            truth=row["expected"],reference=src.get("official_registered_list") or src.get("list") or src["reference"]))
    assert len({r["sha256"] for r in records}) == 18
    return records[-2:]+records[:-2]

if __name__ == "__main__":
    Path("development15.json").write_text(json.dumps(build(),indent=2)+"\n")
