"""Planted-trap benchmark tests for `somatic-cnv-clonal-evolution`."""

import importlib.util
from pathlib import Path
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_som", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_somatic_calls = _mod.verify_somatic_calls


def test_catches_germline_and_unfiltered_tumor_only_trap():
    maf = pd.DataFrame({
        "gene": ["TP53", "KRAS", "BRCA2", "DNMT3A"],
        "ref": ["C", "G", "A", "C"],
        "alt": ["T", "A", "G", "T"],
        "vaf": [0.48, 0.25, 0.51, 0.14],
        "gnomad_af": [0.0, 0.0, 0.025, 0.0],
        "depth": [120, 95, 110, 88],
        "alt_reads": [58, 24, 56, 12],
    })
    res = verify_somatic_calls(maf, matched_normal=False, pon_filtered=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "germline_and_chip_control" and not g["passed"] for g in res["gates"])


def test_catches_ffpe_artifact_and_missing_purity_for_ccf():
    maf = pd.DataFrame({
        "gene": [f"G{i}" for i in range(10)],
        "ref": ["C"] * 6 + ["G"] * 2 + ["A", "T"],
        "alt": ["T"] * 6 + ["A"] * 2 + ["G", "C"],
        "vaf": [0.04, 0.05, 0.06, 0.03, 0.07, 0.05, 0.04, 0.06, 0.25, 0.30],
        "gnomad_af": [0.0] * 10,
        "depth": [80] * 10,
        "alt_reads": [5] * 10,
        "ccf": [0.2] * 10,
    })
    res = verify_somatic_calls(maf, matched_normal=True, purity_estimated=False, ffpe_cohort=True, ffpe_filter_applied=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "ffpe_deamination_artifact" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "purity_ploidy_for_ccf" and not g["passed"] for g in res["gates"])


def test_passes_clean_matched_normal_somatic_calls():
    maf = pd.DataFrame({
        "gene": ["TP53", "KRAS", "STK11", "KEAP1"],
        "ref": ["G", "C", "A", "T"],
        "alt": ["T", "A", "G", "C"],
        "vaf": [0.38, 0.31, 0.27, 0.22],
        "gnomad_af": [0.0, 0.0, 0.00001, 0.0],
        "depth": [140, 120, 95, 110],
        "alt_reads": [53, 37, 26, 24],
        "ccf": [0.95, 0.88, 0.72, 0.65],
    })
    res = verify_somatic_calls(maf, matched_normal=True, pon_filtered=True, purity_estimated=True, ffpe_filter_applied=True)
    assert res["verdict"] == "PASS"
