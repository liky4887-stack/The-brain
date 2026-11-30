"""SYNTHETIC company (invented) generator: determinism and clean ingest. No explain code involved."""
import benchmarks.synth_v2_gen as G


def test_generator_is_deterministic(tmp_path):
    a = G.write_company(tmp_path / "a", 11, 0.8)
    b = G.write_company(tmp_path / "b", 11, 0.8)
    c = G.write_company(tmp_path / "c", 12, 0.8)
    assert a == b and a != c


def test_ingest_is_clean(tmp_path):
    from brain_core.ingest.csv_io import load_csvs
    G.write_company(tmp_path, 11, 0.8)
    rep = load_csvs(tmp_path)
    assert rep.factory is not None and not rep.findings and rep.rows_read == rep.rows_kept
