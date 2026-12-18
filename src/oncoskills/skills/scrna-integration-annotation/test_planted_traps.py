"""Planted-trap benchmark tests for `scrna-integration-annotation`."""

import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_sc", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_scrna_analysis = _mod.verify_scrna_analysis


def _make_obs(clean=True):
    donors = ["D1", "D2", "D3", "D4", "D5", "D6"]
    conds = ["Pre_RT", "Pre_RT", "Pre_RT", "Post_RT", "Post_RT", "Post_RT"]
    rows = []
    for d, c in zip(donors, conds):
        for i in range(40):
            rows.append({
                "donor": d,
                "condition": c,
                "pct_mito": 5.0 if clean else (28.0 if i < 5 else 5.0),
                "is_doublet": False if clean else (i == 0),
            })
    return pd.DataFrame(rows)


def test_catches_cell_level_pseudoreplication_trap():
    obs = _make_obs(clean=True)
    res = verify_scrna_analysis(obs, donor_col="donor", condition_col="condition", deg_unit="cell_level")
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "pseudobulk_anti_pseudoreplication" and not g["passed"] for g in res["gates"])


def test_catches_unfiltered_doublets_high_mito_and_missing_cnv():
    obs = _make_obs(clean=False)
    res = verify_scrna_analysis(obs, donor_col="donor", condition_col="condition", deg_unit="pseudobulk", doublet_removed=False, malignant_cnv_verified=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "scrna_qc_and_doublets" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "malignant_cnv_verification" and not g["passed"] for g in res["gates"])


def test_passes_clean_pseudobulk_scrna():
    obs = _make_obs(clean=True)
    res = verify_scrna_analysis(obs, donor_col="donor", condition_col="condition", deg_unit="pseudobulk", doublet_removed=True, malignant_cnv_verified=True)
    assert res["verdict"] == "PASS"
