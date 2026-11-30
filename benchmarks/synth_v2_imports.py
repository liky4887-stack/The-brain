"""Static proof: which brain_core modules import explain/copilot/cockpit? (AST, no execution).
python benchmarks/synth_v2_imports.py  -> prints importers and the solve-path modules checked"""
import ast
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "packages" / "brain-core" / "brain_core"
targets = ("explain", "copilot")
solve_dirs = {"rolling", "solvers", "compiler", "jobshop", "lotsizing", "staffing", "ingest", "decompose", "guards", "validation"}
bad, importers = [], []
for p in sorted(root.rglob("*.py")):
    rel = p.relative_to(root)
    tree = ast.parse(p.read_text())
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.ImportFrom):
            names = [(n.module or "") + "." + a.name for a in n.names] + [n.module or ""]
            if n.level:
                names = [("." * n.level) + x for x in names]
        elif isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        for nm in names:
            parts = nm.lstrip(".").split(".")
            if any(t in parts for t in targets) and rel.parts[0] not in targets:
                importers.append((str(rel), nm))
                if rel.parts[0] in solve_dirs:
                    bad.append((str(rel), nm))
print("modules outside explain/ and copilot/ that import them:", sorted(set(importers)))
print("solve-path directories checked:", sorted(solve_dirs))
print("IMPORTS FROM SOLVE PATHS:", bad if bad else "none")
sys.exit(1 if bad else 0)
