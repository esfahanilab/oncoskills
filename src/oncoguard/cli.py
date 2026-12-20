"""Command-line interface for OncoGuard preflight auditing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from . import __version__, check_script_structured


def _cmd_check(args: argparse.Namespace) -> int:
    script = Path(args.script).expanduser().resolve()
    data_dir = Path(args.data).expanduser().resolve()
    structured = check_script_structured(script, data_dir)
    violations = [f"[{item['tier']}] {item['message']}" for item in structured]
    hard_errors = [item for item in structured if item["tier"] == "HARD_ERROR"]
    context_reqs = [item for item in structured if item["tier"] == "CONTEXT_DEPENDENT"]
    advisories = [item for item in structured if item["tier"] == "ADVISORY_DIAGNOSTIC"]
    blocking = hard_errors if args.hard_only else (hard_errors + context_reqs)

    if args.json:
        print(
            json.dumps(
                {
                    "script": str(script),
                    "data_dir": str(data_dir),
                    "passed": len(blocking) == 0,
                    "n_violations": len(blocking),
                    "counts_by_tier": {
                        "HARD_ERROR": len(hard_errors),
                        "CONTEXT_DEPENDENT": len(context_reqs),
                        "ADVISORY_DIAGNOSTIC": len(advisories),
                    },
                    "violations": violations,
                    "findings": structured,
                },
                indent=2,
            )
        )
    else:
        if not blocking:
            print(f"[PASS] OncoGuard preflight gate: 0 blocking hazards detected for {script.name}")
        else:
            print(
                f"[BLOCKED] OncoGuard preflight gate detected {len(blocking)} hazard(s) "
                f"({len(hard_errors)} HARD_ERROR, {len(context_reqs)} CONTEXT_DEPENDENT) for {script.name}:"
            )
            for idx, item in enumerate(blocking, 1):
                print(f"  {idx}. [{item['tier']}] {item['message']}")

    return 0 if not blocking else 2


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
    p_check.add_argument(
        "--hard-only",
        action="store_true",
        help="Block only on Tier-1 HARD_ERROR violations (treat Tier-2 CONTEXT_DEPENDENT as warnings).",
    )
    p_check.set_defaults(func=_cmd_check)

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
