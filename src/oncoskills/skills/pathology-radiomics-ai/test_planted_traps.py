"""Planted-trap benchmark tests for `pathology-radiomics-ai` (v2.0.0)."""

import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

_spec = importlib.util.spec_from_file_location("verify_img", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_pathology_radiomics = _mod.verify_pathology_radiomics
verify_pathology_radiomics_pipeline = _mod.verify_pathology_radiomics_pipeline


def _make_clean_pipeline_inputs(modality: str = "multimodal", endpoint_type: str = "binary"):
    splits_df = pd.DataFrame({
        "patient_id": ["P1", "P1", "P2", "P2", "P3", "P3", "P4", "P4", "P5", "P6"],
        "hospital_id": ["H1", "H1", "H1", "H1", "H2", "H2", "H2", "H2", "H_EXT", "H_EXT"],
        "cv_fold": ["fold0", "fold0", "fold1", "fold1", "fold0", "fold0", "fold1", "fold1", "external", "external"],
    })
    modality_qc_df = pd.DataFrame({
        "mpp_verified": [True, True],
        "blur_frac": [0.05, 0.08],
        "artifact_frac": [0.10, 0.12],
        "n_tiles": [250, 180],
        "stain_norm_fixed_template": [True, True],
        "isotropic_resampled": [True, True],
        "slice_thickness_mm": [1.25, 1.5],
        "is_sbrt": [True, True],
        "has_mri": [True, False],
        "mri_collewet_3sigma_norm": [True, False],
        "multi_fractionation": [True, True],
        "eqd2_converted": [True, True],
    })
    contour_icc_df = pd.DataFrame({
        "feature_name": ["f1", "f2", "f3"],
        "icc_value": [0.88, 0.81, 0.55],
        "scan_rescan_icc": [0.91, 0.87, 0.60],
        "vol_abs_rho": [0.35, 0.84, 0.20],
        "vol_partial_q": [0.02, 0.01, 0.50],
        "retained": [True, True, False],
    })
    confound_qc = {
        "loho_cv": False,
        "max_cross_split_cosine": 0.91,
        "site_probe_linear_auc": 0.56,
        "site_probe_nonlinear_auc": 0.59,
        "site_probe_worst_pair_auc": 0.64,
        "within_site_drift_auc": 0.55,
        "permanova_batch_r2": 0.012,
        "combat_mode": "train_fold_only",
        "combat_uses_outcome": False,
        "combat_pooled_train_test": False,
        "scan_rescan_icc": 0.89,
        "auto_segmented": True,
        "serial_oar_or_small_sbrt": True,
        "auto_contour_dice": 0.86,
        "auto_contour_hd95_mm": 2.4,
        "perm_n_iterations": 200,
        "perm_p_value": 0.005,
        "perm_null_auc": 0.50,
        "background_control_auc": 0.51,
        "positive_control_auc": 0.92,
        "adebayo_saliency_rho": 0.06,
        "faithfulness_del_ins_p": 0.002,
        "faithfulness_auc_drop": 0.14,
    }
    if endpoint_type == "binary":
        eval_metrics = {
            "external_hospital_evaluated": True,
            "ext_n_events": 42,
            "worst_subgroup_auc_drop": 0.04,
            "worst_subgroup_abs_citl": 0.09,
            "event_prevalence": 0.30,
            "citl": 0.05,
            "cal_slope": 0.96,
            "ici": 0.022,
            "e90": 0.045,
            "dca_thresholds_prespecified": True,
            "dca_delta_nb_ci_lo": 0.018,
            "stacked_recal_ai_p": 0.003,
            "paired_delta_metric_ci_lo": 0.025,
            "saliency_in_roi_frac": 0.87,
        }
        survival_qc = None
    else:
        eval_metrics = {
            "external_hospital_evaluated": True,
            "ext_n_events": 42,
            "worst_subgroup_auc_drop": 0.05,
            "worst_subgroup_abs_citl": 0.11,
            "horizon_t0": 24.0,
            "horizon_cif": 0.28,
            "ipcw_citl": 0.06,
            "ipcw_cal_slope": 0.94,
            "ipcw_ici": 0.025,
            "dca_thresholds_prespecified": True,
            "dca_delta_nb_ci_lo": 0.015,
            "stacked_recal_ai_p": 0.004,
            "paired_delta_metric_ci_lo": 0.022,
            "saliency_in_roi_frac": 0.85,
        }
        survival_qc = {
            "competing_event_cif": 0.12,
            "competing_event_share": 0.22,
            "fine_gray_modeled": True,
            "schoenfeld_ph_p": 0.28,
            "rmst_tau_prespecified": True,
            "uses_minibatch_cox": True,
            "min_uncensored_events_per_batch": 14,
        }
    multimodal_qc = {
        "missingness_mnar_p": 0.02,
        "complete_case_and_masked_reported": True,
        "test_or_pooled_imputation": False,
        "block_variance_standardized": True,
        "block_penalized_or_late_fusion": True,
        "lomo_ablation_complete": True,
        "all_retained_modalities_incremental": True,
    }
    pvals = np.array([0.001, 0.02, 0.15, 0.45, 0.80])
    qvals = multipletests(pvals, method="fdr_bh")[1]
    stats_df = pd.DataFrame({"feature": [f"f{i}" for i in range(5)], "pvalue": pvals, "qvalue": qvals})
    return dict(
        splits_df=splits_df,
        modality_qc_df=modality_qc_df,
        contour_icc_df=contour_icc_df,
        confound_qc=confound_qc,
        eval_metrics=eval_metrics,
        multimodal_qc=multimodal_qc,
        survival_qc=survival_qc,
        stats_df=stats_df,
        modality=modality,
        endpoint_type=endpoint_type,
        n_total_features_tested=len(stats_df),
        patient_grouped_splits=True,
        external_hospital_locked=True,
        contour_icc_train_only=True,
        ibsi2_verified=True,
        tripod_ai_claim_metrics_complete=True,
    )


# --- Backward-Compatible Lightweight Wrapper Planted Traps ---

def test_catches_wsi_tile_patient_leakage_trap():
    df = pd.DataFrame({
        "patient_id": np.repeat([f"PT{i}" for i in range(5)], 20),
        "cv_fold": np.arange(100) % 5,
    })
    res = verify_pathology_radiomics(df, patient_col="patient_id", fold_col="cv_fold", modality="WSI_Pathology")
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "tile_slice_patient_leakage" and not g["passed"] for g in res["gates"])


