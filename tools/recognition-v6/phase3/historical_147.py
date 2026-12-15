"""Audit preserved Muse ingestion metadata without interpreting predictions as labels."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse


def post(url):
    address = urlparse(url)
    found = re.search(r"/status/(\d{10,25})(?:/|$)", address.path)
    if address.hostname not in {"x.com", "www.x.com", "twitter.com", "www.twitter.com"} or not found:
        raise ValueError("Invalid public post locator")
    return found[1]


def audit(path):
    names = ("links.txt", "results.jsonl", "reference_sources.json", "references.json", "progress.json")
    files = {name: (path / name).read_bytes() for name in names}
    urls = [post(s.strip()) for s in files["links.txt"].decode().splitlines() if s.strip()]
    rows = [json.loads(s) for s in files["results.jsonl"].splitlines() if s.strip()]
    by_urls = Counter(urls)
    observed = Counter(post(r["url"]) for r in rows)
    refs, sources = (json.loads(files[k]) for k in ("references.json", "reference_sources.json"))
    if observed != by_urls or len(urls) != 147 or len(rows) != 147:
        raise ValueError("Historical 147-post manifest no longer matches journal")
    verified = [name for name in refs.keys() & sources.keys()
                if sources[name].get("official_registered_list") and sum(refs[name].values()) in (50, 51)]
    return dict(scope="published historical ingestion only; scan results never labels",
                published_urls=len(urls), unique_publications=len(by_urls), journal_rows=len(rows),
                status=dict(Counter(r["status"] for r in rows)), reference_maps=len(refs),
                photo_references_with_official_registration=len(verified),
                non_labelled_predictions_used=0,
                files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa", type=Path, default=Path("tools/launch-qa"))
    parser.add_argument("--out", type=Path)
    options = parser.parse_args()
    result = json.dumps(audit(options.qa), indent=2) + "\n"
    if options.out:
        options.out.write_text(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
