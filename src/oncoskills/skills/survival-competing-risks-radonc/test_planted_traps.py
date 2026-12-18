"""Planted-trap benchmark tests for `survival-competing-risks-radonc`."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_surv", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_survival_analysis = _mod.verify_survival_analysis


def test_catches_immortal_time_bias_trap():
    df = pd.DataFrame({
        "os_months": [1.0, 1.5, 2.0, 8.0, 14.0, 22.0, 30.0, 36.0] * 8,
        "os_event": [1, 1, 1, 1, 1, 0, 0, 0] * 8,
        "adjuvant_io": [0, 0, 0, 1, 1, 1, 1, 1] * 8,
        "stage": [3, 4, 3, 2, 3, 2, 2, 3] * 8,
    })
    res = verify_survival_analysis(
        df,
        time_col="os_months",
        event_col="os_event",
        predictor_cols=["adjuvant_io", "stage"],
        post_baseline_var_col="adjuvant_io",
        post_baseline_measurement_time=3.0,
        used_landmark_or_tvc=False,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "immortal_time_bias" and not g["passed"] for g in res["gates"])


def test_catches_unmodeled_competing_risks_in_local_failure():
    df = pd.DataFrame({
        "lf_months": np.linspace(2, 48, 80),
        "local_failure": [1] * 24 + [0] * 56,
        "competing_death": [0] * 24 + [1] * 20 + [0] * 36,  # 25% competing death rate!
        "dose_gy": np.linspace(54, 70, 80),
    })
    res = verify_survival_analysis(
        df,
        time_col="lf_months",
        event_col="local_failure",
        predictor_cols=["dose_gy"],
        competing_event_col="competing_death",
        used_competing_risks_model=False,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "competing_risks" and not g["passed"] for g in res["gates"])


def test_catches_crossing_hazards_and_cutoff_phacking():
    # Group 1 fails early (t=2..8), Group 0 fails late (t=25..40) -> crossing hazards!
    df = pd.DataFrame({
        "os_months": [2, 3, 4, 5, 6, 7, 8, 35, 36, 38, 40, 42] * 3 + [18, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 42] * 3,
        "os_event": [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0] * 3 + [0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0] * 3,
        "risk_grp": [1] * 36 + [0] * 36,
    })
    res = verify_survival_analysis(
        df,
        time_col="os_months",
        event_col="os_event",
        predictor_cols=["risk_grp"],
        risk_group_col="risk_grp",
        cutoff_method="optimal_unadjusted",
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "proportional_hazards" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "epv_and_cutoffs" and not g["passed"] for g in res["gates"])