def test_catches_scanner_shortcut_and_unstable_gtv_contours():
    df = pd.DataFrame({
        "patient_id": np.repeat([f"PT{i}" for i in range(6)], 10),
        "cv_fold": np.repeat([0, 0, 1, 1, 2, 2], 10),
    })
    res = verify_pathology_radiomics(
        df, patient_col="patient_id", fold_col="cv_fold",
        site_probe_auc=0.88, harmonization_applied=False,
        modality="CT_Radiomics", contour_icc=0.52, ibsi_compliant=False,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "site_scanner_shortcut_audit" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "ibsi_and_contour_stability" and not g["passed"] for g in res["gates"])


def test_passes_clean_patient_grouped_harmonized_radiomics():
    df = pd.DataFrame({
        "patient_id": np.repeat([f"PT{i}" for i in range(6)], 10),
        "cv_fold": np.repeat([0, 0, 1, 1, 2, 2], 10),
    })
    res = verify_pathology_radiomics(
        df, patient_col="patient_id", fold_col="cv_fold",
        site_probe_auc=0.58, harmonization_applied=True,
        modality="CT_Radiomics", contour_icc=0.89, ibsi_compliant=True, external_site_validated=True,
    )
    assert res["verdict"] == "PASS"


def test_fail_closed_defaults_and_no_harmonization_bypass_on_high_site_auc():
    df = pd.DataFrame({
        "patient_id": np.repeat([f"PT{i}" for i in range(4)], 5),
        "cv_fold": np.repeat([0, 0, 1, 1], 5),
    })
    # Default call must fail closed (no honor-system PASS)
    res_default = verify_pathology_radiomics(df, patient_col="patient_id", fold_col="cv_fold")
    assert res_default["verdict"] == "FAIL"
    # Even if harmonization_applied=True, site_probe_auc=0.99 MUST fail!
    res_bypass = verify_pathology_radiomics(
        df, patient_col="patient_id", fold_col="cv_fold",
        site_probe_auc=0.99, harmonization_applied=True,
        modality="radonc_dosiomics", contour_icc=0.85, ibsi_compliant=True,
    )
    assert res_bypass["verdict"] == "FAIL"
    assert any(g["gate"] == "site_scanner_shortcut_audit" and not g["passed"] for g in res_bypass["gates"])
    # Dosiomics & multimodal must NOT bypass contour ICC / IBSI gate
    res_dosi = verify_pathology_radiomics(
        df, patient_col="patient_id", fold_col="cv_fold",
        site_probe_auc=0.55, harmonization_applied=True,
        modality="radonc_dosiomics", contour_icc=0.60, ibsi_compliant=True,
    )
    assert res_dosi["verdict"] == "FAIL"
    assert any(g["gate"] == "ibsi_and_contour_stability" and not g["passed"] for g in res_dosi["gates"])


