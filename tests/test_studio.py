"""End-to-end automated tests for OncoSkills Posterior Realizer Studio."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path

PKG_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from oncoskills.studio import _PRESET_SPECS, _run_realize_payload, _run_verify_payload, create_studio_server


def test_realize_all_presets_and_abstention() -> None:
    # C01 melanoma multi-table preset must activate scRNA + landmark/competing-risks skills
    c01 = _PRESET_SPECS[0]
    res = _run_realize_payload({
        "text": c01["study_brief"],
        "preset_id": c01["id"],
        "certainty_mode": "clinical",
        "evidence_grip": 1.0,
    })
    dec = res["decision"]
    assert not dec["abstained"], "C01 should be in-scope"
    assert len(dec["active_skills"]) >= 3, f"Expected >=3 active skills on C01, got {dec['active_skills']}"
    assert "ONCOSKILL_POSTERIOR" in res["posterior_skill_md"] or "Posterior OncoSkill Realization" in res["posterior_skill_md"]
    assert "run_preflight_gate" in res["verify_script_py"] or "oncoguard" in res["verify_script_py"]
    assert len(res["inspected_tables"]) == 2

    # C06 pure wet-lab must abstain cleanly
    c06 = _PRESET_SPECS[5]
    res6 = _run_realize_payload({
        "text": c06["study_brief"],
        "preset_id": c06["id"],
        "certainty_mode": "exploratory",
        "evidence_grip": 1.0,
    })
    assert res6["decision"]["abstained"] is True, f"Expected wet-lab abstention, got {res6['decision']}"


def test_uploaded_csv_schema_updating() -> None:
    res = _run_realize_payload({
        "text": "Plasma cell-free DNA tumor mutation monitoring",
        "uploaded_tables": [
            {"filename": "wbc_maf.csv", "content": "sample_id,chrom,pos,wbc_vaf\nP1,chr2,100,0.03\n"},
            {"filename": "preanalytics.csv", "content": "sample_id,tube_type,gc_content\nP1,Streck,0.52\n"},
        ],
        "certainty_mode": "clinical",
        "evidence_grip": 1.0,
    })
    active = set(res["decision"]["active_skills"])
    assert "liquid-biopsy-ctdna-mrd" in active
    assert "cfdna-tf-footprinting-gc-matched" in active


def test_deterministic_verify_blocks_naive_and_passes_valid() -> None:
    for pr in _PRESET_SPECS[:5]:
        v_naive = _run_verify_payload({"preset_id": pr["id"], "code": pr["naive_script"]})
        assert not v_naive["passed"], f"Naive script on {pr['id']} should be BLOCKED!"
        assert v_naive["n_violations"] >= 2, f"Expected >=2 violations on {pr['id']}, got {v_naive}"

        v_valid = _run_verify_payload({"preset_id": pr["id"], "code": pr["valid_script"]})
        assert v_valid["passed"], f"Valid script on {pr['id']} failed: {v_valid['violations']}"


def test_http_endpoints_and_zip_bundle() -> None:
    srv = create_studio_server("127.0.0.1", 0)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/") as r:
            html = r.read().decode("utf-8")
            assert "OncoSkills Studio" in html

        with urllib.request.urlopen(f"{base}/api/presets") as r:
            p = json.loads(r.read().decode("utf-8"))
            assert len(p["presets"]) == 6

        req = urllib.request.Request(
            f"{base}/api/download-bundle",
            data=json.dumps({
                "text": _PRESET_SPECS[1]["study_brief"],
                "preset_id": _PRESET_SPECS[1]["id"],
                "certainty_mode": "clinical",
                "evidence_grip": 1.0,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            zbytes = r.read()
        with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
            names = set(zf.namelist())
            assert names == {"ONCOSKILL_POSTERIOR.md", "verify_posterior.py", "posterior_manifest.json"}
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    test_realize_all_presets_and_abstention()
    test_uploaded_csv_schema_updating()
    test_deterministic_verify_blocks_naive_and_passes_valid()
    test_http_endpoints_and_zip_bundle()
    print("ALL 4 STUDIO END-TO-END TESTS PASSED")
