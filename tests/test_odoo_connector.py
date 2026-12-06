"""G9 Odoo-layout adapters (docs/G9-ODOO-CONNECTOR.md).

Synthetic rows in the Odoo 17.0 layout (read from source) only. The XML-RPC adapter
runs against a local stdlib mock server on 127.0.0.1. No live Odoo is
contacted; both adapters are needs_account = True (not tested live)."""

import csv
import sys
import threading
from pathlib import Path
from xmlrpc.server import SimpleXMLRPCRequestHandler, SimpleXMLRPCServer

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.connectors import (OdooCsvSource, OdooXmlrpcSink,
                                   OdooXmlrpcSource, PushRefused)
from brain_core.connectors.odoo_map import MODEL_FILES

# A tiny plant in the Odoo 17.0 layout: 2 internal locations, 2 products,
# 1 workcenter, 1 operation, stock on hand, 1 confirmed order with 2 lines.
ODOO_ROWS = {
    "stock.location": [
        {"complete_name": "WH/Stock", "name": "Stock", "usage": "internal"},
        {"complete_name": "Customers", "name": "Customers",
         "usage": "customer"},
    ],
    "product.product": [
        {"name": "Greek Yogurt 1kg", "default_code": "YG-1KG",
         "standard_price": "12.5", "uom_id": "kg"},
        {"name": "White Bread", "default_code": "BR-WHT",
         "standard_price": "3.0", "uom_id": "Units"},
    ],
    "mrp.workcenter": [
        {"name": "Line A", "time_efficiency": "90", "default_capacity": "2"},
    ],
    "mrp.routing.workcenter": [
        {"name": "Fill yogurt", "workcenter_id": "Line A",
         "time_cycle": "30"},
    ],
    "stock.quant": [
        {"product_id": "YG-1KG", "location_id": "WH/Stock",
         "quantity": "50", "reserved_quantity": "5"},
        {"product_id": "BR-WHT", "location_id": "Customers",
         "quantity": "7", "reserved_quantity": "0"},
    ],
    "sale.order": [
        {"name": "SO-1001", "commitment_date": "2026-01-10 08:00:00",
         "date_order": "2026-01-05 09:00:00"},
    ],
    "sale.order.line": [
        {"name": "yogurt line", "order_id": "SO-1001", "product_id": "YG-1KG",
         "product_uom_qty": "20"},
        {"name": "bread line", "order_id": "SO-1001", "product_id": "BR-WHT",
         "product_uom_qty": "100"},
    ],
}


def _write_csv_dir(directory: Path, rows: dict) -> None:
    for model, fname in MODEL_FILES.items():
        recs = rows.get(model)
        if recs is None:
            continue
        with open(directory / fname, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(recs[0].keys()))
            w.writeheader()
            w.writerows(recs)


def test_odoo_csv_roundtrip(tmp_path):
    _write_csv_dir(tmp_path, ODOO_ROWS)
    rep = OdooCsvSource(tmp_path).pull()
    assert rep.factory is not None
    # only the customer-location quant is out of scope: exactly one warning
    assert [f.severity for f in rep.findings] == ["warning"]
    assert rep.findings[0].code == "non-internal-stock"
    f = rep.factory
    assert {i.name for i in f.items} == {"YG-1KG", "BR-WHT"}
    assert {r.name for r in f.resources} == {"Line A"}
    res = f.resources[0]
    assert res.maximum == 2.0 and abs(res.efficiency - 0.9) < 1e-9
    assert {o.name for o in f.operations} == {"Fill yogurt"}
    assert f.operations[0].loads[0].resource == "Line A"
    assert abs(f.operations[0].duration.total_seconds() - 30 * 60) < 1e-6
    # on-hand = quantity - reserved = 50 - 5 = 45 on the internal location
    assert len(f.buffers) == 1
    assert f.buffers[0].item == "YG-1KG" and f.buffers[0].onhand == 45.0
    assert {d.name for d in f.demands} == {"SO-1001 / YG-1KG",
                                           "SO-1001 / BR-WHT"}
    dem = next(d for d in f.demands if d.item == "YG-1KG")
    assert dem.quantity == 20.0
    assert dem.due.strftime("%Y-%m-%d %H:%M:%S") == "2026-01-10 08:00:00"
    assert OdooCsvSource.needs_account is True


