"""Default field map: exchange (fake ERP/MES) column -> engine table column."""

FIELD_MAP = {
    "version": "brain-exchange/1",
    "label": "GENERIC / FAKE sample names. Not an Odoo/SAP/MES mapping; real field names are unverified.",
    "files": {
        "erp_materials.csv": {"table": "items", "columns": {
            "MATERIAL_NO": "name", "DESCRIPTION": "description",
            "STD_COST": "cost", "UOM": "unit"}},
        "erp_sales_orders.csv": {"table": "demands", "columns": {
            "SO_NO": "name", "MATERIAL_NO": "item", "DUE_DATE": "due",
            "ORDER_QTY": "quantity", "SITE": "location", "PRIO": "priority"}},
        "erp_stock.csv": {"table": "buffers", "columns": {
            "MATERIAL_NO": "item", "SITE": "location",
            "ON_HAND_QTY": "onhand", "SAFETY_QTY": "minimum"}},
        "mes_work_centers.csv": {"table": "resources", "columns": {
            "WORK_CENTER": "name", "SITE": "location",
            "EFFICIENCY": "efficiency", "CHANGEOVER_GROUP": "setupmatrix"}},
        "mes_changeovers.csv": {"table": "setuprules", "columns": {
            "CHANGEOVER_GROUP": "matrix", "FROM_CLASS": "fromsetup",
            "TO_CLASS": "tosetup", "MINUTES": "duration_min"}},
        "mes_routings.csv": {"table": "routings", "columns": {
            "MATERIAL_NO": "item", "WORK_CENTER": "resource",
            "MIN_PER_UNIT": "duration_per_min", "SETUP_CLASS": "setup",
            "SITE": "location"}},
    },
}
