"""Odoo 17.0 layout -> canonical ingest tables (shared by the CSV and the
external-API adapters).

The field names below were READ from Odoo's public 17.0 source, not verified
against a running Odoo and not checked on any other version (links in
docs/G9-ODOO-CONNECTOR.md):

- sale.order:        commitment_date, date_order, name
- sale.order.line:   order_id, product_id, product_uom_qty, name
- stock.quant:       product_id, location_id, quantity, reserved_quantity
- product.product:   name, default_code, standard_price, uom_id
- stock.location:    complete_name, name, usage
- mrp.workcenter:    name, time_efficiency, default_capacity
- mrp.routing.workcenter: name, workcenter_id, time_cycle

No live Odoo was contacted: the layout is read from the public source and
the adapters are tested on synthetic rows in this layout only
(needs_account = True: a real export or API key requires an account).

Mapping choices (documented, not silent):
- demands   <- sale.order.line joined to sale.order: due is the order's
  commitment_date, falling back to date_order; the demand name is
  "<order> / <product>".
- buffers   <- stock.quant on-hand = quantity - reserved_quantity, internal
  locations only when stock.location rows are present (skipped rows are
  counted in one warning finding, never dropped silently).
- resources <- mrp.workcenter: maximum = default_capacity (Odoo default
  1.0), efficiency = time_efficiency / 100 (Odoo default 100).
- operations + operationloads <- mrp.routing.workcenter: duration_min =
  time_cycle (minutes in Odoo), one load per operation on its workcenter.
- items     <- product.product: canonical name is default_code (Internal
  Reference) when set, else the display name.
"""

from __future__ import annotations

from ..ingest import Finding

# model -> fields read, in the Odoo 17.0 layout (read from source, not run
# against a live Odoo; see module docstring)
MODEL_FIELDS: dict[str, list[str]] = {
    "stock.location": ["complete_name", "name", "usage"],
    "product.product": ["name", "default_code", "standard_price", "uom_id"],
    "mrp.workcenter": ["name", "time_efficiency", "default_capacity"],
    "mrp.routing.workcenter": ["name", "workcenter_id", "time_cycle"],
    "stock.quant": ["product_id", "location_id", "quantity",
                    "reserved_quantity"],
    "sale.order": ["name", "commitment_date", "date_order"],
    "sale.order.line": ["name", "order_id", "product_id", "product_uom_qty"],
}

# CSV file names: one import-compatible CSV per model (Odoo's own export
# with technical field names re-imports in exactly this shape).
MODEL_FILES: dict[str, str] = {
    model: model.replace(".", "_") + ".csv" for model in MODEL_FIELDS
}

# The API source reads only confirmed sale lines (Odoo states: a quotation
# is draft/sent, a confirmed order is sale; 17.0 has no done state). A CSV export carries
# whatever rows the caller exported; no state filtering is possible there.
SALE_LINE_DOMAIN = [("order_id.state", "in", ("sale",))]


def _num(raw: str, model: str, row: int, col: str,
         findings: list[Finding]) -> float | None:
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        findings.append(Finding("error", "bad-number", model, row,
                                f"column {col!r}: {raw!r} is not a number"))
        return None


def _fmt(value: float) -> str:
    return repr(float(value))


