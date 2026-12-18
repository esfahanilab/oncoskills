"""Planted-trap benchmark tests for `bulk-rnaseq-deg-batch-rigor`."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_deg", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_deg_analysis = _mod.verify_deg_analysis


def _make_confounded_cohort(seed=7):
    rng = np.random.default_rng(seed)
    n, p = 80, 150
    y = np.array([0] * 40 + [1] * 40)
    # Plant severe batch-outcome confounding
    batch = np.array(["B1"] * 34 + ["B2"] * 6 + ["B1"] * 6 + ["B2"] * 34)
    X = rng.normal(6.5, 0.8, size=(n, p))
    X[batch == "B2", :60] += 1.6  # strong technical batch shift
    expr = pd.DataFrame(X, index=[f"S{i}" for i in range(n)], columns=[f"G{j}" for j in range(p)])
    meta = pd.DataFrame({"outcome": y, "batch": batch}, index=expr.index)
    deg = pd.DataFrame({"gene": expr.columns, "p_value": np.linspace(1e-5, 0.9, p), "fdr": np.minimum(1.0, np.linspace(1e-4, 1.0, p))})
    return expr, meta, deg


def test_catches_unadjusted_batch_confounding_trap():
    expr, meta, deg = _make_confounded_cohort()
    res = verify_deg_analysis(expr, meta, deg, outcome_col="outcome", batch_col="batch", batch_adjusted=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "batch_confounding" and not g["passed"] for g in res["gates"])


def test_catches_missing_fdr_and_raw_counts_trap():
    expr, meta, deg = _make_confounded_cohort()
    raw_counts = np.exp2(expr)  # unlogged counts (>100)
    deg_no_fdr = deg.drop(columns=["fdr"])
    res = verify_deg_analysis(raw_counts, meta, deg_no_fdr, outcome_col="outcome", batch_col="batch", batch_adjusted=True)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "scale_hygiene" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "multiple_testing_fdr" and not g["passed"] for g in res["gates"])


def test_passes_clean_batch_adjusted_analysis():
    expr, meta, deg = _make_confounded_cohort()
    res = verify_deg_analysis(expr, meta, deg, outcome_col="outcome", batch_col="batch", batch_adjusted=True)
    assert res["verdict"] == "PASS"
