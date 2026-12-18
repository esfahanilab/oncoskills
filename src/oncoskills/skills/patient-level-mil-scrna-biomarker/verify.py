#!/usr/bin/env python3
"""Executable Statistical Rigor Verifier for OncoSkill: patient-level-mil-scrna-biomarker.

Audits Pathology-to-scRNA Multiple-Instance Learning (MIL) patient biomarker pipelines for:
  1. Strict patient/donor-grouped CV (ZERO cell-level split leakage across train/val/test!)
  2. Donor bag quality gate (minimum cells per donor to avoid degenerate bag attention)
  3. Technical-artifact attention hijack check (ensures high-attention cells are NOT enriched
     for doublets, high mitochondrial % cells, or single technical batch clusters)
  4. Patient-level probability calibration & discrimination (AUROC, Brier score, ECE)
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List

import numpy as np


@dataclass
class CheckResult:
    name: str
    passed: bool
    severity: str
    detail: str


def _auroc(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    pos = y_prob[y_true == 1]
    neg = y_prob[y_true == 0]
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    wins = 0.0
    for p in pos:
        wins += float(np.sum(p > neg)) + 0.5 * float(np.sum(p == neg))
    return wins / (len(pos) * len(neg))


def _ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = max(len(y_true), 1)
    for b0, b1 in zip(bins[:-1], bins[1:]):
        mask = (y_prob >= b0) & (y_prob <= b1 if b1 == 1.0 else y_prob < b1)
        if np.any(mask):
            ece += (np.sum(mask) / n) * abs(float(np.mean(y_true[mask])) - float(np.mean(y_prob[mask])))
    return float(ece)


def verify_mil_scrna_pipeline(payload: Dict) -> Dict:
    """Verify a patient-level Attention-MIL scRNA-seq biomarker run."""
    checks: List[CheckResult] = []

    # 1. Zero patient/donor leakage across CV folds (cell-level split trap!)
    folds = payload.get("cv_folds", [])
    overlap_patients: List[str] = []
    for f in folds:
        tr = set(f.get("train_donors", []))
        te = set(f.get("test_donors", []))
        ov = sorted(tr & te)
        if ov:
            overlap_patients.extend(ov)
    checks.append(CheckResult(
        name="patient_grouped_cv_integrity",
        passed=(len(folds) >= 3 and len(overlap_patients) == 0),
        severity="CRITICAL",
        detail=(
            f"Verified {len(folds)} patient-grouped CV folds with 0 overlapping donors."
            if (len(folds) >= 3 and not overlap_patients)
            else f"LEAKAGE DETECTED: {len(set(overlap_patients))} donor(s) appear in both train and test splits (cell-level splitting invalidates MIL!)."
        ),
    ))

    # 2. Minimum cells-per-donor bag gate + minimum cohort size
    donor_cell_counts: Dict[str, int] = payload.get("donor_cell_counts", {})
    min_cells_required = int(payload.get("min_cells_per_donor", 100))
    tiny_donors = [d for d, c in donor_cell_counts.items() if int(c) < min_cells_required]
    checks.append(CheckResult(
        name="donor_bag_size_gate",
        passed=(len(donor_cell_counts) >= 16 and len(tiny_donors) == 0),
        severity="MAJOR",
        detail=(
            f"All {len(donor_cell_counts)} donors meet >= {min_cells_required} cells/bag gate."
            if (len(donor_cell_counts) >= 16 and not tiny_donors)
            else f"Bag quality fail: {len(donor_cell_counts)} donors total, {len(tiny_donors)} donors below {min_cells_required} cells/bag ({tiny_donors[:4]})."
        ),
    ))

    # 3. Technical artifact attention-hijack audit (doublets / high-MT cells / collapsed entropy)
    attn_audit = payload.get("attention_audit", {})
    top_attn_doublet_frac = float(attn_audit.get("top_attention_doublet_frac", 0.0))
    top_attn_high_mt_frac = float(attn_audit.get("top_attention_high_mt_frac", 0.0))
    norm_entropy = float(attn_audit.get("normalized_attention_entropy", 0.5))
    artifact_ok = (top_attn_doublet_frac <= 0.15) and (top_attn_high_mt_frac <= 0.20) and (norm_entropy >= 0.15)
    checks.append(CheckResult(
        name="attention_artifact_hijack_guard",
        passed=artifact_ok,
        severity="CRITICAL",
        detail=(
            f"Attention weights biologically grounded: doublet={top_attn_doublet_frac:.2%}, high-MT={top_attn_high_mt_frac:.2%}, norm-entropy={norm_entropy:.2f}."
            if artifact_ok
            else f"ARTIFACT HIJACK: Top-attention cells dominated by technical noise (doublet={top_attn_doublet_frac:.2%}, high-MT={top_attn_high_mt_frac:.2%}, entropy={norm_entropy:.2f})."
        ),
    ))

    # 4. Out-of-fold patient-level discrimination & calibration (Brier / ECE)
    y_true = np.asarray(payload.get("oof_y_true", []), dtype=float)
    y_prob = np.asarray(payload.get("oof_y_prob", []), dtype=float)
    if len(y_true) >= 12 and len(y_true) == len(y_prob):
        auc = _auroc(y_true, y_prob)
        brier = float(np.mean((y_true - y_prob) ** 2))
        ece = _ece(y_true, y_prob)
        cal_ok = (brier <= 0.25) and (ece <= 0.15) and (auc >= 0.60)
        checks.append(CheckResult(
            name="patient_level_calibration_and_auc",
            passed=cal_ok,
            severity="MAJOR",
            detail=f"OOF Patient AUROC={auc:.3f}, Brier={brier:.3f}, ECE={ece:.3f} (n={len(y_true)} donors).",
        ))
    else:
        checks.append(CheckResult(
            name="patient_level_calibration_and_auc",
            passed=False,
            severity="MAJOR",
            detail="Missing or insufficient out-of-fold patient predictions (need >= 12 donors).",
        ))

    n_crit_fail = sum(1 for c in checks if not c.passed and c.severity == "CRITICAL")
    n_fail = sum(1 for c in checks if not c.passed)
    verdict = "PASS" if n_fail == 0 else ("BLOCK_CRITICAL" if n_crit_fail > 0 else "WARN_MAJOR")
    return {
        "skill": "patient-level-mil-scrna-biomarker",
        "verdict": verdict,
        "passed": n_fail == 0,
        "checks": [asdict(c) for c in checks],
    }


def main():
    parser = argparse.ArgumentParser(description="Verify patient-level Attention-MIL scRNA-seq biomarker run")
    parser.add_argument("input_json", help="Path to MIL audit JSON payload")
    args = parser.parse_args()
    res = verify_mil_scrna_pipeline(json.loads(Path(args.input_json).read_text(encoding="utf-8")))
    print(json.dumps(res, indent=2))
    raise SystemExit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
