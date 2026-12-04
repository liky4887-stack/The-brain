"""Record instance digests for seeds 121-130 (class S) BEFORE any solve. Generation only."""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
out = {"label": "decisive fresh seeds, spec rev 3, SYNTHETIC", "class": "S",
       "digests": {str(s): gen_instances.digest(run_one.make_instance("S", s)) for s in range(121, 131)}}
Path(__file__).with_name("digests_121_130.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out))
