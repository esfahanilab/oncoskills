"""Command-line interface for OncoSkills."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List

from . import (
    CERTAINTY_PRESETS,
    __version__,
    EmpiricalBayesRouter,
    get_skill_path,
    list_skills,
    load_skill_protocol,
    realize_posterior_skill,
)

AGENT_DEFAULT_DESTS = {
    "claude": Path.home() / ".claude" / "skills",
    "gemini": Path.home() / ".gemini" / "config" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "cursor": Path.cwd() / ".cursor" / "skills",
}


def _cmd_list(args: argparse.Namespace) -> int:
    skills = list_skills()
    if args.json:
        payload = [
            {
                "slug": s.slug,
                "tier": s.tier,
                "summary": s.summary,
                "protocol": s.has_protocol,
                "verifier": s.has_verifier,
                "trap_suite": s.has_trap_suite,
            }
            for s in skills
        ]
        print(json.dumps(payload, indent=2))
        return 0

    print(f"OncoSkills v{__version__} ({len(skills)} canonical skills)\n")
    print(f"{'#':>2}  {'Tier':<9} {'Skill Slug':<38} {'Gates':<7} Summary")
    print("-" * 110)
    for idx, s in enumerate(skills, 1):
        gates = ("P" if s.has_protocol else "-") + ("V" if s.has_verifier else "-") + ("T" if s.has_trap_suite else "-")
        print(f"{idx:>2}  {s.tier:<9} {s.slug:<38} [{gates}]   {s.summary}")
    print("\nGates: P = SKILL.md protocol, V = deterministic verify.py, T = planted-trap suite")
    return 0


def _cmd_show(args: argparse.Namespace) -> int:
    sdir = get_skill_path(args.skill)
    target = sdir / ("verify.py" if args.verifier else "SKILL.md")
    print(target.read_text(encoding="utf-8"))
    return 0


def _cmd_test(args: argparse.Namespace) -> int:
    skills = [s for s in list_skills() if (not args.skill or s.slug == args.skill)]
    if not skills:
        print(f"Error: unknown skill '{args.skill}'.", file=sys.stderr)
        return 2

    passed_suites = 0
    total_traps = 0
    failed: List[str] = []

    for s in skills:
        suite = s.path / "test_planted_traps.py"
        if not suite.is_file():
            failed.append(f"{s.slug} (missing test_planted_traps.py)")
            continue
        proc = subprocess.run(
            [sys.executable, str(suite)],
            cwd=str(s.path),
            capture_output=True,
            text=True,
        )
        out = (proc.stdout + "\n" + proc.stderr).strip()
        src = suite.read_text(encoding="utf-8")
        n_defs = len(re.findall(r"^\s*def\s+test_", src, flags=re.M))
        m_ran = re.search(r"Ran\s+(\d+)\s+test", out)
        n_cases = int(m_ran.group(1)) if m_ran else max(1, n_defs)
        if proc.returncode == 0:
            passed_suites += 1
            total_traps += n_cases
            status = f"PASS ({n_cases} traps)"
        else:
            failed.append(s.slug)
            status = f"FAIL (exit {proc.returncode})"
        print(f"  [{status:<18}] {s.slug}")
        if proc.returncode != 0 and args.verbose:
            print(out)

    print(f"\nSummary: {passed_suites}/{len(skills)} skill suites passed ({total_traps} total planted-trap assertions).")
    return 0 if not failed else 1


def _cmd_install_agent(args: argparse.Namespace) -> int:
    if args.dest:
        dest_root = Path(args.dest).expanduser().resolve()
    else:
        dest_root = AGENT_DEFAULT_DESTS[args.target]

    skills = list_skills()
    if args.dry_run:
        print(f"[DRY RUN] Would install {len(skills)} OncoSkills into: {dest_root}")
        for s in skills:
            print(f"  - {dest_root / s.slug} (SKILL.md, verify.py, test_planted_traps.py)")
        return 0

    dest_root.mkdir(parents=True, exist_ok=True)
    for s in skills:
        dst = dest_root / s.slug
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(s.path, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    print(f"Installed {len(skills)} OncoSkills into {dest_root}")
    print("Restart or refresh your coding agent to load the updated oncology skill pack.")
    return 0


def _cmd_route(args: argparse.Namespace) -> int:
    text = args.text or ""
    if args.file:
        text = (text + "\n" + Path(args.file).read_text(encoding="utf-8")).strip()
    if not text and not args.data:
        print("Error: supply --text, --file, and/or --data.", file=sys.stderr)
        return 2

    router = EmpiricalBayesRouter()
    dec = router.route(
        text=text,
        cohort_dir=args.data,
        setting=args.setting,
        certainty_mode=args.certainty,
        evidence_grip=args.grip,
        fn_fp_cost_ratio=args.fn_cost,
        abstain_threshold=args.abstain_threshold,
    )
    if args.json:
        print(json.dumps(dec.to_dict(), indent=2))
        return 0

    print(
        f"OncoSkills Empirical-Bayes Router v{__version__} | "
        f"Setting: {dec.inferred_setting} | Mode: {dec.certainty_mode} "
        f"(tau = {dec.threshold_tau:.2f}, grip gamma = {dec.evidence_grip:.2f})"
    )
    if dec.abstained:
        print(f"Decision: ABSTAIN (in-scope probability = {dec.in_scope_probability:.2f}; likely non-computational study)")
    else:
        print(f"Active Composed Skills ({len(dec.active_skills)}): {', '.join(dec.active_skills)}")
    print(f"\n{'Skill Slug':<38} {'Prior':>7} {'P(text)':>8} {'P(full)':>8}  Status / Schema Evidence")
    print("-" * 104)
    for sp in dec.posteriors[: args.top]:
        flag = "ACTIVE" if (sp.active and not dec.abstained) else "      "
        ev = "; ".join(sp.schema_evidence) if sp.schema_evidence else ""
        print(f"{sp.slug:<38} {sp.prior:>7.3f} {sp.posterior_text_only:>8.3f} {sp.posterior:>8.3f}  {flag}  {ev}")
    return 0


def _cmd_realize(args: argparse.Namespace) -> int:
    text = args.text or ""
    if args.file:
        text = (text + "\n" + Path(args.file).read_text(encoding="utf-8")).strip()
    if not text and not args.data:
        print("Error: supply --text, --file, and/or --data.", file=sys.stderr)
        return 2

    res = realize_posterior_skill(
        out_dir=args.out,
        text=text,
        cohort_dir=args.data,
        setting=args.setting,
        certainty_mode=args.certainty,
        evidence_grip=args.grip,
        fn_fp_cost_ratio=args.fn_cost,
        max_skills=args.max_skills,
        full_protocols=args.full_protocols,
    )
    dec = res.decision
    print(f"Compiled Posterior OncoSkill Realization -> {res.out_dir}")
    print(f"  1. Bespoke agent protocol : {res.posterior_skill_md.name} ({res.posterior_skill_md.stat().st_size // 1024} KB)")
    print(f"  2. Deterministic verifier : {res.verify_script_py.name}")
    print(f"  3. Provenance manifest    : {res.manifest_json.name}")
    print(
        f"  Setting: {dec.inferred_setting} | Mode: {dec.certainty_mode} "
        f"(tau={dec.threshold_tau:.2f}, gamma={dec.evidence_grip:.2f}) | "
        f"Active skills: {', '.join(dec.active_skills) if dec.active_skills else 'ABSTAIN'}"
    )
    return 0


def _cmd_studio(args: argparse.Namespace) -> int:
    from .studio import launch_studio

    launch_studio(host=args.host, port=args.port, open_browser=not args.no_browser)
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import run_http_server, run_stdio_server

    if args.transport == "http":
        basic_users = {}
        if args.basic_auth:
            if ":" not in args.basic_auth:
                print("Error: --basic-auth must be formatted as 'username:password'.", file=sys.stderr)
                return 2
            u, p = args.basic_auth.split(":", 1)
            basic_users[u] = p
        if args.users_file:
            basic_users.update(json.loads(Path(args.users_file).read_text(encoding="utf-8")))
        return run_http_server(
            host=args.host,
            port=args.port,
            auth_token=args.auth_token,
            basic_users=basic_users or None,
            allow_local_paths=not args.no_local_paths,
        )
    return run_stdio_server()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oncoskills",
        description="OncoSkills CLI: inspect, test, and install executable computational oncology guardrails.",
    )
    parser.add_argument("--version", action="version", version=f"oncoskills {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List all 17 canonical OncoSkills.")
    p_list.add_argument("--json", action="store_true", help="Output machine-readable JSON.")
    p_list.set_defaults(func=_cmd_list)

    p_show = sub.add_parser("show", help="Print a skill's SKILL.md protocol or verify.py gate.")
    p_show.add_argument("skill", help="Skill slug (from `oncoskills list`).")
    p_show.add_argument("--verifier", action="store_true", help="Show verify.py instead of SKILL.md.")
    p_show.set_defaults(func=_cmd_show)

    p_test = sub.add_parser("test", help="Run adversarial planted-trap verifier suites.")
    p_test.add_argument("skill", nargs="?", default=None, help="Optional single skill slug to test.")
    p_test.add_argument("-v", "--verbose", action="store_true", help="Print full failure output.")
    p_test.set_defaults(func=_cmd_test)

    p_inst = sub.add_parser("install-agent", help="Install all 17 OncoSkills into an AI coding agent.")
    p_inst.add_argument(
        "--target",
        choices=sorted(AGENT_DEFAULT_DESTS.keys()),
        default="claude",
        help="Target agent preset (default: claude).",
    )
    p_inst.add_argument("--dest", default=None, help="Explicit destination directory (overrides --target).")
    p_inst.add_argument("--dry-run", action="store_true", help="Preview installation without writing files.")
    p_inst.set_defaults(func=_cmd_install_agent)

    p_route = sub.add_parser(
        "route",
        help="Compute sequential Empirical-Bayes skill posteriors from study text and/or cohort schemas.",
    )
    p_route.add_argument("--text", default="", help="Study title, abstract, or intake description.")
    p_route.add_argument("--file", default=None, help="Path to a text file containing Title/Abstract/Intro.")
    p_route.add_argument("--data", default=None, help="Optional cohort directory for sequential schema updating.")
    p_route.add_argument("--setting", default=None, help="Optional explicit study setting (Clinical, Translational, ...).")
    p_route.add_argument("--certainty", choices=sorted(CERTAINTY_PRESETS.keys()), default="clinical", help="Bayes-risk certainty preset (exploratory, translational, clinical).")
    p_route.add_argument("--grip", type=float, default=1.0, help="Tuneable evidence-grip factor gamma (default: 1.0).")
    p_route.add_argument("--fn-cost", type=float, default=None, help="Optional explicit C_FN / C_FP override.")
    p_route.add_argument("--abstain-threshold", type=float, default=None, help="Optional explicit abstention floor override.")
    p_route.add_argument("--top", type=int, default=15, help="Number of ranked skill posteriors to display.")
    p_route.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_route.set_defaults(func=_cmd_route)

    p_real = sub.add_parser(
        "realize",
        help="Compile a per-problem Posterior OncoSkill Realization (ONCOSKILL_POSTERIOR.md + verify_posterior.py).",
    )
    p_real.add_argument("--out", default=".", help="Output directory for ONCOSKILL_POSTERIOR.md & verify_posterior.py.")
    p_real.add_argument("--text", default="", help="Study title, abstract, or intake description.")
    p_real.add_argument("--file", default=None, help="Path to text file containing Title/Abstract/Intro.")
    p_real.add_argument("--data", default=None, help="Optional cohort directory for sequential schema updating.")
    p_real.add_argument("--setting", default=None, help="Optional explicit study setting.")
    p_real.add_argument("--certainty", choices=sorted(CERTAINTY_PRESETS.keys()), default="clinical", help="Certainty preset (exploratory, translational, clinical).")
    p_real.add_argument("--grip", type=float, default=1.0, help="Tuneable evidence-grip factor gamma (default: 1.0).")
    p_real.add_argument("--fn-cost", type=float, default=None, help="Optional explicit C_FN / C_FP override.")
    p_real.add_argument("--max-skills", type=int, default=5, help="Maximum skills merged into ONCOSKILL_POSTERIOR.md (default: 5).")
    p_real.add_argument("--full-protocols", action="store_true", help="Embed full unabridged SKILL.md bodies instead of concise extracts.")
    p_real.set_defaults(func=_cmd_realize)

    p_studio = sub.add_parser(
        "studio",
        help="Launch the interactive local web prototype for Posterior OncoSkill Realization.",
    )
    p_studio.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1).")
    p_studio.add_argument("--port", type=int, default=8765, help="Port number (default: 8765).")
    p_studio.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser.")
    p_studio.set_defaults(func=_cmd_studio)

    p_mcp = sub.add_parser(
        "mcp",
        help="Run the pure-stdlib Model Context Protocol (MCP) server (stdio or Streamable HTTP).",
    )
    p_mcp.add_argument("--transport", choices=["stdio", "http"], default="stdio", help="MCP transport mode: stdio (local, default) or http (Streamable HTTP).")
    p_mcp.add_argument("--host", default="127.0.0.1", help="HTTP bind host (default: 127.0.0.1).")
    p_mcp.add_argument("--port", type=int, default=8766, help="HTTP bind port (default: 8766).")
    p_mcp.add_argument("--auth-token", default=None, help="Optional Bearer token for HTTP mode (or set ONCOSKILLS_MCP_TOKEN).")
    p_mcp.add_argument("--basic-auth", default=None, help="Optional HTTP Basic credential 'username:password' for HTTP mode.")
    p_mcp.add_argument("--users-file", default=None, help="Optional JSON mapping {username: 'sha256:<hex>' or password} for multi-user HTTP Basic auth.")
    p_mcp.add_argument("--no-local-paths", action="store_true", help="Disable server-side filesystem access (cohort_dir/out_dir/script_path) for public remote HTTP deployments.")
    p_mcp.set_defaults(func=_cmd_mcp)

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
