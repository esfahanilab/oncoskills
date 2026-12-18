"""Planted-trap adversarial tests for OncoSkill: patient-level-mil-scrna-biomarker."""

from __future__ import annotations

import numpy as np
from verify import verify_mil_scrna_pipeline


def _clean_payload() -> dict:
    rng = np.random.default_rng(42)
    donors = [f"PT_{i:02d}" for i in range(24)]
    y_true = np.array([0] * 12 + [1] * 12)
    y_prob = np.clip(0.08 + 0.84 * y_true + rng.normal(0, 0.05, size=24), 0.02, 0.98)
    return {
        "cv_folds": [
            {"train_donors": donors[6:], "test_donors": donors[:6]},
            {"train_donors": donors[:6] + donors[12:], "test_donors": donors[6:12]},
            {"train_donors": donors[:12] + donors[18:], "test_donors": donors[12:18]},
            {"train_donors": donors[:18], "test_donors": donors[18:]},
        ],
        "donor_cell_counts": {d: 850 for d in donors},
        "min_cells_per_donor": 100,
        "attention_audit": {
            "top_attention_doublet_frac": 0.03,
            "top_attention_high_mt_frac": 0.05,
            "normalized_attention_entropy": 0.42,
        },
        "oof_y_true": y_true.tolist(),
        "oof_y_prob": y_prob.tolist(),
    }


def test_clean_patient_grouped_mil_passes():
    res = verify_mil_scrna_pipeline(_clean_payload())
    assert res["passed"] is True
    assert res["verdict"] == "PASS"


def test_trap_cell_level_donor_leakage_blocked():
    bad = _clean_payload()
    # Plant fatal cell-level split leakage: PT_00 and PT_01 appear in both train and test!
    bad["cv_folds"][0]["train_donors"].extend(["PT_00", "PT_01"])
    res = verify_mil_scrna_pipeline(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "patient_grouped_cv_integrity" and not c["passed"] for c in res["checks"])


def test_trap_doublet_attention_hijack_blocked():
    bad = _clean_payload()
    # Plant technical artifact hijack: MIL attention collapses onto doublet/stressed-MT cluster!
    bad["attention_audit"] = {
        "top_attention_doublet_frac": 0.48,
        "top_attention_high_mt_frac": 0.35,
        "normalized_attention_entropy": 0.04,
    }
    res = verify_mil_scrna_pipeline(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "attention_artifact_hijack_guard" and not c["passed"] for c in res["checks"])


def test_trap_tiny_donor_bag_flagged():
    bad = _clean_payload()
    bad["donor_cell_counts"]["PT_03"] = 18
    res = verify_mil_scrna_pipeline(bad)
    assert res["passed"] is False
    assert any(c["name"] == "donor_bag_size_gate" and not c["passed"] for c in res["checks"])
