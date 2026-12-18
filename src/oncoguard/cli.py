"""Command-line interface for OncoGuard preflight auditing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from . import __version__, check_script


def _cmd_check(args: argparse.Namespace) -> int:
    script = Path(args.script).expanduser().resolve()
    data_dir = Path(args.data).expanduser().resolve()
    violations = check_script(script, data_dir)

    if args.json:
        print(
            json.dumps(
                {
                    "script": str(script),
                    "data_dir": str(data_dir),
                    "passed": len(violations) == 0,
                    "n_violations": len(violations),
                    "violations": violations,
                },
                indent=2,
            )
        )
    else:
        if not violations:
            print(f"[PASS] OncoGuard preflight gate: 0 structural hazards detected for {script.name}")
        else:
            print(f"[BLOCKED] OncoGuard preflight gate detected {len(violations)} hazard(s) for {script.name}:")
            for idx, v in enumerate(violations, 1):
                print(f"  {idx}. {v}")

    return 0 if not violations else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oncoguard",
        description="OncoGuard CLI: ground-truth-free statistical preflight auditing for oncology scripts.",
    )
    parser.add_argument("--version", action="version", version=f"oncoguard {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser(
        "check",
        help="Audit a candidate Python analysis script against a cohort data directory (ground-truth-free).",
    )
    p_check.add_argument("script", help="Path to candidate Python script.")
    p_check.add_argument("--data", required=True, help="Directory containing cohort CSV tables.")
    p_check.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_check.set_defaults(func=_cmd_check)

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
