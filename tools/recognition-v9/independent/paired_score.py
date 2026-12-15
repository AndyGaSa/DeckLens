"""Score three already sealed, image-only DeckLens QA receipts.

Pass the separately verified GitHub seal (not an edited local copy) and
the freeze first. Raw predictions, registered lists, and photos stay
private. Use --historical only for the already unblinded 53 comparator.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean

ARM = ("v8-base", "v8-digital", "v9-combined")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def demand(condition, message):
    if not condition:
        raise ValueError(message)


def stats(got, expected):
    if got is None:
        return dict(exact=0, scanner_errors=1, omissions=0, extras=0, quantities=0,
                    count_abs_error=None)
    return dict(exact=int(got == expected), scanner_errors=0,
                omissions=len(expected.keys() - got.keys()),
                extras=len(got.keys() - expected.keys()),
                quantities=sum(got[k] != expected[k] for k in expected.keys() & got.keys()),
                count_abs_error=sum(abs(got.get(k, 0) - expected.get(k, 0))
                                    for k in got.keys() | expected.keys()))


def delta(before, after, expected):
    if before is None or after is None:
        return {}
    return {k: (before.get(k, 0), after.get(k, 0), expected.get(k, 0))
            for k in sorted(before.keys() | after.keys())
            if before.get(k, 0) != after.get(k, 0)
            and abs(before.get(k, 0) - expected.get(k, 0))
            != abs(after.get(k, 0) - expected.get(k, 0))}


def quantile95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def write_csv(path, rows, fields):
    with path.open("x", newline="") as fp:
        wr = csv.DictWriter(fp, fieldnames=fields, lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("seal", "freeze", "labels", "out", *ARM):
        parser.add_argument("--"+name, required=True, type=Path)
    parser.add_argument("--historical", action="store_true")
    a = parser.parse_args()
    seal = read(a.seal)
    freeze = read(a.freeze)
    demand(seal["freeze_sha256"] == sha(a.freeze), "Configuration commitment mismatch")
    receipts, sets = {}, {}
    for k in ARM:
        path = getattr(a,k.replace("-", "_"))
        demand(sha(path) == seal["arms"][k]["prediction_sha256"], "Prediction seal mismatch")
        receipts[k] = r = read(path)
        demand(r["index_lock_sha256"] == freeze["index_lock_sha256"], "Index mismatch")
        if not a.historical:
            arm = freeze["arms"][k]
            demand(r["commit"] == arm["commit"] and r["flags"] == arm["flags"],
                   "Commit or flags mismatch")
            demand(r["manifest_sha256"] == freeze["v8_intake"]["image_manifest_sha256"],
                   "Image manifest mismatch")
            demand((r["opencv"],r["numpy"],r["cpu_affinity"]) ==
                   (freeze["opencv"],freeze["numpy"],2), "Runtime mismatch")
        sets[k] = {x["alias"]: x for x in r["results"]}
        demand(len(sets[k]) == len(r["results"]) == seal["arms"][k]["rows"],
               "Missing or duplicate prediction")
    ids = list(sets[ARM[0]])
    demand(all(list(sets[k])==ids for k in ARM), "Case sets or order mismatch")
    demand(len({r["manifest_sha256"] for r in receipts.values()})==1,
           "Comparing different inputs")
    demand(len(ids) == (53 if a.historical else 44), "Incomplete evaluation")
    # No read of the answer file until all candidate receipts have passed the seal.
    label_digest = seal["label_sha256"] if a.historical else freeze["v8_intake"]["label_commitment_sha256"]
    demand(sha(a.labels) == label_digest, "Answer commitment mismatch")
    labels = read(a.labels)
    demand(set(labels) == set(ids), "Expected case IDs mismatch")
    domain = {}
    matrix, improvements, regressions, neutral = [], [], [], []
    for case in ids:
        slices = {sets[k][case]["slice"] for k in ARM}
        demand(len(slices) == 1, "Partition mismatch")
        partition = slices.pop()
        medium = (("digital" if sets["v8-base"][case].get("mode") == "digital" else "photo")
                  if a.historical else partition.rsplit("_", 1)[-1])
        demand(medium in ("photo","digital"), "Unknown media")
        domain[case] = medium
        exp = labels[case]["expected"]
        demand(isinstance(exp,dict) and exp and all(type(n) is int and n>0 for n in exp.values()),
               "Invalid registered counts")
        counts = {k: sets[k][case].get("counts") for k in ARM}
        by_arm = {}
        for k in ARM:
            r = sets[k][case]
            demand((counts[k] is not None)==(r["status"]=="ok"),"Failed scan was not explicit")
            rt = float(r["seconds"])
            demand(math.isfinite(rt) and rt>=0,"Invalid runtime")
            by_arm[k] = stats(counts[k],exp)
            matrix.append(dict(alias=case,slice=partition,medium=medium,arm=k,
                               **by_arm[k],seconds=round(rt,6)))
        for baseline,candidate in ((ARM[0],ARM[1]),(ARM[0],ARM[2]),(ARM[1],ARM[2])):
            for code,(b,c,e) in delta(counts[baseline],counts[candidate],exp).items():
                record = dict(alias=case,medium=medium,baseline=baseline,candidate=candidate,
                              code=code,baseline_qty=b,candidate_qty=c,reference_qty=e)
                if abs(c-e)>abs(b-e):
                    regressions.append(record)
                else:
                    improvements.append(record)
            bb, cc = counts[baseline], counts[candidate]
            if bb is not None and cc is not None:
                for code in sorted(bb.keys() | cc.keys()):
                    b, c, e = bb.get(code,0), cc.get(code,0), exp.get(code,0)
                    if b != c and abs(b-e) == abs(c-e):
                        neutral.append(dict(alias=case,medium=medium,baseline=baseline,candidate=candidate,
                                            code=code,baseline_qty=b,candidate_qty=c,reference_qty=e))
    if not a.historical:
        demand(Counter(domain.values()) == {"photo":42,"digital":2}, "Independent split changed")
    result={"scope":"history53" if a.historical else "independent44",
            "image_manifest_sha256":receipts[ARM[0]]["manifest_sha256"],
            "labels_sha256":label_digest,"prediction_seal_sha256":sha(a.seal),
            "timing_method":"scans only; mean and nearest-rank p95; RSS process-wide, not per image type",
            "resources":{k:{"peak_rss_kib":receipts[k]["peak_rss_kib"]} for k in ARM},
            "groups":{}}
    for group in ("all","photo","digital"):
        data = [x for x in matrix if group=="all" or x["medium"]==group]
        result["groups"][group] = out = {"arms":{},"paired":{}}
        for k in ARM:
            selected = [x for x in data if x["arm"]==k]
            aggregate={field:sum(x[field] or 0 for x in selected)
                       for field in ("exact","scanner_errors","omissions","extras","quantities","count_abs_error")}
            elapsed = [sets[k][x["alias"]]["seconds"] for x in selected]
            out["arms"][k] = aggregate | {"n":len(selected),"mean_seconds":round(mean(elapsed),3),
                                          "p95_seconds":round(quantile95(elapsed),3)}
        for b,c in ((ARM[0],ARM[1]),(ARM[0],ARM[2]),(ARM[1],ARM[2])):
            outcomes={k:{x["alias"]:x["exact"] for x in data if x["arm"]==k} for k in (b,c)}
            keep=lambda z:z["baseline"]==b and z["candidate"]==c and (group=="all" or z["medium"]==group)
            out["paired"][b+" to "+c]=dict(exact_lost=sorted(x for x in outcomes[b] if outcomes[b][x]>outcomes[c][x]),
                             exact_gained=sorted(x for x in outcomes[b] if outcomes[b][x]<outcomes[c][x]),
                             codes_worse=sum(keep(z) for z in regressions),
                             codes_better=sum(keep(z) for z in improvements),
                             codes_changed_same_error=sum(keep(z) for z in neutral))
    a.out.mkdir(exist_ok=False,parents=True)
    (a.out/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    write_csv(a.out/"matrix.csv",matrix,list(matrix[0]))
    fields="alias medium baseline candidate code baseline_qty candidate_qty reference_qty".split()
    write_csv(a.out/"regressions.csv",regressions,fields)
    write_csv(a.out/"improvements.csv",improvements,fields)
    write_csv(a.out/"neutral-changes.csv",neutral,fields)


if __name__=="__main__":
    main()
