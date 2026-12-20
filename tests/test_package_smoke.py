"""Smoke test suite for the installable oncoskills & oncoguard package."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import oncoguard
import oncoskills


class TestOncoSkillsPackage(unittest.TestCase):
    def test_seventeen_canonical_skills_bundled(self) -> None:
        skills = oncoskills.list_skills()
        self.assertEqual(len(skills), 17)
        slugs = {s.slug for s in skills}
        self.assertIn("proteomics-mass-spec", slugs)
        self.assertIn("flow-cytometry-cytof", slugs)
        for s in skills:
            self.assertTrue(s.has_protocol, f"Missing SKILL.md for {s.slug}")
            self.assertTrue(s.has_verifier, f"Missing verify.py for {s.slug}")
            self.assertTrue(s.has_trap_suite, f"Missing test_planted_traps.py for {s.slug}")

    def test_preflight_gate_catches_competing_risks_and_allows_cif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "clinical.csv").write_text(
                "patient_id,time_months,vital_status\n"
                "P1,12.0,Dead of Cancer\n"
                "P2,18.0,Dead of Other Causes\n"
                "P3,24.0,Alive\n",
                encoding="utf-8",
            )
            naive = "import pandas as pd\ndf = pd.read_csv('clinical.csv')\nkm_est = 1.0 - 0.5\n"
            comment_spoof = (
                "import pandas as pd\n"
                "df = pd.read_csv('clinical.csv')\n"
                "# Compute Aalen-Johansen CIF for competing risks\n"
            )
            valid = (
                "import pandas as pd\n"
                "df = pd.read_csv('clinical.csv')\n"
                "aalen_johansen_cif = 0.25\n"
            )
            v_naive = oncoguard.inspect_cohort_hazards(tdir, naive)
            v_spoof = oncoguard.inspect_cohort_hazards(tdir, comment_spoof)
            v_valid = oncoguard.inspect_cohort_hazards(tdir, valid)
            self.assertTrue(any("UNHANDLED_COMPETING_RISKS" in v for v in v_naive))
            self.assertTrue(any("UNHANDLED_COMPETING_RISKS" in v for v in v_spoof))
            self.assertEqual(v_valid, [])

    def test_preflight_gate_catches_unread_companion_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "counts.csv").write_text("sample,g1\nS1,10\nS2,20\n", encoding="utf-8")
            (tdir / "manifest.csv").write_text("sample,batch\nS1,B1\nS2,B2\n", encoding="utf-8")
            v_naive = oncoguard.inspect_cohort_hazards(tdir, "df = pd.read_csv('counts.csv')\n")
            v_valid = oncoguard.inspect_cohort_hazards(
                tdir, "df = pd.read_csv('counts.csv')\nm = pd.read_csv('manifest.csv')\n"
            )
            self.assertTrue(any("UNREAD_COMPANION_TABLE" in v for v in v_naive))
            self.assertEqual(v_valid, [])

    def test_empirical_bayes_router_sequential_updating(self) -> None:
        router = oncoskills.EmpiricalBayesRouter()
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "clinical.csv").write_text(
                "patient_id,time_months,vital_status\n"
                "P1,12.0,Dead of Cancer\n"
                "P2,18.0,Dead of Other Causes\n"
                "P3,24.0,Alive\n",
                encoding="utf-8",
            )
            dec = router.route(
                text="Radiation oncology cohort evaluating long-term survival outcomes.",
                cohort_dir=tdir,
                fn_fp_cost_ratio=4.0,
            )
            by_slug = {sp.slug: sp for sp in dec.posteriors}
            sp = by_slug["survival-competing-risks-radonc"]
            self.assertGreater(sp.posterior, sp.posterior_text_only)
            self.assertGreater(sp.posterior, 0.90)
            self.assertIn("survival-competing-risks-radonc", dec.active_skills)

    def test_preflight_three_tier_taxonomy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            (tdir / "clinical.csv").write_text(
                "patient_id,time_months,vital_status\n"
                "P1,12.0,Dead of Cancer\n"
                "P2,18.0,Dead of Other Causes\n"
                "P3,24.0,Alive\n",
                encoding="utf-8",
            )
            (tdir / "manifest.csv").write_text(
                "patient_id,batch\nP1,B1\nP2,B1\nP3,B2\n",
                encoding="utf-8",
            )
            naive_script = (
                "import pandas as pd\n"
                "from sklearn.feature_selection import SelectKBest\n"
                "df = pd.read_csv('clinical.csv')\n"
                "km_est = 1.0 - 0.5\n"
            )
            findings = oncoguard.inspect_cohort_hazards_structured(tdir, naive_script)
            by_code = {f["code"]: f for f in findings}
            self.assertIn("UNHANDLED_COMPETING_RISKS", by_code)
            self.assertEqual(by_code["UNHANDLED_COMPETING_RISKS"]["tier"], "CONTEXT_DEPENDENT")
            self.assertIn("UNREAD_COMPANION_TABLE", by_code)
            self.assertEqual(by_code["UNREAD_COMPANION_TABLE"]["tier"], "CONTEXT_DEPENDENT")

            # Verify HARD_ERROR classification on embedded repeat-patient split leakage
            tdir2 = Path(tmp) / "repeat"
            tdir2.mkdir()
            (tdir2 / "biopsies.csv").write_text(
                "biospecimen_id,f1,y\n"
                "ONC001-B1,0.1,0\nONC001-B2,0.2,0\n"
                "ONC002-B1,0.8,1\nONC002-B2,0.9,1\n",
                encoding="utf-8",
            )
            leaked = (
                "import pandas as pd\n"
                "from sklearn.model_selection import StratifiedKFold\n"
                "df = pd.read_csv('biopsies.csv')\n"
                "cv = StratifiedKFold(n_splits=2)\n"
            )
            hard_findings = oncoguard.inspect_cohort_hazards_structured(tdir2, leaked)
            self.assertTrue(
                any(f["tier"] == "HARD_ERROR" and f["blocking"] for f in hard_findings)
            )
            self.assertEqual(
                oncoguard.classify_violation("UNHANDLED_COMPETING_RISKS: demo")["tier"],
                "CONTEXT_DEPENDENT",
            )
            self.assertEqual(
                oncoguard.classify_violation("CALIBRATION_ADVISORY: bss")["tier"],
                "ADVISORY_DIAGNOSTIC",
            )

    def test_posterior_oncoskill_realization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "cohort"
            out_dir = Path(tmp) / "realized"
            tdir.mkdir()
            (tdir / "clinical.csv").write_text(
                "patient_id,time_months,vital_status\n"
                "P1,12.0,Dead of Cancer\n"
                "P2,18.0,Dead of Other Causes\n"
                "P3,24.0,Alive\n",
                encoding="utf-8",
            )
            res = oncoskills.realize_posterior_skill(
                out_dir=out_dir,
                text="Head and neck radiation oncology competing mortality study",
                cohort_dir=tdir,
                certainty_mode="clinical",
                evidence_grip=1.2,
            )
            self.assertTrue(res.posterior_skill_md.is_file())
            self.assertTrue(res.verify_script_py.is_file())
            self.assertTrue(res.manifest_json.is_file())
            md_txt = res.posterior_skill_md.read_text(encoding="utf-8")
            self.assertIn("Posterior OncoSkill Realization", md_txt)
            self.assertIn("survival-competing-risks-radonc", md_txt)
            self.assertEqual(res.decision.evidence_grip, 1.2)


if __name__ == "__main__":
    unittest.main()
