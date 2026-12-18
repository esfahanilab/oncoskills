"""Planted-trap benchmark tests for `spatial-transcriptomics-niche`."""

import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_sp", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_spatial_analysis = _mod.verify_spatial_analysis


def test_catches_random_spot_spatial_autocorrelation_leakage():
    df = pd.DataFrame({
        "slide_id": ["SL1"] * 30 + ["SL2"] * 30 + ["SL3"] * 30,
        "patient_id": ["P1"] * 30 + ["P2"] * 30 + ["P3"] * 30,
        "cv_fold": np.arange(90) % 3,  # BUG: random spot split leaks every slide into all 3 folds!
    })
    res = verify_spatial_analysis(df, slide_col="slide_id", patient_col="patient_id", platform="Visium")
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "spatial_autocorrelation_leakage" and not g["passed"] for g in res["gates"])


def test_catches_undeconvolved_visium_and_missing_perm_fdr():
    df = pd.DataFrame({
        "slide_id": ["SL1"] * 20 + ["SL2"] * 20 + ["SL3"] * 20,
        "patient_id": ["P1"] * 20 + ["P2"] * 20 + ["P3"] * 20,
        "cv_fold": [0] * 20 + [1] * 20 + [2] * 20,
    })
    res = verify_spatial_analysis(
        df, slide_col="slide_id", patient_col="patient_id",
        platform="Visium", spot_deconvolution_applied=False, spatial_perm_fdr_applied=False,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "platform_spot_deconvolution" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "spatial_permutation_fdr" and not g["passed"] for g in res["gates"])


def test_passes_clean_patient_grouped_spatial_analysis():
    df = pd.DataFrame({
        "slide_id": ["SL1"] * 20 + ["SL2"] * 20 + ["SL3"] * 20,
        "patient_id": ["P1"] * 20 + ["P2"] * 20 + ["P3"] * 20,
        "cv_fold": [0] * 20 + [1] * 20 + [2] * 20,
    })
    res = verify_spatial_analysis(
        df, slide_col="slide_id", patient_col="patient_id",
        platform="Visium", spot_deconvolution_applied=True, spatial_perm_fdr_applied=True,
    )
    assert res["verdict"] == "PASS"
