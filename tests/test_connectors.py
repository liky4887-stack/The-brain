"""G9 piece 1: connector contract and local adapters (docs/G9-PLAN.md).

Nothing external is contacted: REST adapters run against a local stdlib
mock server on 127.0.0.1. needs_account adapters are NOT tested live."""

import csv
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))


from brain_core.connectors import (CsvDirSink, CsvDirSource, JsonTablesSource,
                                   PushRefused, RestSink, RestSource,
                                   plan_lines, push_plan)
from brain_core.connectors.rest import urllib_transport
from brain_core.ingest import TABLES, dump_csvs
from brain_core.rolling import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory


def _canon(factory):
    d = factory.model_dump()
    for key in ("locations", "items", "setup_matrices", "resources", "operations", "demands"):
        d[key] = sorted(d[key], key=lambda r: r["name"])
    d["buffers"] = sorted(d["buffers"], key=lambda r: (r["item"], r["location"]))
    return d


@pytest.fixture(scope="module")
def plant():
    return generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=3,
                                          active_fraction=0.9, utilization=0.5,
                                          n_raw_materials=4,
                                          families=("DAIRY", "BAKERY")))


def _tables_from_csv_dir(d):
    out = {}
    for table, (fname, _, _) in TABLES.items():
        with open(Path(d) / fname, newline="") as fh:
            out[table] = list(csv.DictReader(fh))
    return out


def test_csv_dir_source_roundtrip(plant, tmp_path):
    dump_csvs(plant.factory, tmp_path)
    rep = CsvDirSource(tmp_path).pull()
    assert rep.findings == [] and rep.score == 100.0
    assert _canon(rep.factory) == _canon(plant.factory)
    assert CsvDirSource.needs_account is False


def test_json_tables_roundtrip_and_bad_rows(plant, tmp_path):
    dump_csvs(plant.factory, tmp_path)
    tables = _tables_from_csv_dir(tmp_path)
    rep = JsonTablesSource(tables=tables).pull()
    assert rep.findings == [] and _canon(rep.factory) == _canon(plant.factory)
    p = tmp_path / "t.json"
    p.write_text(json.dumps(tables))
    assert _canon(JsonTablesSource(path=p).pull().factory) == _canon(plant.factory)
    # a non-numeric quantity and a non-object row become findings, not silent coercion
    bad = json.loads(json.dumps(tables))
    bad["demands"][0]["quantity"] = "many"
    bad["demands"].append("not a row")
    rep = JsonTablesSource(tables=bad).pull()
    assert rep.score < 100.0 and rep.findings
    assert any(f.code == "bad_row" for f in rep.findings)
    # unreadable and non-object inputs are fatal findings, never an exception
    assert JsonTablesSource(path=tmp_path / "missing.json").pull().factory is None
    p.write_text("[1, 2]")
    assert JsonTablesSource(path=p).pull().factory is None
    with pytest.raises(ValueError):
        JsonTablesSource()


class _Mock:
    def __init__(self, tables, status_by_table=None, post_status=200):
        self.tables, self.status_by_table = tables, status_by_table or {}
        self.post_status, self.posts, self.auth = post_status, [], []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, payload):
                body = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                outer.auth.append(self.headers.get("Authorization"))
                table = self.path.rsplit("/", 1)[1]
                code = outer.status_by_table.get(table, 200)
                if code != 200:
                    self._send(code, {})
                elif table in outer.tables:
                    self._send(200, outer.tables[table])
                else:
                    self._send(404, {})

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                outer.posts.append(json.loads(self.rfile.read(n)))
                self._send(outer.post_status, {})

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def test_rest_source_against_local_mock(plant, tmp_path):
    dump_csvs(plant.factory, tmp_path)
    m = _Mock(_tables_from_csv_dir(tmp_path))
    try:
        rep = RestSource(m.url, token="local-test-token").pull()
        assert rep.findings == [] and _canon(rep.factory) == _canon(plant.factory)
        assert set(m.auth) == {"Bearer local-test-token"}
        assert set(m.auth) != {None}
        RestSource(m.url).pull()
        assert None in m.auth                       # no token configured, none sent
        assert RestSource.needs_account is True
    finally:
        m.close()
    # one table answering 500 -> a finding, never a silent empty table
    m = _Mock(_tables_from_csv_dir(tmp_path), status_by_table={"demands": 500})
    try:
        rep = RestSource(m.url).pull()
        assert any(f.code == "http_status" and f.table == "demands" for f in rep.findings)
        assert rep.score < 100.0
    finally:
        m.close()
    # connection refused -> findings per table, no exception
    rep = RestSource("http://127.0.0.1:9").pull()
    assert rep.findings and all(f.code == "fetch_failed" for f in rep.findings if f.code != "bad_row")


def test_urllib_transport_rejects_non_http():
    with pytest.raises(ValueError):
        urllib_transport("GET", "file:///etc/hostname", None, {})


@pytest.fixture(scope="module")
def solved(plant):
    h0 = plant.params.horizon_start
    plan = solve_window(plant.factory, h0, 3, plant.day_capacity_minutes,
                        bucket_time_s=10, seq_time_s=5)
    return plan, (plant.day_capacity_minutes)


def test_push_plan_validates_then_sends(plant, solved, tmp_path):
    plan, cap = solved
    if plan.problems:
        pytest.skip("synthetic plan not clean on this machine; covered by the refusal test")
    lines = plan_lines(plan)
    assert len(lines) == len(plan.assignments)
    assert sum(ln.quantity for ln in lines) == pytest.approx(sum(a.qty for a in plan.assignments))
    m = _Mock({})
    try:
        rec = push_plan(plant.factory, plan, cap, RestSink(m.url, token="t"))
        assert rec.lines_sent == len(lines) and len(m.posts) == 1
        assert len(m.posts[0]["lines"]) == len(lines)
    finally:
        m.close()
    rec = push_plan(plant.factory, plan, cap, CsvDirSink(tmp_path / "out" / "plan.csv"))
    rows = list(csv.DictReader(open(tmp_path / "out" / "plan.csv")))
    assert len(rows) == rec.lines_sent == len(lines)


def test_push_refuses_problem_plans_and_sink_errors(plant, solved):
    plan, cap = solved
    m = _Mock({}, post_status=500)
    try:
        if not plan.problems:
            with pytest.raises(PushRefused):
                push_plan(plant.factory, plan, cap, RestSink(m.url))     # sink 500
        bad = type(plan)(plan.horizon_start, plan.days, plan.assignments, plan.bucket,
                         plan.seq_status, plan.kpis, ["synthetic problem for the test"])
        before = len(m.posts)
        with pytest.raises(PushRefused):
            push_plan(plant.factory, bad, cap, RestSink(m.url))
        assert len(m.posts) == before                                # nothing sent
        # transport failure is a refusal, not a crash
        with pytest.raises(PushRefused):
            RestSink("http://127.0.0.1:9").push([])
    finally:
        m.close()
