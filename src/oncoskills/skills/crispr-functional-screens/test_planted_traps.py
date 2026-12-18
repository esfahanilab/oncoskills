"""Planted-trap benchmark tests for `crispr-functional-screens`."""

import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_crispr", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_crispr_screen = _mod.verify_crispr_screen


def test_catches_bottleneck_and_uncorrected_cn_trap():
    rng = np.random.default_rng(1)
    t0 = np.concatenate([np.zeros(40), rng.exponential(500, size=160)])  # 20% zeros + high Gini!
    counts = pd.DataFrame({"T0": t0})
    hits = pd.DataFrame({"gene": ["ATM", "PRKDC"], "fdr": [0.001, 0.01]})
    res = verify_crispr_screen(counts, t0_col="T0", hit_table=hits, cn_correction_applied=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "library_representation_qc" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "copy_number_cutting_correction" and not g["passed"] for g in res["gates"])


def test_catches_poor_essential_control_and_missing_fdr():
    counts = pd.DataFrame({"T0": np.full(200, 500.0)})
    hits = pd.DataFrame({"gene": ["ATM"], "p_value": [0.01]})
    res = verify_crispr_screen(counts, t0_col="T0", hit_table=hits, essential_control_auc=0.68, n_replicates=1)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "essential_gene_positive_control" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "replicates_and_fdr" and not g["passed"] for g in res["gates"])


def test_passes_clean_crispr_screen():
    rng = np.random.default_rng(7)
    counts = pd.DataFrame({"T0": rng.normal(500, 45, size=200).clip(100, 900)})
    hits = pd.DataFrame({"gene": ["ATM", "PRKDC", "RAD51"], "fdr": [0.001, 0.005, 0.02]})
    res = verify_crispr_screen(counts, t0_col="T0", hit_table=hits, n_replicates=3, cn_correction_applied=True, essential_control_auc=0.95)
    assert res["verdict"] == "PASS"
