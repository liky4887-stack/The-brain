import json, glob, os, sys
R = sys.argv[1]; out = []
for chg in ("0.15", "0.3"):
  for inst in ("MODEL001","MODEL002","MODEL003","MODEL004"):
    rr = {a: json.load(open(f"{R}/{inst}_chg{chg}/run_{inst}_chg{chg}_{a}.json")) for a in ("v2","v3")}
    out.append(f"\n## {inst} chg={chg}")
    for a, r in rr.items():
        c = [x for x in r["solve_mip_calls"] if x["limit_s"] == 60.0]
        st = lambda x: "OPT" if "Optimal" in x["status"] else ("LIMIT" if "limit" in x["status"].lower() else x["status"][:25])
        out.append(f"{a}: total_wall {r['total_wall_s']}s err={r['error']} bucket calls={len(c)} OPT={sum(st(x)=='OPT' for x in c)} "
                   f"maxgap={max((x['gap_primary'] or 0) for x in c):.4g} sum_bucket_wall={sum(x['wall_s'] for x in c):.1f}s nodes={sum(x['node_count'] or 0 for x in c)}")
        out.append("   per-window: " + "; ".join(f"{x['call']}:{st(x)} obj={x['objective']:.6g} db={x['dual_bound']:.6g} gap={x['gap_primary']:.3g} n={x['node_count']} t={x['wall_s']}" for x in c))
        rc = r["raw_check"]; k = r["brain_kpis"]; d = rc["dataset_cost_recomputed"]
        out.append(f"   quality: backlog_end={rc['backlog_units_end']:.4g} raw_problems={len(rc['problems'])} brain_problems={len(r['brain_validator_problems'])} "
                   f"setup_cost={d['setup']:.6g} hold={d['holding']:.6g} backorder={d['backorder']:.6g} total={sum(d.values()):.8g} "
                   f"brain backlog_unit_days={k.get('backlog_unit_days'):.6g} early_unit_days={k.get('early_unit_days'):.6g} setups={k.get('setups')} seq={[w['seq_status'] for w in r['window_status']]}")
open(f"{R}/summary.txt","w").write("\n".join(out)); print("\n".join(out))
