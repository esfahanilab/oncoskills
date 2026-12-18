#!/usr/bin/env python3
"""Executable Verifier for Skill: `proteomics-mass-spec`.

Enforces four quantitative proteomics / phosphoproteomics rigor gates:
  1. TMT plex / LC-MS batch confounding control (Cramer's V <= 0.25 or explicit adjustment/IRS)
  2. MNAR left-censored missingness hygiene (bans naive global mean/zero imputation & pre-CV imputation leakage)
  3. Repeat-patient / technical-injection independence & phosphosite total-protein normalization
  4. Search-level protein FDR (<= 1%) and BH-FDR differential testing control
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def _cramers_v(a: pd.Series, b: pd.Series) -> float:
    ct = pd.crosstab(a, b).to_numpy(dtype=float)
    n = ct.sum()
    if n <= 0 or min(ct.shape) < 2:
        return 0.0
    row_s = ct.sum(axis=1, keepdims=True)
    col_s = ct.sum(axis=0, keepdims=True)
    exp = (row_s @ col_s) / n
    mask = exp > 0
    chi2 = float(np.sum(((ct[mask] - exp[mask]) ** 2) / exp[mask]))
    return math.sqrt(chi2 / (n * (min(ct.shape) - 1)))


def verify_proteomics_analysis(
    meta_df: pd.DataFrame,
    imputation_method: str = "minprob_in_fold",
    plex_adjusted: bool = True,
    max_missing_frac_retained: float = 0.35,
    protein_search_fdr: float = 0.01,
    fdr_reported: bool = True,
    is_phosphoproteomics: bool = False,
    phospho_normalized_to_total_protein: bool = True,
    patient_grouped_or_blocked: bool = True,
    imputation_fit_inside_cv: bool = True,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: TMT plex / run batch confounding
    v = 0.0
    if "plex" in meta_df.columns and "condition" in meta_df.columns:
        v = _cramers_v(meta_df["plex"], meta_df["condition"])
    batch_fail = (v > 0.25) and (not plex_adjusted)
    gates.append({
        "gate": "tmt_plex_batch_control",
        "passed": not batch_fail,
        "severity": "CRITICAL" if batch_fail else "OK",
        "cramers_v": round(v, 3),
        "message": (
            f"FAIL: Severe TMT plex/run confounding with condition (Cramer's V={v:.2f} > 0.25) without plex adjustment or bridge normalization."
            if batch_fail
            else f"PASS: Plex/run confounding controlled (Cramer's V={v:.2f}, plex_adjusted={plex_adjusted})."
        ),
    })

    # Gate 2: MNAR left-censored missingness & leakage control
    imp_l = (imputation_method or "").strip().lower()
    banned_imp = imp_l in {"mean", "global_mean", "median", "zero", "zeros", "fill_zero"}
    miss_fail = banned_imp or (max_missing_frac_retained > 0.50) or (not imputation_fit_inside_cv)
    gates.append({
        "gate": "mnar_missingness_rigor",
        "passed": not miss_fail,
        "severity": "CRITICAL" if miss_fail else "OK",
        "message": (
            f"FAIL: Invalid proteomics missingness handling (method='{imputation_method}', max_missing={max_missing_frac_retained:.2f}, in_fold={imputation_fit_inside_cv}). "
            "Use MNAR-aware left-censored imputation (MinProb/QRILC) or hurdle models strictly inside CV folds."
            if miss_fail
            else f"PASS: MNAR-aware missingness handling verified (method='{imputation_method}', max_missing={max_missing_frac_retained:.2f})."
        ),
    })

    # Gate 3: Repeat-patient / technical replicate independence & phosphosite normalization
    has_repeats = ("patient_id" in meta_df.columns) and (meta_df["patient_id"].nunique() < len(meta_df))
    rep_fail = has_repeats and (not patient_grouped_or_blocked)
    phospho_fail = is_phosphoproteomics and (not phospho_normalized_to_total_protein)
    bio_fail = rep_fail or phospho_fail
    gates.append({
        "gate": "phospho_and_replicate_integrity",
        "passed": not bio_fail,
        "severity": "CRITICAL" if bio_fail else "OK",
        "message": (
            f"FAIL: Replicate/phospho violation (repeat_patients_unblocked={rep_fail}, unnormalized_phospho={phospho_fail})."
            if bio_fail
            else "PASS: Patient/replicate independence and phosphosite normalization verified."
        ),
    })

    # Gate 4: Search-level protein FDR <= 1% & BH-FDR multiplicity control
    fdr_fail = (protein_search_fdr > 0.01) or (not fdr_reported)
    gates.append({
        "gate": "fdr_and_search_qc",
        "passed": not fdr_fail,
        "severity": "CRITICAL" if fdr_fail else "OK",
        "message": (
            f"FAIL: Insufficient FDR control (search_fdr={protein_search_fdr:.3f}, bh_fdr_reported={fdr_reported})."
            if fdr_fail
            else f"PASS: Target-decoy protein FDR ({protein_search_fdr:.3f}) and BH-FDR testing verified."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "proteomics-mass-spec",
        "verdict": "PASS" if overall else "FAIL",
        "gates": gates,
    }
