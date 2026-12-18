"""Planted-trap adversarial tests for OncoSkill: sc-spatial-competing-risks-landmark."""

from __future__ import annotations

import numpy as np
from verify import verify_sc_spatial_competing_risks


def _clean_payload() -> dict:
    rng = np.random.default_rng(11)
    # 60 patients, on-treatment biopsy landmarked at day 28, CLR-transformed 3 niche features
    raw_props = rng.dirichlet([2.0, 3.0, 1.5, 2.5], size=60)
    clr = np.log(raw_props) - np.mean(np.log(raw_props), axis=1, keepdims=True)
    status = [1] * 24 + [2] * 12 + [0] * 24  # 33% competing events
    times = (28.0 + rng.uniform(10.0, 720.0, size=60)).tolist()
    return {
        "biopsy_timing": "on_treatment",
        "landmark_applied": True,
        "landmark_time_days": 28.0,
        "event_times_days": times,
        "event_status": status,
        "survival_estimator": "fine_gray_and_cause_specific",
        "compositional_transform": "clr",
        "predictor_proportion_matrix": clr[:, :2].tolist(),
        "n_model_predictors": 2,
        "penalized_regression": False,
    }


def test_clean_landmarked_clr_fine_gray_passes():
    res = verify_sc_spatial_competing_risks(_clean_payload())
    assert res["passed"] is True
    assert res["verdict"] == "PASS"


def test_trap_immortal_time_bias_blocked():
    bad = _clean_payload()
    # Plant immortal-time bias: on-treatment biopsy cohort analyzed from diagnosis without landmarking!
    bad["landmark_applied"] = False
    bad["event_times_days"][0] = 12.0
    res = verify_sc_spatial_competing_risks(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "immortal_time_landmark_guard" and not c["passed"] for c in res["checks"])


def test_trap_naive_km_with_competing_deaths_blocked():
    bad = _clean_payload()
    # Plant competing-risks violation: 33% competing deaths analyzed with naive Kaplan-Meier!
    bad["survival_estimator"] = "kaplan_meier"
    res = verify_sc_spatial_competing_risks(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "competing_risks_estimator_guard" and not c["passed"] for c in res["checks"])


def test_trap_simplex_closure_collinearity_blocked():
    bad = _clean_payload()
    # Plant simplex trap: raw cell-type proportions summing to 1.0 fed directly into regression!
    rng = np.random.default_rng(3)
    bad["compositional_transform"] = "none"
    bad["predictor_proportion_matrix"] = rng.dirichlet([1.0, 2.0, 3.0, 4.0], size=60).tolist()
    res = verify_sc_spatial_competing_risks(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "compositional_simplex_collinearity_guard" and not c["passed"] for c in res["checks"])
