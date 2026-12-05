"""Odoo external-API adapter (XML-RPC, Odoo's documented protocol).

Protocol (Odoo 17.0 external API documentation, see
docs/G9-ODOO-CONNECTOR.md): authenticate on {url}/xmlrpc/2/common, then
call models on {url}/xmlrpc/2/object with execute_kw(db, uid, key, model,
method, args, kwargs). Sale lines are read with the confirmed-order domain
from odoo_map.SALE_LINE_DOMAIN. stdlib xmlrpc.client only; no new
dependency. The API key is passed by the caller and never stored here.

The write-back sink creates DRAFT manufacturing orders (mrp.production)
with product, quantity and planned start date only; workcenter sequencing
is NOT written (mrp.production carries no direct workcenter field in the
grounded 17.0 model). Products are resolved by default_code or name; an
unresolved product refuses the whole push (PushRefused, nothing half-sent
is guaranteed only for the first failure: created ids before the failure
are listed in the exception message).

needs_account = True on both classes: tested only against a local stdlib
mock XML-RPC server on 127.0.0.1; no live Odoo was contacted."""

from __future__ import annotations

import tempfile
import xmlrpc.client
from pathlib import Path
from typing import Any, Callable

from ..ingest import Finding, IngestReport, load_csvs
from .base import PlanLine, PushReceipt, PushRefused
from .json_tables import tables_to_csv_dir
from .odoo_map import MODEL_FIELDS, SALE_LINE_DOMAIN, rows_to_tables

ProxyFactory = Callable[[str], Any]  # Any: ServerProxy methods are dynamic


def _cell(value: object) -> str:
    """One XML-RPC cell -> string: many2one [id, display_name] -> name,
    False -> empty, numbers -> str."""
    if value is False or value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return str(value[1]) if len(value) > 1 else ""
    if isinstance(value, float):
        return repr(value)
    return str(value)


class OdooXmlrpcSource:
    """Pull canonical records from Odoo's external API (17.0 layout)."""

    needs_account = True

    def __init__(self, url: str, db: str, username: str, api_key: str,
                 proxy_factory: ProxyFactory | None = None):
        self.url = url.rstrip("/")
        self.db, self.username, self.api_key = db, username, api_key
        self._factory: ProxyFactory = (proxy_factory
                                       or xmlrpc.client.ServerProxy)
        self.name = f"odoo-api:{self.url.split('//')[-1]}"

    def _authenticate(self, findings: list[Finding]) -> int | None:
        try:
            common = self._factory(f"{self.url}/xmlrpc/2/common")
            uid = common.authenticate(self.db, self.username, self.api_key, {})
        except (OSError, xmlrpc.client.Error) as e:
            findings.append(Finding("error", "unreachable", "all", 0,
                                    type(e).__name__))
            return None
        if not uid:
            findings.append(Finding("error", "auth-failed", "all", 0,
                                    "authenticate returned no uid"))
            return None
        return int(uid)

    def pull(self) -> IngestReport:
        findings: list[Finding] = []
        uid = self._authenticate(findings)
        if uid is None:
            return IngestReport(factory=None, findings=findings).finalize()
        models = self._factory(f"{self.url}/xmlrpc/2/object")
        rows: dict[str, list[dict[str, str]]] = {}
        for model, fields in MODEL_FIELDS.items():
            domain = SALE_LINE_DOMAIN if model == "sale.order.line" else []
            try:
                records = models.execute_kw(
                    self.db, uid, self.api_key, model, "search_read",
                    [domain], {"fields": fields})
            except (OSError, xmlrpc.client.Error) as e:
                findings.append(Finding("error", "fetch-failed", model, 0,
                                        type(e).__name__))
                continue
            rows[model] = [{k: _cell(v) for k, v in rec.items()}
                           for rec in records]
        tables, map_findings = rows_to_tables(rows)
        with tempfile.TemporaryDirectory() as d:
            tables_to_csv_dir(tables, Path(d), findings)
            rep = load_csvs(d)
        rep.findings = findings + map_findings + rep.findings
        return rep.finalize()


class OdooXmlrpcSink:
    """Push a validated plan to Odoo as draft manufacturing orders."""

    needs_account = True

    def __init__(self, url: str, db: str, username: str, api_key: str,
                 proxy_factory: ProxyFactory | None = None):
        self.url = url.rstrip("/")
        self.db, self.username, self.api_key = db, username, api_key
        self._factory: ProxyFactory = (proxy_factory
                                       or xmlrpc.client.ServerProxy)
        self.name = f"odoo-api:{self.url.split('//')[-1]}"

    def push(self, lines: list[PlanLine]) -> PushReceipt:
        common = self._factory(f"{self.url}/xmlrpc/2/common")
        try:
            uid = common.authenticate(self.db, self.username, self.api_key, {})
        except (OSError, xmlrpc.client.Error) as e:
            raise PushRefused(f"transport error: {type(e).__name__}") from e
        if not uid:
            raise PushRefused("authenticate returned no uid")
        models = self._factory(f"{self.url}/xmlrpc/2/object")
        created: list[int] = []
        for ln in lines:
            try:
                ids = models.execute_kw(
                    self.db, uid, self.api_key, "product.product", "search",
                    [[("|", ("default_code", "=", ln.item),
                      ("name", "=", ln.item))]], {"limit": 1})
                if not ids:
                    raise PushRefused(
                        f"no product.product matches {ln.item!r} "
                        f"({len(created)} order(s) already created: {created})")
                mo_id = models.execute_kw(
                    self.db, uid, self.api_key, "mrp.production", "create",
                    [{"product_id": ids[0], "product_qty": ln.quantity,
                      "date_planned_start": f"{ln.start_date} 00:00:00"}])
            except xmlrpc.client.Error as e:
                raise PushRefused(
                    f"Odoo fault after {len(created)} created "
                    f"({created}): {type(e).__name__}") from e
            except OSError as e:
                raise PushRefused(f"transport error: {type(e).__name__}") from e
            created.append(int(mo_id))
        return PushReceipt(self.name, len(lines),
                           f"draft mrp.production ids {created}")