def test_odoo_csv_bad_rows_and_missing_files(tmp_path):
    _write_csv_dir(tmp_path, ODOO_ROWS)
    # a non-numeric quantity and a line naming an unknown order are findings
    with open(tmp_path / MODEL_FILES["sale.order.line"], "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ODOO_ROWS["sale.order.line"][0]))
        w.writerow({"name": "bad", "order_id": "SO-9999", "product_id": "YG-1KG",
                    "product_uom_qty": "5"})
        w.writerow({"name": "bad2", "order_id": "SO-1001", "product_id": "YG-1KG",
                    "product_uom_qty": "lots"})
    rep = OdooCsvSource(tmp_path).pull()
    codes = {f.code for f in rep.findings}
    assert "bad-number" in codes and "unknown-order" in codes
    # a directory with no Odoo files is a fatal finding, never an exception
    empty = tmp_path / "empty"
    empty.mkdir()
    assert OdooCsvSource(empty).pull().factory is None


def _mock_server(tables_rows, uid=42, mo_start=5000):
    products = {r.get("default_code") or r.get("name"): 100 + i
                for i, r in enumerate(tables_rows["product.product"])}
    state = {"next_mo": mo_start, "created": []}

    def authenticate(db, user, key, ctx):
        return uid

    def execute_kw(db, uid_, key, model, method, args, kwargs=None):
        if method == "search_read":
            out = []
            for r in tables_rows.get(model, []):
                row = dict(r)
                row["id"] = len(out) + 1
                out.append(row)
            return out
        if method == "search" and model == "product.product":
            def _wanted(domain):
                found = set()
                for el in domain:
                    if isinstance(el, (list, tuple)):
                        if len(el) == 3 and el[1] == "=":
                            found.add(el[2])
                        else:
                            found |= _wanted(el)
                return found
            wanted = _wanted(args[0]) if args else set()
            return [products[n] for n in wanted if n in products][:1]
        if method == "create" and model == "mrp.production":
            state["created"].append(args[0])
            state["next_mo"] += 1
            return state["next_mo"] - 1
        raise ValueError(f"unexpected call {model}.{method}")

    class _Handler(SimpleXMLRPCRequestHandler):
        rpc_paths = ("/", "/RPC2", "/xmlrpc/2/common", "/xmlrpc/2/object")

    server = SimpleXMLRPCServer(("127.0.0.1", 0), requestHandler=_Handler,
                                logRequests=False)
    server.register_function(authenticate, "authenticate")
    server.register_function(execute_kw, "execute_kw")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, state


def test_odoo_xmlrpc_source_matches_csv(tmp_path):
    server, _ = _mock_server(ODOO_ROWS)
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        rep_api = OdooXmlrpcSource(url, "db", "u", "k").pull()
        _write_csv_dir(tmp_path, ODOO_ROWS)
        rep_csv = OdooCsvSource(tmp_path).pull()
        assert rep_api.factory is not None
        assert rep_api.factory.model_dump() == rep_csv.factory.model_dump()
        assert {f.code for f in rep_api.findings} == {
            f.code for f in rep_csv.findings}
        assert OdooXmlrpcSource.needs_account is True
    finally:
        server.shutdown()


def test_odoo_xmlrpc_auth_failure_and_unreachable():
    server, _ = _mock_server(ODOO_ROWS, uid=0)
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        rep = OdooXmlrpcSource(url, "db", "u", "bad-key").pull()
        assert rep.factory is None
        assert any(f.code == "auth-failed" for f in rep.findings)
    finally:
        server.shutdown()
    rep = OdooXmlrpcSource("http://127.0.0.1:9", "db", "u", "k").pull()
    assert rep.factory is None
    assert any(f.code == "unreachable" for f in rep.findings)


def test_odoo_xmlrpc_sink_creates_draft_mos():
    from brain_core.connectors import PlanLine
    server, state = _mock_server(ODOO_ROWS)
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}"
        sink = OdooXmlrpcSink(url, "db", "u", "k")
        lines = [PlanLine("YG-1KG", "Line A", "2026-01-09", 20.0, 0),
                 PlanLine("BR-WHT", "Line A", "2026-01-09", 100.0, 1)]
        receipt = sink.push(lines)
        assert receipt.lines_sent == 2
        assert state["created"][0]["product_qty"] == 20.0
        assert state["created"][0]["date_start"] == "2026-01-09 00:00:00"
        # an unknown product refuses the push; the already-created id is named
        with pytest.raises(PushRefused) as e:
            sink.push([PlanLine("YG-1KG", "Line A", "2026-01-09", 1.0, 0),
                       PlanLine("NOPE", "Line A", "2026-01-09", 1.0, 1)])
        assert "no product.product matches" in str(e.value)
        assert OdooXmlrpcSink.needs_account is True
    finally:
        server.shutdown()
