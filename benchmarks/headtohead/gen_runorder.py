"""Pre-registered run order (fixed shuffle seed). Runs no solver."""
import json, random
from pathlib import Path
here = Path(__file__).parent
inst = json.loads((here / "instances.json").read_text())["instances"]
systems = ["A", "A-w1", "B1", "B1s", "B2"]
units = []
for r in inst:
    reps = 3 if r["class"] == "S" else 1
    for s in systems:
        for k in range(1, reps + 1):
            units.append({"class": r["class"], "seed": r["seed"], "system": s, "rep": k})
random.Random(20261201).shuffle(units)
(here / "runorder.json").write_text(json.dumps({"shuffle_seed": 20261201, "n_runs": len(units), "units": units}, indent=1))
print(len(units), "runs")
