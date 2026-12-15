"""Post-seal ledger; manifest-backed predictions and traces stay private."""
import argparse
from collections import Counter
import csv,hashlib,json
from pathlib import Path
import numpy as np
def rd(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser(description=__doc__)
for name in ("freeze","seal","labels","predictions","cache","out"):
    p.add_argument("--"+name,required=True,type=Path)
p.add_argument("--trace-dir",action="append",required=True,type=Path)
args=p.parse_args()
fz=rd(args.freeze); s=rd(args.seal)
assert sha(args.freeze)==s["freeze_sha256"]
label=args.labels
pred=args.predictions
assert sha(pred)==s["arms"]["v9-combined"]["prediction_sha256"]
assert sha(label)==fz["v8_intake"]["label_commitment_sha256"]
labels=rd(label)
cache=args.cache
assert all(sha(cache/k)==fz["major_asset_hashes"][k] for k in ("catalog.json","index.npz","points.npz"))
refs={row["id"]:row["kind"] for row in rd(cache/"catalog.json").values()}
sets=[]
for index in ("index.npz","points.npz"):
 with np.load(cache/index) as q: sets.append({str(x).split("_")[0] for x in q["keys"]})
global_ids,local_ids=sets
traces={p.name.split(".")[0]:rd(p) for directory in args.trace_dir for p in directory.glob("*.private.json")}
rows=[]
for result in rd(pred)["results"]:
 a=result["alias"]; exp=labels[a]["expected"]; pred=result["counts"]; t=traces.get(a)
 for k in sorted(exp.keys()|pred.keys()):
  e=exp.get(k,0); g=pred.get(k,0)
  if e==g:continue
  kind="omisión" if g==0 else "extra" if e==0 else "conteo_bajo" if g<e else "conteo_alto"
  subtype="líder" if refs.get(k)=="Leader" else "mazo"
  cat="global+y+local" if k in global_ids and k in local_ids else "solo_global" if k in global_ids else "solo_local" if k in local_ids else "sin_código_en_índice"
  confirm="sin_traza"
  if t and t["proof"]=="same final counts":
   obs=t["sections"]; events=[v for part in obs for v in part["events"]]; q=[v for v in events if (v.get("key") or "").split("_")[0]==k or (v.get("code") or v.get("id"))==k]
   rem=next((x for part in obs for x in (part.get("local_omission") or {}).get("proposals",[]) if x["id"]==k),None)
   phys=next(((part.get("physical") or {}).get("evidence",{}).get(k) for part in obs if k in (part.get("physical") or {}).get("projection",{})),None)
   if rem:
    confirm="identidad_recuperada_por_SIFT_local_con_conteo_inexacto"
   elif phys:
    confirm="ajuste_físico_V9_"+phys.get("method","método_no_disponible")
   elif kind=="omisión" and any(v["stage"]=="final" and v.get("excluded") for v in q):
    confirm="salida_excluida_en_una_lectura"
   elif kind=="omisión" and any(v["stage"]=="candidate_region" and v.get("code")==k for v in q):
    confirm="región_clasificada_no_conservada"
   elif kind=="omisión" and any(v["stage"]=="geometry_selection" and v.get("gate")=="proposal" for v in q):
    confirm="propuesta_geométrica_no_conservada"
   elif kind=="omisión" and any(v["stage"]=="geometry" and v.get("gate") in ("min_correspondences","inliers_or_span") for v in q):
    confirm="correspondencias_no_superan_geometría"
   elif kind=="omisión" and any(v["stage"]=="candidate_region" and any(str(y[0]).split("_")[0]==k for y in v.get("ranked",[])) for v in events):
    confirm="código_en_top10_no_elegido"
   elif kind=="extra" and any(v["stage"]=="final" and not v.get("excluded") and v.get("id")==k for v in q):
    confirm="identidad_extra_aceptada_causa_visual_no_verificada"
   elif kind.startswith("conteo"):
    confirm="identidad_aceptada_conteo_base_causa_visual_no_verificada"
   else:
    confirm="traza_sin_ubicación_o_causa_concluyente"
  elif t:confirm="replay_no_coincide_no_atribuible"
  if cat=="sin_código_en_índice":
   confirm="sin_cobertura_del_código_en_ambos_índices"
  rows.append(dict(alias=a,code=k,symptom=kind,role=subtype,index_coverage=cat,trace_observed=confirm))
tmp=args.out
with tmp.open("x",newline="") as g:
 w=csv.DictWriter(g,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)
print(json.dumps({"symptoms":Counter(x["symptom"] for x in rows),"trace_buckets":Counter(x["trace_observed"] for x in rows),
 "only_missing_coverage":Counter(x["index_coverage"] for x in rows if x["symptom"]=="omisión"),
 "missing_role":Counter(x["role"] for x in rows if x["symptom"]=="omisión")},indent=2,ensure_ascii=False))
