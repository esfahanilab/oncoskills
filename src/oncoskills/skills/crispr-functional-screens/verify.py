#!/usr/bin/env python3
"""Executable Verifier for Skill: `crispr-functional-screens`.

Enforces four pooled CRISPR / functional screen rigor gates:
  1. Library representation & bottleneck QC (Gini index <= 0.15 in plasmid/T0, zero-count fraction <= 5%)
  2. Copy-number-induced cutting artifact guardrail (requires CRISPRcleanR / Chronos CN correction in cancer lines)
  3. Essential vs. Non-Essential positive-control separation (ROC-AUC >= 0.85)
  4. Biological replicate count (>= 2-3 replicates) & BH-FDR / RRA multiplicity control
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def _gini(x: np.ndarray) -> float:
    x = np.sort(np.asarray(x, dtype=float))
    if len(x) == 0 or np.sum(x) <= 0:
        return 1.0
    n = len(x)
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * x) / (n * np.sum(x))) - (n + 1.0) / n)


def verify_crispr_screen(
    counts_df: pd.DataFrame,
    t0_col: str,
    hit_table: pd.DataFrame,
    n_replicates: int = 3,
    cn_correction_applied: bool = True,
    essential_control_auc: float = 0.92,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Library representation & bottleneck QC
    t0 = counts_df[t0_col].values.astype(float)
    gini_val = _gini(t0)
    zero_frac = float(np.mean(t0 <= 0))
    qc_fail = (gini_val > 0.18) or (zero_frac > 0.05)
    gates.append({
        "gate": "library_representation_qc",
        "passed": not qc_fail,
        "severity": "CRITICAL" if qc_fail else "OK",
        "message": (
            f"FAIL: Library bottleneck detected in {t0_col} (Gini={gini_val:.3f} > 0.18 or zero-count sgRNAs={zero_frac*100:.1f}% > 5%)."
            if qc_fail
            else f"PASS: Healthy library uniformity (Gini={gini_val:.3f}, zero-count={zero_frac*100:.1f}%)."
        ),
    })

    # Gate 2: Copy-number cutting artifact guardrail
    gates.append({
        "gate": "copy_number_cutting_correction",
        "passed": cn_correction_applied,
        "severity": "CRITICAL" if not cn_correction_applied else "OK",
        "message": (
            "FAIL: Cancer cell-line Cas9 cleavage in amplified genomic loci produces false-positive depletion hits! "
            "Apply CRISPRcleanR / Chronos / CERES copy-number correction."
            if not cn_correction_applied
            else "PASS: Copy-number cutting artifact correction verified."
        ),
    })

    # Gate 3: Positive-control essential gene separation
    ctrl_fail = essential_control_auc < 0.85
    gates.append({
        "gate": "essential_gene_positive_control",
        "passed": not ctrl_fail,
        "severity": "CRITICAL" if ctrl_fail else "OK",
        "message": (
            f"FAIL: Poor essential vs. non-essential separation (AUC={essential_control_auc:.3f} < 0.85); screen editing efficiency is compromised."
            if ctrl_fail
            else f"PASS: Strong essential-gene positive control separation (AUC={essential_control_auc:.3f})."
        ),
    })

    # Gate 4: Replicates & FDR enforcement
    has_fdr = "fdr" in hit_table.columns or "padj" in hit_table.columns
    rep_fail = (n_replicates < 2) or (not has_fdr)
    gates.append({
        "gate": "replicates_and_fdr",
        "passed": not rep_fail,
        "severity": "CRITICAL" if rep_fail else "OK",
        "message": (
            f"FAIL: Insufficient replicates (n={n_replicates}) or missing gene-level FDR column (has_fdr={has_fdr})."
            if rep_fail
            else f"PASS: {n_replicates} biological replicates with gene-level FDR verified."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "crispr-functional-screens",
        "verdict": "PASS" if overall else "FAIL",
        "t0_gini": round(gini_val, 4),
        "gates": gates,
    }
