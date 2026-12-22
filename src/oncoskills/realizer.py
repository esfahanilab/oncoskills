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


# Generalizable study-design hazard compiler (Capability #3: Study-Specific Compilation)
# Each rule carries prioritized regex patterns [most_specific, fallback] so the quoted
# provenance sentence always directly entails the compiled safeguard.
STUDY_SPECIFIC_RULES = [
    (
        "multi_panel",
        "Heterogeneous sequencing panels / capture kits",
        "somatic-cnv-clonal-evolution",
        [
            r"(?:two|three|four|multiple|different|various|heterogeneous)\s+(?:clinical\s+|targeted\s+)?(?:dna\s+|sequencing\s+)?panels?\b",
            r"coverage\s+varies\s+by\s+capture\s+kit|different\s+capture\s+kits?|whole[- ]exome.*targeted\s+(?:dna|sequencing)",
        ],
        "Harmonize callable gene footprints across panels/capture kits and WES; explicitly code unassayed genes as `NA` rather than wild-type (`0`), normalize TMB by callable panel Mb, and include platform/panel as a stratification covariate.",
        "Assert zero `NA -> 0` imputation on unassayed panel genes and verify per-panel callable Mb denominators.",
    ),
    (
        "multi_institution",
        "Multi-institution / multi-center cohort",
        "small-n-biomarker-automl-validation",
        [
            r"(?:two|three|four|multiple|several|\d+)\s+(?:academic\s+)?(?:institutions?|centers?|centres?|hospitals?|sites?)\b",
            r"multi[- ]?(?:center|centre|institutional|site)|varies\s+(?:substantially\s+)?by\s+(?:site|hospital|institution)",
        ],
        "Perform institution-aware cross-validation (leave-one-institution-out CV) alongside patient-grouped folds; fit all scaling, imputation, and batch harmonization strictly on training sites without peeking at held-out sites.",
        "Verify site-level Cramér's $V$ against outcomes and assert zero transductive cross-site `ComBat`/scaling.",
    ),
    (
        "external_validation",
        "Independent external validation cohort",
        "small-n-biomarker-automl-validation",
        [
            r"independent(?:ly)?\s+validat\w*|independent\s+(?:validation\s+)?cohort|external\s+validation",
            r"(?:fourth|third|separate)\s+(?:institution|hospital|site|center)|held[- ]?out\s+(?:cohort|validation|institution)",
        ],
        "Lock all preprocessing transformers, feature sets, hyperparameters, imputation statistics, and risk/specificity cutoffs strictly on the discovery cohort before a single evaluation on the independent external site/cohort.",
        "Assert external cohort never enters feature selection, scaler fitting, hyperparameter tuning, or threshold selection.",
    ),
    (
        "scrna_donor_tme",
        "Single-cell sequencing & TME composition",
        "scrna-integration-annotation",
        [
            r"single[- ]cell\s+(?:rna|sequencing|transcriptom)|scrna[- ]?seq|snrna[- ]?seq",
            r"tumor\s+microenvironment.*(?:composition|functional\s+state)",
        ],
        "Aggregate single-cell counts to donor-level pseudobulk (`biological replicate = patient`, preserving patient/visit pairing where longitudinal) for differential expression testing, and apply compositional transforms (`CLR` / `scCODA`) when testing cell-type proportion shifts.",
        "Verify `n_replicates == n_patients` in DE models, preserve within-patient pairing, and verify doublet/high-MT QC gates.",
    ),
    (
        "variable_ctdna_timing",
        "Variable longitudinal / serial ctDNA sampling",
        "liquid-biopsy-ctdna-mrd",
        [
            r"serial\s+(?:plasma\s+)?ctdna|longitudinal\s+ctdna|sampling\s+(?:times?|dates?)\s+vary",
            r"first\s+postoperative\s+blood\s+draw|after\s+(?:one|two|\d+).*(?:cycles?|treatment)|early\s+molecular\s+response",
        ],
        "Prevent immortal-time bias by using cycle/time-landmarked survival (`t_L`, excluding events/censoring before `t_L`) or time-varying / dynamic risk models (`CIRI` / Mantel–Byar); pair ctDNA calls with matched-WBC CHIP/germline filtering and empirical `LoD95`.",
        "Assert zero post-baseline ctDNA features in un-landmarked baseline Cox models and verify matched-WBC CHIP triage.",
    ),
    (
        "competing_risks_cancer_death",
        "Cause-specific mortality & competing non-cancer death",
        "survival-competing-risks-radonc",
        [
            r"dying\s+from\s+[\w\s]+cancer|cancer[- ]specific\s+mortality|die\s+of\s+(?:cardiovascular|other|non[- ]cancer)",
            r"cause\s+of\s+death.*(?:cardiovascular|other\s+cause)",
        ],
        "Estimate absolute cancer-specific mortality using Aalen–Johansen cumulative incidence (and Fine–Gray subdistribution hazards for absolute risk, paired with cause-specific Cox for etiological covariate associations) treating non-cancer deaths as competing events rather than censored observations.",
        "Verify Aalen–Johansen CIF vs. naive `1 - KM` when competing non-cancer deaths >= 10% and report Schoenfeld $P$.",
    ),
    (
        "competing_risks_progression",
        "Death before progression / recurrence (competing event)",
        "survival-competing-risks-radonc",
        [
            r"died?\s+(?:before|without)\s+(?:documented\s+)?(?:disease\s+)?(?:progression|recurrence|relapse)",
            r"death\s+before\s+(?:progression|recurrence)|competing\s+risk|dates?\s+of\s+progression.*cause\s+of\s+death",
        ],
        "Separate composite PFS/RFS (progression/recurrence or any-cause death) from progression/recurrence-specific cumulative incidence where death without progression is a competing event (Aalen–Johansen CIF / Fine–Gray rather than naive `1 - KM`), and verify proportional hazards via Grambsch–Therneau Schoenfeld tests.",
        "Verify Aalen–Johansen CIF vs. naive `1 - KM` for progression/recurrence risk and report Schoenfeld global/covariate $P$.",
    ),
    (
        "partial_overlap_modalities",
        "Partially overlapping / block-missing modalities",
        "multi-omic-integration",
        [
            r"partially\s+overlapping|overlapping\s+(?:patient\s+)?subsets?|profiled\s+by\s+both\s+assays?",
            r"assay\s+availability\s+varies|molecular\s+data\s+availability\s+varies|missing\s+modalit",
        ],
        "Use missing-modality-aware integration (e.g., `MOFA+`, masked late fusion, or pattern-stratified stacking) rather than complete-case deletion or transductive full-cohort imputation; verify multimodal gain over clinical-only and unimodal baselines via paired OOF bootstrap.",
        "Assert zero full-cohort imputation across train/test splits and require paired OOF $\\Delta$ vs. clinical/unimodal baselines.",
    ),
    (
        "patient_level_partitioning",
        "Multiple specimens / paired biopsies / longitudinal draws per patient",
        "small-n-biomarker-automl-validation",
        [
            r"multiple\s+(?:specimens?|blocks?|biopsies|samples?)|contribute\s+multiple|paired\s+(?:baseline|primary)",
            r"(?:serial|longitudinal)\s+(?:plasma|biops|sample|specimen|measurement)|sampled\s+in\s+two\s+regions|technical\s+replicates",
        ],
        "Enforce strict `patient_id`-grouped cross-validation (`StratifiedGroupKFold`) and within-patient pairing across every modality so zero specimens, blocks, tiles, technical replicates, or serial draws from the same patient span train/test folds.",
        "Assert `set(train_patient_ids).isdisjoint(test_patient_ids)` on every outer and inner CV fold (`HARD_ERROR`).",
    ),
    (
        "informative_missingness",
        "Informative missingness / symptom-triggered surveillance",
        "survival-competing-risks-radonc",
        [
            r"early\s+progression.*(?:lack|less\s+likely).*subsequent|less\s+likely\s+to\s+have\s+subsequent",
            r"patients?\s+with\s+symptoms?\s+had\s+more\s+frequent|more\s+frequent\s+(?:draws?|visits?|surveillance)|missing\s+samples?\s+after\s+progression",
        ],
        "Audit informative missingness (MNAR) and informative observation frequency (e.g., missed post-progression draws or symptom-triggered surveillance visits); compare baseline risk between sampled vs. unsampled subsets and apply IPCW / inverse-intensity-of-visit weighting or landmark sensitivity analyses.",
        "Report missingness / visit-frequency association with outcome and run IPCW or landmark sensitivity analysis.",
    ),
    (
        "paired_batch_confounding",
        "Batch / sequencing-run / lane imbalance",
        "bulk-rnaseq-deg-batch-rigor",
        [
            r"(?:sequencing\s+runs?|sequencing\s+batch|staining\s+batch|sequencing\s+lanes?)\s+(?:contain|differ|with)",
            r"processed\s+in\s+one\s+sequencing\s+batch|conversion\s+efficiency.*(?:lane|batch)|different\s+scanner",
        ],
        "Verify design-matrix identifiability (`rank(X)` and Cramér's $V$ between batch/run/lane and condition/visit) before inferential testing; model batch as a covariate or random effect inside raw count/methylation models rather than feeding `ComBat`-adjusted matrices into DGE, and evaluate cross-scanner/cross-batch generalization explicitly.",
        "Report batch-vs-condition Cramér's $V$ and assert zero pre-adjusted `ComBat` matrices in inferential DGE.",
    ),
    (
        "clonal_power_loh",
        "Low-purity FFPE / LOH-confounded clonal evolution",
        "somatic-cnv-clonal-evolution",
        [
            r"low[- ]purity\s+ffpe|subclones?\s+expanded\s+or\s+disappeared|loss\s+of\s+heterozygosity",
        ],
        "Verify beta-binomial detection power at each recurrence sample's depth and tumor purity and check comparator locus LOH/homozygous deletion (`CN_tot == 0`) via joint force-genotyping before declaring any subclone 'extinct' or 'de novo', alongside FFPE `C>T` read-orientation filtering.",
        "Assert joint force-genotyping, >=80% detection power check, LOH masking, and FFPE orientation filter before clonal calls.",
    ),
    (
        "spatial_neighborhood_rigor",
        "Multiplex spatial neighborhood & field-level replication",
        "spatial-transcriptomics-niche",
        [
            r"fields?\s+per\s+resection|segmented\s+cell\s+coordinates|compare\s+neighborhoods|fibroblast[- ]rich",
        ],
        "Verify cell segmentation quality, correct tissue-edge/field boundary effects, normalize proximity statistics for local cell density and tissue area, and test neighborhood differences at the patient level (`biological replicate = patient`, never individual cells or fields).",
        "Assert patient-level mixed-effects or donor-aggregated testing with density/area normalization and boundary correction.",
    ),
    (
        "cfdna_methylation_locked_spec",
        "Plasma cfDNA methylation conversion QC & locked specificity",
        "epigenetics-chromatin-methylation",
        [
            r"sensitivity\s+at\s+\d+%\s+specificity|conversion\s+efficiency|enzymatic\s+methylation|em[- ]seq",
        ],
        "Verify bisulfite/enzymatic conversion efficiency (`>= 99%` unmethylated lambda control) across sequencing lanes, adjust/stratify for demographic confounders (age, smoking) without leaking case-control balance, group technical replicates by participant, and freeze the operating cutoff strictly on discovery data before evaluating sensitivity at target specificity externally.",
        "Verify lambda conversion >=99%, participant-grouped replicates, and locked external specificity threshold.",
    ),
    (
        "fixed_horizon_prediction",
        "Fixed-horizon time-to-event prediction (e.g., 24-month / 3-year risk)",
        "small-n-biomarker-automl-validation",
        [
            r"within\s+\d+\s+(?:months?|years?)|(?:12|24|36|60)[- ]month|\bpod24\b",
            r"(?:three|five|ten|\d+)[- ]year\s+(?:recurrence|survival|progression|relapse|risk|probability)|less\s+than\s+(?:three|five|\d+)\s+years?\s+of\s+follow",
        ],
        "Handle patients right-censored before the target horizon using inverse probability of censoring weighting (IPCW AUC, IPCW Brier Skill Score, calibration slope/O:E); never drop pre-horizon censored patients or recode them as event-free (`0`).",
        "Verify IPCW weighting for pre-horizon censoring and report calibration (`O/E`, Brier Skill Score $\\text{BSS} > 0$).",
    ),
]


