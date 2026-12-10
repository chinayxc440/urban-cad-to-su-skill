"""TCP-only check, authenticated status, or the reversible SketchUp smoke test."""

import argparse
from pathlib import Path
import sys

from su_common import HOST, PORT, SkillError, emit
from su_ruby_bridge import main as bridge, tcp_probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tcp-only", action="store_true")
    mode.add_argument("--smoke", type=Path, metavar="REPORT_DIR")
    args = parser.parse_args()
    if args.smoke:
        return bridge(["smoke", "--report-dir", str(args.smoke)])
    if not args.tcp_only:
        return bridge(["status"])
    try:
        tcp_probe()
        emit({"ok": True, "route": "tcp_only", "endpoint": f"{HOST}:{PORT}", "authenticated": False})
        return 0
    except SkillError as exc:
        emit({"ok": False, "code": exc.code, "message": str(exc)})
        return 2


if __name__ == "__main__":
    sys.exit(main())
