"""Planted-trap benchmark tests for `tme-deconvolution-cellchat`."""

import importlib.util
from pathlib import Path
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_tme", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_tme_deconv_and_cci = _mod.verify_tme_deconv_and_cci


def test_catches_low_overlap_and_naive_compositional_trap():
    fracs = pd.DataFrame({"Tumor": [0.6, 0.5], "CD8_T": [0.2, 0.3], "Myeloid": [0.2, 0.2]})
    res = verify_tme_deconv_and_cci(fractions_df=fracs, signature_overlap_frac=0.35, used_compositional_method=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "deconvolution_simplex_and_overlap" and not g["passed"] for g in res["gates"])
    assert any(g["gate"] == "compositional_closure_rigor" and not g["passed"] for g in res["gates"])


def test_catches_pooled_cell_lr_without_fdr():
    lr = pd.DataFrame({"pair": ["CXCL9_CXCR3", "TGFB1_TGFBR1"], "p_value": [0.001, 0.02]})
    res = verify_tme_deconv_and_cci(lr_df=lr, lr_donor_level_tested=False)
    assert res["verdict"] == "FAIL"
    assert any(g["gate"] == "cci_donor_level_and_fdr" and not g["passed"] for g in res["gates"])


def test_passes_clean_clr_deconv_and_donor_fdr_cci():
    fracs = pd.DataFrame({"Tumor": [0.55, 0.45], "CD8_T": [0.25, 0.35], "Myeloid": [0.20, 0.20]})
    lr = pd.DataFrame({"pair": ["CXCL9_CXCR3", "TGFB1_TGFBR1"], "p_value": [0.001, 0.02], "fdr": [0.01, 0.04]})
    res = verify_tme_deconv_and_cci(fractions_df=fracs, signature_overlap_frac=0.82, used_compositional_method=True, lr_df=lr, lr_donor_level_tested=True)
    assert res["verdict"] == "PASS"
