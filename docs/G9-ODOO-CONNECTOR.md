# G9 Odoo-layout connector (piece 1b)

Branch: feat/g9-odoo-connector. New files only (`connectors/odoo_map.py`, `odoo_csv.py`, `odoo_api.py`, `tests/test_odoo_connector.py`) plus exports in `connectors/__init__.py`. No solver, weight, default or tolerance change; nothing in rolling/ imports these modules.

## What it does
- `OdooCsvSource(dir)`: reads one CSV per Odoo 17.0 model (`sale_order.csv`, `sale_order_line.csv`, `stock_quant.csv`, `product_product.csv`, `stock_location.csv`, `mrp_workcenter.csv`, `mrp_routing_workcenter.csv`), technical field names as headers. `product_id/id` style headers read as `product_id`.
- `OdooXmlrpcSource(url, db, user, api_key)`: Odoo's documented XML-RPC (`/xmlrpc/2/common` authenticate, `/xmlrpc/2/object` execute_kw search_read). Sale lines read only for confirmed orders (state sale/done).
- `OdooXmlrpcSink`: pushes a validated plan (through `push_plan`) as DRAFT `mrp.production` records: product, quantity, planned start. No workcenter sequencing is written.
- Both sources map to the existing canonical tables and go through the same tolerant loader, so bad rows become findings, never silent coercion.

## Field sources (Odoo public 17.0 source, read 2026-12-05)
sale.order (commitment_date, date_order), sale.order.line (product_uom_qty), stock.quant (quantity, reserved_quantity), product.product (default_code, standard_price), stock.location (complete_name, usage), mrp.workcenter (time_efficiency, default_capacity), mrp.routing.workcenter (workcenter_id, time_cycle). Base: https://github.com/odoo/odoo/tree/17.0/addons

## Mapping choices
due = commitment_date else date_order; on-hand = quantity - reserved_quantity on internal locations (others counted in one warning); efficiency = time_efficiency / 100; item name = default_code else name.

## What is NOT claimed
- No live Odoo was contacted; tested on synthetic rows and a local stdlib XML-RPC mock on 127.0.0.1. `needs_account = True`: not tested live.
- Other Odoo versions, custom fields, multi-company, units of measure conversion, and many2one rows with duplicate display names are not handled (display name is used as identifier).
- Odoo's external API is only on some plans (see Odoo docs); the account question is the owner's.
