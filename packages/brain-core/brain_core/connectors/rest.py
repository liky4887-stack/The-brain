"""Generic REST adapter with an injectable transport.

GET  {base}/tables/{table}  -> JSON list of row objects (ingest.TABLES names)
POST {base}/plan-lines      -> JSON {"lines": [...]}; 2xx = accepted

The default transport is stdlib urllib, http/https only, with a timeout.
No credential is stored here: a caller who has a token passes it as
`token` (sent as a Bearer header). No real service was contacted:
needs_account = True means "talks to a system that needs an account; not
tested live", only a local mock server is used in tests."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable

from ..ingest import TABLES, Finding, IngestReport
from .base import PlanLine, PushReceipt, PushRefused
from .json_tables import JsonTablesSource

Transport = Callable[[str, str, bytes | None, dict], tuple[int, bytes]]
TIMEOUT_S = 10.0


def urllib_transport(method: str, url: str, body: bytes | None,
                     headers: dict) -> tuple[int, bytes]:
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise ValueError("only http/https URLs are allowed")
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _headers(token: str | None) -> dict:
    h = {"Accept": "application/json", "Content-Type": "application/json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


class RestSource:
    needs_account = True   # a real endpoint would; tested against a mock only

    def __init__(self, base_url: str, token: str | None = None,
                 transport: Transport = urllib_transport):
        self.base = base_url.rstrip("/")
        self.token, self.transport = token, transport
        self.name = f"rest:{urllib.parse.urlparse(base_url).netloc}"

    def pull(self) -> IngestReport:
        tables: dict = {}
        findings: list[Finding] = []
        for table in TABLES:
            try:
                code, body = self.transport(
                    "GET", f"{self.base}/tables/{table}", None,
                    _headers(self.token))
            except (OSError, ValueError) as e:
                findings.append(Finding("error", "fetch_failed", table, 0,
                                        type(e).__name__))
                continue
            if code == 404:
                continue          # a missing optional table is just empty
            if not 200 <= code < 300:
                findings.append(Finding("error", "http_status", table, 0,
                                        f"status {code}"))
                continue
            try:
                tables[table] = json.loads(body)
            except ValueError:
                findings.append(Finding("error", "bad_json", table, 0,
                                        "response is not JSON"))
        rep = JsonTablesSource(tables=tables).pull()
        failed = {f.table for f in findings}
        # a table that failed to fetch is already reported; its empty
        # stand-in file must not add a second, misleading finding
        rep.findings = findings + [
            f for f in rep.findings
            if not (f.code == "header-only" and f.table in failed)]
        return rep.finalize()


class RestSink:
    needs_account = True

    def __init__(self, base_url: str, token: str | None = None,
                 transport: Transport = urllib_transport):
        self.base = base_url.rstrip("/")
        self.token, self.transport = token, transport
        self.name = f"rest:{urllib.parse.urlparse(base_url).netloc}"

    def push(self, lines: list[PlanLine]) -> PushReceipt:
        body = json.dumps({"lines": [ln.as_dict() for ln in lines]}).encode()
        try:
            code, resp = self.transport("POST", f"{self.base}/plan-lines",
                                        body, _headers(self.token))
        except (OSError, ValueError) as e:
            raise PushRefused(f"transport error: {type(e).__name__}") from e
        if not 200 <= code < 300:
            raise PushRefused(f"sink answered status {code}")
        return PushReceipt(self.name, len(lines), f"status {code}")
