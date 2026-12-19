"""Unit and subprocess integration tests for the pure-stdlib OncoSkills MCP server."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

from oncoskills.mcp_server import handle_rpc_request, run_stdio_server


def _call_tool(name: str, arguments: dict, req_id: int = 1) -> dict:
    resp = handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert resp is not None
    assert "result" in resp, resp
    assert resp["result"]["isError"] is False, resp
    return json.loads(resp["result"]["content"][0]["text"])


def test_mcp_initialize_and_discovery() -> None:
    init = handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "clientInfo": {"name": "pytest", "version": "1.0"}},
        }
    )
    assert init is not None
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert init["result"]["serverInfo"]["name"] == "oncoskills-mcp"

    # Notifications must return None
    notif = handle_rpc_request({"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert notif is None

    tools = handle_rpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tool_names = {t["name"] for t in tools["result"]["tools"]}
    assert tool_names == {
        "oncoskills_list_skills",
        "oncoskills_route_study",
        "oncoskills_realize_bundle",
        "oncoskills_get_skill",
        "oncoguard_preflight_check",
    }

    resources = handle_rpc_request({"jsonrpc": "2.0", "id": 3, "method": "resources/list"})
    uris = {r["uri"] for r in resources["result"]["resources"]}
    assert "oncoskills://catalog" in uris
    assert "oncoskills://priors/v2026.Q4" in uris
    assert "oncoskills://skill/survival-competing-risks-radonc" in uris


def test_mcp_list_route_realize_and_get_skill(tmp_path: Path) -> None:
    listed = _call_tool("oncoskills_list_skills", {"include_emerging": True})
    assert listed["n_canonical_skills"] == 17
    assert len(listed["emerging_preview_skills"]) == 5

    routed = _call_tool(
        "oncoskills_route_study",
        {
            "text": "Retrospective radiation oncology survival cohort with non-cancer competing mortality and QuPath spatial proteomics",
            "certainty_mode": "clinical",
        },
    )
    assert "survival-competing-risks-radonc" in routed["active_skills"]
    assert any(e["active"] and e["slug"] == "spatial-proteomics-multiplex-imaging" for e in routed["emerging_preview"])

    # Inline realization
    realized = _call_tool(
        "oncoskills_realize_bundle",
        {
            "text": "Radiation oncology survival cohort with competing mortality",
            "certainty_mode": "clinical",
        },
    )
    assert realized["written_to_disk"] is False
    assert "survival-competing-risks-radonc" in realized["active_skills"]
    assert "Posterior OncoSkill Realization" in realized["core_transfer_md"]
    assert "check_script" in realized["verify_posterior_py"]

    # Write-to-disk realization
    out_dir = tmp_path / "bundle_out"
    written = _call_tool(
        "oncoskills_realize_bundle",
        {
            "text": "Plasma ctDNA MRD monitoring with matched WBC controls",
            "out_dir": str(out_dir),
        },
    )
    assert written["written_to_disk"] is True
    assert Path(written["files"]["core_transfer_md"]).is_file()
    assert Path(written["files"]["verify_posterior_py"]).is_file()

    # Get individual skill + verifier
    skill_obj = _call_tool(
        "oncoskills_get_skill",
        {"slug": "survival-competing-risks-radonc", "include_verifier": True},
    )
    assert len(skill_obj["skill_md"]) > 500
    assert skill_obj["verify_py"] and "def " in skill_obj["verify_py"]

    # Read resource
    res = handle_rpc_request(
        {"jsonrpc": "2.0", "id": 9, "method": "resources/read", "params": {"uri": "oncoskills://catalog"}}
    )
    cat = json.loads(res["result"]["contents"][0]["text"])
    assert cat["n_canonical_skills"] == 17


def test_mcp_oncoguard_preflight_blocks_and_passes(tmp_path: Path) -> None:
    # Create a mini cohort with a companion WBC control table
    (tmp_path / "plasma.csv").write_text("patient_id,variant,vaf\nP1,TP53,0.01\n", encoding="utf-8")
    (tmp_path / "wbc_maf.csv").write_text("patient_id,variant,wbc_vaf\nP1,DNMT3A,0.02\n", encoding="utf-8")

    bad = _call_tool(
        "oncoguard_preflight_check",
        {
            "cohort_dir": str(tmp_path),
            "script_code": "import pandas as pd\ndf = pd.read_csv('plasma.csv')\nprint(len(df))\n",
        },
    )
    assert bad["status"] == "BLOCK"
    assert bad["n_violations"] >= 1
    assert any("UNREAD_COMPANION_TABLE" in v for v in bad["violations"])

    good = _call_tool(
        "oncoguard_preflight_check",
        {
            "cohort_dir": str(tmp_path),
            "script_code": (
                "import pandas as pd\n"
                "df = pd.read_csv('plasma.csv')\n"
                "wbc = pd.read_csv('wbc_maf.csv')\n"
                "print(len(df), len(wbc))\n"
            ),
        },
    )
    assert good["status"] == "PASS"
    assert good["n_violations"] == 0


def test_mcp_stdio_subprocess_roundtrip() -> None:
    pkg_src = str(Path(__file__).resolve().parents[1] / "src")
    env = dict(os.environ)
    env["PYTHONPATH"] = pkg_src + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    reqs = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
        ]
    ) + "\n"

    proc = subprocess.run(
        [sys.executable, "-m", "oncoskills.mcp_server"],
        input=reqs,
        capture_output=True,
        text=True,
        env=env,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines() if ln.strip()]
    assert len(lines) == 3  # initialize, ping, tools/list (no reply for notification)
    assert lines[0]["id"] == 1
    assert lines[1]["id"] == 2
    assert lines[2]["id"] == 3 and len(lines[2]["result"]["tools"]) == 5


def test_mcp_in_memory_stdio_stream() -> None:
    inp = io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 42, "method": "ping"}) + "\n")
    out = io.StringIO()
    assert run_stdio_server(stdin=inp, stdout=out) == 0
    resp = json.loads(out.getvalue().strip())
    assert resp == {"jsonrpc": "2.0", "id": 42, "result": {}}


def test_mcp_remote_mode_blocks_local_paths_and_verifies_auth() -> None:
    import base64
    import hashlib
    from oncoskills.mcp_server import verify_http_auth

    # Remote mode (--no-local-paths) hides server-side preflight tool and rejects cohort_dir
    tools = handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, allow_local_paths=False)
    names = {t["name"] for t in tools["result"]["tools"]}
    assert "oncoguard_preflight_check" not in names
    assert "oncoskills_route_study" in names

    blocked = handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "oncoskills_route_study", "arguments": {"text": "test", "cohort_dir": "/etc"}},
        },
        allow_local_paths=False,
    )
    assert blocked["result"]["isError"] is True
    assert "no-local-paths" in blocked["result"]["content"][0]["text"]

    # Bearer token auth
    assert verify_http_auth("Bearer secret-token", auth_token="secret-token") is True
    assert verify_http_auth("Bearer wrong-token", auth_token="secret-token") is False
    assert verify_http_auth(None, auth_token="secret-token") is False

    # HTTP Basic auth (plain & salted sha256)
    tok = base64.b64encode(b"alice:my-pass").decode("ascii")
    h = "sha256:" + hashlib.sha256(b"my-pass").hexdigest()
    assert verify_http_auth(f"Basic {tok}", basic_users={"alice": h}) is True
    bad_tok = base64.b64encode(b"alice:wrong").decode("ascii")
    assert verify_http_auth(f"Basic {bad_tok}", basic_users={"alice": h}) is False


def test_mcp_semantic_llr_parser() -> None:
    from oncoskills.mcp_server import parse_semantic_llr

    res = parse_semantic_llr(
        "Bulk RNA-seq differential gene expression across 40 lung tumor biopsies from two hospital centers."
    )
    assert res["in_scope_oncology"] is True
    assert "bulk-rnaseq-deg-batch-rigor" in res["skills"]
    assert res["skills"]["bulk-rnaseq-deg-batch-rigor"]["status"] == "present"

    short = parse_semantic_llr("hi")
    assert short["in_scope_oncology"] is False

