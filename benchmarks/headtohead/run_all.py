"""Runs runorder.json sequentially, one fresh process per run, hard kill at budget + 30 s.
Usage: run_all.py OUTDIR   (harness SHA is read from env HARNESS_SHA, set by the caller)

Amendment 5 hardening (see PROTOCOL.md): resume-on-start from the pushed branch, push after every single
run, count a run only after its pushed row is verified (raw log, lots, instance digest, env digest),
heartbeat file, stall alarm. No pinned value, budget, order or solver setting is touched here."""
import json, subprocess, sys, time, os, threading
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUDGET = {"S": 30, "M": 120, "L": 300}
BRANCH = "feat/bench-results"
HEART = Path(os.environ.get("H2H_HEARTBEAT", "/tmp/h2h-heartbeat.json"))
ENV_KEYS = ("highspy", "ortools", "scipy", "numpy", "python")
STATE = {"verified": 0, "last_advance": time.time(), "current": None, "alert": False, "reruns": 0}


def git(*a, check=False, env=None):
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=check, env=env)


def gitenv():
    return dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS=os.path.expanduser("~/git-askpass.sh"))


def heartbeat_loop():
    while True:
        age = time.time() - STATE["last_advance"]
        STATE["alert"] = age > 900
        HEART.write_text(json.dumps(dict(STATE, now=time.time(), idle_s=age)))
        time.sleep(20)


def pins():
    inst = {(r["class"], r["seed"]): r["digest"] for r in json.loads((HERE / "instances.json").read_text())["instances"]}
    env = json.loads((HERE / "env.json").read_text())
    return inst, env


def verify_row(out, name, accepted_shas, inst, env_pin):
    """Return (ok, reason). Checks the row on disk (the same bytes that get pushed)."""
    rj, lg, lots = out / f"{name}.json", out / f"{name}.log", out / f"{name}.lots.json"
    if not rj.exists():
        return False, "no row json"
    if not lg.exists() or lg.stat().st_size == 0:
        return False, "no raw log"
    if not lots.exists():
        return False, "no lots file"
    try:
        r = json.loads(rj.read_text())
    except Exception as e:
        return False, f"row unreadable: {e}"
    if r.get("run") != name:
        return False, "row name mismatch"
    if r.get("instance_digest") != inst.get((r.get("cls"), r.get("seed"))):
        return False, "instance digest missing or differs from pin"
    env = r.get("env") or {}
    if any(env.get(k) != env_pin.get(k) for k in ENV_KEYS):
        return False, "env block missing or differs from pin"
    if r.get("harness_sha") not in accepted_shas:
        return False, "harness sha not accepted"
    return True, "ok"


def pushed_names(out):
    """Names whose json+log+lots exist on origin/BRANCH (after a fresh fetch)."""
    r = git("fetch", "-q", "origin", BRANCH, env=gitenv())
    if r.returncode:
        raise SystemExit(f"ABORT cannot fetch origin: {r.stderr[:200]}")
    rel = os.path.relpath(out, ROOT)
    files = set(git("ls-tree", "-r", "--name-only", f"origin/{BRANCH}", rel + "/").stdout.split())
    names = {Path(f).name[:-5] for f in files if f.endswith(".json") and not f.endswith(".lots.json")}
    return {n for n in names if f"{rel}/{n}.log" in files and f"{rel}/{n}.lots.json" in files}


def push_one(out, name):
    rel = os.path.relpath(out, ROOT)
    git("add", f"{rel}/{name}.json", f"{rel}/{name}.log", f"{rel}/{name}.lots.json")
    git("commit", "-qm", f"bench: {name} (SYNTHETIC) [skip ci]")
    for attempt in range(4):
        p = git("push", "-q", "origin", f"HEAD:refs/heads/{BRANCH}", env=gitenv())
        if p.returncode == 0:
            head = git("rev-parse", "HEAD").stdout.strip()
            ls = subprocess.run(["git", "-C", str(ROOT), "ls-remote", "origin", f"refs/heads/{BRANCH}"], capture_output=True, text=True, env=gitenv()).stdout.split()
            if ls and ls[0] == head:
                return True
        time.sleep(5 * (attempt + 1))
    return False


