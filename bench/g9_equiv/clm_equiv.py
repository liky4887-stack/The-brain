"""G9 equivalence D3 (car seats CLSP, instance origin UNCONFIRMED: never 'real plant').
python clm_equiv.py INSTANCE.txt OUT.json
ORIGINAL v2 runner (unmodified copy) with the Factory routed through the own master-data layer;
compared with the RECORDED results_v2 row. Reference logic is not recomputed."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "packages", "brain-core"))
sys.path.insert(0, HERE)
import clm_run_v2 as cm  # noqa: E402
import viastore  # noqa: E402

_orig = cm.build


def build_via_store(d):
    fac, nreq = _orig(d)
    return viastore.roundtrip(fac), nreq


cm.build = build_via_store
inst, out = sys.argv[1], sys.argv[2]
cm.main(inst, out + ".raw.json")
new = json.load(open(out + ".raw.json"))
ref = json.load(open(os.path.join(HERE, "ref", "clm", os.path.basename(inst).replace(".txt", ".json"))))
diffs = []
if new["sha256"] != ref["sha256"]:
    diffs.append(f"C5 instance sha256: recorded {ref['sha256']}, measured {new['sha256']}")
for label, a, b in (("final_shortfall_units", ref["checker"].get("final_shortfall_units"), new["checker"].get("final_shortfall_units")),
                    ("bucket status", ref["bucket"]["status"], new["bucket"]["status"]),
                    ("n_lots", ref["n_lots"], new["n_lots"]),
                    ("changeover_hours_in_plan", ref["checker"].get("changeover_hours_in_plan"), new["checker"].get("changeover_hours_in_plan")),
                    ("hours_used_total", ref["checker"].get("hours_used_total"), new["checker"].get("hours_used_total")),
                    ("linking_m", ref["linking_m"], new["linking_m"])):
    if a != b:
        diffs.append(f"{label}: recorded {a}, measured {b}")
if new["engine_problems"] or new["checker"].get("cells_over_capacity"):
    diffs.append("engine or checker problems: " + json.dumps([new["engine_problems"], new["checker"].get("cells_over_capacity")]))
c = viastore.LAST
if not (c.get("C1_factory_equal") and c.get("C2_findings_equal")):
    diffs.append("C1/C2 failed: " + json.dumps(c))
res = {"dataset": "car seats CLSP (origin unconfirmed)", "instance": os.path.basename(inst), "verdict": "PASS" if not diffs else "FAIL",
       "differences_vs_recorded": diffs, "viastore": c,
       "recorded": {"final_shortfall_units": ref["checker"].get("final_shortfall_units"), "status": ref["bucket"]["status"], "n_lots": ref["n_lots"], "machine": ref["python"], "wall_s": ref["wall_s"]},
       "measured": {"final_shortfall_units": new["checker"].get("final_shortfall_units"), "status": new["bucket"]["status"], "n_lots": new["n_lots"], "wall_s": new["wall_s"]}}
json.dump(res, open(out, "w"), indent=1, default=str)
print("EQUIV", json.dumps(res, default=str))
