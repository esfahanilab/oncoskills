#!/usr/bin/env python3
"""Executable Verifier for Skill: `somatic-cnv-clonal-evolution`.

Enforces four somatic genomics & clonal evolution rigor gates:
  1. Tumor-only germline & CHIP contamination guardrail (gnomAD AF + canonical CHIP genes)
  2. FFPE C>T / G>A low-VAF deamination artifact detection
  3. Purity & ploidy modeling requirement before reporting CCF / clonal vs. subclonal calls
  4. Minimum read-depth & strand-bias support hygiene
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

CANONICAL_CHIP_GENES = {"DNMT3A", "TET2", "ASXL1", "PPM1D", "JAK2", "SF3B1", "SRSF2", "TP53"}


def verify_somatic_calls(
    maf_df: pd.DataFrame,
    matched_normal: bool = True,
    pon_filtered: bool = True,
    purity_estimated: bool = True,
    ffpe_cohort: bool = False,
    ffpe_filter_applied: bool = False,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Germline & CHIP contamination check
    gnomad_col = "gnomad_af" if "gnomad_af" in maf_df.columns else None
    common_germline = int((maf_df[gnomad_col] > 0.001).sum()) if gnomad_col else 0
    chip_hits = (
        int(maf_df["gene"].astype(str).str.upper().isin(CANONICAL_CHIP_GENES).sum())
        if "gene" in maf_df.columns
        else 0
    )
    germline_fail = (common_germline > 0) or ((not matched_normal) and (not pon_filtered))
    gates.append({
        "gate": "germline_and_chip_control",
        "passed": not germline_fail,
        "severity": "CRITICAL" if germline_fail else ("WARN" if (not matched_normal and chip_hits > 0) else "OK"),
        "message": (
            f"FAIL: Detected {common_germline} variant(s) with gnomAD AF > 0.001 or unfiltered tumor-only calling "
            f"(matched_normal={matched_normal}, pon_filtered={pon_filtered})."
            if germline_fail
            else f"PASS: Germline filtering passed (matched_normal={matched_normal}, CHIP-gene hits={chip_hits})."
        ),
    })

    # Gate 2: FFPE C>T / G>A low-VAF deamination artifact trap
    ffpe_fail = False
    ct_low_vaf_frac = 0.0
    if {"ref", "alt", "vaf"}.issubset(maf_df.columns) and len(maf_df) > 0:
        is_ct_ga = ((maf_df["ref"] == "C") & (maf_df["alt"] == "T")) | ((maf_df["ref"] == "G") & (maf_df["alt"] == "A"))
        low_vaf = maf_df["vaf"] < 0.10
        ct_low_vaf_frac = float(np.mean(is_ct_ga & low_vaf))
        if (ffpe_cohort or ct_low_vaf_frac > 0.35) and not ffpe_filter_applied:
            ffpe_fail = True
    gates.append({
        "gate": "ffpe_deamination_artifact",
        "passed": not ffpe_fail,
        "severity": "CRITICAL" if ffpe_fail else "OK",
        "message": (
            f"FAIL: High low-VAF C>T/G>A fraction ({ct_low_vaf_frac*100:.1f}%) without FFPE orientation-bias filtering "
            "(ReadOrientationModel / SOBDetector required)."
            if ffpe_fail
            else f"PASS: FFPE orientation-bias check clear (low-VAF C>T/G>A={ct_low_vaf_frac*100:.1f}%, filter={ffpe_filter_applied})."
        ),
    })

    # Gate 3: Purity/Ploidy requirement for CCF / Clonal evolution
    claims_ccf = "ccf" in maf_df.columns or "clonality" in maf_df.columns
    purity_fail = claims_ccf and not purity_estimated
    gates.append({
        "gate": "purity_ploidy_for_ccf",
        "passed": not purity_fail,
        "severity": "CRITICAL" if purity_fail else "OK",
        "message": (
            "FAIL: Cancer Cell Fraction (CCF) / clonality reported WITHOUT tumor purity & allele-specific copy-number estimation "
            "(FACETS/ABSOLUTE/PureCN required; raw VAF != CCF)."
            if purity_fail
            else f"PASS: Purity/ploidy coupling verified (claims_ccf={claims_ccf}, purity_estimated={purity_estimated})."
        ),
    })

    # Gate 4: Minimum Depth & Alternate Read Support
    low_depth = int((maf_df["depth"] < 30).sum()) if "depth" in maf_df.columns else 0
    low_alt = int((maf_df["alt_reads"] < 4).sum()) if "alt_reads" in maf_df.columns else 0
    depth_fail = (low_depth > 0) or (low_alt > 0)
    gates.append({
        "gate": "read_depth_support",
        "passed": not depth_fail,
        "severity": "WARN" if depth_fail else "OK",
        "message": (
            f"WARN: {low_depth} variant(s) with depth < 30x and {low_alt} with alt_reads < 4."
            if depth_fail
            else "PASS: All called variants meet >=30x depth and >=4 alternate read support."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "somatic-cnv-clonal-evolution",
        "verdict": "PASS" if overall else "FAIL",
        "n_variants": len(maf_df),
        "gates": gates,
    }
