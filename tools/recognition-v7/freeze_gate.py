"""Issue a V7 experiment receipt from completed development and regression runs.
This tool has no input or path for blind images, labels, or predictions.
"""
import argparse
from pathlib import Path
import re

from evaluate_development import ROOT, read, sha, write


def gate(dev, end_to_end, scores, historical, baseline, candidate):
    for pin in (baseline,candidate):
        if not re.fullmatch(r"[a-f0-9]{40}",pin):
            raise ValueError("Both commits must be fully pinned")
    if baseline==candidate or end_to_end.get("commit")!=candidate:
        raise ValueError("The end-to-end entrypoint did not use the pinned candidate")
    if dev["input_sha256"]!=end_to_end["input_sha256"] or dev["index_lock_sha256"]!=end_to_end["index_lock_sha256"]:
        raise ValueError("End-to-end inputs differ from development ablation")
    if end_to_end["flags"]!={
        "DECKLENS_STABLE_SPAN_RETRY_V51":"1","DECKLENS_DIGITAL_QUANTITY_V7":"candidate"}:
        raise ValueError("Unexpected candidate flags")
    rows={r["alias"]:r for r in dev["results"]}
    exact_physical_diff=0
    e2e_by_alias={r["alias"]:r for r in end_to_end["results"]}
    if len(rows)!=14 or len(e2e_by_alias)!=14 or rows.keys()!=e2e_by_alias.keys():
        raise ValueError("The expected development cases were not paired")
    for alias,r in e2e_by_alias.items():
        ref=rows[alias]
        if r["status"]!="scanned" or r["mode"]!=ref["mode"] or ref["arms"]["pill_only"]["counts"]!=r["counts"]:
            raise ValueError("End-to-end differs from the selected projection")
        if ref["domain"]=="photo":
            exact_physical_diff+=int(r["counts"]!=ref["arms"]["base"]["counts"])
    if sum(r["domain"]=="photo" for r in rows.values())!=2 or exact_physical_diff:
        raise ValueError("Unexpected physical results")
    hist=historical["arms"]
    if any(hist[arm]["cases"]!=34 or hist[arm]["failed"] for arm in ("base","candidate")):
        raise ValueError("Original benchmark incomplete")
    if historical["codes_regressed"] or historical["statuses_changed"] or hist["candidate"]["exact"]<hist["base"]["exact"]:
        raise ValueError("Historical regression")
    digital=scores["summary"]["digital"]["pill_only"]
    if digital["exact"]<10 or digital["regressions"] or digital["cases"]!=12:
        raise ValueError("Digital development gate not met")
    return dict(
        decision="freeze_then_score_once_no_retuning",
        base_commit=baseline,candidate_commit=candidate,
        base_flags={"DECKLENS_STABLE_SPAN_RETRY_V51":"1"},
        candidate_flags=end_to_end["flags"],
        development_exact=digital["exact"],development_cases=12,physical_cases_unchanged=2,
        historical_exact={k:v["exact"] for k,v in hist.items()},historical_cases=34,
        historical_code_regressions=0,
        asset_lock_sha256=end_to_end["index_lock_sha256"],
        digital_reader_sha256=sha(ROOT/"digital_quantity_v7.py"),
        no_blind_data_used_for_selection=True,
        blind_protocol="same V6 sealed five; scan each image once per arm, seal hashes before running scorer; never adjust using results",
    )


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("development","end-to-end","scores","historical","out"):
        p.add_argument("--"+n,type=Path,required=True)
    for n in ("baseline","candidate"):
        p.add_argument("--"+n,required=True)
    a=p.parse_args()
    file_args=("development","end_to_end","scores","historical")
    x=gate(*(read(getattr(a,n)) for n in file_args),a.baseline,a.candidate)
    x["gate_inputs_sha256"]={n:sha(getattr(a,n)) for n in file_args}
    write(a.out,x)
