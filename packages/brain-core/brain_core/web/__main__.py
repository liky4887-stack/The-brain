"""python -m brain_core.web [--port 8080]  (127.0.0.1 only)."""

import argparse

from .server import make_server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="brain_core.web")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1",
                    help="default 127.0.0.1 (local only); a container sets 0.0.0.0 inside and publishes to loopback only")
    a = ap.parse_args(argv)
    srv = make_server(a.host, a.port)
    print(f"G9 web UI on http://{a.host}:{srv.server_address[1]} (no auth, no TLS: keep it on loopback)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
