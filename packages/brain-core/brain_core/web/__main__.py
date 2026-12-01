"""python -m brain_core.web [--port 8080]  (127.0.0.1 only)."""

import argparse

from .server import make_server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="brain_core.web")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args(argv)
    srv = make_server("127.0.0.1", a.port)
    print(f"G9 web UI on http://127.0.0.1:{srv.server_address[1]} (local only)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
