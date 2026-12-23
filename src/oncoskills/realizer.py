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


def _clean_protocol_tone(text: str, radonc_context: bool = False) -> str:
    """Remove hyperbolic journal-rejection phrasing and neutralize radiation-oncology-specific
    examples when compiling for non-radiotherapy studies."""
    # Remove hyperbolic language flagged in external review
    s = re.sub(
        r"Designed to eliminate the fatal biostatistical failure modes that trigger desk rejections or retractions[^.\n]*\.\s*",
        "",
        text,
        flags=re.I,
    )
    s = re.sub(r"\*\*Library:\*\*\s*`OncoSkills`[^\n]*\n?", "", s)
    s = re.sub(r"\(Un-Overrideable\s*[—–-]\s*Abort[^)]*\)", "(Blocking Verification Rules)", s, flags=re.I)
    s = re.sub(r"\(Abort Immediately if Violated\)", "(Blocking Verification Rules)", s, flags=re.I)
    if not radonc_context:
        replacements = [
            (r"\bin Radiation Oncology and translational oncology\b", "in clinical and translational oncology"),
            (r"\bin radiation oncology cohorts\b", "in oncology cohorts"),
            (r"\bpost-baseline Radiation Oncology exposures or biomarkers:\s*mid-RT/post-RT\b", "post-baseline exposures or biomarkers: on-treatment/post-treatment"),
            (r"\bmid-RT/post-RT\b", "on-treatment/post-treatment"),
            (r"\bpre-/post-RT\b", "pre-/post-treatment"),
            (r"\bpre-RT,\s*mid-RT\s*EMR,\s*and\s*post-RT\b", "baseline, on-treatment, and post-treatment"),
            (r"\bpre-RT,\s*on-treatment,\s*and\s*post-RT/recurrent\b", "baseline, on-treatment, and post-treatment/relapse"),
            (r"\bpre-\s*vs\.\s*post-RT\b", "pre- vs. post-treatment"),
            (r"\bradiation sensitivity/resistance\b", "treatment sensitivity/resistance"),
            (r"\bradiation-resistant\b", "treatment-resistant"),
            (r"\bradiation-induced structural variants\b", "therapy-associated structural variants"),
            (r",\s*COSMIC `ID8` radiation-associated NHEJ deletions,\s*chemotherapy footprints", ", therapy-associated mutational signatures"),
            (r"\blate Grade\s*≥\s*3 radiation toxicity\s*\(e\.g\.,\s*pneumonitis,\s*radionecrosis,\s*major adverse cardiac events\)", "severe treatment-related toxicity or non-death clinical events"),
            (r"\(especially delayed separation in immuno-RT\)", "(e.g., delayed separation under immunochemotherapy or immunotherapy)"),
            (r"\bdelivered RT dose completion,\s*", ""),
            (r"\bdosimetric \(DVH\),\s*radiomic,\s*or molecular\b", "clinical, imaging, or molecular"),
            (r",\s*RT dosimetry/DVH", ""),
            (r"\s*/\s*DVH dosimetry", ""),
            (r"\bin elderly and irradiated patients\b", "in elderly and previously treated patients"),
            (r"\badaptive RT escalation/de-escalation\b", "risk-adapted therapy escalation/de-escalation"),
            (r"\bRT response/toxicity prediction\b", "treatment response/toxicity prediction"),
            (r"\bradiobiology axes\b", "pathway axes"),
            (r"\bacute Grade\s*\\ge\s*3 RT toxicity\b", "acute severe treatment toxicity"),
            (r"\bfor radiobiology axes\b", "for pathway axes"),
            (r"`rt_response`", "`treatment_response`"),
        ]
        for pat, rep in replacements:
            s = re.sub(pat, rep, s, flags=re.I)
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def _extract_concise_protocol(md: str, max_chars: int = 3800, radonc_context: bool = False) -> str:
    """Extract SUBSTANTIVE actionable guardrails (Hard-Stop Failure Modes, Execution Order,
    and Mandatory Pre-Analysis/Verification Checklists) rather than truncating inside
    generic 'When to Use' intro text."""
    body = _strip_yaml_frontmatter(md)
    lines = body.splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    body = "\n".join(lines).strip()

    # Split into level-2/level-3 blocks so we prioritize actionable guardrails over intro prose
    sections: List[tuple[str, str]] = []
    cur_head = "__intro__"
    cur_lines: List[str] = []
    for ln in body.splitlines():
        if ln.startswith("## ") or ln.startswith("### "):
            if cur_lines:
                sections.append((cur_head, "\n".join(cur_lines).strip()))
            cur_head = ln.strip()
            cur_lines = [ln]
        else:
            cur_lines.append(ln)
    if cur_lines:
        sections.append((cur_head, "\n".join(cur_lines).strip()))

    # Priority buckets: (1) Hard-stop / Primary failure modes, (2) Mandatory guardrails / gates / checklist,
    # (3) Step-by-step execution / protocol workflow, (4) Biophysical/statistical principle (for transfer skills)
    selected: List[str] = []
    def _is_priority(h: str) -> int:
        hl = h.lower()
        if any(k in hl for k in ("hard-stop", "failure mode", "mandatory hard-stop", "verification contract")):
            return 1
        if any(k in hl for k in ("mandatory pre-", "guardrail", "checklist", "quantitative gate", "negative control", "positive, conservation")):
            return 2
        if any(k in hl for k in ("step-by-step", "ordered execution", "executable workflow", "modern 2026 consensus", "biophysical &")):
            return 3
        return 99

    ranked = [(p, idx, txt) for idx, (h, txt) in enumerate(sections) if (p := _is_priority(h)) < 99 and len(txt) > 40]
    ranked.sort(key=lambda x: (x[0], x[1]))

    total = 0
    for _, _, blk in ranked:
        clean_blk = _clean_protocol_tone(blk, radonc_context=radonc_context)
        if not clean_blk:
            continue
        if total + len(clean_blk) <= max_chars:
            selected.append(clean_blk)
            total += len(clean_blk) + 2
        elif total < max_chars - 350:
            rem = max_chars - total
            cut = clean_blk[:rem]
            nl = cut.rfind("\n")
            if nl > rem // 2:
                cut = cut[:nl]
            selected.append(cut.rstrip())
            total = max_chars
            break

    if not selected:
        cleaned = _clean_protocol_tone(body, radonc_context=radonc_context)
        cut = cleaned[:max_chars]
        nl = cut.rfind("\n")
        return (cut[:nl] if nl > max_chars // 2 else cut).rstrip()

    out_text = "\n\n".join(selected).strip()
    # Demote internal SKILL.md section headings (## 4. Foo -> #### Foo) so exported bundles keep strict sequential ## 1..N numbering
    out_text = re.sub(r"(?m)^#{2,3}\s+(?:\d+(?:\.\d+)?\.?\s+)?", "#### ", out_text)
    return out_text


def compile_nli_safeguards(
    nli_hazards: List[Dict[str, object]],
    active_skills: List[str],
    mandatory_skills: Optional[List[str]] = None,
) -> List[Dict[str, str]]:
    """Zero-regex, active-skill-owned study-specific safeguard compiler driven purely by NLI entailment.

    Every emitted safeguard is:
      1. Grounded in a verbatim entailing sentence from NLI (`universal_hazards`),
      2. Strictly gated on its owning skill(s) being active (preventing contradictions), and
      3. Domain-conditioned on the active skills (e.g., predictive CV vs. descriptive pairing;
         pathology scanner vs. bulk RNA counts vs. LC-MS plexes vs. CyTOF instruments).
    """
    if not nli_hazards:
        return []
    neural_path = Path(__file__).resolve().parent / "neural_router_bge_2026q4.json"
    if not neural_path.exists():
        return []
    specs = {hz["key"]: hz for hz in json.loads(neural_path.read_text(encoding="utf-8")).get("universal_hazards", [])}
    act_set = set(active_skills or [])
    if mandatory_skills is not None:
        mand_set = set(mandatory_skills)
        if not mand_set:
            return []
        gate_set = mand_set
    else:
        gate_set = act_set
    has_ml = "small-n-biomarker-automl-validation" in gate_set

    hits: List[Dict[str, str]] = []
    for h in nli_hazards:
        key = str(h.get("key", ""))
        spec = specs.get(key)
        if not spec:
            continue
        owners = spec.get("owner_skills") or []
        if owners and not any(o in gate_set for o in owners):
            continue
        owner_lbl = next((o for o in owners if o in gate_set), ((mandatory_skills or active_skills or ["cross-domain"])[0]))

        if "action_predictive" in spec and "action_descriptive" in spec:
            action = spec["action_predictive"] if has_ml else spec["action_descriptive"]
            check = spec["check_predictive"] if has_ml else spec["check_descriptive"]
        elif "action_by_domain" in spec:
            abd = spec["action_by_domain"]
            chosen = None
            for sk in (mandatory_skills or active_skills or []):
                if sk in abd:
                    chosen = abd[sk]
                    owner_lbl = sk
                    break
            action = chosen or abd.get("default", "")
            check = spec.get("check_default", "")
        else:
            action = spec.get("action_default", "")
            check = spec.get("check_default", "")

        quote = str(h.get("quote", "")).strip()
        if len(quote) > 175:
            quote = quote[:172].rstrip() + "…"
        hits.append({
            "key": key,
            "characteristic": spec["label"],
            "owner_skill": owner_lbl,
            "quote": quote,
            "action": action,
            "check": check,
        })
    return hits


def compile_study_specific_safeguards(study_text: str, nli_hazards: Optional[List[Dict[str, object]]] = None, active_skills: Optional[List[str]] = None) -> List[Dict[str, str]]:
    """Backwards-compatible entry point delegating strictly to zero-regex NLI hazard compilation."""
    if nli_hazards:
        return compile_nli_safeguards(nli_hazards, active_skills or [])
    return []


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
        is_radonc = bool(re.search(
            r"\b(?:radiotherap|radiation\s+oncolog|irradiat|sbrt|imrt|brachytherap|chemoradiat|dosimetr|\bdvh\b|pre-?rt|post-?rt|mid-?rt|pneumonitis|radionecrosis)\b",
            text or "",
            re.I,
        ))
        study_safeguards = compile_nli_safeguards(
            getattr(dec, "nli_hazards", []),
            dec.active_skills,
            getattr(dec, "mandatory_skills", dec.active_skills),
        )
        if study_safeguards:
            md.extend([
                "",
                "## 2. Study-Specific Compiled Safeguards (Traceable to Your Study Design)",
                "| Study Characteristic | Traceable Study Evidence | Mandatory Actionable Safeguard | Verification Check |",
                "| :--- | :--- | :--- | :--- |",
            ])
            for sg in study_safeguards:
                q_clean = sg["quote"].replace("|", "/")
                md.append(f"| **{sg['characteristic']}** (`{sg['owner_skill']}`) | *\"{q_clean}\"* | {sg['action']} | {sg['check']} |")

        sec_exec = "3" if study_safeguards else "2"
        sec_proto = "4" if study_safeguards else "3"
        md.extend([
            "",
            f"## {sec_exec}. Mandatory Execution Contract (Deterministic Hard-Stops)",
            "1. Follow every **Primary** skill protocol below strictly, and enforce every **Secondary Guardrail** wherever applicable.",
            "2. Never ignore companion metadata tables (`manifest.csv`, `wbc_maf.csv`, `probe_manifest.csv`, `preanalytics.csv`) present in the cohort directory.",
            "3. Never split repeated patients, donors, or slides across cross-validation folds; never treat single cells or spatial spots as independent donor replicates.",
            "4. Before finalizing results, execute `python3 verify_posterior.py <your_analysis.py>` and resolve **all** deterministic guardrail violations until exit code `0`.",
            "",
            f"## {sec_proto}. Posterior-Ordered Skill Protocols",
        ])
        for idx, sp in enumerate(active_sps, 1):
            tier_lbl, summary = CANONICAL_METADATA.get(sp.slug, ("Core", "Computational oncology skill"))
            role = "PRIMARY" if sp.posterior >= 0.50 else "SECONDARY GUARDRAIL"
            raw_proto = load_skill_protocol(sp.slug)
            proto_body = _strip_yaml_frontmatter(raw_proto) if full_protocols else _extract_concise_protocol(raw_proto, radonc_context=is_radonc)
            md.extend([
                "",
                f"### {sec_proto}.{idx} `{sp.slug}` [{role} | Posterior = {sp.posterior:.2f} | {tier_lbl}]",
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
