"""python benchmarks/bsh_select.py DATASET_DIR OUT.json
Selection per BSH_PROTOCOL.md section 2. Mapping only, no engine run. Aggregates only."""
import json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bsh_run as b

HS = [3, 5, 7, 10, 14, 20, 30]


def main(root, out):
    rows = []
    for scope in ["4M", "7M", "16M"]:
        for per in ["Aug", "Oct", "Nov"]:
            d = b.load(root, scope, per)
            hmax = int(math.ceil(d["dem"].req_time_sec.max() / b.DAY))
            hs = HS + ([hmax] if hmax > 30 else [])
            for H in hs:
                d["wend"] = H * b.DAY
                elig, need, T, rep = b.mapping(d)
                req_min = sum(q * float(d["S"].loc[c, "Cycletime"]) / 60.0 for (c, day), q in need.items())
                avail = len(d["mach"]) * 1440.0 * T
                items = sorted({c for (c, day) in need})
                if len(items) > 1:
                    off = [d["chg"][(x, y)] for x in items for y in items if x != y]
                    mc = float(np.mean(off))
                else:
                    mc = 0.0
                chg_est = len(items) * mc
                proxy = chg_est / (req_min + chg_est) if req_min + chg_est > 0 else 0.0
                rows.append({"scope": scope, "period": per, "H": H, "machines": len(d["mach"]), "items": len(items),
                             "demand_lines": len(need), "req_min": round(req_min, 1), "avail_min": avail,
                             "ratio": round(req_min / avail, 4), "mean_chg_min": round(mc, 1), "proxy_share": round(proxy, 4),
                             "no_elig": len(rep["components_no_eligible_machine"]), "two_cav": len(rep["two_cavity_in_scope"])})
                print(rows[-1], flush=True)
    ok = [r for r in rows if r["ratio"] <= 0.90]
    A = sorted(ok, key=lambda r: (-r["ratio"], -r["items"]))[0]
    B = sorted(ok, key=lambda r: (-r["proxy_share"], -r["items"]))[0]
    json.dump({"rows": rows, "A_highest_ratio": A, "B_highest_proxy": B}, open(out, "w"), indent=1)
    print("A", A); print("B", B)


if __name__ == "__main__":
    main(*sys.argv[1:3])
