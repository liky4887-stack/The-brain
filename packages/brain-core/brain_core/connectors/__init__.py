"""G9 connector contract (docs/G9-PLAN.md): Source / Sink protocols and
local adapters. Nothing here talks to a real ERP/MES; adapters that would
need an account are labelled `needs_account = True` and are tested only
against local files or a local mock."""

from .base import (PlanLine, PushReceipt, PushRefused, Sink, Source,
                   plan_lines, push_plan)
from .csv_dir import CsvDirSink, CsvDirSource
from .frepple_csv import FrepplePlanCsvSource, duration_seconds
from .json_tables import JsonTablesSource
from .masterdata import (MasterDataError, MasterDataSink, MasterDataSource,
                         MasterDataStore)
from .odoo_api import OdooXmlrpcSink, OdooXmlrpcSource
from .odoo_csv import OdooCsvSource
from .rest import RestSink, RestSource

__all__ = ["PlanLine", "PushReceipt", "PushRefused", "Sink", "Source",
           "plan_lines", "push_plan", "CsvDirSink", "CsvDirSource",
           "JsonTablesSource", "RestSink", "RestSource",
           "FrepplePlanCsvSource", "duration_seconds", "MasterDataError", "MasterDataSink", "MasterDataSource",
           "MasterDataStore", "OdooCsvSource", "OdooXmlrpcSink", "OdooXmlrpcSource"]
