"""Run the cockpit locally on a SYNTHETIC demo plant (docs/G9-RUNBOOK.md).

  python -m brain_core.cockpit --out cockpit.html        # write the page
  python -m brain_core.cockpit --serve [--port 8080]      # 127.0.0.1 only

Demo data is `generate_fnb_factory` (synthetic); the page says so. This
proves render and arithmetic only, not usability with real planners.
"""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer

from ..rolling import solve_window
from ..synthetic import FnbParams, generate_fnb_factory
from .page import render_cockpit_html

LABEL = "SYNTHETIC demo data (generate_fnb_factory seed 3), not a real plant"


def build_demo_html() -> str:
    p = generate_fnb_factory(FnbParams(
        seed=3, n_lines=2, n_skus=12, days=6, active_fraction=0.9,
        utilization=0.5, n_raw_materials=4, families=("DAIRY", "BAKERY")))
    plan = solve_window(p.factory, p.params.horizon_start, 6,
                        p.day_capacity_minutes, bucket_time_s=20,
                        seq_time_s=5)
    return render_cockpit_html(p.factory, plan, p.day_capacity_minutes,
                               None, LABEL)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="brain_core.cockpit")
    ap.add_argument("--out")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args(argv)
    html = build_demo_html()
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(html)
    if a.serve:
        body = html.encode()

        class H(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        HTTPServer(("127.0.0.1", a.port), H).serve_forever()
    if not a.out and not a.serve:
        ap.error("give --out FILE and/or --serve")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
