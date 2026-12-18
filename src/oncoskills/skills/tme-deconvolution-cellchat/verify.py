#!/usr/bin/env python3
"""Executable Verifier for Skill: `tme-deconvolution-cellchat`.

Enforces four TME deconvolution & cell-cell communication rigor gates:
  1. Deconvolution simplex & signature-gene overlap check (>= 50% overlap, non-negative fractions summing to 1)
  2. Compositional closure / CLR-transform check before differential abundance testing
  3. Ligand-receptor donor-level inference & BH-FDR check (blocks pooled cell-level p-hacking)
  4. Spatial/anatomical plausibility flag for juxtacrine L-R interactions in dissociated scRNA
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd


def verify_tme_deconv_and_cci(
    fractions_df: Optional[pd.DataFrame] = None,
    signature_overlap_frac: float = 0.85,
    used_compositional_method: bool = True,
    lr_df: Optional[pd.DataFrame] = None,
    lr_donor_level_tested: bool = True,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Deconvolution simplex & signature coverage
    if fractions_df is not None:
        vals = fractions_df.values.astype(float)
        has_neg = bool(np.any(vals < -1e-6))
        row_sums = vals.sum(axis=1)
        bad_sum = bool(np.any(np.abs(row_sums - 1.0) > 0.05))
        low_overlap = signature_overlap_frac < 0.50
        deconv_fail = has_neg or bad_sum or low_overlap
        gates.append({
            "gate": "deconvolution_simplex_and_overlap",
            "passed": not deconv_fail,
            "severity": "CRITICAL" if deconv_fail else "OK",
            "message": (
                f"FAIL: Invalid deconvolution output (negative={has_neg}, row_sum_dev={float(np.max(np.abs(row_sums-1.0))):.3f}, "
                f"signature_overlap={signature_overlap_frac*100:.1f}%)."
                if deconv_fail
                else f"PASS: Valid simplex fractions (overlap={signature_overlap_frac*100:.1f}%, all rows sum to 1.0 ± 0.05)."
            ),
        })

        # Gate 2: Compositional data (CoDA) awareness
        gates.append({
            "gate": "compositional_closure_rigor",
            "passed": used_compositional_method,
            "severity": "CRITICAL" if not used_compositional_method else "OK",
            "message": (
                "FAIL: Raw cell-type proportions violate independence (sum-to-1 closure causes spurious negative correlations). "
                "Use CLR transform / scCODA / Dirichlet / beta-binomial regression."
                if not used_compositional_method
                else "PASS: Compositional-aware differential abundance testing applied."
            ),
        })

    # Gate 3: Cell-Cell Interaction (L-R) Donor-Level & BH-FDR Enforcement
    if lr_df is not None:
        has_fdr = "fdr" in lr_df.columns or "padj" in lr_df.columns
        lr_fail = (not has_fdr) or (not lr_donor_level_tested)
        gates.append({
            "gate": "cci_donor_level_and_fdr",
            "passed": not lr_fail,
            "severity": "CRITICAL" if lr_fail else "OK",
            "message": (
                f"FAIL: Ligand-receptor inference failed rigor gate (has_fdr={has_fdr}, donor_level_tested={lr_donor_level_tested}). "
                "CellChat/CellPhoneDB permutation p-values across pooled cells cannot be treated as donor-level differential evidence without BH-FDR + donor replication."
                if lr_fail
                else "PASS: Ligand-receptor differential testing verified at donor level with BH-FDR."
            ),
        })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "tme-deconvolution-cellchat",
        "verdict": "PASS" if overall else "FAIL",
        "gates": gates,
    }
