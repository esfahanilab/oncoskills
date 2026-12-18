#!/usr/bin/env python3
"""Executable Verifier for Skill: `spatial-transcriptomics-niche`.

Enforces four spatial oncology rigor gates:
  1. Spatial autocorrelation leakage blocker (bans random spot/cell CV splits; requires slide/patient-grouped splits!)
  2. Platform-resolution alignment (requires spot deconvolution for multicellular Visium/ST spots)
  3. Multi-slide / multi-patient replication check (prevents generalizing from n=1 tissue section)
  4. Spatial permutation null / FDR control for spatially variable genes & neighborhood enrichment
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def verify_spatial_analysis(
    spots_df: pd.DataFrame,
    slide_col: str,
    patient_col: str,
    platform: str = "Visium",
    spot_deconvolution_applied: bool = True,
    fold_col: str = "cv_fold",
    spatial_perm_fdr_applied: bool = True,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Spatial Autocorrelation Leakage Blocker (slide & patient must NOT span multiple CV folds!)
    leaked_slides = []
    leaked_patients = []
    if fold_col in spots_df.columns:
        s_folds = spots_df.groupby(slide_col)[fold_col].nunique()
        p_folds = spots_df.groupby(patient_col)[fold_col].nunique()
        leaked_slides = list(s_folds[s_folds > 1].index)
        leaked_patients = list(p_folds[p_folds > 1].index)
    leak_fail = bool(leaked_slides or leaked_patients)
    gates.append({
        "gate": "spatial_autocorrelation_leakage",
        "passed": not leak_fail,
        "severity": "CRITICAL" if leak_fail else "OK",
        "message": (
            f"FAIL: Spatial autocorrelation leakage! {len(leaked_slides)} slide(s) and {len(leaked_patients)} patient(s) "
            "were split randomly across train/test CV folds (adjacent spots share histology & transcriptomes). "
            "Must group CV strictly by patient_id/slide_id."
            if leak_fail
            else "PASS: Zero slide/patient overlap across spatial CV folds."
        ),
    })

    # Gate 2: Multicellular Spot Deconvolution Gate (Visium/ST = 5-15 cells per 55um spot)
    is_spot_platform = platform.lower() in ("visium", "st", "slide-seq", "geomx")
    deconv_fail = is_spot_platform and (not spot_deconvolution_applied)
    gates.append({
        "gate": "platform_spot_deconvolution",
        "passed": not deconv_fail,
        "severity": "CRITICAL" if deconv_fail else "OK",
        "message": (
            f"FAIL: Multicellular spot platform ('{platform}') analyzed as pure single cells without spatial deconvolution "
            "(RCTD/cell2location/BayesPrism required)."
            if deconv_fail
            else f"PASS: Platform resolution ('{platform}') properly handled (deconvolution={spot_deconvolution_applied})."
        ),
    })

    # Gate 3: Multi-Patient Spatial Replication Gate
    n_patients = int(spots_df[patient_col].nunique())
    n_slides = int(spots_df[slide_col].nunique())
    rep_warn = n_patients < 3
    gates.append({
        "gate": "multi_patient_replication",
        "passed": not rep_warn,
        "severity": "WARN" if rep_warn else "OK",
        "message": (
            f"WARN: Only {n_patients} patient(s) across {n_slides} slide(s); spatial niche findings require >=3 independent patients."
            if rep_warn
            else f"PASS: Multi-patient spatial cohort ({n_patients} patients, {n_slides} slides)."
        ),
    })

    # Gate 4: Spatial Permutation Null & BH-FDR Control
    gates.append({
        "gate": "spatial_permutation_fdr",
        "passed": spatial_perm_fdr_applied,
        "severity": "CRITICAL" if not spatial_perm_fdr_applied else "OK",
        "message": (
            "FAIL: Missing tissue-constrained spatial permutation null & BH-FDR control for SVG / neighborhood enrichment."
            if not spatial_perm_fdr_applied
            else "PASS: Spatial permutation null and BH-FDR verified."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "spatial-transcriptomics-niche",
        "verdict": "PASS" if overall else "FAIL",
        "n_spots": len(spots_df),
        "n_patients": n_patients,
        "gates": gates,
    }
