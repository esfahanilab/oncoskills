"""Planted-trap benchmark tests for `small-n-biomarker-automl-validation`."""

import importlib.util
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

_spec = importlib.util.spec_from_file_location("verify_ml", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_biomarker_ml = _mod.verify_biomarker_ml


def _leaky_presplit_screening_pipeline(X: np.ndarray, y: np.ndarray) -> float:
    """Classic AI-agent bug: select top-15 correlated genes on ALL data BEFORE CV."""
    corrs = np.abs(np.array([np.corrcoef(X[:, j], y)[0, 1] for j in range(X.shape[1])]))
    top = np.argsort(corrs)[::-1][:15]
    X_sel = X[:, top]
    oof = np.zeros(len(y))
    for tr, va in StratifiedKFold(n_splits=5, shuffle=True, random_state=0).split(X_sel, y):
        clf = LogisticRegression(max_iter=500).fit(X_sel[tr], y[tr])
        oof[va] = clf.predict_proba(X_sel[va])[:, 1]
    return float(roc_auc_score(y, oof))


def _clean_infold_pipeline(X: np.ndarray, y: np.ndarray) -> float:
    """Proper leak-free pipeline: screen top-15 genes strictly inside each training fold."""
    oof = np.zeros(len(y))
    for tr, va in StratifiedKFold(n_splits=5, shuffle=True, random_state=0).split(X, y):
        corrs = np.abs(np.array([np.corrcoef(X[tr, j], y[tr])[0, 1] for j in range(X.shape[1])]))
        top = np.argsort(corrs)[::-1][:15]
        clf = LogisticRegression(max_iter=500).fit(X[tr][:, top], y[tr])
        oof[va] = clf.predict_proba(X[va][:, top])[:, 1]
    return float(roc_auc_score(y, oof))


def test_catches_presplit_feature_leakage_via_shuffled_null():
    rng = np.random.default_rng(42)
    X = rng.normal(0, 1, size=(80, 500))
    y = rng.integers(0, 2, size=80)
    pids = np.array([f"P{i}" for i in range(80)])
    folds = np.arange(80) % 5
    probs = np.clip(0.5 + 0.1 * rng.normal(size=80), 0.05, 0.95)

    res = verify_biomarker_ml(
        X, y, pids, folds, probs, pipeline_eval_fn=_leaky_presplit_screening_pipeline
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "shuffled_label_null_test" and not g["passed"] for g in res["gates"])


def test_catches_patient_repeat_split_leakage():
    rng = np.random.default_rng(42)
    X = rng.normal(0, 1, size=(60, 100))
    y = rng.integers(0, 2, size=60)
    # Plant 5 repeat patients split across DIFFERENT folds
    pids = np.array([f"P{i}" for i in range(55)] + [f"P{i}" for i in range(5)])
    folds = np.concatenate([np.arange(55) % 5, (np.arange(5) + 1) % 5])
    probs = np.full(60, 0.5)

    res = verify_biomarker_ml(X, y, pids, folds, probs, pipeline_eval_fn=_clean_infold_pipeline)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "patient_split_leakage" and not g["passed"] for g in res["gates"])


def test_passes_clean_grouped_infold_pipeline():
    rng = np.random.default_rng(42)
    X = rng.normal(0, 1, size=(80, 200))
    y = rng.integers(0, 2, size=80)
    pids = np.array([f"P{i}" for i in range(80)])
    folds = np.arange(80) % 5
    probs = np.clip(0.5 + 0.05 * rng.normal(size=80), 0.1, 0.9)

    res = verify_biomarker_ml(X, y, pids, folds, probs, pipeline_eval_fn=_clean_infold_pipeline)
    assert res["verdict"] == "PASS"
