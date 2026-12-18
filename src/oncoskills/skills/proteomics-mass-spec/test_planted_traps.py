"""Planted-trap benchmark tests for `proteomics-mass-spec`."""

import importlib.util
from pathlib import Path
import unittest
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_prot", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_proteomics_analysis = _mod.verify_proteomics_analysis


class TestProteomicsPlantedTraps(unittest.TestCase):
    def test_catches_tmt_plex_batch_confounding_trap(self):
        meta = pd.DataFrame({
            "patient_id": [f"P{i}" for i in range(12)],
            "plex": ["Plex1"] * 6 + ["Plex2"] * 6,
            "condition": ["Tumor"] * 5 + ["Normal"] + ["Normal"] * 5 + ["Tumor"],
        })
        res = verify_proteomics_analysis(meta, plex_adjusted=False)
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "tmt_plex_batch_control" and not g["passed"] for g in res["gates"]))

    def test_catches_naive_mean_mnar_imputation_and_cv_leakage_trap(self):
        meta = pd.DataFrame({"patient_id": ["P1", "P2", "P3", "P4"], "plex": ["A", "A", "B", "B"], "condition": [0, 1, 0, 1]})
        res = verify_proteomics_analysis(meta, imputation_method="global_mean", imputation_fit_inside_cv=False)
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "mnar_missingness_rigor" and not g["passed"] for g in res["gates"]))

    def test_catches_unnormalized_phospho_and_repeat_injection_trap(self):
        meta = pd.DataFrame({"patient_id": ["P1", "P1", "P2", "P2"], "plex": ["A", "A", "A", "A"], "condition": [1, 1, 0, 0]})
        res = verify_proteomics_analysis(
            meta,
            is_phosphoproteomics=True,
            phospho_normalized_to_total_protein=False,
            patient_grouped_or_blocked=False,
        )
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "phospho_and_replicate_integrity" and not g["passed"] for g in res["gates"]))

    def test_passes_clean_dia_tmt_proteomics(self):
        meta = pd.DataFrame({
            "patient_id": [f"P{i}" for i in range(8)],
            "plex": ["Plex1", "Plex1", "Plex2", "Plex2"] * 2,
            "condition": [0, 1, 0, 1] * 2,
        })
        res = verify_proteomics_analysis(
            meta,
            imputation_method="qrilc_in_fold",
            plex_adjusted=True,
            max_missing_frac_retained=0.30,
            protein_search_fdr=0.01,
            fdr_reported=True,
            is_phosphoproteomics=True,
            phospho_normalized_to_total_protein=True,
            patient_grouped_or_blocked=True,
            imputation_fit_inside_cv=True,
        )
        self.assertEqual(res["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