def rows_to_tables(rows: dict[str, list[dict[str, str]]]
                   ) -> tuple[dict[str, list[dict[str, str]]], list[Finding]]:
    """Odoo model rows (string values) -> canonical TABLES-shaped dict.

    Rows that cannot be mapped become error findings and are skipped;
    nothing is silently coerced. The returned dict feeds the SAME tolerant
    loader as every other adapter, so referential and row-level checks all
    run downstream of this mapping.
    """
    findings: list[Finding] = []
    tables: dict[str, list[dict[str, str]]] = {}

    internal: set[str] = set()
    locations: list[dict[str, str]] = []
    for i, r in enumerate(rows.get("stock.location", []), 1):
        name = r.get("complete_name") or r.get("name") or ""
        if not name:
            findings.append(Finding("error", "missing-field",
                                    "stock.location", i, "no name"))
            continue
        if (r.get("usage") or "") == "internal":
            internal.add(name)
        locations.append({"name": name, "description": r.get("name") or ""})
    tables["locations"] = locations

    items: list[dict[str, str]] = []
    for i, r in enumerate(rows.get("product.product", []), 1):
        name = r.get("default_code") or r.get("name") or ""
        if not name:
            findings.append(Finding("error", "missing-field",
                                    "product.product", i,
                                    "no default_code and no name"))
            continue
        item: dict[str, str] = {"name": name,
                                "description": r.get("name") or ""}
        cost = r.get("standard_price") or ""
        if cost:
            val = _num(cost, "product.product", i, "standard_price", findings)
            if val is not None:
                item["cost"] = _fmt(val)
        if r.get("uom_id"):
            item["unit"] = r["uom_id"]
        items.append(item)
    tables["items"] = items

    resources: list[dict[str, str]] = []
    for i, r in enumerate(rows.get("mrp.workcenter", []), 1):
        name = r.get("name") or ""
        if not name:
            findings.append(Finding("error", "missing-field",
                                    "mrp.workcenter", i, "no name"))
            continue
        res: dict[str, str] = {"name": name}
        cap = r.get("default_capacity") or ""
        if cap:
            val = _num(cap, "mrp.workcenter", i, "default_capacity", findings)
            if val is not None:
                res["maximum"] = _fmt(val)
        eff = r.get("time_efficiency") or ""
        if eff:
            val = _num(eff, "mrp.workcenter", i, "time_efficiency", findings)
            if val is not None:
                res["efficiency"] = _fmt(val / 100.0)
        resources.append(res)
    tables["resources"] = resources

    operations: list[dict[str, str]] = []
    loads: list[dict[str, str]] = []
    for i, r in enumerate(rows.get("mrp.routing.workcenter", []), 1):
        name = r.get("name") or ""
        if not name:
            findings.append(Finding("error", "missing-field",
                                    "mrp.routing.workcenter", i, "no name"))
            continue
        op: dict[str, str] = {"name": name}
        dur = r.get("time_cycle") or ""
        if dur:
            val = _num(dur, "mrp.routing.workcenter", i, "time_cycle",
                       findings)
            if val is not None:
                op["duration_min"] = _fmt(val)
        operations.append(op)
        wc = r.get("workcenter_id") or ""
        if wc:
            loads.append({"operation": name, "resource": wc})
        else:
            findings.append(Finding("error", "missing-field",
                                    "mrp.routing.workcenter", i,
                                    "no workcenter_id"))
    tables["operations"] = operations
    tables["operationloads"] = loads

    buffers: list[dict[str, str]] = []
    skipped_stock = 0
    for i, r in enumerate(rows.get("stock.quant", []), 1):
        prod = r.get("product_id") or ""
        loc = r.get("location_id") or ""
        if not prod or not loc:
            findings.append(Finding("error", "missing-field", "stock.quant",
                                    i, "no product_id or location_id"))
            continue
        if internal and loc not in internal:
            skipped_stock += 1     # out-of-scope stock, counted below
            continue
        qty = _num(r.get("quantity") or "", "stock.quant", i, "quantity",
                   findings)
        reserved = _num(r.get("reserved_quantity") or "0", "stock.quant", i,
                        "reserved_quantity", findings)
        if qty is None or reserved is None:
            continue
        buffers.append({"item": prod, "location": loc,
                        "onhand": _fmt(qty - reserved)})
    if skipped_stock:
        findings.append(Finding("warning", "non-internal-stock",
                                "stock.quant", 0,
                                f"{skipped_stock} quant row(s) on "
                                "non-internal locations skipped"))
    tables["buffers"] = buffers

    orders: dict[str, str] = {}
    for i, r in enumerate(rows.get("sale.order", []), 1):
        name = r.get("name") or ""
        if not name:
            findings.append(Finding("error", "missing-field", "sale.order",
                                    i, "no name"))
            continue
        due = r.get("commitment_date") or r.get("date_order") or ""
        if not due:
            findings.append(Finding("error", "missing-field", "sale.order",
                                    i, "no commitment_date or date_order"))
            continue
        orders[name] = due

    demands: list[dict[str, str]] = []
    for i, r in enumerate(rows.get("sale.order.line", []), 1):
        order = r.get("order_id") or ""
        product = r.get("product_id") or ""
        if not order or not product:
            findings.append(Finding("error", "missing-field",
                                    "sale.order.line", i,
                                    "no order_id or product_id"))
            continue
        if orders and order not in orders:
            findings.append(Finding("error", "unknown-order",
                                    "sale.order.line", i,
                                    f"order {order!r} not in sale.order"))
            continue
        qty = _num(r.get("product_uom_qty") or "", "sale.order.line", i,
                   "product_uom_qty", findings)
        if qty is None:
            continue
        dem: dict[str, str] = {"name": f"{order} / {product}",
                               "item": product,
                               "quantity": _fmt(qty)}
        if order in orders:
            dem["due"] = orders[order]
        demands.append(dem)
    tables["demands"] = demands

    return tables, findings
