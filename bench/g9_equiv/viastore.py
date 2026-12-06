"""Round trip a Factory through the own master-data layer (dump_csvs -> MasterDataStore -> pull)."""
import hashlib
import json
import tempfile
from pathlib import Path

from brain_core.connectors import MasterDataStore
from brain_core.ingest import dump_csvs, load_csvs

LAST = {}


def canon(fac):
    d = fac.model_dump()
    for k in ("locations", "items", "setup_matrices", "resources", "operations", "demands"):
        d[k] = sorted(d[k], key=lambda r: r["name"])
    d["buffers"] = sorted(d["buffers"], key=lambda r: (r["item"], r["location"]))
    return d


def fh(fac):
    return hashlib.sha256(json.dumps(canon(fac), sort_keys=True, default=str).encode()).hexdigest()


def fnd(r):
    return sorted((f.severity, f.code, f.table, f.row, f.detail) for f in r.findings)


def roundtrip(fac):
    with tempfile.TemporaryDirectory() as d:
        csvd = Path(d) / "csv"
        dump_csvs(fac, csvd)
        direct = load_csvs(csvd)
        store = MasterDataStore(Path(d) / "md.sqlite")
        store.import_csv_dir(csvd)
        rep = store.source().pull()
        LAST["snapshot_hash"] = store.snapshot_hash()
        store.close()
    f2 = rep.factory
    LAST["C1_factory_equal"] = f2 is not None and canon(f2) == canon(fac)
    LAST["C2_findings_equal"] = fnd(rep) == fnd(direct)
    LAST["factory_hash_direct"] = fh(fac)
    LAST["factory_hash_via_store"] = fh(f2) if f2 else None
    if f2 is None:
        raise SystemExit("store pull returned no factory")
    return f2
