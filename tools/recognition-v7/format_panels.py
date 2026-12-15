"""Generate abstract, artwork-free phase 1 panels and de-identified numeric tables.

This tool only reads explicit development manifests and matching baseline counts.
Format/visibility input is separately visually adjudicated; no inference is run.
"""
import argparse
from collections import Counter
import csv
import hashlib
import html
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def esc(s):
    return html.escape(str(s))


def svg_panels(out):
    def box(x,y,w,h,fill,stroke="none",rx=0):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>'
    def label(x,y,text,size=18,color="#102232"):
        return f'<text x="{x}" y="{y}" fill="{color}" font-family="sans-serif" font-size="{size}">{esc(text)}</text>'
    elements=[box(0,0,1000,416,"#f4f6fb"),
              label(24,38,"DeckLens V7 · Dos formatos digitales observados",25),
              label(24,64,"Esquema abstracto: no reproduce imágenes, identificadores ni listas.",15)]
    for x,kind,title,card_count,screen in (
        (24,"gold","Píldora dorada · ×N",6,"#131927"),
        (512,"disc","Disco negro · N",5,"#f7f8ff"),
    ):
        elements += [box(x,82,464,309,"#ffffff","#bdc9db",10),
                     label(x+20,113,title,23),
                     box(x+20,133,424,154,screen,"#c0c6d3",5)]
        gap=64 if kind=="gold" else 75
        for row in range(2):
            for col in range(card_count if row==0 else card_count-1):
                xx=x+34+col*gap
                yy=143+row*67
                elements += [box(xx,yy,43,59,"#405876" if kind=="gold" else "#a5b8d5","#60738b",4),
                             box(xx+7,yy+11,29,25,"#7f98b7"),
                             box(xx+6,yy+42,30,3,"#d1dce9")]
                if kind=="gold":
                    elements.extend([box(xx+22,yy+2,21,12,"#f3c96b","none",5),
                                     label(xx+24,yy+11,"×4",9)])
                else:
                    elements.extend([f'<circle cx="{xx+42}" cy="{yy+3}" r="8" fill="#121923"/>',
                                     label(xx+39,yy+7,"5",10,"white")])
        if kind=="gold":
            elements += [label(x+20,315,"Dentro de la esquina superior derecha",17),
                         label(x+20,341,"11/11 rejillas aceptadas, códigos completos",14),
                         label(x+20,365,"153 cantidades incorrectas; se devolvió 1",14)]
        else:
            elements += [label(x+20,315,"Anclado al vértice, entre carta y fondo",17),
                         label(x+20,341,"1 rejilla; un 5 visible leído como 3",14),
                         label(x+20,365,"Líder fuera de la vista: no inferir",14)]
    out.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="416" viewBox="0 0 1000 416" role="img" aria-label="Esquema de dos formatos de cantidades digitales">'+''.join(elements)+'</svg>\n')


def run(a):
    records=load(a.manifest)
    predictions=load(a.baseline)
    if predictions["input_sha256"]!=sha(a.manifest):
        raise SystemExit("baseline and development manifest hashes differ")
    selected={r["alias"]:r for r in records if r["domain"]=="digital"}
    labels={r["alias"]:r for r in load(a.labels) if r["alias"] in selected}
    base={r["alias"]:r for r in predictions["results"] if r["alias"] in selected}
    reviews=load(a.review)
    if set(selected)!=set(labels) or set(selected)!=set(base) or set(selected)!=set(reviews):
        raise SystemExit("digital inputs/labels/measurements/reviews differ")
    rows=[]
    hist=Counter()
    for alias,r in selected.items():
        expected=labels[alias]["expected"]
        rec=base[alias]
        if rec["status"]!="scanned":
            raise SystemExit("baseline must contain all scanned digital cases")
        got=rec["counts"]
        rv=reviews[alias]
        visible={k:v for k,v in expected.items() if k not in rv.get("not_visible",[])}
        if not set(rv.get("not_visible",[])) <= set(expected):
            raise SystemExit("visibility note does not match registered label")
        bad=[k for k in visible.keys()&got.keys() if visible[k]!=got[k]]
        hist.update(f'{visible[k]}→{got[k]}' for k in bad)
        rows.append(dict(alias=alias,layout=rv["layout"],baseline_mode=rec["mode"],
              award_badge_location="top_right",registered_codes=len(expected),visible_codes=len(visible),
              baseline_total=sum(got.values()),reported_qty_errors=len(bad),
              registered_omissions=len(expected.keys()-got.keys()),
              visible_omissions=len(visible.keys()-got.keys()),
              observed_extras=len(got.keys()-expected.keys()),
              registered_abs_qty_error=sum(abs(expected.get(k,0)-got.get(k,0)) for k in expected.keys()|got.keys()),
              visible_abs_qty_error=sum(abs(visible.get(k,0)-got.get(k,0)) for k in visible.keys()|got.keys())))
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/"digital-development-formats.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader();writer.writerows(rows)
    svg_panels(a.out/"digital-formats-schematic.svg")
    summary=dict(scope="development digital only",benchmark_commit=predictions["commit"],
        manifest_sha256=sha(a.manifest),index_lock_sha256=predictions["index_lock_sha256"],
        digital_aliases=len(rows),layout_counts=dict(Counter(r["layout"] for r in rows)),
        digital_mode_correct=sum(r["baseline_mode"]=="digital" for r in rows),
        visible_omissions=sum(r["visible_omissions"] for r in rows),
        registered_omissions=sum(r["registered_omissions"] for r in rows),
        extras=sum(r["observed_extras"] for r in rows),
        quantity_mismatches=sum(r["reported_qty_errors"] for r in rows),
        visible_abs_qty_error=sum(r["visible_abs_qty_error"] for r in rows),
        registered_abs_qty_error=sum(r["registered_abs_qty_error"] for r in rows),
        mismatch_histogram=dict(hist),flags=predictions["flags"])
    (a.out/"digital-development-summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary,ensure_ascii=False))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","labels","baseline","review","out"):
        p.add_argument("--"+name,required=True,type=Path)
    run(p.parse_args())
