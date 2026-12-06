import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2]))
keys = ["n_assignments", "assignments_sha256", "window_status_raw", "window_objective", "backlog_units_end", "validator_problems", "raw_problems", "kpis"]
diff = {k: {"run3": a[k], "current": b[k]} for k in keys if a[k] != b[k]}
res = {"instance": a["instance"], "chg": a["chg"], "identical_on_all_compared_fields": not diff, "differences": diff,
       "run3_wall_s": a["wall_s"], "current_wall_s": b["wall_s"]}
json.dump(res, open(sys.argv[3], "w"), indent=1, default=str); print(json.dumps(res, default=str)[:1500])
