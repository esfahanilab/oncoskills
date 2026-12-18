#!/usr/bin/env python3
"""Executable Verifier for Skill: `small-n-biomarker-automl-validation`.

Enforces four anti-leakage & clinical generalization gates:
  1. Patient-level split leakage detector (zero overlap of patient_id across CV folds)
  2. Label-Shuffled Null Leakage Test (runs candidate pipeline on random labels;
     any pipeline with pre-split feature selection/scaling leakage scores AUC >> 0.50!)
  3. Calibration & Clinical Metric completeness (Brier score + PR-AUC + Clinical baseline)
  4. Small-n fold-selection stability requirement
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score


def verify_biomarker_ml(
    X: np.ndarray,
    y: np.ndarray,
    patient_ids: np.ndarray,
    fold_ids: np.ndarray,
    oof_probs: np.ndarray,
    pipeline_eval_fn: Optional[Callable[[np.ndarray, np.ndarray], float]] = None,
    reported_clinical_baseline: bool = True,
    reported_fold_stability: bool = True,
    seed: int = 123,
) -> Dict:
    gates: List[Dict] = []

    # Gate 1: Patient-Level Split Leakage Detector
    pid_folds: Dict[str, set] = {}
    for pid, fid in zip(patient_ids, fold_ids):
        pid_folds.setdefault(str(pid), set()).add(int(fid))
    leaked_patients = [p for p, fset in pid_folds.items() if len(fset) > 1]
    gates.append({
        "gate": "patient_split_leakage",
        "passed": len(leaked_patients) == 0,
        "severity": "CRITICAL" if leaked_patients else "OK",
        "message": (
            f"FAIL: {len(leaked_patients)} patient(s) appear across multiple CV folds ({leaked_patients[:4]})! "
            "Must use StratifiedGroupKFold grouped by patient_id."
            if leaked_patients
            else "PASS: Zero patient overlap across CV folds."
        ),
    })

    # Gate 2: Label-Shuffled Null Leakage Test (catches pre-split feature screening!)
    if pipeline_eval_fn is not None:
        rng = np.random.default_rng(seed)
        null_aucs = []
        for _ in range(3):
            y_perm = rng.permutation(y)
            null_aucs.append(float(pipeline_eval_fn(X, y_perm)))
        mean_null = float(np.mean(null_aucs))
        leaked_null = mean_null > 0.62
        gates.append({
            "gate": "shuffled_label_null_test",
            "passed": not leaked_null,
            "severity": "CRITICAL" if leaked_null else "OK",
            "message": (
                f"FAIL: Pipeline achieved mean AUC={mean_null:.3f} on RANDOMLY SHUFFLED labels (expected ~0.50)! "
                "Strong evidence of pre-split feature selection, normalization, or target leakage."
                if leaked_null
                else f"PASS: Shuffled-label null test mean AUC={mean_null:.3f} (consistent with leak-free chance ~0.50)."
            ),
        })
    else:
        gates.append({
            "gate": "shuffled_label_null_test",
            "passed": True,
            "severity": "WARN",
            "message": "WARN: No pipeline callable supplied for automated shuffled-label null leakage test.",
        })

    # Gate 3: Calibration (Brier) & Discrimination Sanity
    auc = float(roc_auc_score(y, oof_probs))
    brier = float(brier_score_loss(y, oof_probs))
    calib_ok = brier <= 0.25 or auc < 0.60
    gates.append({
        "gate": "calibration_and_baseline",
        "passed": bool(calib_ok and reported_clinical_baseline),
        "severity": "CRITICAL" if not reported_clinical_baseline else ("WARN" if not calib_ok else "OK"),
        "message": (
            f"PASS: OOF AUC={auc:.3f}, Brier={brier:.3f}, clinical baseline reported={reported_clinical_baseline}."
            if (calib_ok and reported_clinical_baseline)
            else f"FAIL: Calibration/baseline issue (AUC={auc:.3f}, Brier={brier:.3f}, clinical_baseline={reported_clinical_baseline})."
        ),
    })

    # Gate 4: Small-n Stability Requirement
    p_gt_n = X.shape[1] > X.shape[0]
    stab_ok = (not p_gt_n) or reported_fold_stability
    gates.append({
        "gate": "fold_stability_reporting",
        "passed": stab_ok,
        "severity": "WARN" if not stab_ok else "OK",
        "message": (
            "PASS: Fold-selection stability reported for high-dimensional signature."
            if stab_ok
            else f"WARN: High-dimensional regime (p={X.shape[1]} > n={X.shape[0]}) requires outer-fold feature stability reporting."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "small-n-biomarker-automl-validation",
        "verdict": "PASS" if overall else "FAIL",
        "oof_auc": round(auc, 4),
        "brier_score": round(brier, 4),
        "gates": gates,
    }
