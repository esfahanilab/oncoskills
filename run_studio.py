#!/usr/bin/env python3
"""Zero-dependency launcher for the OncoSkills Posterior Skill Realization Studio.

Usage:
    python3 oncoskills_pkg/run_studio.py
    python3 oncoskills_pkg/run_studio.py --port 8765 --no-browser
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from oncoskills.studio import launch_studio


def main() -> None:
    parser = argparse.ArgumentParser(description="Launch OncoSkills Posterior Skill Realization Studio (local PHI-safe).")
    parser.add_argument("--host", default="127.0.0.1", help="Local loopback host (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8765, help="Local port (default: 8765).")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser window.")
    args = parser.parse_args()
    launch_studio(host=args.host, port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