# --- Full Hardened Pipeline v2.0.0 Planted Traps ---

def test_clean_multimodal_and_survival_pipelines_pass():
    res_bin = verify_pathology_radiomics_pipeline(**_make_clean_pipeline_inputs("multimodal", "binary"))
    assert res_bin["verdict"] == "PASS"
    res_surv = verify_pathology_radiomics_pipeline(**_make_clean_pipeline_inputs("radonc_dosiomics", "survival"))
    assert res_surv["verdict"] == "PASS"


def test_catches_cross_split_near_duplicate_and_external_hospital_overlap():
    kw = _make_clean_pipeline_inputs("wsi_mil", "binary")
    kw["confound_qc"]["max_cross_split_cosine"] = 0.992
    res = verify_pathology_radiomics_pipeline(**kw)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "split_hospital_duplicate_leakage" and not g["passed"] for g in res["gates"])

    kw2 = _make_clean_pipeline_inputs("wsi_mil", "binary")
    kw2["splits_df"].loc[kw2["splits_df"]["cv_fold"] == "external", "hospital_id"] = "H1"
    res2 = verify_pathology_radiomics_pipeline(**kw2)
    assert res2["verdict"] == "FAIL"


def test_catches_nonlinear_and_worst_pair_site_probe_and_transductive_combat_traps():
    kw = _make_clean_pipeline_inputs("radonc_dosiomics", "binary")
    kw["confound_qc"]["site_probe_nonlinear_auc"] = 0.74
    kw["confound_qc"]["site_probe_worst_pair_auc"] = 0.78
    kw["confound_qc"]["permanova_batch_r2"] = 0.06
    res = verify_pathology_radiomics_pipeline(**kw)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "site_probes_combat_permanova" and not g["passed"] for g in res["gates"])

    # Transductive ComBat without zero-adaptation benchmark must FAIL
    kw2 = _make_clean_pipeline_inputs("radonc_dosiomics", "binary")
    kw2["confound_qc"]["combat_mode"] = "transductive_unlabeled_ref_batch"
    kw2["confound_qc"]["transductive_n_unlabeled"] = 20
    kw2["confound_qc"]["zero_adaptation_benchmark_reported"] = False
    res2 = verify_pathology_radiomics_pipeline(**kw2)
    assert res2["verdict"] == "FAIL"


def test_catches_multimodal_mnar_and_missing_lomo_ablation():
    kw = _make_clean_pipeline_inputs("multimodal", "binary")
    kw["multimodal_qc"]["complete_case_and_masked_reported"] = False
    kw["multimodal_qc"]["lomo_ablation_complete"] = False
    res = verify_pathology_radiomics_pipeline(**kw)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "multimodal_fusion_rigor" and not g["passed"] for g in res["gates"])


def test_catches_underpowered_controls_calibration_dca_and_prefiltered_fdr():
    kw = _make_clean_pipeline_inputs("radonc_dosiomics", "survival")
    kw["confound_qc"]["perm_n_iterations"] = 20
    kw["confound_qc"]["adebayo_saliency_rho"] = 0.55
    kw["eval_metrics"]["dca_thresholds_prespecified"] = False
    kw["survival_qc"]["fine_gray_modeled"] = False
    kw["survival_qc"]["min_uncensored_events_per_batch"] = 4
    kw["n_total_features_tested"] = 500  # stats_df has only 5 rows -> pre-filtered BH-FDR trap!
    with pytest.raises(AssertionError):
        verify_pathology_radiomics_pipeline(**kw, raise_on_fail=True)
