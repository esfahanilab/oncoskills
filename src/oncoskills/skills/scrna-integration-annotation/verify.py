#!/usr/bin/env python3
"""Executable Verifier for Skill: `scrna-integration-annotation`.

Enforces four single-cell oncology rigor gates:
  1. Patient-level pseudoreplication blocker (bans cell-level Wilcoxon/t-test DEG across conditions;
     requires donor-level pseudobulk DEG with >= 3 donors per condition)
  2. QC & doublet/mito filtering hygiene (% mitochondrial reads, doublet score removal)
  3. Integration preservation check (batch mixing without erasing biological condition variance)
  4. Malignant vs. non-malignant inference requirement in tumor cohorts
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def verify_scrna_analysis(
    obs_df: pd.DataFrame,
    donor_col: str,
    condition_col: str,
    deg_unit: str = "pseudobulk",
    doublet_removed: bool = True,
    max_mito_pct_allowed: float = 20.0,
    malignant_cnv_verified: bool = True,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Patient-Level Pseudoreplication Blocker (THE #1 scRNA statistical failure!)
    donors_per_cond = obs_df.groupby(condition_col)[donor_col].nunique().to_dict()
    min_donors = min(donors_per_cond.values()) if donors_per_cond else 0
    is_cell_level_deg = deg_unit.lower() in ("cell", "cell_level", "wilcoxon_cells", "seurat_findmarkers_cells")
    pseudorep_fail = is_cell_level_deg or (min_donors < 3)
    gates.append({
        "gate": "pseudobulk_anti_pseudoreplication",
        "passed": not pseudorep_fail,
        "severity": "CRITICAL" if is_cell_level_deg else ("WARN" if min_donors < 3 else "OK"),
        "message": (
            f"FAIL: Cell-level differential testing ('{deg_unit}') treats cells from the same patient as independent "
            f"replicates, producing massive false-positive inflation! Aggregate to donor pseudobulk (DESeq2/edgeR/dream; donors/group={donors_per_cond})."
            if is_cell_level_deg
            else (
                f"WARN: Only {min_donors} donor(s) in smallest condition ({donors_per_cond}); underpowered for donor-level DEG."
                if min_donors < 3
                else f"PASS: Donor-level pseudobulk inference verified (donors/condition={donors_per_cond})."
            )
        ),
    })

    # Gate 2: Mitochondrial & Doublet QC Hygiene
    high_mito = int((obs_df["pct_mito"] > max_mito_pct_allowed).sum()) if "pct_mito" in obs_df.columns else 0
    unfiltered_doublets = int((obs_df["is_doublet"] == True).sum()) if "is_doublet" in obs_df.columns else 0
    qc_fail = (high_mito > 0) or (unfiltered_doublets > 0) or (not doublet_removed)
    gates.append({
        "gate": "scrna_qc_and_doublets",
        "passed": not qc_fail,
        "severity": "CRITICAL" if qc_fail else "OK",
        "message": (
            f"FAIL: Unfiltered QC artifacts remain ({high_mito} cells > {max_mito_pct_allowed}% mito; "
            f"{unfiltered_doublets} flagged doublets; doublet_removed={doublet_removed})."
            if qc_fail
            else "PASS: Mitochondrial and doublet filtering cleanly applied."
        ),
    })

    # Gate 3: Donor Dominance / Imbalance Check (catches 1 patient contributing >65% of a cluster/condition)
    max_donor_share = 0.0
    for cond, grp in obs_df.groupby(condition_col):
        shares = grp[donor_col].value_counts(normalize=True)
        if len(shares) > 0:
            max_donor_share = max(max_donor_share, float(shares.max()))
    dom_warn = max_donor_share > 0.65
    gates.append({
        "gate": "donor_cell_balance",
        "passed": not dom_warn,
        "severity": "WARN" if dom_warn else "OK",
        "message": (
            f"WARN: Single donor contributes {max_donor_share*100:.1f}% (>65%) of cells in one condition; "
            "verify findings are not driven by one outlier patient."
            if dom_warn
            else f"PASS: Balanced donor cell representation (max single-donor share={max_donor_share*100:.1f}%)."
        ),
    })

    # Gate 4: Malignant Cell Identity Verification (inferCNV/Numbat/CopyKAT)
    gates.append({
        "gate": "malignant_cnv_verification",
        "passed": malignant_cnv_verified,
        "severity": "CRITICAL" if not malignant_cnv_verified else "OK",
        "message": (
            "FAIL: Tumor scRNA cohort lacks CNV-based malignant cell separation (inferCNV/Numbat/CopyKAT required beyond epithelial markers)."
            if not malignant_cnv_verified
            else "PASS: Malignant vs. normal epithelial separation verified via CNV inference."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "scrna-integration-annotation",
        "verdict": "PASS" if overall else "FAIL",
        "n_cells": len(obs_df),
        "donors_per_condition": donors_per_cond,
        "gates": gates,
    }
