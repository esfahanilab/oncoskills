"""Posterior OncoSkill Realization Engine.

Compiles a bespoke, study-specific Posterior OncoSkill Realization for any
oncology project by combining:
  1. Sequential Empirical-Bayes posteriors P(s_k = 1 | text, schema, t) with
     tuneable evidence grip (gamma) and Bayes-risk certainty mode (tau).
  2. Priority-ordered synthesis of the activated SKILL.md protocols into one
     self-contained `ONCOSKILL_POSTERIOR.md` file ready for Claude Code,
     Gemini CLI, Codex, Cursor, or local institutional LLMs.
  3. A companion deterministic `verify_posterior.py` script that runs the
     ground-truth-free OncoGuard preflight gate and verifies active guardrails.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from . import CANONICAL_METADATA, __version__, load_skill_protocol
from .bayes_router import EmpiricalBayesRouter, RoutingDecision, SkillPosterior
from .emerging import evaluate_emerging_skills


@dataclass(frozen=True)
class RealizationOutputs:
    out_dir: Path
    posterior_skill_md: Path
    verify_script_py: Path
    manifest_json: Path
    decision: RoutingDecision
    comprehensive_skill_md: Optional[Path] = None
    emerging_skills_active: tuple = ()


def _strip_yaml_frontmatter(md: str) -> str:
    if md.startswith("---"):
        parts = md.split("---", 2)
        if len(parts) == 3:
            return parts[2].strip()
    return md.strip()


def _extract_concise_protocol(md: str, max_chars: int = 2400) -> str:
    """Extract clean, high-signal protocol instructions (guardrails, rules, defaults)
    without bloating the user's LLM context window."""
    body = _strip_yaml_frontmatter(md)
    # Remove any redundant top-level H1 if present
    lines = body.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    cleaned = "\n".join(lines).strip()
    if len(cleaned) <= max_chars:
        return cleaned
    # Keep structured sections up to max_chars cleanly at a paragraph/line boundary
    cut = cleaned[:max_chars]
    nl = cut.rfind("\n")
    if nl > max_chars // 2:
        cut = cut[:nl]
    return cut.rstrip() + "\n\n*(Full reference protocol available via `oncoskills show <slug>`.)*"


