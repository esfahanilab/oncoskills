"""Planted-trap benchmark tests for `liquid-biopsy-ctdna-mrd`."""

import importlib.util
from pathlib import Path
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_lb", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_liquid_biopsy = _mod.verify_liquid_biopsy


def test_catches_unfiltered_chip_and_gdna_hemolysis_trap():
    df = pd.DataFrame({
        "sample_id": ["PL1", "PL2", "PL3"],
        "long_frag_pct": [4.2, 24.5, 5.1],  # PL2 has severe leukocyte lysis gDNA contamination!
        "unique_duplex_depth": [2500, 1800, 2200],
    })
    res = verify_liquid_biopsy(df, wbc_chip_filtered=False, umi_dedup_applied=True)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "wbc_chip_filtering" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "preanalytical_and_umi_qc" and not g["passed"] for g in res["gates"])


def test_catches_immortal_time_bias_and_low_specificity():
    df = pd.DataFrame({"sample_id": ["PL1", "PL2"], "long_frag_pct": [3.5, 4.0], "unique_duplex_depth": [3000, 2800]})
    res = verify_liquid_biopsy(
        df, wbc_chip_filtered=True, healthy_control_specificity=0.86,
        lod95_reported=False, has_longitudinal_mrd_survival=True, landmark_or_dynamic_model_used=False,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "specificity_and_lod95" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "longitudinal_mrd_landmarking" and not g["passed"] for g in res["gates"])


def test_passes_clean_wbc_filtered_landmarked_ctdna():
    df = pd.DataFrame({"sample_id": ["PL1", "PL2"], "long_frag_pct": [3.8, 4.4], "unique_duplex_depth": [3200, 2900]})
    res = verify_liquid_biopsy(
        df, wbc_chip_filtered=True, umi_dedup_applied=True,
        healthy_control_specificity=0.985, lod95_reported=True,
        has_longitudinal_mrd_survival=True, landmark_or_dynamic_model_used=True,
    )
    assert res["verdict"] == "PASS"
