"""Planted-trap adversarial tests for OncoSkill: cfdna-tf-footprinting-gc-matched."""

from __future__ import annotations

import numpy as np
from verify import verify_cfdna_footprinting


def _clean_payload() -> dict:
    rng = np.random.default_rng(7)
    gc = np.linspace(0.32, 0.72, 60)
    zscores = rng.normal(0.0, 1.0, size=60)
    # Orthogonalize strictly against GC so |r| ~ 0
    zscores = zscores - np.polyval(np.polyfit(gc, zscores, 1), gc)
    batches = ["Streck_SiteA", "Streck_SiteB"] * 20
    labels = [0, 0, 1, 1] * 10
    return {
        "motif_gc_fraction": gc.tolist(),
        "mean_tf_zscores": zscores.tolist(),
        "sample_preanalytical_batches": batches,
        "sample_case_labels": labels,
        "n_healthy_reference_samples": 32,
        "fragment_length_matched_bg": True,
        "tf_stratified_auroc": {"tf_lt_1pct": 0.78, "tf_1_to_5pct": 0.89, "tf_gt_5pct": 0.96},
    }


def test_clean_cfdna_gc_matched_passes():
    res = verify_cfdna_footprinting(_clean_payload())
    assert res["passed"] is True
    assert res["verdict"] == "PASS"


def test_trap_residual_gc_bias_blocked():
    bad = _clean_payload()
    gc = np.array(bad["motif_gc_fraction"])
    # Plant strong uncorrected GC drift mimicking TF activity!
    bad["mean_tf_zscores"] = (4.5 * (gc - 0.5) + np.random.default_rng(1).normal(0, 0.2, len(gc))).tolist()
    res = verify_cfdna_footprinting(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "residual_gc_bias_check" and not c["passed"] for c in res["checks"])


def test_trap_preanalytical_tube_batch_confound_blocked():
    bad = _clean_payload()
    # Plant classic liquid biopsy catastrophe: controls in EDTA, cancer cases in Streck!
    bad["sample_preanalytical_batches"] = ["EDTA"] * 20 + ["Streck"] * 20
    bad["sample_case_labels"] = [0] * 20 + [1] * 20
    res = verify_cfdna_footprinting(bad)
    assert res["passed"] is False
    assert res["verdict"] == "BLOCK_CRITICAL"
    assert any(c["name"] == "preanalytical_batch_balance" and not c["passed"] for c in res["checks"])


def test_trap_small_healthy_panel_flagged():
    bad = _clean_payload()
    bad["n_healthy_reference_samples"] = 6
    bad["fragment_length_matched_bg"] = False
    res = verify_cfdna_footprinting(bad)
    assert res["passed"] is False
    assert any(c["name"] == "healthy_panel_and_length_matching" and not c["passed"] for c in res["checks"])
