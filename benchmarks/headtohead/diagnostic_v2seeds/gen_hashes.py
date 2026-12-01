"""Spec B step 1: generate NEW class-S instances (seeds 111..120, same generator parameters as pinned class S) and record their digests BEFORE any run."""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
out = {"label": "unpinned new seeds, DIAGNOSTIC", "class": "S", "digests": {str(s): gen_instances.digest(run_one.make_instance("S", s)) for s in range(111, 121)}}
(Path(__file__).with_name("new_seed_digests.json")).write_text(json.dumps(out, indent=1))
print(json.dumps(out)[:400])
