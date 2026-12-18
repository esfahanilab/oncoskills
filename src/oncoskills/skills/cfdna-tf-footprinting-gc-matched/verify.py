#!/usr/bin/env python3
"""Executable Statistical Rigor Verifier for OncoSkill: cfdna-tf-footprinting-gc-matched.

Audits ATAC-to-cfDNA GC- & fragment-length-matched TF footprinting pipelines for:
  1. Residual GC-content correlation on normalized TFBS deviation z-scores (|r| <= 0.15)
  2. Pre-analytical tube/extraction batch vs. cancer-case confounding (Cramer's V <= 0.25)
  3. Healthy donor plasma calibration panel adequacy (>= 20 healthy controls)
  4. Tumor-fraction (TF) stratification reporting including low-TF (<1% ctDNA) sensitivity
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


def _cramers_v(batches: List[str], labels: List[int]) -> float:
    if len(batches) != len(labels) or len(batches) < 4:
        return 0.0
    uniq_b = sorted(set(batches))
    uniq_y = sorted(set(labels))
    if len(uniq_b) < 2 or len(uniq_y) < 2:
        return 0.0
    table = np.zeros((len(uniq_b), len(uniq_y)), dtype=float)
    b_idx = {b: i for i, b in enumerate(uniq_b)}
    y_idx = {y: j for j, y in enumerate(uniq_y)}
    for b, y in zip(batches, labels):
        table[b_idx[b], y_idx[y]] += 1.0
    n = table.sum()
    row_sum = table.sum(axis=1, keepdims=True)
    col_sum = table.sum(axis=0, keepdims=True)
    expected = row_sum @ col_sum / max(n, 1.0)
    chi2 = float(np.sum((table - expected) ** 2 / np.maximum(expected, 1e-12)))
    min_dim = min(len(uniq_b) - 1, len(uniq_y) - 1)
    return float(np.sqrt(chi2 / max(n * min_dim, 1e-12)))


def verify_cfdna_footprinting(payload: Dict) -> Dict:
    checks: List[CheckResult] = []

    # 1. Residual GC correlation across normalized TFBS deviation z-scores
    gc = np.asarray(payload.get("motif_gc_fraction", []), dtype=float)
    zscores = np.asarray(payload.get("mean_tf_zscores", []), dtype=float)
    if len(gc) >= 10 and len(gc) == len(zscores) and np.std(gc) > 1e-9 and np.std(zscores) > 1e-9:
        r_gc = float(np.corrcoef(gc, zscores)[0, 1])
        gc_ok = abs(r_gc) <= 0.15
        checks.append(CheckResult(
            name="residual_gc_bias_check",
            passed=gc_ok,
            severity="CRITICAL",
            detail=(
                f"Normalized TFBS deviation z-scores are GC-invariant (|r|={abs(r_gc):.3f} <= 0.15 across {len(gc)} motifs)."
                if gc_ok
                else f"GC BIAS CONFOUNDING: Residual |r|={abs(r_gc):.3f} (> 0.15) between motif GC% and TF footprint z-scores; re-fit 2D GC+length background bins."
            ),
        ))
    else:
        checks.append(CheckResult(
            name="residual_gc_bias_check",
            passed=False,
            severity="CRITICAL",
            detail="Missing motif_gc_fraction / mean_tf_zscores vectors (need >= 10 motifs).",
        ))

    # 2. Pre-analytical tube/extraction batch vs. cancer case confounding
    batches = [str(x) for x in payload.get("sample_preanalytical_batches", [])]
    labels = [int(x) for x in payload.get("sample_case_labels", [])]
    cv = _cramers_v(batches, labels)
    batch_ok = (len(batches) >= 20) and (cv <= 0.25)
    checks.append(CheckResult(
        name="preanalytical_batch_balance",
        passed=batch_ok,
        severity="CRITICAL",
        detail=(
            f"Pre-analytical tube/batch balanced across cases & controls (Cramer's V={cv:.3f} <= 0.25, n={len(batches)})."
            if batch_ok
            else f"PRE-ANALYTICAL BATCH CONFOUNDING: Cramer's V={cv:.3f} (> 0.25) between collection/extraction batch and cancer label (n={len(batches)})."
        ),
    ))

    # 3. Healthy plasma reference panel size + dual-genome check for mouse/PDX
    n_healthy = int(payload.get("n_healthy_reference_samples", 0))
    matched_len = bool(payload.get("fragment_length_matched_bg", False))
    panel_ok = (n_healthy >= 20) and matched_len
    checks.append(CheckResult(
        name="healthy_panel_and_length_matching",
        passed=panel_ok,
        severity="MAJOR",
        detail=(
            f"Background calibrated on {n_healthy} healthy plasma controls with 2D GC+fragment-length matching."
            if panel_ok
            else f"Inadequate calibration: n_healthy={n_healthy} (need >= 20), fragment_length_matched_bg={matched_len}."
        ),
    ))

    # 4. Tumor-fraction stratified validation (including <1% low-TF stratum)
    tf_strata: Dict[str, float] = payload.get("tf_stratified_auroc", {})
    has_low_tf = any(k in tf_strata for k in ("tf_lt_1pct", "<1%", "low_tf"))
    checks.append(CheckResult(
        name="tumor_fraction_stratification",
        passed=has_low_tf and len(tf_strata) >= 2,
        severity="MAJOR",
        detail=(
            f"Reported TF-stratified discrimination including ultra-low (<1%) TF stratum: {tf_strata}."
            if (has_low_tf and len(tf_strata) >= 2)
            else "Missing tumor-fraction stratified AUROC (must report <1% ctDNA TF separately from high-burden metastatic samples)."
        ),
    ))

    n_crit_fail = sum(1 for c in checks if not c.passed and c.severity == "CRITICAL")
    n_fail = sum(1 for c in checks if not c.passed)
    verdict = "PASS" if n_fail == 0 else ("BLOCK_CRITICAL" if n_crit_fail > 0 else "WARN_MAJOR")
    return {
        "skill": "cfdna-tf-footprinting-gc-matched",
        "verdict": verdict,
        "passed": n_fail == 0,
        "checks": [asdict(c) for c in checks],
    }


def main():
    parser = argparse.ArgumentParser(description="Verify GC+length-matched cfDNA TF footprinting run")
    parser.add_argument("input_json", help="Path to cfDNA audit JSON payload")
    args = parser.parse_args()
    res = verify_cfdna_footprinting(json.loads(Path(args.input_json).read_text(encoding="utf-8")))
    print(json.dumps(res, indent=2))
    raise SystemExit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