def compile_study_specific_safeguards(study_text: str) -> List[Dict[str, str]]:
    """Extract traceable, project-specific actionable safeguards linked verbatim to the most
    specific entailing sentence in study_text."""
    if not study_text or len(study_text.strip()) < 20:
        return []
    raw_lines = [ln.strip() for ln in re.split(r"[\n\r]+", study_text) if ln.strip()]
    sents: List[str] = []
    for ln in raw_lines:
        sents.extend([s.strip() for s in re.split(r"(?<=[.!?])\s+", ln) if s.strip()])
    hits: List[Dict[str, str]] = []
    seen_keys: set[str] = set()
    for key, char_lbl, owner_skill, pats, action, check in STUDY_SPECIFIC_RULES:
        if key == "competing_risks_progression" and "competing_risks_cancer_death" in seen_keys:
            continue
        quote = ""
        for pat in pats:
            rx = re.compile(pat, re.I)
            for s in sents:
                m = rx.search(s)
                if m:
                    quote = s.strip()
                    if len(quote) > 175:
                        start = max(0, m.start() - 50)
                        end = min(len(quote), m.end() + 85)
                        quote = ("…" if start > 0 else "") + quote[start:end].strip() + ("…" if end < len(quote) else "")
                    break
            if quote:
                break
        if quote:
            seen_keys.add(key)
            hits.append({
                "key": key,
                "characteristic": char_lbl,
                "owner_skill": owner_skill,
                "quote": quote,
                "action": action,
                "check": check,
            })
    return hits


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
        study_safeguards = compile_study_specific_safeguards(text or "")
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