def realize_posterior_skill(
    out_dir: Path | str,
    text: str = "",
    cohort_dir: Path | str | None = None,
    setting: Optional[str] = None,
    certainty_mode: str = "clinical",
    evidence_grip: float = 1.0,
    fn_fp_cost_ratio: Optional[float] = None,
    max_skills: int = 5,
    full_protocols: bool = False,
) -> RealizationOutputs:
    """Synthesize a bespoke Posterior OncoSkill Realization for a specific oncology problem."""
    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    router = EmpiricalBayesRouter()
    dec = router.route(
        text=text,
        cohort_dir=cohort_dir,
        setting=setting,
        certainty_mode=certainty_mode,
        evidence_grip=evidence_grip,
        fn_fp_cost_ratio=fn_fp_cost_ratio,
        include_transfer_skills=True,
    )

    active_sps: List[SkillPosterior] = [sp for sp in dec.posteriors if sp.slug in dec.active_skills][:max_skills]
    generated_at = time.strftime("%Y-%m-%dT%H:%M:%S")

    # 1. Build bespoke ONCOSKILL_POSTERIOR.md
    md: List[str] = [
        "---",
        f"name: oncoskill-posterior-realization",
        f"oncoskills_version: {__version__}",
        f"generated_at: {generated_at}",
        f"inferred_setting: {dec.inferred_setting}",
        f"certainty_mode: {dec.certainty_mode}",
        f"evidence_grip_gamma: {dec.evidence_grip:.2f}",
        f"bayes_risk_tau: {dec.threshold_tau:.2f}",
        f"abstained: {str(dec.abstained).lower()}",
        f"active_skills: [{', '.join(sp.slug for sp in active_sps)}]",
        "---",
        "",
        "# Posterior OncoSkill Realization",
        "",
        "This bespoke analytical guardrail file was compiled automatically for your specific study by the "
        f"OncoSkills Empirical-Bayes Posterior Router (`v{__version__}`, trained on 12,813 flagship cancer papers). "
        "Provide this file directly to any AI coding agent (Claude Code, Gemini CLI, Codex, Cursor, or local HPC LLM) "
        "and run `python3 verify_posterior.py <your_analysis.py>` before trusting any downstream claim.",
        "",
        "## 1. Posterior Routing Summary",
        f"- **Inferred study setting:** `{dec.inferred_setting}`",
        f"- **Certainty preset:** `{dec.certainty_mode}` (Bayes-risk threshold $\\tau = {dec.threshold_tau:.2f}$, $C_{{\\text{{FN}}}}/C_{{\\text{{FP}}}} = {dec.fn_fp_cost_ratio:.1f}$, evidence grip $\\gamma = {dec.evidence_grip:.2f}$)",
        f"- **In-scope probability:** `{dec.in_scope_probability:.3f}`",
    ]
    if cohort_dir:
        md.append(f"- **Observed cohort directory:** `{Path(cohort_dir).expanduser().resolve()}`")
    if text.strip():
        snippet = re.sub(r"\s+", " ", text.strip())[:240]
        md.append(f"- **Study brief excerpt:** \"{snippet}{'...' if len(text.strip()) > 240 else ''}\"")

    md.extend([
        "",
        "| Priority | Skill | Role | 12.8K Prior (95% CI) | P(text) | P(full) | Observed Schema Evidence |",
        "| :---: | :--- | :--- | :---: | :---: | :---: | :--- |",
    ])
    for idx, sp in enumerate(active_sps, 1):
        role = "Primary" if sp.posterior >= 0.50 else "Secondary Guardrail"
        ev_str = "; ".join(sp.schema_evidence) if sp.schema_evidence else "text + empirical prior"
        md.append(
            f"| {idx} | `{sp.slug}` | {role} | {sp.prior:.2f} ({sp.prior_ci95[0]:.2f}–{sp.prior_ci95[1]:.2f}) | "
            f"{sp.posterior_text_only:.2f} | **{sp.posterior:.2f}** | {ev_str} |"
        )

    if dec.abstained or not active_sps:
        md.extend([
            "",
            "## Abstention Notice",
            "No canonical computational oncology skill exceeded the posterior abstention threshold. "
            "This study appears to be outside computational bioinformatics scope (for example, a pure wet-lab assay). "
            "Do not fabricate an unnecessary bioinformatics pipeline; verify assay-specific statistical design manually.",
        ])
    else:
        md.extend([
            "",
            "## 2. Mandatory Execution Contract (Deterministic Hard-Stops)",
            "1. Follow every **Primary** skill protocol below strictly, and enforce every **Secondary Guardrail** wherever applicable.",
            "2. Never ignore companion metadata tables (`manifest.csv`, `wbc_maf.csv`, `probe_manifest.csv`, `preanalytics.csv`) present in the cohort directory.",
            "3. Never split repeated patients, donors, or slides across cross-validation folds; never treat single cells or spatial spots as independent donor replicates.",
            "4. Before finalizing results, execute `python3 verify_posterior.py <your_analysis.py>` and resolve **all** deterministic guardrail violations until exit code `0`.",
            "",
            "## 3. Posterior-Ordered Skill Protocols",
        ])
        for idx, sp in enumerate(active_sps, 1):
            tier_lbl, summary = CANONICAL_METADATA.get(sp.slug, ("Core", "Computational oncology skill"))
            role = "PRIMARY" if sp.posterior >= 0.50 else "SECONDARY GUARDRAIL"
            raw_proto = load_skill_protocol(sp.slug)
            proto_body = _strip_yaml_frontmatter(raw_proto) if full_protocols else _extract_concise_protocol(raw_proto)
            md.extend([
                "",
                f"### 3.{idx} `{sp.slug}` [{role} | Posterior = {sp.posterior:.2f} | {tier_lbl}]",
                f"*{summary}*",
                "",
                proto_body,
            ])

    md_path = out / "ONCOSKILL_POSTERIOR.md"
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")

    # 2. Build deterministic companion verify_posterior.py
    default_data_repr = repr(str(Path(cohort_dir).expanduser().resolve())) if cohort_dir else "None"
    active_list_repr = repr([sp.slug for sp in active_sps])
    verify_src = f'''#!/usr/bin/env python3
"""Deterministic Verification Runner for this Posterior OncoSkill Realization.

Generated by OncoSkills v{__version__} ({generated_at}).
Certainty mode: {dec.certainty_mode} (tau={dec.threshold_tau:.2f}, gamma={dec.evidence_grip:.2f}).
Active composed skills: {[sp.slug for sp in active_sps]}

Usage:
  python3 verify_posterior.py path/to/your_analysis.py [--data path/to/cohort_dir]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from oncoguard import check_script

ACTIVE_SKILLS = {active_list_repr}
DEFAULT_COHORT_DIR = {default_data_repr}


def main() -> int:
    ap = argparse.ArgumentParser(description="Deterministic OncoGuard + Posterior OncoSkill verifier.")
    ap.add_argument("script", help="Path to the candidate analysis Python script.")
    ap.add_argument("--data", default=DEFAULT_COHORT_DIR, help="Cohort data directory containing CSV tables.")
    ap.add_argument("--json", action="store_true", help="Emit JSON report.")
    args = ap.parse_args()

    if not args.data:
        print("Error: --data <cohort_dir> is required.", file=sys.stderr)
        return 2

    violations = check_script(args.script, args.data)
    report = {{
        "script": str(Path(args.script).resolve()),
        "cohort_dir": str(Path(args.data).resolve()),
        "active_posterior_skills": ACTIVE_SKILLS,
        "deterministic_gate_passed": len(violations) == 0,
        "n_violations": len(violations),
        "violations": violations,
    }}

    if args.json:
        print(json.dumps(report, indent=2))
    elif not violations:
        print(f"[PASS] Deterministic gate passed for {{Path(args.script).name}} (active skills: {{', '.join(ACTIVE_SKILLS)}})")
    else:
        print(f"[BLOCKED] Deterministic gate detected {{len(violations)}} statistical hazard(s):")
        for i, v in enumerate(violations, 1):
            print(f"  {{i}}. {{v}}")
    return 0 if not violations else 2


if __name__ == "__main__":
    sys.exit(main())
'''
    verify_path = out / "verify_posterior.py"
    verify_path.write_text(verify_src, encoding="utf-8")

    # 2b. Build Comprehensive (Core + Transfer + empirically discovered Emerging Preview) bundle
    obs_cols: List[str] = []
    if cohort_dir and Path(cohort_dir).is_dir():
        import csv as _csv
        for cp in sorted(Path(cohort_dir).glob("*.csv")):
            try:
                with open(cp, "r", encoding="utf-8", newline="") as _f:
                    obs_cols.extend(_csv.DictReader(_f).fieldnames or [])
            except Exception:
                pass
    em_results = evaluate_emerging_skills(text=text, table_columns=obs_cols)
    em_active = [e for e in em_results if e["active"]]

    comp_md_lines = [
        md_path.read_text(encoding="utf-8").rstrip(),
        "",
        "---",
        "",
        "## 3. Empirically Discovered Emerging Preview Skills (`Comprehensive` Bundle)",
        "",
        "The skills below were discovered via unsupervised open-vocabulary emergence scanning across 12,813 flagship cancer papers (`2024-2026` vs. `2010-2021`). "
        "They are provided as exploratory guardrails alongside the 17 validated `Core + Transfer` skills and are strictly separated from the locked `v2026.Q4` benchmark set.",
        "",
    ]
    if not em_active:
        comp_md_lines.append("*No Emerging Preview skills activated for this study description/schema; this bundle is identical to `Core + Transfer`.*")
    else:
        for i, em in enumerate(em_active, 1):
            comp_md_lines.append(f"### [Emerging {i}] `{em['slug']}` (Posterior {100.0 * em['posterior']:.1f}% | {em['domain']})")
            comp_md_lines.append(f"- **Corpus Provenance:** {em['empirical_signal']}")
            if em["evidence"]:
                comp_md_lines.append(f"- **Matched Cues:** {'; '.join(em['evidence'])}")
            comp_md_lines.append("")
            comp_md_lines.append(em["concise_protocol"])
            comp_md_lines.append("")
    comp_md_path = out / "ONCOSKILL_POSTERIOR_COMPREHENSIVE.md"
    comp_md_path.write_text("\n".join(comp_md_lines) + "\n", encoding="utf-8")

    # 3. Write machine-readable posterior_manifest.json
    manifest_payload = {
        "oncoskills_version": __version__,
        "generated_at": generated_at,
        "cohort_dir": str(Path(cohort_dir).expanduser().resolve()) if cohort_dir else None,
        "outputs": {
            "posterior_skill_md": str(md_path),
            "comprehensive_skill_md": str(comp_md_path),
            "verify_script_py": str(verify_path),
        },
        "routing_decision": dec.to_dict(),
        "emerging_preview_skills": em_results,
    }
    manifest_path = out / "posterior_manifest.json"
    manifest_path.write_text(json.dumps(manifest_payload, indent=2), encoding="utf-8")

    return RealizationOutputs(
        out_dir=out,
        posterior_skill_md=md_path,
        verify_script_py=verify_path,
        manifest_json=manifest_path,
        decision=dec,
        comprehensive_skill_md=comp_md_path,
        emerging_skills_active=tuple(e["slug"] for e in em_active),
    )
