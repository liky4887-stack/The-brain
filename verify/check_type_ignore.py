"""Every `# type: ignore` needs a written reason, except the recorded baseline.

A line passes if it carries `# reason: <text>` after the ignore, or if (file, stripped line) is in
verify/type_ignore_baseline.txt (the suppressions recorded on 11-30, a known debt; see docs/TYPING-TIGHTENING.md).
Anything else fails. Usage: python verify/check_type_ignore.py [--write-baseline]"""
import collections, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "verify" / "type_ignore_baseline.txt"
DIRS = ["packages", "benchmarks", "tests", "serving", "verify", "apps"]

def scan():
    found = []
    for d in DIRS:
        for p in sorted((ROOT / d).rglob("*.py")):
            for line in p.read_text().splitlines():
                if re.search(r"#\s*type:\s*ignore", line) and p.name != "check_type_ignore.py":
                    found.append((str(p.relative_to(ROOT)), line.strip()))
    return found

def main():
    found = scan()
    if "--write-baseline" in sys.argv:
        BASE.write_text("\n".join(f"{f}\t{l}" for f, l in found if not re.search(r"#\s*reason:\s*\S", l)) + "\n")
        print("baseline lines:", sum(1 for f, l in found if not re.search(r"#\s*reason:\s*\S", l))); return 0
    base = collections.Counter(tuple(x.split("\t", 1)) for x in BASE.read_text().splitlines() if x)
    bad = []
    for f, l in found:
        if re.search(r"#\s*reason:\s*\S", l):
            continue
        if base[(f, l)] > 0:
            base[(f, l)] -= 1
        else:
            bad.append((f, l))
    for f, l in bad:
        print(f"NEW type: ignore without a reason: {f}: {l}\n  add '  # reason: <why>' after it")
    print("type: ignore lines:", len(found), "| new without reason:", len(bad))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
