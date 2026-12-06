import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2])); c = json.load(open(sys.argv[3]))
keys = ["n_lots", "lots_sha256", "bucket_status", "bucket_objective", "final_shortfall_units", "changeover_hours_in_plan", "engine_problems"]
d = lambda x, y: {k: {"A": x[k], "B": y[k]} for k in keys if x[k] != y[k]}
res = {"instance": a["instance"], "run3_vs_current": d(a, b), "current_vs_current_repeat": d(b, c), "run3_vs_current_identical": not d(a, b), "same_tree_repeat_identical": not d(b, c)}
json.dump(res, open(sys.argv[4], "w"), indent=1, default=str); print(json.dumps(res, default=str)[:1200])
