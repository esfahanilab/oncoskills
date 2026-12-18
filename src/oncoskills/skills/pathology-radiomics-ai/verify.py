#!/usr/bin/env python3
"""Executable Verifier for Skill: `pathology-radiomics-ai` (Esfahani Lab Flagship, v2.0.0).

Provides two synchronized, fail-closed entry points:
  1. `verify_pathology_radiomics_pipeline(...)`: Full hardened v2.0.0 multi-table audit gate
     matching SKILL.md line-for-line (all safety flags default to False/None; zero honor-system
     bypasses; unconditional CRITICAL fail on post-mitigation linear/nonlinear site-probe
     AUC > 0.65 or worst-pair AUC > 0.70, patient/hospital/near-duplicate leakage, IBSI-2/
     contour-ICC < 0.75 across radiomics/dosiomics/multimodal, transductive vs. zero-adaptation
     ComBat rules, multimodal MNAR/dominance/LOMO ablations, ICI/IPCW calibration, pre-specified
     DCA, stacked recalibration + nonparametric incremental value, positive/faithfulness/
     repeatability/permutation controls, competing risks, and complete-universe BH-FDR).
  2. `verify_pathology_radiomics(...)`: Hardened lightweight wrapper preserving compatibility
     with planted-trap benchmark harnesses (fail-closed defaults, unconditional CRITICAL fail on
     site_probe_auc > 0.65 regardless of harmonization_applied, dosiomics/multimodal coverage,
     and optional hospital-split isolation).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

IMAGING_MODALITY_TOKENS = ("radio", "ct", "mri", "pet", "dosi", "dose", "multimodal")
WSI_MODALITY_TOKENS = ("wsi", "path", "histo", "multimodal")


def _needs_imaging_gates(modality: str) -> bool:
    m = (modality or "").lower()
    return any(tok in m for tok in IMAGING_MODALITY_TOKENS)


def _needs_wsi_gates(modality: str) -> bool:
    m = (modality or "").lower()
    return any(tok in m for tok in WSI_MODALITY_TOKENS)


def _add_gate(gates: List[Dict], gate: str, passed: bool, severity: str, message: str) -> None:
    gates.append({
        "gate": gate,
        "passed": bool(passed),
        "severity": severity,
        "message": message,
    })


def verify_pathology_radiomics(
    instances_df: pd.DataFrame,
    patient_col: str,
    fold_col: str,
    site_probe_auc: float = 1.0,
    harmonization_applied: bool = False,
    modality: str = "CT_Radiomics",
    contour_icc: float = 0.0,
    ibsi_compliant: bool = False,
    external_site_validated: bool = False,
    hospital_col: Optional[str] = None,
    site_probe_nonlinear_auc: Optional[float] = None,
    site_probe_worst_pair_auc: Optional[float] = None,
) -> Dict:
    """Hardened lightweight verifier with fail-closed defaults and zero site-probe bypasses."""
    gates: List[Dict] = []

    # Gate 1: Tile / Slice / Slide Patient-Level Split Leakage Blocker
    p_folds = instances_df.groupby(patient_col)[fold_col].nunique()
    leaked_patients = list(p_folds[p_folds > 1].index)
    _add_gate(
        gates,
        "tile_slice_patient_leakage",
        len(leaked_patients) == 0,
        "CRITICAL" if leaked_patients else "OK",
        (
            f"FAIL: Tile/slice/slide split leakage! {len(leaked_patients)} patient(s) span multiple folds."
            if leaked_patients
            else "PASS: Zero patient overlap across CV/test splits."
        ),
    )

    # Gate 1b: Optional Hospital-Level Split Isolation
    if hospital_col is not None and hospital_col in instances_df.columns:
        h_folds = instances_df.groupby(hospital_col)[fold_col].nunique()
        leaked_hospitals = list(h_folds[h_folds > 1].index)
        _add_gate(
            gates,
            "hospital_split_isolation",
            len(leaked_hospitals) == 0,
            "CRITICAL" if leaked_hospitals else "OK",
            (
                f"FAIL: Hospital leakage! {len(leaked_hospitals)} hospital(s) span multiple grouped/external folds."
                if leaked_hospitals
                else "PASS: Hospital-grouped split isolation verified."
            ),
        )

    # Gate 2: Unconditional Site / Scanner / Stain Shortcut Confounding Audit (zero bypass!)
    linear_fail = float(site_probe_auc) > 0.65
    nonlinear_fail = (site_probe_nonlinear_auc is not None) and (float(site_probe_nonlinear_auc) > 0.65)
    worst_pair_fail = (site_probe_worst_pair_auc is not None) and (float(site_probe_worst_pair_auc) > 0.70)
    site_fail = linear_fail or nonlinear_fail or worst_pair_fail
    site_warn = (not site_fail) and (
        float(site_probe_auc) > 0.60
        or (site_probe_nonlinear_auc is not None and float(site_probe_nonlinear_auc) > 0.60)
    )
    _add_gate(
        gates,
        "site_scanner_shortcut_audit",
        not site_fail,
        "CRITICAL" if site_fail else ("WARN" if site_warn else "OK"),
        (
            f"FAIL: Residual hospital/scanner/stain shortcut signal exceeds cutoff "
            f"(linear_auc={site_probe_auc:.2f}, nonlinear_auc={site_probe_nonlinear_auc}, "
            f"worst_pair_auc={site_probe_worst_pair_auc}, harmonized={harmonization_applied}). "
            "Harmonization flag never overrides residual site-probe AUC > 0.65 / worst-pair > 0.70."
            if site_fail
            else f"PASS: Site/scanner confounding controlled (linear_auc={site_probe_auc:.2f}, harmonized={harmonization_applied})."
        ),
    )

    # Gate 3: Radiomics / Dosiomics / Multimodal Contour Stability (ICC >= 0.75) & IBSI Compliance
    is_imaging = _needs_imaging_gates(modality)
    rad_fail = is_imaging and ((float(contour_icc) < 0.75) or (not bool(ibsi_compliant)))
    _add_gate(
        gates,
        "ibsi_and_contour_stability",
        not rad_fail,
        "CRITICAL" if rad_fail else "OK",
        (
            f"FAIL: Imaging/dosiomics stability failure (modality={modality}, ICC={contour_icc:.2f} < 0.75 or IBSI={ibsi_compliant})."
            if rad_fail
            else f"PASS: Feature extraction & contour stability verified (modality={modality}, ICC={contour_icc:.2f}, IBSI={ibsi_compliant})."
        ),
    )

    # Gate 4: External Hospital Validation
    _add_gate(
        gates,
        "external_hospital_validation",
        bool(external_site_validated),
        "WARN" if not external_site_validated else "OK",
        (
            "WARN: No locked external-hospital validation — restrict claims to internal discovery only."
            if not external_site_validated
            else "PASS: Locked external-hospital validation cohort verified."
        ),
    )

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "pathology-radiomics-ai",
        "verdict": "PASS" if overall else "FAIL",
        "n_instances": len(instances_df),
        "gates": gates,
    }


def verify_pathology_radiomics_pipeline(
    splits_df: pd.DataFrame,
    modality_qc_df: Optional[pd.DataFrame] = None,
    contour_icc_df: Optional[pd.DataFrame] = None,
    confound_qc: Optional[Dict] = None,
    eval_metrics: Optional[Dict] = None,
    multimodal_qc: Optional[Dict] = None,
    survival_qc: Optional[Dict] = None,
    stats_df: Optional[pd.DataFrame] = None,
    modality: str = "",
    species: str = "human",
    endpoint_type: str = "binary",
    clinical_claim: bool = True,
    n_total_features_tested: Optional[int] = None,
    patient_grouped_splits: bool = False,
    external_hospital_locked: bool = False,
    contour_icc_train_only: bool = False,
    ibsi2_verified: bool = False,
    tripod_ai_claim_metrics_complete: bool = False,
    raise_on_fail: bool = False,
) -> Dict:
    """Full hardened v2.0.0 multi-table audit gate synchronized with SKILL.md.

    All safety flags default to False and missing required audit artifacts fail closed.
    """
    gates: List[Dict] = []
    confound_qc = confound_qc or {}
    eval_metrics = eval_metrics or {}
    multimodal_qc = multimodal_qc or {}
    survival_qc = survival_qc or {}

    needs_img = _needs_imaging_gates(modality)
    needs_wsi = _needs_wsi_gates(modality)
    is_multimodal = (modality or "").lower() == "multimodal"

    # 1. Patient-Level, Hospital-Level & Near-Duplicate Split Leakage Blocker
    split_col = "cv_fold" if "cv_fold" in splits_df.columns else ("split" if "split" in splits_df.columns else None)
    split_errors: List[str] = []
    if not patient_grouped_splits:
        split_errors.append("patient_grouped_splits=False")
    if "patient_id" not in splits_df.columns or split_col is None:
        split_errors.append("splits_df missing patient_id or split/cv_fold column")
    else:
        leaked_pts = splits_df.groupby("patient_id")[split_col].nunique()
        n_leaked_pts = int((leaked_pts > 1).sum())
        if n_leaked_pts > 0:
            split_errors.append(f"{n_leaked_pts} patient(s) overlap across splits")

    if "hospital_id" not in splits_df.columns:
        split_errors.append("splits_df missing hospital_id column")
    elif split_col is not None:
        ext_mask = splits_df[split_col].astype(str).str.lower().str.contains("ext")
        if ext_mask.any():
            ext_hosp = set(splits_df.loc[ext_mask, "hospital_id"].unique())
            int_hosp = set(splits_df.loc[~ext_mask, "hospital_id"].unique())
            overlap_h = ext_hosp & int_hosp
            if overlap_h:
                split_errors.append(f"external hospital(s) overlap internal splits: {sorted(overlap_h)}")
        if bool(confound_qc.get("loho_cv", False)):
            int_df = splits_df.loc[~ext_mask] if ext_mask.any() else splits_df
            h_folds = int_df.groupby("hospital_id")[split_col].nunique()
            if int((h_folds > 1).sum()) > 0:
                split_errors.append("LOHO CV violated: hospital_id spans multiple internal folds")

    max_cos = confound_qc.get("max_cross_split_cosine")
    if max_cos is None:
        split_errors.append("missing cross-split embedding/pHash near-duplicate check (max_cross_split_cosine)")
    elif float(max_cos) > 0.98:
        split_errors.append(f"cross-split near-duplicate detected (max_cross_split_cosine={float(max_cos):.4f} > 0.98)")

    if clinical_claim and not external_hospital_locked:
        split_errors.append("external_hospital_locked=False for clinical claim")

    _add_gate(
        gates,
        "split_hospital_duplicate_leakage",
        len(split_errors) == 0,
        "CRITICAL" if split_errors else "OK",
        "FAIL: " + "; ".join(split_errors) if split_errors else "PASS: Zero patient/hospital/near-duplicate leakage across splits.",
    )

    # 2. Modality Preprocessing QC (WSI QC + IBSI-2 Imaging/Dosiomics QC)
    qc_errors: List[str] = []
    if modality_qc_df is None or len(modality_qc_df) == 0:
        qc_errors.append("modality_qc_df missing or empty")
    else:
        if needs_wsi:
            if "mpp_verified" not in modality_qc_df.columns or not bool(modality_qc_df["mpp_verified"].all()):
                qc_errors.append("WSI missing or unverified MPP")
            if "blur_frac" not in modality_qc_df.columns or float(modality_qc_df["blur_frac"].max()) > 0.25:
                qc_errors.append("WSI blur_frac > 0.25 (or column missing)")
            if "artifact_frac" not in modality_qc_df.columns or float(modality_qc_df["artifact_frac"].max()) > 0.40:
                qc_errors.append("WSI artifact_frac > 0.40 (or column missing)")
            if "n_tiles" not in modality_qc_df.columns or int(modality_qc_df["n_tiles"].min()) < 50:
                qc_errors.append("WSI n_tiles < 50 (or column missing)")
            if "stain_norm_fixed_template" in modality_qc_df.columns and not bool(modality_qc_df["stain_norm_fixed_template"].all()):
                qc_errors.append("WSI stain normalization not fit to fixed template")
        if needs_img:
            if not ibsi2_verified:
                qc_errors.append("ibsi2_verified=False (IBSI-1/IBSI-2 filter verification required)")
            if "isotropic_resampled" not in modality_qc_df.columns or not bool(modality_qc_df["isotropic_resampled"].all()):
                qc_errors.append("imaging isotropic_resampled missing or False")
            if "slice_thickness_mm" in modality_qc_df.columns:
                max_slice = float(modality_qc_df["slice_thickness_mm"].max())
                is_sbrt = bool(modality_qc_df.get("is_sbrt", pd.Series([False])).any())
                slice_cap = 1.5 if is_sbrt else 5.0
                if max_slice > slice_cap:
                    qc_errors.append(f"CT slice_thickness_mm={max_slice:.2f} > {slice_cap:.1f} mm")
            if "has_mri" in modality_qc_df.columns and bool(modality_qc_df["has_mri"].any()):
                if "mri_collewet_3sigma_norm" not in modality_qc_df.columns or not bool(
                    modality_qc_df.loc[modality_qc_df["has_mri"], "mri_collewet_3sigma_norm"].all()
                ):
                    qc_errors.append("MRI missing N4ITK + Collewet +/-3sigma clipping/intensity normalization")
            if "multi_fractionation" in modality_qc_df.columns and bool(modality_qc_df["multi_fractionation"].any()):
                if "eqd2_converted" not in modality_qc_df.columns or not bool(
                    modality_qc_df.loc[modality_qc_df["multi_fractionation"], "eqd2_converted"].all()
                ):
                    qc_errors.append("multi-fractionation RTDOSE pooled without voxel-wise EQD2 conversion")

    _add_gate(
        gates,
        "modality_ibsi2_wsi_qc",
        len(qc_errors) == 0,
        "CRITICAL" if qc_errors else "OK",
        "FAIL: " + "; ".join(qc_errors) if qc_errors else f"PASS: Modality QC & IBSI-2/WSI gates verified ({modality}).",
    )

    # 3. Contour Stability (ICC >= 0.75, train-only), Scan-Rescan Repeatability (ICC >= 0.85) & Auto-Contour QA
    if needs_img:
        icc_errors: List[str] = []
        if not contour_icc_train_only:
            icc_errors.append("contour_icc_train_only=False (test/external scans forbidden in ICC feature selection)")
        if contour_icc_df is None or len(contour_icc_df) == 0:
            icc_errors.append("contour_icc_df missing for imaging/dosiomics/multimodal pipeline")
        else:
            retained = contour_icc_df[contour_icc_df["retained"].astype(bool)] if "retained" in contour_icc_df.columns else contour_icc_df
            if len(retained) == 0:
                icc_errors.append("no retained imaging features in contour_icc_df")
            elif float(retained["icc_value"].min()) < 0.75:
                icc_errors.append(f"retained feature has contour ICC={float(retained['icc_value'].min()):.3f} < 0.75")
            if "scan_rescan_icc" in retained.columns and float(retained["scan_rescan_icc"].min()) < 0.85:
                icc_errors.append(f"retained feature fails scan-rescan repeatability ICC={float(retained['scan_rescan_icc'].min()):.3f} < 0.85")
            if "vol_abs_rho" in retained.columns:
                vol_surr = retained[retained["vol_abs_rho"] >= 0.80]
                if len(vol_surr) > 0:
                    if "vol_partial_q" not in vol_surr.columns or float(vol_surr["vol_partial_q"].max()) >= 0.05:
                        icc_errors.append("volume-surrogate feature (|rho|>=0.80) retained without volume-adjusted BH-FDR q < 0.05")

        rescan_icc = confound_qc.get("scan_rescan_icc")
        if rescan_icc is None:
            icc_errors.append("missing scan-rescan repeatability control (scan_rescan_icc)")
        elif float(rescan_icc) < 0.85:
            icc_errors.append(f"scan_rescan_icc={float(rescan_icc):.3f} < 0.85")

        if confound_qc.get("auto_segmented", False):
            dice = confound_qc.get("auto_contour_dice")
            hd95 = confound_qc.get("auto_contour_hd95_mm")
            hd95_limit = 3.0 if confound_qc.get("serial_oar_or_small_sbrt", False) else 5.0
            if dice is None or float(dice) < 0.80:
                icc_errors.append(f"auto_contour_dice={dice} < 0.80")
            if hd95 is None or float(hd95) > hd95_limit:
                icc_errors.append(f"auto_contour_hd95_mm={hd95} > {hd95_limit:.1f} mm")

        _add_gate(
            gates,
            "contour_icc_repeatability",
            len(icc_errors) == 0,
            "CRITICAL" if icc_errors else "OK",
            "FAIL: " + "; ".join(icc_errors) if icc_errors else "PASS: Train-only contour ICC >= 0.75 and scan-rescan ICC >= 0.85 verified.",
        )

    # 4. Linear + Nonlinear + Worst-Pair Site Probes, Within-Site Drift, ComBat Mode & PERMANOVA R^2
    conf_errors: List[str] = []
    lin_auc = confound_qc.get("site_probe_linear_auc")
    nl_auc = confound_qc.get("site_probe_nonlinear_auc")
    wp_auc = confound_qc.get("site_probe_worst_pair_auc")
    if lin_auc is None or float(lin_auc) > 0.65:
        conf_errors.append(f"site_probe_linear_auc={lin_auc} (> 0.65 or missing)")
    if nl_auc is None or float(nl_auc) > 0.65:
        conf_errors.append(f"site_probe_nonlinear_auc={nl_auc} (> 0.65 or missing)")
    if wp_auc is None or float(wp_auc) > 0.70:
        conf_errors.append(f"site_probe_worst_pair_auc={wp_auc} (> 0.70 or missing)")

    drift_auc = confound_qc.get("within_site_drift_auc")
    if drift_auc is not None and float(drift_auc) > 0.65:
        conf_errors.append(f"within_site_drift_auc={float(drift_auc):.3f} > 0.65")

    perm_r2 = confound_qc.get("permanova_batch_r2")
    if perm_r2 is None:
        conf_errors.append("missing permanova_batch_r2 effect-size gate")
    elif float(perm_r2) >= 0.05:
        conf_errors.append(f"permanova_batch_r2={float(perm_r2):.4f} >= 0.05 (hard stop; target < 0.02)")

    combat_mode = str(confound_qc.get("combat_mode", "unspecified")).lower()
    if bool(confound_qc.get("combat_uses_outcome", False)):
        conf_errors.append("ComBat outcome leakage (combat_uses_outcome=True)")
    if bool(confound_qc.get("combat_pooled_train_test", False)):
        conf_errors.append("ComBat pooled across train+test (combat_pooled_train_test=True)")
    if combat_mode == "transductive_unlabeled_ref_batch":
        n_unlab = int(confound_qc.get("transductive_n_unlabeled", 0) or 0)
        if n_unlab < 15:
            conf_errors.append(f"transductive ComBat requires >= 15 unlabeled external scans (got {n_unlab})")
        if not bool(confound_qc.get("zero_adaptation_benchmark_reported", False)):
            conf_errors.append("transductive ComBat used without reporting mandatory zero-adaptation single-scan benchmark")
    elif combat_mode not in ("none", "train_fold_only"):
        conf_errors.append(f"invalid or unspecified combat_mode={combat_mode!r}")

    _add_gate(
        gates,
        "site_probes_combat_permanova",
        len(conf_errors) == 0,
        "CRITICAL" if conf_errors else ("WARN" if perm_r2 is not None and float(perm_r2) >= 0.02 else "OK"),
        (
            "FAIL: " + "; ".join(conf_errors)
            if conf_errors
            else f"PASS: Linear/nonlinear/worst-pair site probes, ComBat ({combat_mode}), and PERMANOVA R^2={float(perm_r2):.4f} passed."
        ),
    )

    # 5. Mandatory Negative, Positive & Faithfulness Controls
    ctrl_errors: List[str] = []
    n_perm = int(confound_qc.get("perm_n_iterations", 0) or 0)
    p_perm = confound_qc.get("perm_p_value")
    null_auc = confound_qc.get("perm_null_auc")
    if n_perm < 100:
        ctrl_errors.append(f"perm_n_iterations={n_perm} < 100")
    if p_perm is None or float(p_perm) >= 0.01:
        ctrl_errors.append(f"perm_p_value={p_perm} (>= 0.01 or missing)")
    if null_auc is None or not (0.45 <= float(null_auc) <= 0.55):
        ctrl_errors.append(f"perm_null_auc={null_auc} outside [0.45, 0.55]")

    bg_auc = confound_qc.get("background_control_auc")
    if bg_auc is None or not (0.45 <= float(bg_auc) <= 0.55):
        ctrl_errors.append(f"background_control_auc={bg_auc} outside [0.45, 0.55]")

    pos_auc = confound_qc.get("positive_control_auc")
    pos_ok = bool(confound_qc.get("positive_control_passed", False)) or (pos_auc is not None and float(pos_auc) >= 0.85)
    if not pos_ok:
        ctrl_errors.append(f"known-biology positive control failed or missing (positive_control_auc={pos_auc})")

    adebayo_rho = confound_qc.get("adebayo_saliency_rho")
    faith_p = confound_qc.get("faithfulness_del_ins_p")
    faith_drop = confound_qc.get("faithfulness_auc_drop")
    if adebayo_rho is None or abs(float(adebayo_rho)) >= 0.20:
        ctrl_errors.append(f"Adebayo weight-randomization check failed/missing (rho={adebayo_rho}, need |rho| < 0.20)")
    if faith_p is None or float(faith_p) >= 0.05 or faith_drop is None or float(faith_drop) < 0.05:
        ctrl_errors.append(f"deletion/insertion faithfulness failed/missing (p={faith_p}, drop={faith_drop})")

    _add_gate(
        gates,
        "negative_positive_faithfulness_controls",
        len(ctrl_errors) == 0,
        "CRITICAL" if ctrl_errors else "OK",
        "FAIL: " + "; ".join(ctrl_errors) if ctrl_errors else "PASS: Permutation (>=100), background, positive biology, Adebayo & faithfulness controls passed.",
    )

    # 6. Multimodal Fusion Gates (MNAR Leakage, Variance Domination, Full LOMO Ablation)
    if is_multimodal:
        mm_errors: List[str] = []
        mnar_p = multimodal_qc.get("missingness_mnar_p")
        if mnar_p is None:
            mm_errors.append("missing missingness_mnar_p audit")
        elif float(mnar_p) < 0.05 and not bool(multimodal_qc.get("complete_case_and_masked_reported", False)):
            mm_errors.append("MNAR missingness predicts outcome (p<0.05) without complete-case + masked-modality subgroup reporting")
        if bool(multimodal_qc.get("test_or_pooled_imputation", True)):
            mm_errors.append("test_or_pooled_imputation not verified False")
        if not bool(multimodal_qc.get("block_variance_standardized", False)):
            mm_errors.append("block_variance_standardized=False")
        if not bool(multimodal_qc.get("block_penalized_or_late_fusion", False)):
            mm_errors.append("block_penalized_or_late_fusion=False")
        if not bool(multimodal_qc.get("lomo_ablation_complete", False)):
            mm_errors.append("full Leave-One-Modality-Out (LOMO) ablation matrix missing")
        if not bool(multimodal_qc.get("all_retained_modalities_incremental", False)):
            mm_errors.append("not all retained modalities proved statistically significant LOMO incremental utility")

        _add_gate(
            gates,
            "multimodal_fusion_rigor",
            len(mm_errors) == 0,
            "CRITICAL" if mm_errors else "OK",
            "FAIL: " + "; ".join(mm_errors) if mm_errors else "PASS: Multimodal MNAR, block-scaling/fusion, and LOMO ablation gates passed.",
        )

    # 7. External Validation, Worst-Subgroup Audit, ICI/IPCW Calibration, Pre-Specified DCA & Incremental Value
    eval_errors: List[str] = []
    if clinical_claim:
        if not bool(eval_metrics.get("external_hospital_evaluated", False)):
            eval_errors.append("external_hospital_evaluated=False for clinical claim")
        ext_events = int(eval_metrics.get("ext_n_events", 0) or 0)
        if ext_events < 15:
            eval_errors.append(f"ext_n_events={ext_events} < 15")

    worst_drop = eval_metrics.get("worst_subgroup_auc_drop")
    worst_citl = eval_metrics.get("worst_subgroup_abs_citl")
    if worst_drop is None or float(worst_drop) > 0.10:
        eval_errors.append(f"worst_subgroup_auc_drop={worst_drop} (> 0.10 or missing)")
    if worst_citl is None or float(worst_citl) > 0.25:
        eval_errors.append(f"worst_subgroup_abs_citl={worst_citl} (> 0.25 or missing)")

    if endpoint_type == "survival":
        citl = eval_metrics.get("ipcw_citl")
        slope = eval_metrics.get("ipcw_cal_slope")
        ici = eval_metrics.get("ipcw_ici")
        prev = eval_metrics.get("horizon_cif")
        if eval_metrics.get("horizon_t0") is None:
            eval_errors.append("survival IPCW calibration missing pre-specified horizon_t0")
    else:
        citl = eval_metrics.get("citl")
        slope = eval_metrics.get("cal_slope")
        ici = eval_metrics.get("ici")
        prev = eval_metrics.get("event_prevalence")
        e90 = eval_metrics.get("e90")
        if prev is None or e90 is None or float(e90) > min(0.10, 0.30 * float(prev)):
            eval_errors.append(f"binary E90 calibration failed/missing (e90={e90}, prev={prev})")

    if citl is None or abs(float(citl)) > 0.15:
        eval_errors.append(f"|CITL|={citl} > 0.15 (or missing)")
    if slope is None or not (0.80 <= float(slope) <= 1.20):
        eval_errors.append(f"cal_slope={slope} outside [0.80, 1.20] (or missing)")
    if ici is None or prev is None or float(ici) > min(0.05, 0.15 * float(prev)):
        eval_errors.append(f"ICI={ici} exceeds min(0.05, 0.15*prevalence) (prev={prev})")

    if not bool(eval_metrics.get("dca_thresholds_prespecified", False)):
        eval_errors.append("dca_thresholds_prespecified=False")
    dca_ci_lo = eval_metrics.get("dca_delta_nb_ci_lo")
    if dca_ci_lo is None or float(dca_ci_lo) <= 0.0:
        eval_errors.append(f"pre-specified DCA bootstrap delta-NB 95% CI lower bound={dca_ci_lo} <= 0")

    recal_p = eval_metrics.get("stacked_recal_ai_p")
    delta_ci_lo = eval_metrics.get("paired_delta_metric_ci_lo")
    if recal_p is None or float(recal_p) >= 0.05:
        eval_errors.append(f"stacked recalibration incremental test stacked_recal_ai_p={recal_p} >= 0.05 (or missing)")
    if delta_ci_lo is None or float(delta_ci_lo) <= 0.0:
        eval_errors.append(f"nonparametric paired delta-AUC/C/IBS 95% CI lower bound={delta_ci_lo} <= 0 (or missing)")

    sal_frac = eval_metrics.get("saliency_in_roi_frac")
    if sal_frac is None or float(sal_frac) < 0.80:
        eval_errors.append(f"saliency_in_roi_frac={sal_frac} < 0.80 (or missing)")

    if not tripod_ai_claim_metrics_complete:
        eval_errors.append("tripod_ai_claim_metrics_complete=False (TRIPOD+AI / CLAIM 2024 / METRICS / CLEAR required)")

    _add_gate(
        gates,
        "external_calibration_dca_incremental",
        len(eval_errors) == 0,
        "CRITICAL" if eval_errors else "OK",
        "FAIL: " + "; ".join(eval_errors) if eval_errors else "PASS: External validation, worst-subgroup audit, ICI/IPCW calibration, DCA & incremental utility passed.",
    )

    # 8. Survival, Competing Risks, Mini-Batch Cox & Complete-Universe BH-FDR
    stat_errors: List[str] = []
    if endpoint_type == "survival":
        comp_cif = float(survival_qc.get("competing_event_cif", 0.0) or 0.0)
        comp_share = float(survival_qc.get("competing_event_share", 0.0) or 0.0)
        if (comp_cif >= 0.05 or comp_share >= 0.10) and not bool(survival_qc.get("fine_gray_modeled", False)):
            stat_errors.append("competing events >= 5% CIF or >= 10% share without Fine-Gray/Aalen-Johansen")
        ph_p = survival_qc.get("schoenfeld_ph_p")
        if ph_p is None:
            stat_errors.append("missing schoenfeld_ph_p")
        elif float(ph_p) < 0.05 and not bool(survival_qc.get("rmst_tau_prespecified", False)):
            stat_errors.append("Schoenfeld PH violated (p < 0.05) without pre-specified RMST tau or time-varying model")
        if bool(survival_qc.get("uses_minibatch_cox", False)):
            ev_batch = int(survival_qc.get("min_uncensored_events_per_batch", 0) or 0)
            if ev_batch < 10:
                stat_errors.append(f"mini-batch Cox has {ev_batch} < 10 uncensored events per batch")

    if stats_df is not None:
        if n_total_features_tested is None or len(stats_df) != int(n_total_features_tested):
            stat_errors.append(
                f"complete-universe BH-FDR violation: len(stats_df)={len(stats_df)} != n_total_features_tested={n_total_features_tested}"
            )
        elif "pvalue" in stats_df.columns and "qvalue" in stats_df.columns:
            expected_q = multipletests(stats_df["pvalue"].to_numpy(dtype=float), method="fdr_bh")[1]
            if not np.allclose(stats_df["qvalue"].to_numpy(dtype=float), expected_q, atol=1e-4, rtol=1e-3):
                stat_errors.append("reported qvalue does not match exact full-universe BH-FDR")

    _add_gate(
        gates,
        "survival_competing_risks_fdr",
        len(stat_errors) == 0,
        "CRITICAL" if stat_errors else "OK",
        "FAIL: " + "; ".join(stat_errors) if stat_errors else "PASS: Survival/competing-risks and full-universe BH-FDR verified.",
    )

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    result = {
        "skill": "pathology-radiomics-ai",
        "version": "2.0.0",
        "modality": modality,
        "species": species,
        "endpoint_type": endpoint_type,
        "verdict": "PASS" if overall else "FAIL",
        "n_rows": len(splits_df),
        "gates": gates,
    }
    if raise_on_fail and not overall:
        failed = [f"{g['gate']}: {g['message']}" for g in gates if g["severity"] == "CRITICAL" and not g["passed"]]
        raise AssertionError("CRITICAL pathology-radiomics-ai audit failure:\n  - " + "\n  - ".join(failed))
    return result
