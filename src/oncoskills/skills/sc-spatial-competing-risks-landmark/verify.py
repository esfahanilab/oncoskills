#!/usr/bin/env python3
"""Executable Statistical Rigor Verifier for OncoSkill: sc-spatial-competing-risks-landmark.

Audits Clinical-to-scRNA/Spatial competing-risks & landmark survival pipelines for:
  1. Immortal-time bias guard (on-treatment biopsies landmarked at biopsy_time; zero events before landmark)
  2. Competing-risks estimator enforcement (blocks naive 1-KM when competing events >= 10% of events)
  3. Simplex-closure collinearity guard (blocks raw sum-to-1 cell-type proportions without CLR/ILR/ref drop)
  4. Events-Per-Variable (EPV) & penalization adequacy check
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


def verify_sc_spatial_competing_risks(payload: Dict) -> Dict:
    checks: List[CheckResult] = []

    # 1. Immortal-time bias / Landmarking check for on-treatment biopsies
    biopsy_timing = str(payload.get("biopsy_timing", "baseline")).lower()
    landmark_applied = bool(payload.get("landmark_applied", False))
    landmark_time = float(payload.get("landmark_time_days", 0.0))
    event_times = np.asarray(payload.get("event_times_days", []), dtype=float)

    if biopsy_timing in ("on_treatment", "post_rt", "longitudinal"):
        pre_landmark_events = int(np.sum(event_times < landmark_time)) if len(event_times) else 0
        lm_ok = landmark_applied and (landmark_time > 0.0) and (pre_landmark_events == 0)
        checks.append(CheckResult(
            name="immortal_time_landmark_guard",
            passed=lm_ok,
            severity="CRITICAL",
            detail=(
                f"On-treatment biopsy cohort properly landmarked at t0={landmark_time:.1f}d with 0 pre-landmark events."
                if lm_ok
                else f"IMMORTAL-TIME BIAS: On-treatment biopsy cohort has landmark_applied={landmark_applied}, t0={landmark_time:.1f}d, pre_landmark_events={pre_landmark_events}."
            ),
        ))
    else:
        checks.append(CheckResult(
            name="immortal_time_landmark_guard",
            passed=True,
            severity="CRITICAL",
            detail="Baseline pre-treatment biopsy cohort (t0=0); immortal-time bias not triggered.",
        ))

    # 2. Competing-risks estimator check (blocks naive 1-KM when competing deaths >= 10% of events)
    status = np.asarray(payload.get("event_status", []), dtype=int)  # 0=censored, 1=primary, 2=competing
    n_primary = int(np.sum(status == 1))
    n_competing = int(np.sum(status == 2))
    comp_share = n_competing / max(n_primary + n_competing, 1)
    estimator = str(payload.get("survival_estimator", "")).lower()
    valid_cr_estimators = {"fine_gray", "aalen_johansen", "fine_gray_and_cause_specific"}
    if comp_share >= 0.10:
        cr_ok = estimator in valid_cr_estimators
        checks.append(CheckResult(
            name="competing_risks_estimator_guard",
            passed=cr_ok,
            severity="CRITICAL",
            detail=(
                f"Competing events = {comp_share:.1%} ({n_competing}/{n_primary + n_competing}); valid competing-risks estimator '{estimator}' used."
                if cr_ok
                else f"COMPETING-RISKS VIOLATION: Competing events = {comp_share:.1%} (>=10%), but naive estimator '{estimator}' used instead of Fine-Gray/Aalen-Johansen CIF."
            ),
        ))
    else:
        checks.append(CheckResult(
            name="competing_risks_estimator_guard",
            passed=True,
            severity="CRITICAL",
            detail=f"Low competing-event burden ({comp_share:.1%} < 10%); estimator '{estimator}' acceptable.",
        ))

    # 3. Simplex-closure collinearity check on cell-type/niche proportions
    transform = str(payload.get("compositional_transform", "none")).lower()
    prop_mat = np.asarray(payload.get("predictor_proportion_matrix", []), dtype=float)
    simplex_trap = False
    if prop_mat.ndim == 2 and prop_mat.shape[1] >= 2:
        row_sums = np.sum(prop_mat, axis=1)
        is_raw_simplex = bool(np.all(prop_mat >= -1e-6) and np.allclose(row_sums, 1.0, atol=0.02))
        if is_raw_simplex and transform in ("none", "raw", ""):
            simplex_trap = True
    checks.append(CheckResult(
        name="compositional_simplex_collinearity_guard",
        passed=not simplex_trap,
        severity="CRITICAL",
        detail=(
            f"Cell-type/niche predictors properly transformed ('{transform}') or non-singular."
            if not simplex_trap
            else "SIMPLEX COLLINEARITY TRAP: Raw cell-type proportions summing to 1.0 passed directly into survival regression without CLR/ILR/scCODA or reference-category drop!"
        ),
    ))

    # 4. Events-Per-Variable (EPV) adequacy or penalization
    n_predictors = int(payload.get("n_model_predictors", prop_mat.shape[1] if prop_mat.ndim == 2 else 1))
    penalized = bool(payload.get("penalized_regression", False))
    epv = n_primary / max(n_predictors, 1)
    epv_ok = (epv >= 10.0) or (penalized and n_primary >= 15)
    checks.append(CheckResult(
        name="epv_and_overfitting_guard",
        passed=epv_ok,
        severity="MAJOR",
        detail=f"Primary events={n_primary}, predictors={n_predictors}, EPV={epv:.1f}, penalized={penalized}.",
    ))

    n_crit_fail = sum(1 for c in checks if not c.passed and c.severity == "CRITICAL")
    n_fail = sum(1 for c in checks if not c.passed)
    verdict = "PASS" if n_fail == 0 else ("BLOCK_CRITICAL" if n_crit_fail > 0 else "WARN_MAJOR")
    return {
        "skill": "sc-spatial-competing-risks-landmark",
        "verdict": verdict,
        "passed": n_fail == 0,
        "checks": [asdict(c) for c in checks],
    }


def main():
    parser = argparse.ArgumentParser(description="Verify scRNA/Spatial competing-risks & landmark survival run")
    parser.add_argument("input_json", help="Path to survival audit JSON payload")
    args = parser.parse_args()
    res = verify_sc_spatial_competing_risks(json.loads(Path(args.input_json).read_text(encoding="utf-8")))
    print(json.dumps(res, indent=2))
    raise SystemExit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
