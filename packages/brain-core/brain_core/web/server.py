"""Local HTTP server: JSON API + static front end (apps/web).

Binds 127.0.0.1 by default. No authentication; data and plans are not persisted
(the audit log is, only if BRAIN_AUDIT_LOG is set): a local,
single-user tool (GitHub Pages/Actions terms prohibit customer-facing
hosting, docs/DECISIONS.md). Stdlib only."""

from __future__ import annotations

import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import services as svc
from .models import ValidationError, parse_plan, parse_replan

MAX_BODY = 8_000_000
STATIC_ROOT = Path(os.environ.get(
    "BRAIN_WEB_STATIC", Path(__file__).resolve().parents[4] / "apps" / "web"))


def _json_body(handler: BaseHTTPRequestHandler) -> dict:
    n = int(handler.headers.get("Content-Length") or 0)
    if n > MAX_BODY:
        raise ValidationError({"body": "request too large"})
    raw = handler.rfile.read(n) if n else b""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        raise ValidationError({"body": "not valid JSON"}) from None
    if not isinstance(data, dict):
        raise ValidationError({"body": "JSON object expected"})
    return data


def make_server(host: str = "127.0.0.1", port: int = 8080,
                static_root: Path | None = None) -> ThreadingHTTPServer:
    session = svc.Session()
    root = Path(static_root or STATIC_ROOT).resolve()

    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, body: object,
                  ctype: str = "application/json") -> None:
            data: bytes
            if isinstance(body, (dict, list)):
                data = json.dumps(body, default=str).encode()
            elif isinstance(body, str):
                data = body.encode()
            elif isinstance(body, bytes):
                data = body
            else:
                raise TypeError("unsupported body type")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _err(self, code: int, kind: str, message: str,
                 fields: dict | None = None) -> None:
            self._send(code, {"error": {"kind": kind, "message": message,
                                        "fields": fields or {}}})

        def _api(self, method: str, path: str) -> None:
            try:
                if method == "GET":
                    if path == "/api/health":
                        return self._send(200, {"status": "ok"})
                    if path == "/api/capabilities":
                        return self._send(200, {"capabilities": svc.capabilities()})
                    if path == "/api/session":
                        return self._send(200, svc.session_info(session))
                    if path == "/api/factory":
                        return self._send(200, svc.factory_summary(session))
                    if path == "/api/plan":
                        return self._send(200, svc.plan_payload(session))
                    if path == "/api/forecast":
                        return self._send(200, svc.forecast_report(session))
                    if path == "/api/backtest":
                        return self._send(200, svc.backtest_report())
                    if path == "/api/explain/late":
                        return self._send(200, svc.explain_late_payload(session))
                    if path == "/api/audit":
                        return self._send(200, svc.audit_snapshot(session))
                    if path == "/api/csv-schema":
                        return self._send(200, svc.csv_schema())
                    if path == "/api/plan-timeline":
                        return self._send(200, svc.plan_timeline(session))
                    if path == "/api/plan.xlsx":
                        return self._send(
                            200, svc.export_xlsx(session),
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                    if path == "/api/plan-lines.csv":
                        return self._send(200, svc.export_lines_csv(session),
                                          "text/csv; charset=utf-8")
                elif method == "POST":
                    body = _json_body(self)
                    if path == "/api/data/demo":
                        out = svc.load_demo(session, body)
                        svc.audit_event(session, "data_loaded", session.source)
                        return self._send(200, out)
                    if path == "/api/data/csv":
                        out = svc.load_csv_files(session, body.get("files"))
                        if not out.get("import_failed"):
                            svc.audit_event(session, "data_loaded", session.source)
                        return self._send(200, out)
                    if path == "/api/data/json":
                        out = svc.load_json_tables(session, body.get("tables"))
                        if not out.get("import_failed"):
                            svc.audit_event(session, "data_loaded", session.source)
                        return self._send(200, out)
                    if path == "/api/plan":
                        req = parse_plan(body, need_horizon=False)
                        out = svc.make_plan(session, req)
                        svc.audit_event(session, "plan_made",
                                        f"{req.days} days, cap {req.cap_min} min per line per day")
                        return self._send(200, out)
                    if path == "/api/replan":
                        if session.plan_req is None:
                            raise svc.NoPlan("make a plan first")
                        req2 = parse_replan(body, session.plan_req.days)
                        out = svc.run_replan(session, req2)
                        svc.audit_event(session, "replan_run", "replan from actuals")
                        return self._send(200, out)
                    if path == "/api/decisions":
                        return self._send(200, svc.record_decision(session, body))
                return self._err(404, "not_found", f"{method} {path}")
            except ValidationError as e:
                self._err(400, "invalid_input", "Input rejected", e.errors)
            except (svc.NoData, svc.NoPlan) as e:
                self._err(409, "precondition", str(e))
            except svc.ExportRefused as e:
                self._err(422, "export_refused", str(e))
            except Exception as e:  # solver/engine errors are shown, not hidden
                self._err(500, "engine_error", f"{type(e).__name__}: {e}")

        def _static(self, path: str) -> None:
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            target = (root / rel).resolve()
            if root not in target.parents and target != root \
                    or not target.is_file():
                return self._err(404, "not_found", path)
            ctype = mimetypes.guess_type(target.name)[0] or "text/plain"
            if target.suffix == ".js":
                ctype = "text/javascript"
            self._send(200, target.read_bytes(), f"{ctype}; charset=utf-8"
                       if ctype.startswith("text") else ctype)

        def do_GET(self) -> None:  # noqa: N802
            p = urlparse(self.path).path
            self._api("GET", p) if p.startswith("/api/") else self._static(p)

        def do_POST(self) -> None:  # noqa: N802
            p = urlparse(self.path).path
            if not p.startswith("/api/"):
                return self._err(404, "not_found", p)
            self._api("POST", p)

        def log_message(self, *args: object) -> None:
            pass

    return ThreadingHTTPServer((host, port), H)
