import glob, json, os, re
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
rows = {}
for f in sorted(glob.glob(R + "/run_*.json")):
    d = json.load(open(f))
    s = re.search(r"_(s\d)\.json$", f).group(1)
    rows[(d["instance"], d["chg"], d["weights_id"], s)] = d
def m(d):
    k, c = d["brain_kpis"], d["dataset_cost"]
    return dict(contam=d["contaminated"], nlim=d["n_limit"], ninc=d["n_optimal_inconsistent"],
                setups=k["setups"], bl_end=k["backlog_units_end"], bl_ud=k["backlog_unit_days"],
                early_ud=k["early_unit_days"], ds_total=c["total"], ds_setup=c["setup"],
                ds_hold=c["holding"], ds_back=c["backorder"], wall=d["total_wall_s"],
                raw_prob=len(d["raw_check"]["problems"]), val_prob=len(d["brain_validator_problems"]),
                err=d["error"], proxy_own=d["proxy_under_own"])
print("cell | contam(n_inc) lim | setups | bl_end | bl_unit_days | early_unit_days | dataset total | setup | holding | backorder | wall | raw/val problems | d_total vs W0")
for (i, c, w, s), d in rows.items():
    x = m(d)
    b = rows.get((i, c, "W0", "s1"))
    dt = (x["ds_total"] - m(b)["ds_total"]) if b else float("nan")
    print(f"{i} chg{c} {w} {s} | {x['contam']}({x['ninc']}) {x['nlim']} | {x['setups']} | {x['bl_end']:.0f} | {x['bl_ud']:.0f} | {x['early_ud']:.0f} | {x['ds_total']:.1f} | {x['ds_setup']:.1f} | {x['ds_hold']:.3g} | {x['ds_back']:.3g} | {x['wall']} | {x['raw_prob']}/{x['val_prob']} | {dt:+.1f}")
print("\nREPEAT PAIRS (s1 vs s2): dataset total, setups, early_unit_days")
for (i, c, w, s), d in rows.items():
    if s == "s2":
        a, b = m(rows[(i, c, w, "s1")]), m(d)
        print(i, c, w, "contam", a["contam"], b["contam"], "ds", a["ds_total"], b["ds_total"], "setups", a["setups"], b["setups"],
              "early", round(a["early_ud"]), round(b["early_ud"]), "bl_ud", round(a["bl_ud"]), round(b["bl_ud"]))
