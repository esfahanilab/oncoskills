"""Planted-trap benchmark tests for `epigenetics-chromatin-methylation`."""

import importlib.util
from pathlib import Path
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_epi", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_epigenetics_analysis = _mod.verify_epigenetics_analysis


def test_catches_low_tss_frip_and_venn_peak_overlap_trap():
    qc = pd.DataFrame({"sample": ["S1", "S2"], "tss_enrichment": [2.8, 6.2], "frip": [0.08, 0.24]})
    res = verify_epigenetics_analysis("ATAC-seq", qc, blacklist_filtered=False, used_count_based_diff_model=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "epigenetic_qc_thresholds" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "count_based_differential_testing" and not g["passed"] for g in res["gates"])


def test_catches_bad_bisulfite_conversion_and_unadjusted_purity():
    qc = pd.DataFrame({"sample": ["S1", "S2"], "bisulfite_conversion_pct": [97.4, 99.2]})
    res = verify_epigenetics_analysis("WGBS Methylation", qc, composition_or_purity_adjusted=False, fdr_reported=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "epigenetic_qc_thresholds" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "confounding_and_background_matching" and not g["passed"] for g in res["gates"])


def test_passes_clean_atac_and_methylation():
    qc = pd.DataFrame({"sample": ["S1", "S2"], "tss_enrichment": [8.4, 9.1], "frip": [0.31, 0.28]})
    res = verify_epigenetics_analysis("ATAC-seq", qc, blacklist_filtered=True, used_count_based_diff_model=True, gc_matched_motif_bg=True, composition_or_purity_adjusted=True, fdr_reported=True)
    assert res["verdict"] == "PASS"
