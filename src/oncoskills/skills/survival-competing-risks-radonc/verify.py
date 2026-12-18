#!/usr/bin/env python3
"""Executable Verifier for Skill: `survival-competing-risks-radonc`.

Enforces four Radiation Oncology survival rigor gates:
  1. Immortal-time bias check for post-baseline variables (e.g. mid-RT ctDNA / adjuvant therapy)
  2. Competing-risks guardrail (Fine-Gray / Aalen-Johansen CIF vs. naive 1-KM for non-death endpoints)
  3. Proportional hazards assumption check (early vs. late hazard reversal / time-residual correlation)
  4. Events-Per-Variable (EPV >= 10) & prespecified cutoff check
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats


def verify_survival_analysis(
    df: pd.DataFrame,
    time_col: str,
    event_col: str,
    predictor_cols: List[str],
    competing_event_col: Optional[str] = None,
    used_competing_risks_model: bool = False,
    post_baseline_var_col: Optional[str] = None,
    post_baseline_measurement_time: Optional[float] = None,
    used_landmark_or_tvc: bool = False,
    risk_group_col: Optional[str] = None,
    cutoff_method: str = "prespecified",
) -> Dict:
    gates: List[Dict] = []
    times = df[time_col].values.astype(float)
    events = df[event_col].values.astype(int)
    n = len(df)
    n_events = int(np.sum(events == 1))

    # Gate 1: Immortal-Time Bias Guardrail
    if post_baseline_var_col and post_baseline_measurement_time is not None:
        early_events = int(np.sum((times < post_baseline_measurement_time) & (events == 1)))
        immortal_risk = (early_events > 0) and (not used_landmark_or_tvc)
        gates.append({
            "gate": "immortal_time_bias",
            "passed": not immortal_risk,
            "severity": "CRITICAL" if immortal_risk else "OK",
            "message": (
                f"FAIL: Immortal-time bias detected! '{post_baseline_var_col}' is measured at t={post_baseline_measurement_time}, "
                f"but {early_events} event(s) occur before that landmark and no landmarking/time-varying Cox was used."
                if immortal_risk
                else f"PASS: Post-baseline exposure properly handled (landmark/TVC={used_landmark_or_tvc}, early_events={early_events})."
            ),
        })
    else:
        gates.append({
            "gate": "immortal_time_bias",
            "passed": True,
            "severity": "OK",
            "message": "PASS: Baseline-only predictors declared (no post-baseline immortal-time exposure flagged).",
        })

    # Gate 2: Competing-Risks Guardrail (critical for RadOnc local/regional failure!)
    if competing_event_col and competing_event_col in df.columns:
        comp_rate = float(np.mean(df[competing_event_col].values == 1))
        needs_cr = comp_rate >= 0.10
        cr_ok = (not needs_cr) or used_competing_risks_model
        gates.append({
            "gate": "competing_risks",
            "passed": cr_ok,
            "severity": "CRITICAL" if not cr_ok else "OK",
            "message": (
                f"FAIL: Competing event rate is {comp_rate*100:.1f}% (>=10%), but standard KM/Cox was used instead of "
                "Aalen-Johansen CIF + Fine-Gray subdistribution / cause-specific Cox modeling (overestimates cumulative failure)."
                if not cr_ok
                else f"PASS: Competing risks properly addressed (competing rate={comp_rate*100:.1f}%, CR model={used_competing_risks_model})."
            ),
        })
    else:
        gates.append({
            "gate": "competing_risks",
            "passed": True,
            "severity": "OK",
            "message": "PASS: Overall survival / no competing-event column present.",
        })

    # Gate 3: Proportional Hazards Check (early vs. late hazard ratio consistency)
    ph_passed = True
    ph_msg = "PASS: Proportional hazards check passed (or no binary risk group provided)."
    if risk_group_col and risk_group_col in df.columns and n_events >= 12:
        grp = df[risk_group_col].values.astype(int)
        med_ev_t = float(np.median(times[events == 1]))
        # Compare event rates in high vs low risk before vs after median event time
        early_hi = np.sum((grp == 1) & (events == 1) & (times <= med_ev_t)) / max(np.sum(grp == 1), 1)
        early_lo = np.sum((grp == 0) & (events == 1) & (times <= med_ev_t)) / max(np.sum(grp == 0), 1)
        late_at_risk_hi = np.sum((grp == 1) & (times > med_ev_t))
        late_at_risk_lo = np.sum((grp == 0) & (times > med_ev_t))
        if late_at_risk_hi >= 5 and late_at_risk_lo >= 5:
            late_hi = np.sum((grp == 1) & (events == 1) & (times > med_ev_t)) / late_at_risk_hi
            late_lo = np.sum((grp == 0) & (events == 1) & (times > med_ev_t)) / late_at_risk_lo
            log_rr_early = np.log((early_hi + 0.01) / (early_lo + 0.01))
            log_rr_late = np.log((late_hi + 0.01) / (late_lo + 0.01))
            # Crossing hazards: opposite signs with substantial magnitude
            if (log_rr_early * log_rr_late < 0) and (abs(log_rr_early - log_rr_late) > 0.95):
                ph_passed = False
                ph_msg = (
                    f"FAIL: Non-proportional / crossing hazards detected! Early log-RR={log_rr_early:+.2f} vs "
                    f"Late log-RR={log_rr_late:+.2f}. Report RMST (Restricted Mean Survival Time) or time-varying HR instead of a single Cox HR."
                )
    gates.append({
        "gate": "proportional_hazards",
        "passed": ph_passed,
        "severity": "CRITICAL" if not ph_passed else "OK",
        "message": ph_msg,
    })

    # Gate 4: Events-Per-Variable (EPV >= 10) & Cutoff p-Hacking Check
    epv = n_events / max(len(predictor_cols), 1)
    cutoff_bad = cutoff_method.lower() in ("optimal_unadjusted", "min_p_sweep", "maxstat_unadjusted")
    epv_ok = (epv >= 10.0) and (not cutoff_bad)
    gates.append({
        "gate": "epv_and_cutoffs",
        "passed": epv_ok,
        "severity": "CRITICAL" if cutoff_bad else ("WARN" if epv < 10.0 else "OK"),
        "message": (
            f"FAIL: Unadjusted optimal-cutoff p-hacking ('{cutoff_method}') invalidates log-rank p-values! "
            "Use continuous risk modeling, prespecified median/tertile, or out-of-fold / Miller-Siegmund adjusted cutoffs."
            if cutoff_bad
            else (
                f"WARN: Low Events-Per-Variable (EPV={epv:.1f} < 10; {n_events} events / {len(predictor_cols)} predictors). "
                "Use Ridge/L1 penalized Cox rather than unpenalized multivariable Cox."
                if epv < 10.0
                else f"PASS: Adequate EPV={epv:.1f} ({n_events} events / {len(predictor_cols)} predictors) and prespecified cutoff ('{cutoff_method}')."
            )
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "survival-competing-risks-radonc",
        "verdict": "PASS" if overall else "FAIL",
        "n_events": n_events,
        "epv": round(epv, 2),
        "gates": gates,
    }
