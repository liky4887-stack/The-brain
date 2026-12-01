"""Runs runorder.json sequentially, one fresh process per run, hard kill at budget + 30 s.
Resumable: a run whose row JSON exists is skipped. Usage: run_all.py OUTDIR [--push-every N]"""
import json, subprocess, sys, time, os
from pathlib import Path
HERE = Path(__file__).resolve().parent
BUDGET = {"S": 30, "M": 120, "L": 300}

def main(outdir, push_every=5):
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    units = json.loads((HERE / "runorder.json").read_text())["units"]
    done_since_push = 0
    for i, u in enumerate(units):
        name = f"{u['class']}-{u['seed']}-{u['system']}-r{u['rep']}"
        if (out / f"{name}.json").exists():
            continue
        log = out / f"{name}.log"
        t0 = time.monotonic()
        killed = False
        with open(log, "w") as lf:
            pr = subprocess.Popen([sys.executable, str(HERE / "run_one.py"), u["class"], str(u["seed"]), u["system"], str(u["rep"]), str(out)],
                                  stdout=lf, stderr=subprocess.STDOUT)
            try:
                rc = pr.wait(timeout=BUDGET[u["class"]] + 30)
            except subprocess.TimeoutExpired:
                pr.kill(); pr.wait(); killed = True; rc = -9
        if not (out / f"{name}.json").exists():
            (out / f"{name}.json").write_text(json.dumps({
                "run": name, "system": u["system"], "cls": u["class"], "seed": u["seed"], "rep": u["rep"],
                "status": "killed" if killed else f"process exit {rc} with no row (see log)", "valid": False, "has_plan": False,
                "killed": killed, "wall_s": time.monotonic() - t0, "label": "SYNTHETIC"}, indent=1))
        print(i + 1, name, "killed" if killed else rc, f"{time.monotonic() - t0:.1f}s", flush=True)
        done_since_push += 1
        if done_since_push >= push_every:
            push(out); done_since_push = 0
    push(out)

def push(out):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS=os.path.expanduser("~/git-askpass.sh"))
    subprocess.run(["git", "add", str(out)], check=False)
    subprocess.run(["git", "commit", "-qm", "bench: raw results (SYNTHETIC)"], check=False)
    subprocess.run(["git", "push", "-q", "origin", "HEAD"], check=False, env=env)

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[3]) if len(sys.argv) > 3 else 5)
