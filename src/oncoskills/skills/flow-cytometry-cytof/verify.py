#!/usr/bin/env python3
"""Executable Verifier for Skill: `flow-cytometry-cytof`.

Enforces four multiparameter flow cytometry & CyTOF rigor gates:
  1. Donor-level differential abundance (DA) & differential state (DS) inference (bans cell-level pseudoreplication)
  2. Assay-appropriate arcsinh/logicle scaling, compensation/bead normalization, and doublet/viability QC
  3. Acquisition-batch / barcoding-plate confounding control (Cramer's V <= 0.25 or CytoNorm/design adjustment)
  4. Compositional offset/CLR handling and BH-FDR multiplicity control
"""

from __future__ import annotations

import math
from typing import Dict, List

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


def verify_cytometry_analysis(
    assay: str,
    meta_df: pd.DataFrame,
    n_units_tested: int,
    used_donor_level_da_ds: bool = True,
    transform_applied: str = "arcsinh",
    cofactor: float = 5.0,
    compensation_or_bead_norm: bool = True,
    doublet_viability_cleaned: bool = True,
    batch_adjusted: bool = True,
    compositional_offset_or_clr: bool = True,
    fdr_reported: bool = True,
) -> Dict:
    gates: List[Dict] = []
    assay_l = (assay or "").lower()

    # Gate 1: Donor-level DA/DS inference (ban cell-level pseudoreplication)
    n_donors = int(meta_df["donor_id"].nunique()) if "donor_id" in meta_df.columns else len(meta_df)
    min_grp = int(meta_df.groupby("condition")["donor_id"].nunique().min()) if {"donor_id", "condition"}.issubset(meta_df.columns) else 3
    pseudo_fail = (not used_donor_level_da_ds) or (n_units_tested > max(n_donors * 2, n_donors + 2)) or (min_grp < 3)
    gates.append({
        "gate": "donor_level_inference",
        "passed": not pseudo_fail,
        "severity": "CRITICAL" if pseudo_fail else "OK",
        "message": (
            f"FAIL: Cytometry pseudoreplication or underpowered donors detected (n_units_tested={n_units_tested}, n_donors={n_donors}, min_donors_per_group={min_grp}, donor_level={used_donor_level_da_ds}). "
            "Use donor-level diffcyt-DA-edgeR/GLMM or diffcyt-DS-limma."
            if pseudo_fail
            else f"PASS: Donor-level cytometry inference verified (n_donors={n_donors}, min_per_group={min_grp})."
        ),
    })

    # Gate 2: Transformation, compensation/bead norm, and doublet/viability QC
    tr_l = (transform_applied or "").strip().lower()
    valid_tr = tr_l in {"arcsinh", "biexponential", "logicle"}
    cofactor_bad = (tr_l == "arcsinh") and (
        ("cytof" in assay_l and not (1.0 <= cofactor <= 20.0))
        or ("flow" in assay_l and "cytof" not in assay_l and cofactor < 50.0)
    )
    qc_fail = (not valid_tr) or cofactor_bad or (not compensation_or_bead_norm) or (not doublet_viability_cleaned)
    gates.append({
        "gate": "transform_and_qc_hygiene",
        "passed": not qc_fail,
        "severity": "CRITICAL" if qc_fail else "OK",
        "message": (
            f"FAIL: Cytometry preprocessing/QC failure (transform='{transform_applied}', cofactor={cofactor}, comp/bead={compensation_or_bead_norm}, doublet/viability={doublet_viability_cleaned})."
            if qc_fail
            else f"PASS: Cytometry transform ('{transform_applied}', cofactor={cofactor}) and QC verified."
        ),
    })

    # Gate 3: Acquisition-batch confounding
    v = 0.0
    if "batch" in meta_df.columns and "condition" in meta_df.columns:
        v = _cramers_v(meta_df["batch"], meta_df["condition"])
    batch_fail = (v > 0.25) and (not batch_adjusted)
    gates.append({
        "gate": "acquisition_batch_control",
        "passed": not batch_fail,
        "severity": "CRITICAL" if batch_fail else "OK",
        "cramers_v": round(v, 3),
        "message": (
            f"FAIL: Acquisition-batch confounding with condition (Cramer's V={v:.2f} > 0.25) without CytoNorm or batch covariate adjustment."
            if batch_fail
            else f"PASS: Acquisition-batch balance/adjustment verified (Cramer's V={v:.2f}, batch_adjusted={batch_adjusted})."
        ),
    })

    # Gate 4: Compositional handling & BH-FDR
    stat_fail = (not compositional_offset_or_clr) or (not fdr_reported)
    gates.append({
        "gate": "compositional_and_fdr_control",
        "passed": not stat_fail,
        "severity": "CRITICAL" if stat_fail else "OK",
        "message": (
            f"FAIL: Missing compositional offset/CLR ({compositional_offset_or_clr}) or BH-FDR ({fdr_reported})."
            if stat_fail
            else "PASS: Compositional count-offset/CLR handling and BH-FDR multiplicity control verified."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "flow-cytometry-cytof",
        "verdict": "PASS" if overall else "FAIL",
        "assay": assay,
        "gates": gates,
    }
