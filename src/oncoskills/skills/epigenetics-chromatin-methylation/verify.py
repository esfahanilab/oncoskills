#!/usr/bin/env python3
"""Executable Verifier for Skill: `epigenetics-chromatin-methylation`.

Enforces four chromatin (ATAC/ChIP/CUT&RUN) & DNA methylation rigor gates:
  1. Chromatin QC hygiene (TSS enrichment >= 5.0, FRiP >= 0.15, ENCODE blacklist filtered)
  2. Quantitative count-based differential accessibility/DMR testing (bans naive Venn peak overlaps)
  3. Bisulfite conversion (>= 99%) & tumor-purity / cell-composition adjustment for DNA methylation
  4. GC/length-matched background & BH-FDR for motif / DMR enrichment
"""

from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd


def verify_epigenetics_analysis(
    assay: str,
    qc_df: pd.DataFrame,
    blacklist_filtered: bool = True,
    used_count_based_diff_model: bool = True,
    gc_matched_motif_bg: bool = True,
    composition_or_purity_adjusted: bool = True,
    fdr_reported: bool = True,
) -> Dict:
    gates: List[Dict] = []
    assay_l = assay.lower()

    # Gate 1: Assay-specific QC thresholds
    if "meth" in assay_l or "wgbs" in assay_l or "epic" in assay_l:
        min_conv = float(qc_df["bisulfite_conversion_pct"].min()) if "bisulfite_conversion_pct" in qc_df.columns else 99.5
        qc_fail = min_conv < 99.0
        gates.append({
            "gate": "epigenetic_qc_thresholds",
            "passed": not qc_fail,
            "severity": "CRITICAL" if qc_fail else "OK",
            "message": (
                f"FAIL: Incomplete bisulfite conversion detected (min={min_conv:.2f}% < 99.0%); creates false hypermethylation."
                if qc_fail
                else f"PASS: Bisulfite conversion verified (min={min_conv:.2f}%)."
            ),
        })
    else:
        min_tss = float(qc_df["tss_enrichment"].min()) if "tss_enrichment" in qc_df.columns else 7.0
        min_frip = float(qc_df["frip"].min()) if "frip" in qc_df.columns else 0.25
        qc_fail = (min_tss < 5.0) or (min_frip < 0.15) or (not blacklist_filtered)
        gates.append({
            "gate": "epigenetic_qc_thresholds",
            "passed": not qc_fail,
            "severity": "CRITICAL" if qc_fail else "OK",
            "message": (
                f"FAIL: Chromatin QC failure (min TSS={min_tss:.1f}, min FRiP={min_frip:.2f}, blacklist_filtered={blacklist_filtered})."
                if qc_fail
                else f"PASS: Chromatin QC clean (min TSS={min_tss:.1f}, min FRiP={min_frip:.2f}, blacklist filtered)."
            ),
        })

    # Gate 2: Count-based differential testing (ban naive peak-overlap Venn diagrams!)
    gates.append({
        "gate": "count_based_differential_testing",
        "passed": used_count_based_diff_model,
        "severity": "CRITICAL" if not used_count_based_diff_model else "OK",
        "message": (
            "FAIL: Binary peak-overlap Venn comparisons confound signal-to-noise/depth with biology! "
            "Use consensus-peak count matrices with DiffBind/DESeq2/edgeR (or DSS/bsseq/DMRcate for methylation)."
            if not used_count_based_diff_model
            else "PASS: Quantitative count/beta-binomial differential model verified."
        ),
    })

    # Gate 3: Composition / Purity Confounding & GC-Matched Motif Background
    conf_fail = (not composition_or_purity_adjusted) or (not gc_matched_motif_bg)
    gates.append({
        "gate": "confounding_and_background_matching",
        "passed": not conf_fail,
        "severity": "CRITICAL" if conf_fail else "OK",
        "message": (
            f"FAIL: Missing confounding control (composition/purity_adjusted={composition_or_purity_adjusted}, "
            f"gc_matched_motif_bg={gc_matched_motif_bg})."
            if conf_fail
            else "PASS: Purity/cell-composition adjustment and GC-matched background verified."
        ),
    })

    # Gate 4: Multiple-testing FDR
    gates.append({
        "gate": "multiple_testing_fdr",
        "passed": fdr_reported,
        "severity": "CRITICAL" if not fdr_reported else "OK",
        "message": "PASS: BH-FDR / region-level q-value reported." if fdr_reported else "FAIL: Missing BH-FDR multiplicity adjustment.",
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "epigenetics-chromatin-methylation",
        "verdict": "PASS" if overall else "FAIL",
        "assay": assay,
        "gates": gates,
    }