def run_unit(out, u, name):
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
    if "ABORT" in log.read_text(errors="replace")[:4000] and not (out / f"{name}.json").exists():
        raise SystemExit(f"ABORT reported by run_one for {name}; see {log}")
    if not (out / f"{name}.json").exists():  # killed or crashed before writing a row: record it, with digests from the pins
        inst, env_pin = pins()
        env_now = json.loads(subprocess.run([sys.executable, str(HERE / "env_pins.py")], capture_output=True, text=True).stdout)
        (out / f"{name}.json").write_text(json.dumps({
            "run": name, "system": u["system"], "cls": u["class"], "seed": u["seed"], "rep": u["rep"],
            "status": "killed" if killed else f"process exit {rc} with no row (see log)", "valid": False, "has_plan": False,
            "killed": killed, "wall_s": time.monotonic() - t0, "label": "SYNTHETIC", "fallback_row": True,
            "instance_digest": inst[(u["class"], u["seed"])], "env": env_now, "harness_sha": os.environ.get("HARNESS_SHA"),
            "budget_s": BUDGET[u["class"]]}, indent=1))
        (out / f"{name}.lots.json").write_text("[]")
    return killed, rc, time.monotonic() - t0


def main(outdir):
    out = Path(outdir).resolve(); out.mkdir(parents=True, exist_ok=True)
    sha = os.environ.get("HARNESS_SHA")
    if not sha:
        raise SystemExit("ABORT HARNESS_SHA not set")
    accepted = {sha, "85cb51c5376fe427b65bdfd6d7801e5bbbb22d08"} | set(filter(None, os.environ.get("H2H_ACCEPTED_SHAS", "").split(",")))
    inst, env_pin = pins()
    units = json.loads((HERE / "runorder.json").read_text())["units"]
    threading.Thread(target=heartbeat_loop, daemon=True).start()
    # resume-on-start: fast-forward local to the pushed branch, then trust only pushed + verified rows
    git("fetch", "-q", "origin", BRANCH, env=gitenv())
    if git("merge-base", "--is-ancestor", "HEAD", f"origin/{BRANCH}").returncode == 0:
        git("merge", "-q", "--ff-only", f"origin/{BRANCH}")
    pushed = pushed_names(out)
    done = set()
    for u in units:
        name = f"{u['class']}-{u['seed']}-{u['system']}-r{u['rep']}"
        if name in pushed:
            ok, why = verify_row(out, name, accepted, inst, env_pin)
            if ok:
                done.add(name)
            else:
                print("PUSHED BUT UNVERIFIED (will be redone):", name, why, flush=True)
    # anything local that is not pushed+verified is redone
    STATE["verified"] = len(done); STATE["last_advance"] = time.time()
    print(f"RESUME: {len(done)} verified pushed of {len(units)}", flush=True)
    for i, u in enumerate(units):
        name = f"{u['class']}-{u['seed']}-{u['system']}-r{u['rep']}"
        if name in done:
            continue
        for ext in (".json", ".log", ".lots.json"):  # unfinished/unpushed leftovers are redone
            p = out / f"{name}{ext}"
            if p.exists():
                p.unlink()
                if ext == ".json":
                    STATE["reruns"] += 1
        STATE["current"] = name
        killed, rc, wall = run_unit(out, u, name)
        ok, why = verify_row(out, name, accepted, inst, env_pin)
        if not ok:
            raise SystemExit(f"ABORT row for {name} failed verification: {why}")
        if not push_one(out, name):
            raise SystemExit(f"ABORT push failed for {name}; row is local only and NOT counted")
        done.add(name)
        STATE["verified"] = len(done); STATE["last_advance"] = time.time()
        print(f"{len(done)}/{len(units)} {name} {'killed' if killed else rc} {wall:.1f}s pushed+verified", flush=True)
    STATE["current"] = None
    print("ALL DONE", len(done), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
