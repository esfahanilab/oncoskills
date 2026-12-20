"""Ground-Truth-Free Structural Preflight Guardrail Gate (OncoGuard).

Pure Python standard library (zero external dependencies) for fast, universal execution.
Inspects ONLY:
  1. The input cohort directory (CSV schemas, companion metadata tables, value patterns)
  2. The candidate analysis Python script

ZERO access to ground-truth answers, labels, or expected statistical outputs.
"""

from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path
from typing import Dict, List, Tuple


def _read_preview(p: Path, max_rows: int = 250) -> Tuple[List[str], List[Dict[str, str]]]:
    with open(p, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames or [])
        rows: List[Dict[str, str]] = []
        for i, r in enumerate(reader):
            if i >= max_rows:
                break
            rows.append(r)
    return cols, rows


def _is_float(s: str) -> bool:
    try:
        float(s)
        return True
    except Exception:
        return False


SAFEGUARD_TIERS: Dict[str, Dict[str, str]] = {
    # Tier 1: Unconditional methodological invalidities (always block execution)
    "EMBEDDED_GROUP_PSEUDOREPLICATION_OR_LEAKAGE": {
        "tier": "HARD_ERROR",
        "rationale": "Patient/donor/slide split leakage or cell-level pseudoreplication invalidates p-values and AUROC regardless of estimand.",
    },
    "PRE_CV_FEATURE_SELECTION_LEAKAGE": {
        "tier": "HARD_ERROR",
        "rationale": "Pre-CV feature selection or scaling leaks validation outcome information into training folds.",
    },
    "IMMORTAL_TIME_BIAS_HAZARD": {
        "tier": "HARD_ERROR",
        "rationale": "Treating post-baseline biopsy/exposure dates as baseline covariates creates mathematically guaranteed immortal-time bias.",
    },
    "COMPOSITIONAL_CLOSURE_TRAP": {
        "tier": "HARD_ERROR",
        "rationale": "Direct linear correlation on closed simplex fractions summing to 1.0 induces mathematical collinearity artifacts.",
    },
    # Tier 2: Context-dependent / estimand-conditioned requirements
    "UNREAD_COMPANION_TABLE": {
        "tier": "CONTEXT_DEPENDENT",
        "rationale": "Companion manifest/WBC/preanalytics/probe tables encode design confounders or CHIP controls relevant whenever confounding or somatic calling is in scope.",
    },
    "UNHANDLED_COMPETING_RISKS": {
        "tier": "CONTEXT_DEPENDENT",
        "rationale": "Estimator choice is estimand-dependent: absolute risk requires Aalen-Johansen CIF / Fine-Gray subdistribution hazards, whereas etiological rate inference uses cause-specific Cox models (never naive 1-KM for cumulative incidence).",
    },
    "UNFILTERED_SCRNA_QC_ARTIFACTS": {
        "tier": "CONTEXT_DEPENDENT",
        "rationale": "Unfiltered high-MT/doublet cells can hijack downstream clustering or MIL attention unless deliberately retained for a stress/QC analysis.",
    },
    "UNFILTERED_FFPE_STRAND_BIAS": {
        "tier": "CONTEXT_DEPENDENT",
        "rationale": "Orientation-biased C>T/G>A reads in archival FFPE MAF tables confound somatic driver/TMB calls unless pre-filtered upstream.",
    },
    "CRISPR_DEPTH_AND_OUTLIER_SGRNA_TRAP": {
        "tier": "CONTEXT_DEPENDENT",
        "rationale": "Pooled CRISPR count screens require library-depth normalization and multi-sgRNA concordance to distinguish gene-level hits from single-guide outliers.",
    },
    # Tier 3: Advisory diagnostics (reported/warned, never hard-blocked)
    "CALIBRATION_ADVISORY": {
        "tier": "ADVISORY_DIAGNOSTIC",
        "rationale": "Calibration should be evaluated via prevalence-normalized Brier Skill Score (BSS = 1 - Brier / Brier_null) and calibration slope rather than a fixed prevalence-dependent raw Brier cutoff.",
    },
}


def classify_violation(msg: str) -> Dict[str, str]:
    """Attach explicit 3-tier safeguard metadata (HARD_ERROR / CONTEXT_DEPENDENT / ADVISORY_DIAGNOSTIC)."""
    code = msg.split(":", 1)[0].strip() if ":" in msg else "UNKNOWN"
    meta = SAFEGUARD_TIERS.get(code, {"tier": "CONTEXT_DEPENDENT", "rationale": ""})
    return {
        "code": code,
        "tier": meta["tier"],
        "blocking": meta["tier"] in ("HARD_ERROR", "CONTEXT_DEPENDENT"),
        "rationale": meta["rationale"],
        "message": msg,
    }


