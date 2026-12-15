"""Generate a public aggregate receipt from two private known-development runs."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
from statistics import median

def read(path):
    with path.open("rb") as f: return json.load(f)
def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def compare(control,release,reference):
    b={r["alias"]:r for r in control["results"]}
    a={(r["alias"],r["arm"]):r for r in release["results"]}
    assert len(b)==5 and set(a)=={(k,arm) for k in b for arm in ("off","unknown","shadow","combined")}
    assert release["invalid_status"]==control["invalid_status"]==422
    assert all(r["status"]==200 for r in (*b.values(),*a.values()))
    unchanged={arm:sum(a[k,arm]["bare_payload_sha256"]==b[k]["bare_payload_sha256"] for k in b)
               for arm in ("off","unknown","shadow")}
    candidate_exact={arm:sum(a[k,arm]["counts"]==reference[k]["expected"] for k in b)
                     for arm in ("off","combined")}
    regressed=sum(any(abs(a[k,"combined"]["counts"].get(c,0)-expected.get(c,0))>
                      abs(a[k,"off"]["counts"].get(c,0)-expected.get(c,0))
                      for c in set(a[k,"combined"]["counts"])|set(a[k,"off"]["counts"])|set(expected))
                  for k in b if (expected:=reference[k]["expected"]))
    assert all(n==len(b) for n in unchanged.values())
    assert all(not a[k,p]["diagnostics"] for k in b for p in ("off","unknown"))
    return dict(cases=len(b), input_domain="explicit development subset of old known 53",
                upload_200=len(a)+len(b), invalid_upload_422=2, all_off_no_diagnostics=True,
                bare_http_response_matches_main=unchanged, candidate_exact=candidate_exact, any_code_regression_decks=regressed,
                candidate_membership_or_quantity_changed=sum(a[k,"combined"]["counts"]!=a[k,"off"]["counts"] for k in b),
                shadow_evidence_present=sum(a[k,"shadow"]["diagnostics"] for k in b),
                peak_rss_kib={"main":control["rss_kib"],"release":release["rss_kib"]},
                seconds_median_uncorrected_for_warmup={arm:round(median(r["seconds"] for r in a.values() if r["arm"]==arm),3)
                  for arm in ("off","unknown","shadow","combined")},
                timing_context="shared CPU with unrelated work; not an ARM/production timing or a performance comparison")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("control","release","references","out"): p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    import cv2, numpy
    summary=compare(read(a.control),read(a.release),read(a.references))
    summary.update(platform=platform.machine(),python=platform.python_version(),opencv=cv2.__version__,numpy=numpy.__version__,
                   private_receipt_sha256={"control":sha(a.control),"release":sha(a.release)})
    with a.out.open("x") as f: json.dump(summary,f,indent=2);f.write("\n")
