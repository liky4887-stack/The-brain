"""Writes the pinned environment (versions) as JSON. Runs no solver."""
import json, platform, os
import importlib.metadata as md
names = ["highspy", "ortools", "scipy", "numpy"]
d = {n: md.version(n) for n in names}
d.update(python=platform.python_version(), os=f"{platform.system()} {platform.machine()}", cpu_count=os.cpu_count(),
         cpu_model=next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "unknown"),
         mem_total_mb=int(next(l.split()[1] for l in open("/proc/meminfo") if l.startswith("MemTotal"))) // 1024)
try:
    import scipy.optimize._highs  # noqa: F401
    d["scipy_bundled_highs"] = "see HIGHS_VERSION in product path: 1.8.0 (measured earlier, owner notes)"
except Exception:
    pass
print(json.dumps(d, indent=1))
