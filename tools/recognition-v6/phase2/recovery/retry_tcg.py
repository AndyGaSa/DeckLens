"""One retry of failed exact product IDs through an alternate TCGplayer asset route."""
import argparse
import concurrent.futures
import json
from pathlib import Path
from retrieve_tcg import fetch, cv


def run(attempts,out):
    cv.setNumThreads(1)
    rows=[json.loads(line) for line in attempts.read_text().splitlines()]
    if len(rows)!=92:
        raise SystemExit("finish the 92-row primary pass before retrying")
    for d in ("raw","normalized"):
        (out/d).mkdir(parents=True,exist_ok=True)
    candidates=[]
    for row in rows:
        if row["status"]=="http_failure" and row["http_status"] in {"000","403","404","502","503"}:
            pid=row["product_id"]
            candidates.append(dict(row,status="mapped",primary_image_url=row["source_url"],
                source_url=f"https://product-images.tcgplayer.com/fit-in/400x400/{pid}.jpg"))
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool, (out/"attempts.jsonl").open("w") as stream:
        for record in pool.map(lambda row:fetch(row,out),candidates):
            stream.write(json.dumps(record,ensure_ascii=False)+"\n")
            stream.flush()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("attempts",type=Path)
    p.add_argument("out",type=Path)
    run(**vars(p.parse_args()))
