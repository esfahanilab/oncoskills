"""Planted-trap benchmark tests for `multi-omic-integration`."""

import importlib.util
from pathlib import Path
import numpy as np

_spec = importlib.util.spec_from_file_location("verify_mo", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_multiomic_fusion = _mod.verify_multiomic_fusion


def test_catches_unscaled_block_domination_and_missing_ablation():
    pids = np.array([f"P{i}" for i in range(40)])
    folds = np.arange(40) % 4
    res = verify_multiomic_fusion(
        modality_shapes={"Bulk_RNA": 15000, "Clinical": 8, "Proteomics": 60},
        patient_ids=pids,
        fold_ids=folds,
        block_scaling_applied=False,
        unimodal_aucs=None,
        fused_auc=0.81,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "modality_block_scaling" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "unimodal_ablation_benchmark" and not g["passed"] for g in res["gates"])


def test_catches_out_of_fold_missing_modality_imputation_and_patient_leak():
    pids = np.array([f"P{i}" for i in range(35)] + ["P0", "P1", "P2", "P3", "P4"])
    folds = np.concatenate([np.arange(35) % 5, (np.arange(5) + 1) % 5])
    res = verify_multiomic_fusion(
        modality_shapes={"RNA": 200, "ctDNA": 50},
        patient_ids=pids,
        fold_ids=folds,
        block_scaling_applied=True,
        missing_modality_frac=0.18,
        imputed_inside_cv_only=False,
        unimodal_aucs={"RNA": 0.72, "ctDNA": 0.74},
        fused_auc=0.79,
    )
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "cross_modality_patient_alignment" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "missing_modality_leakage" and not g["passed"] for g in res["gates"])


def test_passes_clean_multiomic_fusion():
    pids = np.array([f"P{i}" for i in range(50)])
    folds = np.arange(50) % 5
    res = verify_multiomic_fusion(
        modality_shapes={"RNA": 5000, "Proteomics": 120, "Clinical": 10},
        patient_ids=pids,
        fold_ids=folds,
        block_scaling_applied=True,
        missing_modality_frac=0.10,
        imputed_inside_cv_only=True,
        unimodal_aucs={"RNA": 0.73, "Proteomics": 0.70, "Clinical": 0.66},
        fused_auc=0.82,
    )
    assert res["verdict"] == "PASS"
