#!/usr/bin/env python3
"""Executable Verifier for Skill: `multi-omic-integration` (Esfahani Lab, v2.1.0).

Synchronized line-for-line with `SKILL.md` (strictly fail-closed: all safety booleans
default to `False`). Provides three entry points:
  1. `compute_nadeau_bengio_test(...)`: Exact two-sided Nadeau & Bengio (2003) corrected
     resampled t-test across J = R * K repeated CV outer folds.
  2. `verify_multiomic_integration_pipeline(...)`: Full hardened multi-table audit gate
     enforcing cross-omic identity, MFA/AJIVE spectral & Frobenius scaling, binary-mutation
     non-zscore guard, hierarchical (patient_id, slide_id/scan_id) & cross-site/LOSO splits,
     pretraining-cohort disjointness, CovBat/unseen-site batch equivalence (PERMANOVA R^2 +
     95% CI upper + linear site-probe macro-AUC), MultiVI/scIB thresholds, MNAR & Test-Time
     Synthetic Masking Stability, locked inner-CV unimodal ablation (two-sided Nadeau-Bengio,
     paired bootstrap 95% CI > 0, delta >= +0.02), Alignment-Shuffle & High-p SHAP/CPI
     dominance controls, binary vs. horizon-specific survival calibration + DCA net benefit,
     both mandatory Positive Controls (Cis-Regulatory Concordance + Semi-Synthetic Synergy),
     and full-universe BH-FDR.
  3. `verify_multiomic_fusion(...)`: Strictly fail-closed lightweight wrapper preserving
     compatibility with planted-trap benchmark harnesses (`block_scaling_applied=False`,
     `imputed_inside_cv_only=False` by default).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy.stats import t as student_t
from statsmodels.stats.multitest import multipletests


def compute_nadeau_bengio_test(
    fusion_fold_scores: Sequence[float],
    best_unimodal_fold_scores: Sequence[float],
    n_train: int,
    n_test: int,
) -> Dict[str, float]:
    """Two-sided Nadeau & Bengio (2003) corrected resampled t-test over J = R * K folds."""
    f_arr = np.asarray(fusion_fold_scores, dtype=float)
    u_arr = np.asarray(best_unimodal_fold_scores, dtype=float)
    if f_arr.shape != u_arr.shape or f_arr.ndim != 1 or len(f_arr) < 2:
        raise ValueError("Fold score arrays must be 1-D, equal length, with J >= 2.")
    if n_train <= 0 or n_test <= 0:
        raise ValueError("n_train and n_test must be strictly positive integers.")

    diffs = f_arr - u_arr
    j_folds = len(diffs)
    mean_diff = float(np.mean(diffs))
    var_diff = float(np.var(diffs, ddof=1))
    corr_factor = (1.0 / j_folds) + (float(n_test) / float(n_train))
    se = float(np.sqrt(max(corr_factor * var_diff, 0.0)))
    df = j_folds - 1

    if se == 0.0:
        if mean_diff == 0.0:
            t_stat, p_val = 0.0, 1.0
        else:
            t_stat = float(np.sign(mean_diff) * np.inf)
            p_val = 0.0
    else:
        t_stat = mean_diff / se
        p_val = float(2.0 * student_t.sf(abs(t_stat), df=df))

    return {
        "mean_diff": mean_diff,
        "se_corrected": se,
        "t_stat": float(t_stat),
        "p_value": p_val,
        "df": int(df),
        "significant_05": bool((p_val < 0.05) and (mean_diff > 0.0)),
    }


def verify_multiomic_fusion(
    modality_shapes: Dict[str, int],
    patient_ids: np.ndarray,
    fold_ids: np.ndarray,
    block_scaling_applied: bool = False,
    missing_modality_frac: float = 0.0,
    imputed_inside_cv_only: bool = False,
    unimodal_aucs: Optional[Dict[str, float]] = None,
    fused_auc: float = 0.0,
) -> Dict:
    """Fail-closed lightweight 4-gate verifier compatible with planted-trap harnesses."""
    gates: List[Dict] = []

    # Gate 1: Patient-level fold alignment across modalities
    pid_folds: Dict[str, set] = {}
    for p, f in zip(patient_ids, fold_ids):
        pid_folds.setdefault(str(p), set()).add(int(f))
    leaked = [p for p, fs in pid_folds.items() if len(fs) > 1]
    gates.append({
        "gate": "cross_modality_patient_alignment",
        "passed": len(leaked) == 0,
        "severity": "CRITICAL" if leaked else "OK",
        "message": (
            f"FAIL: {len(leaked)} patient(s) span multiple CV folds across modalities; enforce hierarchical patient-grouped nested CV."
            if leaked
            else "PASS: Zero patient-level split leakage across multi-omic blocks."
        ),
    })

    # Gate 2: Modality dimensionality / variance domination check (fail-closed default=False)
    dims = list(modality_shapes.values())
    dim_ratio = max(dims) / max(min(dims), 1) if len(dims) >= 2 else 1.0
    scale_fail = (dim_ratio >= 10.0) and (not bool(block_scaling_applied))
    gates.append({
        "gate": "modality_block_scaling",
        "passed": not scale_fail,
        "severity": "CRITICAL" if scale_fail else "OK",
        "message": (
            f"FAIL: Severe modality dimensionality imbalance ({dim_ratio:.1f}x ratio across {modality_shapes}) "
            "without MFA/AJIVE spectral & block-Frobenius scaling (high-dim omics will drown out smaller blocks)."
            if scale_fail
            else f"PASS: Block scaling verified (dim ratio={dim_ratio:.1f}x, block_scaling={block_scaling_applied})."
        ),
    })

    # Gate 3: Missing-modality leakage check (fail-closed default=False)
    miss_fail = (missing_modality_frac > 0.0) and (not bool(imputed_inside_cv_only))
    miss_extreme = missing_modality_frac > 0.50
    gates.append({
        "gate": "missing_modality_leakage",
        "passed": (not miss_fail) and (not miss_extreme),
        "severity": "CRITICAL" if (miss_fail or miss_extreme) else ("WARN" if missing_modality_frac > 0.25 else "OK"),
        "message": (
            f"FAIL: Missing modality fraction ({missing_modality_frac*100:.1f}%) exceeds 50% early/intermediate fusion limit or was imputed outside CV folds."
            if (miss_fail or miss_extreme)
            else f"PASS: Missing modality handling safe (missing={missing_modality_frac*100:.1f}%, in_fold={imputed_inside_cv_only})."
        ),
    })

    # Gate 4: Mandatory Unimodal Ablation Baseline
    has_ablation = bool(unimodal_aucs) and len(unimodal_aucs) >= len(modality_shapes)
    best_uni = max(unimodal_aucs.values()) if unimodal_aucs else 0.0
    lift = fused_auc - best_uni if has_ablation else 0.0
    gates.append({
        "gate": "unimodal_ablation_benchmark",
        "passed": has_ablation,
        "severity": "CRITICAL" if not has_ablation else ("WARN" if lift < 0.02 else "OK"),
        "message": (
            "FAIL: Missing mandatory unimodal ablation baselines! Multi-omic fusion MUST be compared against each individual modality."
            if not has_ablation
            else f"PASS: Full unimodal ablations reported (best unimodal={best_uni:.3f}, fused={fused_auc:.3f}, delta={lift:+.3f})."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "multi-omic-integration",
        "verdict": "PASS" if overall else "FAIL",
        "gates": gates,
    }


def verify_multiomic_integration_pipeline(
    modality_meta_df: pd.DataFrame,
    cv_assignments_df: pd.DataFrame,
    ablation_folds_df: pd.DataFrame,
    bootstrap_ci_dict: Dict[str, float],
    batch_qc_dict: Dict[str, float],
    positive_controls_dict: Dict[str, float],
    stats_df: pd.DataFrame,
    n_total_hypotheses_tested: int,
    endpoint_type: str = "survival",
    n_train_per_fold: int = 0,
    n_test_per_fold: int = 0,
    in_fold_preprocessing_verified: bool = False,
    in_fold_batch_correction_verified: bool = False,
    modality_spectral_scaling_applied: bool = False,
    binary_mutation_non_zscore_verified: bool = False,
    transductive_full_cohort_fit_avoided: bool = False,
    oos_latent_projection_frozen: bool = False,
    winning_fusion_locked_in_inner_cv: bool = False,
    pretraining_overlap_verified_zero: bool = False,
    cross_site_holdout_evaluated: bool = False,
    landmark_time: Optional[float] = None,
    competing_risks_modeled: bool = False,
    ph_checked: bool = False,
    single_cell_mode: bool = False,
    uses_pretrained_foundation_encoder: bool = False,
    raise_on_fail: bool = True,
) -> Dict:
    """Hardened v2.1.0 multi-table audit gate synchronized line-for-line with SKILL.md.

    Every safety boolean defaults strictly to `False` (zero honor-system bypasses).
    """
    gates: List[Dict] = []

    def _add(gate: str, passed: bool, severity_if_fail: str, msg_pass: str, msg_fail: str) -> None:
        gates.append({
            "gate": gate,
            "passed": bool(passed),
            "severity": "OK" if passed else severity_if_fail,
            "message": msg_pass if passed else msg_fail,
        })

    # ------------------------------------------------------------------
    # Gate 1: Cross-omic genetic identity (Somalier IBS & sex match)
    # ------------------------------------------------------------------
    id_ok = True
    id_msgs: List[str] = []
    if "somalier_min_ibs" in modality_meta_df.columns:
        snp_rows = modality_meta_df["somalier_min_ibs"].dropna()
        if len(snp_rows) > 0 and float(snp_rows.min()) < 0.85:
            id_ok = False
            id_msgs.append(f"min Somalier IBS={float(snp_rows.min()):.3f} < 0.85")
    if "somalier_max_cross_ibs" in modality_meta_df.columns:
        cross_rows = modality_meta_df["somalier_max_cross_ibs"].dropna()
        if len(cross_rows) > 0 and float(cross_rows.max()) >= 0.30:
            id_ok = False
            id_msgs.append(f"max cross-patient IBS={float(cross_rows.max()):.3f} >= 0.30")
    if "sex_concordance_frac" in modality_meta_df.columns:
        sex_rows = modality_meta_df["sex_concordance_frac"].dropna()
        if len(sex_rows) > 0 and float(sex_rows.min()) < 1.0:
            id_ok = False
            id_msgs.append(f"sex concordance={float(sex_rows.min()):.3f} < 1.0")
    _add(
        "cross_omic_identity",
        id_ok,
        "CRITICAL",
        "PASS: Cross-omic Somalier IBS (>=0.85, cross <0.30) and sex concordance verified.",
        "FAIL: Cross-omic identity failure: " + "; ".join(id_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 2: MFA/AJIVE Spectral + Block Frobenius Scaling & Binary Guard
    # ------------------------------------------------------------------
    scale_ok = bool(modality_spectral_scaling_applied)
    scale_msgs: List[str] = []
    if not modality_spectral_scaling_applied:
        scale_msgs.append("modality_spectral_scaling_applied is False")
    if "scaled_sigma1_sq" in modality_meta_df.columns and len(modality_meta_df) >= 2:
        s1 = modality_meta_df["scaled_sigma1_sq"].astype(float)
        s1_ratio = float(s1.max() / max(s1.min(), 1e-12))
        if s1_ratio > 2.5:
            scale_ok = False
            scale_msgs.append(f"leading singular-value ratio sigma_1^2 max/min={s1_ratio:.2f} > 2.5")
    else:
        scale_ok = False
        scale_msgs.append("missing scaled_sigma1_sq column for MFA/AJIVE spectral verification")
    if "scaled_frob_norm_sq" in modality_meta_df.columns and len(modality_meta_df) >= 2:
        fn = modality_meta_df["scaled_frob_norm_sq"].astype(float)
        fn_ratio = float(fn.max() / max(fn.min(), 1e-12))
        if fn_ratio > 10.0:
            scale_ok = False
            scale_msgs.append(f"scaled Frobenius energy ratio={fn_ratio:.2f} > 10.0")
    has_binary = (
        "is_binary_sparse" in modality_meta_df.columns
        and bool(modality_meta_df["is_binary_sparse"].fillna(False).any())
    )
    if has_binary and not bool(binary_mutation_non_zscore_verified):
        scale_ok = False
        scale_msgs.append("sparse binary mutation block present without binary_mutation_non_zscore_verified=True")
    _add(
        "modality_spectral_and_block_scaling",
        scale_ok,
        "CRITICAL",
        "PASS: MFA/AJIVE spectral scaling (sigma_1^2 balanced), Frobenius bounds, and binary-mutation guard verified.",
        "FAIL: Modality scaling violation: " + "; ".join(scale_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 3: Block-Missingness, MNAR & Test-Time Synthetic Masking Stability
    # ------------------------------------------------------------------
    miss_ok = True
    miss_msgs: List[str] = []
    max_miss = float(modality_meta_df["block_missing_frac"].max()) if "block_missing_frac" in modality_meta_df.columns else 0.0
    if max_miss > 0.50:
        miss_ok = False
        miss_msgs.append(f"max block_missing_frac={max_miss:.2f} > 0.50 limit for joint early/intermediate fusion")
    mnar_active = (
        "mnar_outcome_p" in modality_meta_df.columns
        and bool((modality_meta_df["mnar_outcome_p"].dropna() < 0.05).any())
    )
    if mnar_active:
        arms_present = set(ablation_folds_df["arm"].astype(str).unique())
        if "Arm0_missingness" not in arms_present:
            miss_ok = False
            miss_msgs.append("MNAR detected (p < 0.05) without mandatory Arm0_missingness negative control")
        mask_shift = batch_qc_dict.get("synthetic_masking_max_abs_risk_shift", None)
        mask_rho = batch_qc_dict.get("synthetic_masking_min_spearman_rho", None)
        if mask_shift is None or mask_rho is None:
            miss_ok = False
            miss_msgs.append("MNAR active without Test-Time Synthetic Masking Stress Test metrics")
        elif float(mask_shift) > 0.05 or float(mask_rho) < 0.80:
            miss_ok = False
            miss_msgs.append(
                f"Test-Time Synthetic Masking unstable (max_abs_risk_shift={mask_shift:.3f} > 0.05 or min_rho={mask_rho:.3f} < 0.80)"
            )
    if "batch_cramers_v" in modality_meta_df.columns:
        max_v = float(modality_meta_df["batch_cramers_v"].fillna(0.0).max())
        if max_v > 0.30 and not bool(cross_site_holdout_evaluated):
            miss_ok = False
            miss_msgs.append(f"batch-modality confounding Cramer's V={max_v:.2f} > 0.30 without cross-site holdout")
    _add(
        "missing_modality_mnar_and_masking",
        miss_ok,
        "CRITICAL",
        "PASS: Block-missingness (<=50%), MNAR diagnostics, and Test-Time Synthetic Masking Stability verified.",
        "FAIL: Missing-modality / MNAR violation: " + "; ".join(miss_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 4: Batch Harmonization Equivalence (R^2 + 95% CI + Site-Probe AUC) & Single-Cell scIB
    # ------------------------------------------------------------------
    batch_ok = bool(in_fold_batch_correction_verified)
    batch_msgs: List[str] = []
    if not in_fold_batch_correction_verified:
        batch_msgs.append("in_fold_batch_correction_verified is False")
    perm_r2 = batch_qc_dict.get("permanova_batch_r2", None)
    perm_r2_ci_hi = batch_qc_dict.get("permanova_batch_r2_ci_hi", None)
    site_probe_auc = batch_qc_dict.get("linear_site_probe_macro_auc", None)
    if perm_r2 is None or perm_r2_ci_hi is None:
        batch_ok = False
        batch_msgs.append("missing permanova_batch_r2 or permanova_batch_r2_ci_hi (p > 0.05 alone is invalid)")
    elif float(perm_r2) >= 0.03 or float(perm_r2_ci_hi) >= 0.05:
        batch_ok = False
        batch_msgs.append(f"PERMANOVA batch equivalence failed (R^2={perm_r2:.4f}, 95% CI hi={perm_r2_ci_hi:.4f})")
    if site_probe_auc is None:
        batch_ok = False
        batch_msgs.append("missing linear_site_probe_macro_auc on frozen fused embeddings")
    elif float(site_probe_auc) > 0.65:
        batch_ok = False
        batch_msgs.append(f"linear site-probe macro-AUC={site_probe_auc:.3f} > 0.65 (hospital/scanner shortcut leakage)")
    if single_cell_mode:
        ilisi_n = batch_qc_dict.get("normalized_ilisi", 0.0)
        clisi_n = batch_qc_dict.get("normalized_clisi", 0.0)
        scib_bio = batch_qc_dict.get("scib_bio_conservation", 0.0)
        if float(ilisi_n) < 0.70 or float(clisi_n) < 0.90 or float(scib_bio) < 0.60:
            batch_ok = False
            batch_msgs.append(
                f"Single-cell integration failed (norm_iLISI={ilisi_n:.2f}<0.70, norm_cLISI={clisi_n:.2f}<0.90, scIB_bio={scib_bio:.2f}<0.60)"
            )
    _add(
        "batch_harmonization_equivalence",
        batch_ok,
        "CRITICAL",
        f"PASS: Batch equivalence verified (PERMANOVA R^2={perm_r2:.4f}, CI hi={perm_r2_ci_hi:.4f}, site-probe AUC={site_probe_auc:.3f}).",
        "FAIL: Batch harmonization / shortcut violation: " + "; ".join(batch_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 5: Hierarchical (patient_id, slide_id/scan_id) CV, Cross-Site Holdout,
    #         Frozen OOS Projection, Pretraining Disjointness & Landmarking
    # ------------------------------------------------------------------
    cv_ok = (
        bool(in_fold_preprocessing_verified)
        and bool(transductive_full_cohort_fit_avoided)
        and bool(oos_latent_projection_frozen)
        and bool(winning_fusion_locked_in_inner_cv)
    )
    cv_msgs: List[str] = []
    if not in_fold_preprocessing_verified:
        cv_msgs.append("in_fold_preprocessing_verified is False")
    if not transductive_full_cohort_fit_avoided:
        cv_msgs.append("transductive_full_cohort_fit_avoided is False")
    if not oos_latent_projection_frozen:
        cv_msgs.append("oos_latent_projection_frozen is False")
    if not winning_fusion_locked_in_inner_cv:
        cv_msgs.append("winning_fusion_locked_in_inner_cv is False (winner's-curse post-selection bias)")
    if uses_pretrained_foundation_encoder and not bool(pretraining_overlap_verified_zero):
        cv_ok = False
        cv_msgs.append("pretrained foundation encoder used without pretraining_overlap_verified_zero=True")

    # Check hierarchical train/test patient_id, slide_id, scan_id disjointness per (repeat_id, fold_id)
    group_cols = [c for c in ["patient_id", "slide_id", "scan_id"] if c in cv_assignments_df.columns]
    if "patient_id" not in group_cols:
        cv_ok = False
        cv_msgs.append("cv_assignments_df missing patient_id column")
    else:
        for (rep, fld), grp in cv_assignments_df.groupby(["repeat_id", "fold_id"]):
            tr = grp[grp["split"] == "train"]
            te = grp[grp["split"] == "test"]
            for col in group_cols:
                overlap = set(tr[col].dropna().astype(str)) & set(te[col].dropna().astype(str))
                if overlap:
                    cv_ok = False
                    cv_msgs.append(f"{col} overlap ({len(overlap)}) in repeat={rep}, fold={fld}")
                    break

    # Cross-site holdout mandatory whenever >= 2 sites exist
    if "site_id" in cv_assignments_df.columns:
        n_sites = int(cv_assignments_df["site_id"].dropna().nunique())
        if n_sites >= 2 and not bool(cross_site_holdout_evaluated):
            cv_ok = False
            cv_msgs.append(f"{n_sites} sites present without cross_site_holdout_evaluated=True (mandatory for >=2 sites)")

    # Landmarking / immortal-time leakage check for post-baseline assays
    if "assay_time" in cv_assignments_df.columns and "event_time" in cv_assignments_df.columns:
        max_assay_t = float(cv_assignments_df["assay_time"].dropna().max()) if len(cv_assignments_df["assay_time"].dropna()) else 0.0
        if max_assay_t > 0.0:
            if landmark_time is None:
                cv_ok = False
                cv_msgs.append(f"post-baseline assay_time ({max_assay_t}) without pre-specified landmark_time")
            else:
                bad_lm = cv_assignments_df[
                    (cv_assignments_df["assay_time"] > landmark_time)
                    | (cv_assignments_df["event_time"] <= landmark_time)
                ]
                if len(bad_lm) > 0:
                    cv_ok = False
                    cv_msgs.append(f"{len(bad_lm)} rows violate assay_time <= landmark_time ({landmark_time}) < event_time")
    _add(
        "hierarchical_cv_and_leakage",
        cv_ok,
        "CRITICAL",
        "PASS: Hierarchical (patient/slide/scan) CV, cross-site holdout, frozen OOS projection, inner-CV lock, and landmarking verified.",
        "FAIL: Leakage / split violation: " + "; ".join(cv_msgs[:6]),
    )

    # ------------------------------------------------------------------
    # Gate 6: Mandatory Unimodal Ablation, Two-Sided Nadeau-Bengio,
    #         Clinically Meaningful Margin (>= +0.02), Alignment-Shuffle & High-p Dominance
    # ------------------------------------------------------------------
    abl_ok = True
    abl_msgs: List[str] = []
    arms = set(ablation_folds_df["arm"].astype(str).unique())
    fusion_arms = sorted(a for a in arms if a.startswith("Fusion"))
    uni_arms = sorted(a for a in arms if a.startswith("U_"))
    if not fusion_arms or not uni_arms or "ArmC_clinical" not in arms:
        abl_ok = False
        abl_msgs.append("ablation_folds_df must include ArmC_clinical, all U_<modality> arms, and Fusion_<method>")
    else:
        # Pick primary fusion arm (locked in inner CV) and best unimodal/clinical baseline
        f_arm = fusion_arms[0]
        base_candidates = uni_arms + ["ArmC_clinical"]
        if "Arm0_missingness" in arms:
            base_candidates.append("Arm0_missingness")
        mean_by_arm = ablation_folds_df.groupby("arm")["metric_value"].mean().to_dict()
        best_base_arm = max(base_candidates, key=lambda a: mean_by_arm[a])

        f_df = ablation_folds_df[ablation_folds_df["arm"] == f_arm].sort_values(["repeat_id", "fold_id"])
        b_df = ablation_folds_df[ablation_folds_df["arm"] == best_base_arm].sort_values(["repeat_id", "fold_id"])
        if len(f_df) != len(b_df) or len(f_df) < 2 or n_train_per_fold <= 0 or n_test_per_fold <= 0:
            abl_ok = False
            abl_msgs.append("invalid paired outer-fold ablation table or n_train_per_fold/n_test_per_fold <= 0")
        else:
            nb = compute_nadeau_bengio_test(
                f_df["metric_value"].values,
                b_df["metric_value"].values,
                n_train=n_train_per_fold,
                n_test=n_test_per_fold,
            )
            delta_uni_ci_lo = float(bootstrap_ci_dict.get("delta_vs_best_unimodal_ci_lo", -1.0))
            delta_clin_ci_lo = float(bootstrap_ci_dict.get("delta_vs_clinical_ci_lo", -1.0))
            if not nb["significant_05"]:
                abl_ok = False
                abl_msgs.append(
                    f"two-sided Nadeau-Bengio not significant vs {best_base_arm} (delta={nb['mean_diff']:+.4f}, p_NB={nb['p_value']:.4f})"
                )
            if nb["mean_diff"] < 0.02:
                abl_ok = False
                abl_msgs.append(
                    f"fusion gain delta={nb['mean_diff']:+.4f} < +0.02 clinically meaningful effect margin over {best_base_arm}"
                )
            if delta_uni_ci_lo <= 0.0 or delta_clin_ci_lo <= 0.0:
                abl_ok = False
                abl_msgs.append(
                    f"paired bootstrap 95% CI lower bound <= 0 (vs_best_uni={delta_uni_ci_lo:+.4f}, vs_clin={delta_clin_ci_lo:+.4f})"
                )

    # Alignment-Shuffle & Label-Permutation Negative Controls
    shuf_diff_ci_lo = float(bootstrap_ci_dict.get("real_minus_shuffled_ci_lo", -1.0))
    shuf_vs_uni_p = float(bootstrap_ci_dict.get("shuffled_vs_best_unimodal_p_nb", 0.0))
    shuf_delta = float(bootstrap_ci_dict.get("shuffled_minus_best_unimodal_delta", 1.0))
    perm_score = float(bootstrap_ci_dict.get("label_perm_oof_score", 0.0))
    if shuf_diff_ci_lo <= 0.0 or (shuf_delta > 0.0 and shuf_vs_uni_p < 0.05):
        abl_ok = False
        abl_msgs.append(
            f"Alignment-Shuffle negative control failed (real-shuf CI lo={shuf_diff_ci_lo:+.4f}, shuf_delta={shuf_delta:+.4f}, p_NB={shuf_vs_uni_p:.4f})"
        )
    if not (0.45 <= perm_score <= 0.55):
        abl_ok = False
        abl_msgs.append(f"Label-permutation OOF score={perm_score:.3f} outside null band [0.45, 0.55]")

    # High-p Modality Dominance Stress Test (SHAP >= 5% or CPI p < 0.05 for predictive unimodal views)
    if {"unimodal_metric", "shap_mass_frac", "cpi_p_value"}.issubset(modality_meta_df.columns):
        thresh = 0.58 if endpoint_type == "survival" else 0.60
        pred_mods = modality_meta_df[modality_meta_df["unimodal_metric"].astype(float) >= thresh]
        drowned = pred_mods[
            (pred_mods["shap_mass_frac"].astype(float) < 0.05)
            & (pred_mods["cpi_p_value"].astype(float) >= 0.05)
        ]
        if len(drowned) > 0:
            abl_ok = False
            abl_msgs.append(
                f"predictive modalities drowned in fusion (<5% SHAP & CPI p>=0.05): {list(drowned['modality'])}"
            )
    _add(
        "unimodal_ablation_and_negative_controls",
        abl_ok,
        "CRITICAL",
        "PASS: Two-sided Nadeau-Bengio (p<0.05), clinically meaningful gain (>=+0.02), bootstrap 95% CI > 0, Alignment-Shuffle, Label-Perm, and SHAP/CPI dominance verified.",
        "FAIL: Unimodal ablation / negative-control failure: " + "; ".join(abl_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 7: Calibration (Binary vs. Horizon Survival), DCA, Competing Risks, PH & Full-Universe BH-FDR
    # ------------------------------------------------------------------
    cal_ok = True
    cal_msgs: List[str] = []
    cal_slope = batch_qc_dict.get("cal_slope", None)
    delta_bss = batch_qc_dict.get("delta_bss", None)
    dca_ci_lo = batch_qc_dict.get("dca_delta_nb_ci_lo", None)
    if cal_slope is None or not (0.80 <= float(cal_slope) <= 1.20):
        cal_ok = False
        cal_msgs.append(f"cal_slope={cal_slope} outside [0.80, 1.20]")
    if delta_bss is None or float(delta_bss) <= 0.0:
        cal_ok = False
        cal_msgs.append(f"delta_bss={delta_bss} <= 0 (must improve proper Brier Skill Score)")
    if dca_ci_lo is None or float(dca_ci_lo) <= 0.0:
        cal_ok = False
        cal_msgs.append(f"DCA delta_nb 95% CI lower bound={dca_ci_lo} <= 0")

    if endpoint_type == "binary":
        citl = batch_qc_dict.get("citl_log_odds", None)
        if citl is None or abs(float(citl)) > 0.15:
            cal_ok = False
            cal_msgs.append(f"binary |CITL_log_odds|={citl} > 0.15")
    else:
        oe_ratio = batch_qc_dict.get("survival_oe_ratio_at_t_star", None)
        if oe_ratio is None or not (0.85 <= float(oe_ratio) <= 1.15):
            cal_ok = False
            cal_msgs.append(f"survival O/E(t*)={oe_ratio} outside [0.85, 1.15]")
        if not bool(ph_checked):
            cal_ok = False
            cal_msgs.append("ph_checked is False for survival endpoint")
        comp_cif = float(batch_qc_dict.get("competing_event_cif", 0.0))
        if comp_cif >= 0.05 and not bool(competing_risks_modeled):
            cal_ok = False
            cal_msgs.append(f"competing-event CIF={comp_cif:.3f} >= 0.05 without competing_risks_modeled=True")

    # Full-universe BH-FDR check
    if len(stats_df) != int(n_total_hypotheses_tested) or "p_value" not in stats_df.columns:
        cal_ok = False
        cal_msgs.append(f"stats_df rows ({len(stats_df)}) != n_total_hypotheses_tested ({n_total_hypotheses_tested}) or missing p_value")
    elif "q_value" in stats_df.columns and len(stats_df) > 0:
        expected_q = multipletests(stats_df["p_value"].astype(float).values, method="fdr_bh")[1]
        if float(np.max(np.abs(expected_q - stats_df["q_value"].astype(float).values))) > 1e-3:
            cal_ok = False
            cal_msgs.append("reported q_value deviates from exact full-universe BH-FDR")
    _add(
        "calibration_survival_dca_fdr",
        cal_ok,
        "CRITICAL",
        f"PASS: {endpoint_type.capitalize()} calibration, proper BSS/DCA net benefit, survival diagnostics, and full-universe BH-FDR verified.",
        "FAIL: Calibration / survival / FDR failure: " + "; ".join(cal_msgs),
    )

    # ------------------------------------------------------------------
    # Gate 8: Two Mandatory Positive Controls (Cis-Regulatory Concordance + Semi-Synthetic Synergy)
    # ------------------------------------------------------------------
    pos_ok = True
    pos_msgs: List[str] = []
    cis_r = positive_controls_dict.get("cis_concordance_abs_r", None)
    cis_q = positive_controls_dict.get("cis_concordance_bh_fdr_q", None)
    syn_p = positive_controls_dict.get("semisynthetic_synergy_p_nb", None)
    syn_delta = positive_controls_dict.get("semisynthetic_synergy_delta", None)
    if cis_r is None or cis_q is None or float(cis_r) < 0.50 or float(cis_q) >= 0.01:
        pos_ok = False
        pos_msgs.append(
            f"Positive Control 1 (Cis-Regulatory Concordance) failed (|r|={cis_r} < 0.50 or q={cis_q} >= 0.01)"
        )
    if syn_p is None or syn_delta is None or float(syn_p) >= 0.05 or float(syn_delta) <= 0.0:
        pos_ok = False
        pos_msgs.append(
            f"Positive Control 2 (Semi-Synthetic Cross-Omic Synergy) failed (p_NB={syn_p} >= 0.05 or delta={syn_delta} <= 0)"
        )
    _add(
        "mandatory_positive_controls",
        pos_ok,
        "CRITICAL",
        f"PASS: Both Positive Controls passed (cis |r|={cis_r:.2f}, q={cis_q:.4f}; semi-synthetic delta={syn_delta:+.3f}, p_NB={syn_p:.4f}).",
        "FAIL: Positive-control failure: " + "; ".join(pos_msgs),
    )

    # Optional MOFA+/MultiVI seed stability check when present
    if "latent_min_seed_corr" in batch_qc_dict:
        seed_r = float(batch_qc_dict["latent_min_seed_corr"])
        _add(
            "latent_seed_reproducibility",
            seed_r >= 0.85,
            "CRITICAL",
            f"PASS: Cross-seed latent factor stability verified (min |r|={seed_r:.3f} >= 0.85).",
            f"FAIL: Unstable latent factors across random seeds (min |r|={seed_r:.3f} < 0.85).",
        )

    critical_failures = [g for g in gates if (not g["passed"]) and g["severity"] == "CRITICAL"]
    verdict = "PASS" if len(critical_failures) == 0 else "FAIL"
    report = {
        "skill": "multi-omic-integration",
        "version": "2.1.0",
        "verdict": verdict,
        "n_gates": len(gates),
        "n_failed_critical": len(critical_failures),
        "gates": gates,
    }
    if raise_on_fail and verdict == "FAIL":
        summary = " | ".join(f"[{g['gate']}] {g['message']}" for g in critical_failures)
        raise AssertionError(f"Multi-omic integration audit FAILED ({len(critical_failures)} critical gates): {summary}")
    return report
