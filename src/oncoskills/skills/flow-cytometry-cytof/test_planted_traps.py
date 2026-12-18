"""Planted-trap benchmark tests for `flow-cytometry-cytof`."""

import importlib.util
from pathlib import Path
import unittest
import pandas as pd

_spec = importlib.util.spec_from_file_location("verify_cyto", Path(__file__).parent / "verify.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
verify_cytometry_analysis = _mod.verify_cytometry_analysis


class TestCytometryPlantedTraps(unittest.TestCase):
    def test_catches_cell_level_pseudoreplication_trap(self):
        meta = pd.DataFrame({
            "donor_id": [f"D{i}" for i in range(10)],
            "condition": ["Responder"] * 5 + ["NonResponder"] * 5,
            "batch": ["B1", "B2"] * 5,
        })
        res = verify_cytometry_analysis("CyTOF", meta, n_units_tested=50000, used_donor_level_da_ds=False)
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "donor_level_inference" and not g["passed"] for g in res["gates"]))

    def test_catches_untransformed_linear_and_missing_compensation_trap(self):
        meta = pd.DataFrame({
            "donor_id": [f"D{i}" for i in range(8)],
            "condition": ["Responder"] * 4 + ["NonResponder"] * 4,
            "batch": ["B1", "B2"] * 4,
        })
        res = verify_cytometry_analysis(
            "Spectral Flow", meta, n_units_tested=8, transform_applied="none", compensation_or_bead_norm=False, doublet_viability_cleaned=False
        )
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "transform_and_qc_hygiene" and not g["passed"] for g in res["gates"]))

    def test_catches_acquisition_batch_confounding_and_missing_fdr_trap(self):
        meta = pd.DataFrame({
            "donor_id": [f"D{i}" for i in range(12)],
            "condition": ["Responder"] * 5 + ["NonResponder"] + ["NonResponder"] * 5 + ["Responder"],
            "batch": ["Day1"] * 6 + ["Day2"] * 6,
        })
        res = verify_cytometry_analysis("CyTOF", meta, n_units_tested=12, batch_adjusted=False, fdr_reported=False)
        self.assertEqual(res["verdict"], "FAIL")
        self.assertTrue(any(g["gate"] == "acquisition_batch_control" and not g["passed"] for g in res["gates"]))
        self.assertTrue(any(g["gate"] == "compositional_and_fdr_control" and not g["passed"] for g in res["gates"]))

    def test_passes_clean_cytof_and_flow_analysis(self):
        meta = pd.DataFrame({
            "donor_id": [f"D{i}" for i in range(10)],
            "condition": ["Responder", "NonResponder"] * 5,
            "batch": ["Run1", "Run1", "Run2", "Run2", "Run1", "Run2", "Run1", "Run2", "Run1", "Run2"],
        })
        res = verify_cytometry_analysis(
            "CyTOF",
            meta,
            n_units_tested=10,
            used_donor_level_da_ds=True,
            transform_applied="arcsinh",
            cofactor=5.0,
            compensation_or_bead_norm=True,
            doublet_viability_cleaned=True,
            batch_adjusted=True,
            compositional_offset_or_clr=True,
            fdr_reported=True,
        )
        self.assertEqual(res["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