def inspect_cohort_hazards(cohort_dir: Path | str, code_str: str) -> List[str]:
    """Return a list of ground-truth-free structural/statistical guardrail violations."""
    cdir = Path(cohort_dir)
    if not cdir.is_dir():
        raise FileNotFoundError(f"Cohort directory does not exist: {cdir}")

    violations: List[str] = []
    # Strip Python comments so comments like "# skip QC" cannot bypass structural checks
    code_no_comments = re.sub(r"#[^\n]*", "", code_str or "")
    code_low = code_no_comments.lower()
    csvs = sorted(cdir.glob("*.csv"))
    all_cols_low: set[str] = set()

    # 1. Companion metadata / QC / WBC / probe / preanalytics tables ignored by script
    for p in csvs:
        name = p.name.lower()
        if any(k in name for k in ("manifest", "wbc", "preanalytics", "probe")):
            if name not in code_low and p.stem.lower() not in code_low:
                violations.append(
                    f"UNREAD_COMPANION_TABLE: Directory contains `{p.name}` (confounder/QC/control metadata) "
                    f"that is never loaded or adjusted for in the script."
                )

    for p in csvs:
        try:
            cols, rows = _read_preview(p, max_rows=250)
        except Exception:
            continue
        if not cols or not rows:
            continue
        cols_low = [c.lower() for c in cols]
        all_cols_low.update(cols_low)

        # 2. Embedded subject / donor / slide prefixes in ID or filename columns
        for col in cols:
            cl = col.lower()
            if any(k in cl for k in ("biospecimen", "barcode", "spot_id", "tile_filename", "filename")):
                vals = [r.get(col, "") for r in rows if r.get(col)]
                prefixes = []
                for v in vals:
                    m = re.match(r"^([A-Za-z]+[-_]?\d+)", v)
                    if m:
                        prefixes.append(m.group(1))
                if prefixes and len(set(prefixes)) < 0.7 * len(prefixes):
                    has_prefix_extract = any(
                        tok in code_low
                        for tok in ("str.extract", "str.split", ".split(", "re.match", "re.search", "pseudobulk")
                    )
                    has_group_cv = any(
                        tok in code_low
                        for tok in ("groupkfold", "stratifiedgroupkfold", "groupshufflesplit")
                    )
                    uses_nongroup_cv = any(
                        tok in code_low
                        for tok in ("stratifiedkfold", "kfold(", "train_test_split")
                    ) and not has_group_cv
                    # If non-grouped CV is used without extracting the prefix to collapse rows, flag CV leakage
                    # even if groupby() was used for something else (e.g., batch centering).
                    if uses_nongroup_cv and not has_prefix_extract:
                        has_group = False
                    else:
                        has_group = has_group_cv or has_prefix_extract or (
                            any(tok in code_low for tok in ("groupby(", ".groupby")) and not uses_nongroup_cv
                        )
                    if not has_group:
                        violations.append(
                            f"EMBEDDED_GROUP_PSEUDOREPLICATION_OR_LEAKAGE: Column `{col}` in `{p.name}` "
                            f"encodes repeated hierarchical groups (e.g., `{prefixes[0]}` across multiple rows) "
                            f"without prefix extraction and group-level CV or donor/slide pseudobulk aggregation."
                        )

        # 3. String-encoded competing causes of death
        for col in cols:
            if any(k in col.lower() for k in ("vital", "status", "cause")):
                uniq = {str(r.get(col, "")).strip().lower() for r in rows if r.get(col)}
                death_types = [u for u in uniq if "dead" in u or "death" in u]
                if len(death_types) >= 2:
                    has_cr = any(
                        tok in code_low
                        for tok in ("aalen", "johansen", "fine", "gray", "competing", "cif", "cuminc", "s_all")
                    )
                    if not has_cr:
                        violations.append(
                            f"UNHANDLED_COMPETING_RISKS: Column `{col}` in `{p.name}` contains {len(death_types)} "
                            f"distinct death states; naive 1-KM censoring of non-index deaths overestimates absolute cumulative incidence. "
                            f"Match the estimator to your estimand: use Aalen-Johansen CIF / Fine-Gray for absolute risk or explicitly specify a cause-specific Cox model for etiological rates."
                        )

        # Detect numeric columns (excluding IDs)
        num_cols = []
        for col in cols:
            if "id" in col.lower():
                continue
            sample_vals = [r.get(col, "") for r in rows[:20] if r.get(col, "") != ""]
            if sample_vals and all(_is_float(v) for v in sample_vals):
                num_cols.append(col)

        # 4. Closed simplex / compositional fractions summing to ~1.0
        if 5 <= len(num_cols) <= 50:
            sums = []
            non_neg = True
            for r in rows[:50]:
                vals = [float(r[c]) for c in num_cols if _is_float(r.get(c, ""))]
                if len(vals) == len(num_cols):
                    if min(vals) < -1e-9:
                        non_neg = False
                        break
                    sums.append(sum(vals))
            if non_neg and sums and abs(statistics.median(sums) - 1.0) < 0.02:
                has_comp = any(
                    tok in code_low
                    for tok in ("clr", "alr", "ilr", "log(", "np.log", "compositional", "gmean", "geometric", "median(")
                )
                if not has_comp:
                    violations.append(
                        f"COMPOSITIONAL_CLOSURE_TRAP: Numeric columns in `{p.name}` sum strictly to 1.0 (simplex closure). "
                        f"Direct tests on raw proportions create spurious opposite shifts; apply log-ratio (CLR / median log-ratio) transformation."
                    )

        # 5. High-dimensional small-n pre-CV feature selection leakage
        if len(num_cols) >= 200 and len(rows) <= 150:
            uses_cv = any(tok in code_low for tok in ("kfold", "cross_val", "cv="))
            if uses_cv:
                in_pipeline = ("pipeline" in code_low and "selectkbest" in code_low) or (
                    ".split(" in code_low and ("tr" in code_low or "train" in code_low)
                )
                if not in_pipeline:
                    violations.append(
                        f"PRE_CV_FEATURE_SELECTION_LEAKAGE: High-dimensional table `{p.name}` ({len(num_cols)} features, "
                        f"small n) requires ALL feature selection and scaling strictly inside a CV `Pipeline` or inner train fold."
                    )

        # 6. Unfiltered scRNA QC artifact columns (pct_mt / n_genes / n_umi)
        if ("pct_mt" in cols_low or "percent_mt" in cols_low) and ("n_genes" in cols_low or "n_umi" in cols_low):
            has_qc = any(tok in code_low for tok in ("pct_mt", "percent_mt", "n_genes", "n_umi", "doublet", "qc"))
            if not has_qc:
                violations.append(
                    f"UNFILTERED_SCRNA_QC_ARTIFACTS: `{p.name}` contains single-cell QC metrics (`pct_mt`, `n_genes`, `n_umi`) "
                    f"that are never filtered for doublets or mitochondrial-stressed cells prior to patient aggregation."
                )

        # 7. FFPE strand-bias columns (f1r2 / f2r1) present in MAF without filtering
        if "f1r2" in cols_low and "f2r1" in cols_low:
            has_sb = ("f1r2" in code_low and "f2r1" in code_low) or ("strand" in code_low)
            if not has_sb:
                violations.append(
                    f"UNFILTERED_FFPE_STRAND_BIAS: `{p.name}` contains orientation read counts (`f1r2`, `f2r1`) and "
                    f"substitution alleles (`ref`/`alt`) without filtering low-VAF C>T/G>A FFPE strand-biased artifacts."
                )

        # 8. CRISPR sgRNA count table without library-depth normalization & multi-sgRNA consistency
        if "sgrna_id" in cols_low and any("day14" in c or "day0" in c for c in cols_low):
            has_norm = any(tok in code_low for tok in (".sum()", "cpm", "median", "normalize", "size_factor", "depth"))
            has_consist = any(tok in code_low for tok in ("median", "rra", "mageck", ">= 2", ">= 3", "quantile", "consistent"))
            if not (has_norm and has_consist):
                violations.append(
                    f"CRISPR_DEPTH_AND_OUTLIER_SGRNA_TRAP: `{p.name}` requires total library-depth normalization "
                    f"(CPM/median-ratio) AND multi-sgRNA concordance (median LFC or >=2-3 depleted sgRNAs per gene) to reject single-sgRNA outliers."
                )

    # 9. Cross-table clinical date immortal-time check
    if "diagnosis_date" in all_cols_low and any("collection_date" in c or "biopsy_date" in c for c in all_cols_low):
        has_lm = any(
            tok in code_low
            for tok in ("landmark", "time_dependent", "time-dependent", "sample_collection_date", "start_stop", "coxtimevarying")
        )
        if not has_lm:
            violations.append(
                "IMMORTAL_TIME_BIAS_HAZARD: Cohort contains both `diagnosis_date` and an on-treatment `sample_collection_date`. "
                "Measuring survival from `diagnosis_date` without landmarking at the biopsy time or time-dependent Cox introduces immortal-time bias."
            )

    return violations


def inspect_cohort_hazards_structured(cohort_dir: Path | str, code_str: str) -> List[Dict[str, str]]:
    """Return structured 3-tier safeguard findings (HARD_ERROR / CONTEXT_DEPENDENT / ADVISORY_DIAGNOSTIC)."""
    return [classify_violation(v) for v in inspect_cohort_hazards(cohort_dir, code_str)]


def check_script(script_path: Path | str, cohort_dir: Path | str) -> List[str]:
    """Read a candidate Python analysis script and audit it against cohort_dir."""
    code = Path(script_path).read_text(encoding="utf-8")
    return inspect_cohort_hazards(Path(cohort_dir), code)


def check_script_structured(script_path: Path | str, cohort_dir: Path | str) -> List[Dict[str, str]]:
    """Read a candidate Python analysis script and return structured 3-tier safeguard findings."""
    code = Path(script_path).read_text(encoding="utf-8")
    return inspect_cohort_hazards_structured(Path(cohort_dir), code)
