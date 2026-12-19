"""Pure-stdlib Model Context Protocol (MCP) server for OncoSkills & OncoGuard.

Zero external dependencies. Supports two official MCP transports:
  1. Layer 1 — Local stdio (`oncoskills mcp`): newline-delimited JSON-RPC 2.0 on
     stdin/stdout for Claude Code, Claude Desktop, Cursor, Gemini CLI, Codex, and
     Stanford Sherlock / HPC sessions. Zero clinical data leaves the machine.
  2. Layer 2 — Streamable HTTP (`oncoskills mcp --transport http`): threaded HTTP
     JSON-RPC 2.0 server (`POST /mcp`, `GET /health`, `GET /mcp.json`) with optional
     Bearer token or HTTP Basic username/password authentication and `--no-local-paths`
     sandboxing for remote/institutional deployments.

Launch:
    oncoskills mcp
    oncoskills mcp --transport http --host 127.0.0.1 --port 8766
    # or:
    python3 -m oncoskills.mcp_server
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sys
import tempfile
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import (
    CERTAINTY_PRESETS,
    __version__,
    get_skill_path,
    list_skills,
    load_skill_protocol,
    realize_posterior_skill,
)
from .bayes_router import ARTIFACT_PATH, NEURAL_ARTIFACT_PATH, EmpiricalBayesRouter, NeuralEmpiricalBayesRouter
from .emerging import EMERGING_PREVIEW_SKILLS, evaluate_emerging_skills
from oncoguard.preflight import inspect_cohort_hazards

SUPPORTED_PROTOCOL_VERSIONS = {"2024-11-05", "2025-03-26", "2025-06-18"}
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

SERVER_INFO = {
    "name": "oncoskills-mcp",
    "version": __version__,
}


def _tool_definitions() -> List[Dict[str, Any]]:
    return [
        {
            "name": "oncoskills_list_skills",
            "description": (
                "List all 17 canonical OncoSkills (14 core computational oncology domains + "
                "3 biophysically audited cross-modality transfers) and 5 empirically surfaced "
                "Emerging Preview frontiers from the 12,813-paper v2026.Q4 corpus."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "include_emerging": {
                        "type": "boolean",
                        "description": "Include the 5 unsupervised Emerging Preview frontiers (default: true).",
                        "default": True,
                    }
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "oncoskills_route_study",
            "description": (
                "Run the OncoSkills Empirical-Bayes posterior router on a study description and/or "
                "a local cohort directory of CSVs (inspected strictly on-machine, zero PHI upload). "
                "Returns posterior probabilities, active skill set, inferred setting, and emerging matches."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "Study title, abstract, research question, or analysis brief.",
                        "default": "",
                    },
                    "cohort_dir": {
                        "type": "string",
                        "description": "Optional local directory containing CSV files for schema-based posterior updating.",
                    },
                    "setting": {
                        "type": "string",
                        "description": "Optional explicit study setting override (e.g., Clinical, Translational, Preclinical, Computational / Methods Development).",
                    },
                    "certainty_mode": {
                        "type": "string",
                        "enum": sorted(CERTAINTY_PRESETS.keys()),
                        "description": "Bayes-risk activation threshold preset: clinical (tau=0.20), translational (tau=0.33), or exploratory (tau=0.50).",
                        "default": "clinical",
                    },
                    "evidence_grip": {
                        "type": "number",
                        "description": "Evidence-grip scaling factor gamma (0.25 to 2.0, default 1.0).",
                        "default": 1.0,
                    },
                    "include_emerging": {
                        "type": "boolean",
                        "description": "Also evaluate the 5 Emerging Preview frontiers (default: true).",
                        "default": True,
                    },
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "oncoskills_realize_bundle",
            "description": (
                "Synthesize a study-specific Posterior OncoSkill Realization bundle: "
                "ONCOSKILL_POSTERIOR.md (Core + Transfer validated set), "
                "ONCOSKILL_POSTERIOR_COMPREHENSIVE.md (including matched Emerging Preview skills), "
                "and verify_posterior.py. Optionally writes all files to out_dir."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "Study title, abstract, or analysis brief.",
                        "default": "",
                    },
                    "cohort_dir": {
                        "type": "string",
                        "description": "Optional local cohort directory containing CSV files.",
                    },
                    "out_dir": {
                        "type": "string",
                        "description": "Optional output directory to write realized files. If omitted, returns generated file contents inline.",
                    },
                    "setting": {
                        "type": "string",
                        "description": "Optional explicit study setting override.",
                    },
                    "certainty_mode": {
                        "type": "string",
                        "enum": sorted(CERTAINTY_PRESETS.keys()),
                        "default": "clinical",
                    },
                    "evidence_grip": {
                        "type": "number",
                        "default": 1.0,
                    },
                    "max_skills": {
                        "type": "integer",
                        "default": 5,
                    },
                    "full_protocols": {
                        "type": "boolean",
                        "description": "Embed full unabridged SKILL.md bodies instead of concise extracts (default: false).",
                        "default": False,
                    },
                },
                "additionalProperties": False,
            },
        },
        {
            "name": "oncoskills_get_skill",
            "description": (
                "Retrieve the complete SKILL.md guardrail protocol (and optionally the deterministic "
                "verify.py verifier) for any canonical OncoSkills slug."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "slug": {
                        "type": "string",
                        "description": "Canonical skill slug (from oncoskills_list_skills).",
                    },
                    "include_verifier": {
                        "type": "boolean",
                        "description": "Also return the skill's verify.py Python code (default: false).",
                        "default": False,
                    },
                },
                "required": ["slug"],
                "additionalProperties": False,
            },
        },
        {
            "name": "oncoguard_preflight_check",
            "description": (
                "Run the zero-dependency, ground-truth-free OncoGuard structural preflight gate on a "
                "candidate oncology Python analysis script against a local cohort directory of CSVs. "
                "Detects silent statistical/biophysical traps (unread companion metadata, patient leakage, "
                "donor pseudoreplication, competing risks, immortal-time bias, FFPE artifacts, etc.) before execution."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "cohort_dir": {
                        "type": "string",
                        "description": "Local directory containing the cohort CSV files.",
                    },
                    "script_code": {
                        "type": "string",
                        "description": "Python source code of the candidate analysis script to audit.",
                    },
                    "script_path": {
                        "type": "string",
                        "description": "Alternative to script_code: path to a local Python script file to audit.",
                    },
                },
                "required": ["cohort_dir"],
                "additionalProperties": False,
            },
        },
    ]


def _handle_list_skills(args: Dict[str, Any]) -> Dict[str, Any]:
    include_emerging = bool(args.get("include_emerging", True))
    canonical = [
        {
            "slug": s.slug,
            "tier": s.tier,
            "summary": s.summary,
            "has_protocol": s.has_protocol,
            "has_verifier": s.has_verifier,
            "has_trap_suite": s.has_trap_suite,
        }
        for s in list_skills()
    ]
    payload: Dict[str, Any] = {
        "version": __version__,
        "n_canonical_skills": len(canonical),
        "canonical_skills": canonical,
    }
    if include_emerging:
        payload["emerging_preview_skills"] = [
            {
                "slug": e.slug,
                "tier": e.tier,
                "domain": e.domain,
                "empirical_signal": e.empirical_signal,
                "prior_mean": e.prior_mean,
            }
            for e in EMERGING_PREVIEW_SKILLS
        ]
    return payload


def _handle_route_study(args: Dict[str, Any], allow_local_paths: bool = True) -> Dict[str, Any]:
    text = str(args.get("text") or "")
    cohort_dir = args.get("cohort_dir")
    if cohort_dir and not allow_local_paths:
        raise ValueError("Server is running in remote mode (--no-local-paths); pass 'text' instead of server-side 'cohort_dir'.")
    if not text.strip() and not cohort_dir:
        raise ValueError("Provide at least one of 'text' or 'cohort_dir'.")

    router = EmpiricalBayesRouter()
    dec = router.route(
        text=text,
        cohort_dir=cohort_dir,
        setting=args.get("setting"),
        certainty_mode=str(args.get("certainty_mode") or "clinical"),
        evidence_grip=float(args.get("evidence_grip", 1.0)),
        include_transfer_skills=True,
    )
    out = dec.to_dict()
    if bool(args.get("include_emerging", True)):
        cols: List[str] = [str(c) for c in (args.get("csv_columns") or [])]
        if cohort_dir and Path(cohort_dir).is_dir():
            import csv

            for p in sorted(Path(cohort_dir).glob("*.csv")):
                try:
                    with p.open("r", encoding="utf-8", newline="") as fh:
                        cols.extend(next(csv.reader(fh), []))
                except Exception:
                    continue
        em = evaluate_emerging_skills(text=text, table_columns=cols)
        out["emerging_preview"] = [
            {
                "slug": r["slug"],
                "domain": r["domain"],
                "active": r["active"],
                "posterior": r["posterior"],
                "evidence": r["evidence"],
            }
            for r in em
        ]
    return out


def _handle_realize_bundle(args: Dict[str, Any], allow_local_paths: bool = True) -> Dict[str, Any]:
    text = str(args.get("text") or "")
    cohort_dir = args.get("cohort_dir")
    out_dir_arg = args.get("out_dir")
    if not allow_local_paths and (cohort_dir or out_dir_arg):
        raise ValueError("Server is running in remote mode (--no-local-paths); omit 'cohort_dir' and 'out_dir' to receive the realized bundle inline.")
    if not text.strip() and not cohort_dir:
        raise ValueError("Provide at least one of 'text' or 'cohort_dir'.")

    kwargs = dict(
        text=text,
        cohort_dir=cohort_dir,
        setting=args.get("setting"),
        certainty_mode=str(args.get("certainty_mode") or "clinical"),
        evidence_grip=float(args.get("evidence_grip", 1.0)),
        max_skills=int(args.get("max_skills", 5)),
        full_protocols=bool(args.get("full_protocols", False)),
    )

    if out_dir_arg:
        res = realize_posterior_skill(out_dir=out_dir_arg, **kwargs)
        return {
            "written_to_disk": True,
            "out_dir": str(res.out_dir),
            "files": {
                "core_transfer_md": str(res.posterior_skill_md),
                "comprehensive_md": str(res.comprehensive_skill_md) if res.comprehensive_skill_md else None,
                "verify_posterior_py": str(res.verify_script_py),
                "manifest_json": str(res.manifest_json),
            },
            "active_skills": list(res.decision.active_skills),
            "emerging_skills_active": list(res.emerging_skills_active),
            "inferred_setting": res.decision.inferred_setting,
            "abstained": res.decision.abstained,
        }

    with tempfile.TemporaryDirectory(prefix="oncoskills_mcp_") as tmp:
        res = realize_posterior_skill(out_dir=tmp, **kwargs)
        return {
            "written_to_disk": False,
            "active_skills": list(res.decision.active_skills),
            "emerging_skills_active": list(res.emerging_skills_active),
            "inferred_setting": res.decision.inferred_setting,
            "abstained": res.decision.abstained,
            "core_transfer_md": res.posterior_skill_md.read_text(encoding="utf-8"),
            "comprehensive_md": (
                res.comprehensive_skill_md.read_text(encoding="utf-8")
                if res.comprehensive_skill_md and res.comprehensive_skill_md.is_file()
                else None
            ),
            "verify_posterior_py": res.verify_script_py.read_text(encoding="utf-8"),
            "manifest": json.loads(res.manifest_json.read_text(encoding="utf-8")),
        }


def _handle_get_skill(args: Dict[str, Any], allow_local_paths: bool = True) -> Dict[str, Any]:
    slug = str(args.get("slug") or "").strip()
    if not slug:
        raise ValueError("Missing required parameter 'slug'.")
    sdir = get_skill_path(slug)
    payload: Dict[str, Any] = {
        "slug": slug,
        "skill_md": load_skill_protocol(slug),
    }
    if bool(args.get("include_verifier", False)):
        vpath = sdir / "verify.py"
        payload["verify_py"] = vpath.read_text(encoding="utf-8") if vpath.is_file() else None
    return payload


def _handle_preflight_check(args: Dict[str, Any], allow_local_paths: bool = True) -> Dict[str, Any]:
    if not allow_local_paths:
        raise ValueError("oncoguard_preflight_check on server-side paths is disabled in --no-local-paths remote mode; run local `oncoskills mcp` or `oncoguard check` so clinical CSVs never leave your machine.")
    cohort_dir = args.get("cohort_dir")
    if not cohort_dir:
        raise ValueError("Missing required parameter 'cohort_dir'.")
    code = args.get("script_code")
    script_path = args.get("script_path")
    if code is None:
        if not script_path:
            raise ValueError("Provide either 'script_code' or 'script_path'.")
        code = Path(script_path).expanduser().read_text(encoding="utf-8")

    violations = inspect_cohort_hazards(cohort_dir, str(code))
    return {
        "status": "PASS" if not violations else "BLOCK",
        "cohort_dir": str(Path(cohort_dir).expanduser().resolve()),
        "n_violations": len(violations),
        "violations": violations,
    }


def _handle_list_skills_wrapped(args: Dict[str, Any], allow_local_paths: bool = True) -> Dict[str, Any]:
    return _handle_list_skills(args)


TOOL_HANDLERS: Dict[str, Callable[[Dict[str, Any], bool], Dict[str, Any]]] = {
    "oncoskills_list_skills": _handle_list_skills_wrapped,
    "oncoskills_route_study": _handle_route_study,
    "oncoskills_realize_bundle": _handle_realize_bundle,
    "oncoskills_get_skill": _handle_get_skill,
    "oncoguard_preflight_check": _handle_preflight_check,
}


def _list_resources() -> List[Dict[str, Any]]:
    resources: List[Dict[str, Any]] = [
        {
            "uri": "oncoskills://catalog",
            "name": "OncoSkills v2026.Q4 Catalog",
            "description": "Structured JSON catalog of all 17 canonical OncoSkills and 5 Emerging Preview frontiers.",
            "mimeType": "application/json",
        },
        {
            "uri": "oncoskills://priors/v2026.Q4",
            "name": "OncoSkills v2026.Q4 Empirical-Bayes Priors",
            "description": "Locked Kish-normalized Beta-Binomial setting priors and text LLR weights learned from 12,813 oncology papers.",
            "mimeType": "application/json",
        },
    ]
    for s in list_skills():
        resources.append(
            {
                "uri": f"oncoskills://skill/{s.slug}",
                "name": s.slug,
                "description": f"[{s.tier}] {s.summary}",
                "mimeType": "text/markdown",
            }
        )
    return resources


def _read_resource(uri: str) -> List[Dict[str, Any]]:
    if uri == "oncoskills://catalog":
        data = _handle_list_skills({"include_emerging": True})
        return [{"uri": uri, "mimeType": "application/json", "text": json.dumps(data, indent=2)}]
    if uri == "oncoskills://priors/v2026.Q4":
        return [{"uri": uri, "mimeType": "application/json", "text": ARTIFACT_PATH.read_text(encoding="utf-8")}]
    if uri.startswith("oncoskills://skill/"):
        slug = uri.split("oncoskills://skill/", 1)[1].strip()
        md = load_skill_protocol(slug)
        return [{"uri": uri, "mimeType": "text/markdown", "text": md}]
    raise KeyError(f"Unknown resource URI: {uri}")


def handle_rpc_request(msg: Dict[str, Any], allow_local_paths: bool = True) -> Optional[Dict[str, Any]]:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    req_id = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    # Notifications have no 'id' and must not receive a response
    if req_id is None and method.startswith("notifications/"):
        return None

    def _ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def _err(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    try:
        if method == "initialize":
            client_ver = str(params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION)
            proto = client_ver if client_ver in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
            return _ok(
                {
                    "protocolVersion": proto,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": SERVER_INFO,
                    "instructions": (
                        "OncoSkills MCP server (v2026.Q4, Esfahani Lab, Stanford University). "
                        "Use oncoskills_route_study or oncoskills_realize_bundle to select computational "
                        "oncology guardrails for a study, and run oncoguard_preflight_check before executing "
                        "generated analysis scripts on clinical/omics cohorts."
                    ),
                }
            )
        if method == "ping":
            return _ok({})
        if method == "tools/list":
            tools = _tool_definitions()
            if not allow_local_paths:
                tools = [t for t in tools if t["name"] != "oncoguard_preflight_check"]
            return _ok({"tools": tools})
        if method == "tools/call":
            name = str(params.get("name") or "")
            arguments = params.get("arguments") or {}
            if name not in TOOL_HANDLERS:
                return _err(-32602, f"Unknown tool: {name}")
            try:
                result_obj = TOOL_HANDLERS[name](arguments, allow_local_paths)
                return _ok(
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(result_obj, indent=2),
                            }
                        ],
                        "isError": False,
                    }
                )
            except Exception as exc:
                return _ok(
                    {
                        "content": [{"type": "text", "text": f"Error: {exc}"}],
                        "isError": True,
                    }
                )
        if method == "resources/list":
            return _ok({"resources": _list_resources()})
        if method == "resources/read":
            uri = str(params.get("uri") or "")
            contents = _read_resource(uri)
            return _ok({"contents": contents})
        if method == "prompts/list":
            return _ok({"prompts": []})

        if req_id is None:
            return None
        return _err(-32601, f"Method not found: {method}")
    except KeyError as exc:
        return _err(-32602, str(exc))
    except Exception as exc:
        return _err(-32603, f"Internal error: {exc}")


def verify_http_auth(
    auth_header: Optional[str],
    auth_token: Optional[str] = None,
    basic_users: Optional[Dict[str, str]] = None,
) -> bool:
    """Verify optional Bearer token or HTTP Basic username:password credentials."""
    if not auth_token and not basic_users:
        return True
    if not auth_header:
        return False
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2:
        return False
    scheme, value = parts[0].lower(), parts[1].strip()
    if scheme == "bearer" and auth_token:
        return hmac.compare_digest(value, auth_token)
    if scheme == "basic" and basic_users:
        try:
            decoded = base64.b64decode(value).decode("utf-8")
            user, pwd = decoded.split(":", 1)
        except Exception:
            return False
        expected = basic_users.get(user)
        if expected is None:
            return False
        # Support either "sha256:<hex>" or plain string in basic_users map
        if expected.startswith("sha256:"):
            digest = hashlib.sha256(pwd.encode("utf-8")).hexdigest()
            return hmac.compare_digest(digest, expected.split(":", 1)[1])
        return hmac.compare_digest(pwd, expected)
    return False


_CACHED_NEURAL_ROUTER: Optional[NeuralEmpiricalBayesRouter] = None


def parse_semantic_llr(text: str) -> Dict[str, Any]:
    """Parse non-PHI study text into structured semantic skill likelihoods.

    Priority:
      1. Institutional / OpenAI-compatible LLM if `ONCOSKILLS_LLM_URL` is configured
         (e.g., Stanford AI Gateway, Sherlock vLLM `openai/gpt-oss-120b`, or local Ollama).
      2. Local Python `NeuralEmpiricalBayesRouter` (if `oncoskills[neural]` is installed).
      3. Pure-stdlib `EmpiricalBayesRouter` fallback.
    """
    global _CACHED_NEURAL_ROUTER
    clean = (text or "").strip()[:3000]
    if len(clean) < 8:
        return {
            "in_scope_oncology": False,
            "out_of_scope_reason": "Study description too short.",
            "inferred_setting": "Translational",
            "skills": {},
            "backend": "validation",
        }

    llm_url = os.environ.get("ONCOSKILLS_LLM_URL", "").strip()
    if llm_url:
        llm_key = os.environ.get("ONCOSKILLS_LLM_API_KEY", "").strip()
        llm_model = os.environ.get("ONCOSKILLS_LLM_MODEL", "openai/gpt-oss-120b").strip()
        neural_meta = (
            json.loads(NEURAL_ARTIFACT_PATH.read_text(encoding="utf-8"))
            if NEURAL_ARTIFACT_PATH.is_file()
            else {}
        )
        skill_models = neural_meta.get("skill_models", {})
        router0 = EmpiricalBayesRouter()
        skill_lines = "\n".join(
            f"- {slug}: {(skill_models.get(slug) or {}).get('topic', slug)}"
            for slug in router0.all_skills
        )
        system_prompt = (
            "You are a calibrated computational oncology study-design parser. "
            "Output STRICT JSON only (no markdown fences) matching:\n"
            '{"in_scope_oncology": true|false, "out_of_scope_reason": "", '
            '"inferred_setting": "Clinical"|"Translational"|"Pre-Clinical"|"Basic Science"|"Computational", '
            '"skills": {"<slug>": {"status": "present"|"negated"|"absent", "confidence": 0.0-1.0, "quote": "short phrase"}}}\n'
            "Mark status='negated' when explicitly excluded (e.g., 'NOT a survival study'). "
            "Omit absent skills. Set in_scope_oncology=false for non-oncology topics.\n"
            "Skill slugs:\n" + skill_lines
        )
        payload = json.dumps({
            "model": llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": clean},
            ],
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if llm_key:
            headers["Authorization"] = f"Bearer {llm_key}"
        try:
            req = urllib.request.Request(llm_url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            raw_content = (
                body.get("choices", [{}])[0].get("message", {}).get("content", "{}")
                if isinstance(body, dict)
                else "{}"
            )
            cleaned = re.sub(r"^```json\s*|\s*```$", "", str(raw_content).strip())
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                parsed["backend"] = "llm_upstream"
                parsed["model"] = llm_model
                return parsed
        except Exception:
            pass  # Fall through cleanly to local router

    # Local fallback: NeuralEmpiricalBayesRouter if torch/transformers available, else pure-stdlib router
    backend = "python_lexical"
    try:
        if NEURAL_ARTIFACT_PATH.is_file():
            if _CACHED_NEURAL_ROUTER is None:
                _CACHED_NEURAL_ROUTER = NeuralEmpiricalBayesRouter()
            dec = _CACHED_NEURAL_ROUTER.route(text=clean, certainty_mode="translational")
            backend = "python_neural"
        else:
            dec = EmpiricalBayesRouter().route(text=clean, certainty_mode="translational")
    except Exception:
        dec = EmpiricalBayesRouter().route(text=clean, certainty_mode="translational")

    skills_out: Dict[str, Dict[str, Any]] = {}
    for sp in dec.posteriors:
        if sp.text_llr >= 0.4 and sp.posterior >= 0.25:
            skills_out[sp.slug] = {
                "status": "present",
                "confidence": round(min(1.0, max(0.25, sp.posterior)), 3),
                "quote": "",
            }
        elif sp.text_llr <= -2.0:
            skills_out[sp.slug] = {
                "status": "negated",
                "confidence": round(min(1.0, abs(sp.text_llr) / 5.0), 3),
                "quote": "",
            }
    return {
        "in_scope_oncology": not dec.abstained,
        "out_of_scope_reason": "Outside computational oncology scope." if dec.abstained else "",
        "inferred_setting": dec.inferred_setting,
        "skills": skills_out,
        "backend": backend,
    }


def create_http_mcp_server(
    host: str = "127.0.0.1",
    port: int = 8766,
    auth_token: Optional[str] = None,
    basic_users: Optional[Dict[str, str]] = None,
    allow_local_paths: bool = True,
) -> ThreadingHTTPServer:
    """Create a pure-stdlib Streamable HTTP MCP server (POST /mcp, GET /health, GET /mcp.json)."""
    token = auth_token or os.environ.get("ONCOSKILLS_MCP_TOKEN") or None
    users = dict(basic_users or {})
    auth_required = bool(token or users)

    class _MCPHTTPHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # pragma: no cover
            sys.stderr.write(f"[oncoskills-mcp-http] {self.address_string()} - {fmt % args}\n")

        def _send_cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, Mcp-Session-Id")

        def _send_json(self, code: int, payload: Any, extra_headers: Optional[Dict[str, str]] = None) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self._send_cors()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors()
            self.end_headers()

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/health", "/"):
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "server": SERVER_INFO["name"],
                        "version": SERVER_INFO["version"],
                        "transport": "streamable-http",
                        "mcp_endpoint": "/mcp",
                        "semantic_llr_endpoint": "/semantic-llr",
                        "llm_upstream_configured": bool(os.environ.get("ONCOSKILLS_LLM_URL", "").strip()),
                        "auth_required": auth_required,
                        "allow_local_paths": allow_local_paths,
                    },
                )
                return
            if path in ("/mcp.json", "/.well-known/mcp.json"):
                tools = _tool_definitions()
                if not allow_local_paths:
                    tools = [t for t in tools if t["name"] != "oncoguard_preflight_check"]
                self._send_json(
                    200,
                    {
                        "name": SERVER_INFO["name"],
                        "version": SERVER_INFO["version"],
                        "transport": "streamable-http",
                        "endpoint": "/mcp",
                        "semantic_llr_endpoint": "/semantic-llr",
                        "auth_required": auth_required,
                        "tools": [{"name": t["name"], "description": t["description"]} for t in tools],
                    },
                )
                return
            self._send_json(404, {"error": "Not found. Use POST /mcp, POST /semantic-llr, or GET /health."})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            if path not in ("/mcp", "/", "/semantic-llr"):
                self._send_json(404, {"error": "Not found. POST JSON-RPC 2.0 to /mcp or study text to /semantic-llr."})
                return
            if not verify_http_auth(self.headers.get("Authorization"), token, users):
                realm = 'Basic realm="OncoSkills MCP"' if users else 'Bearer realm="OncoSkills MCP"'
                self._send_json(401, {"error": "Unauthorized"}, {"WWW-Authenticate": realm})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "Invalid Content-Length"})
                return
            if length <= 0 or length > 2_000_000:
                self._send_json(413 if length > 2_000_000 else 400, {"error": "Payload empty or exceeds 2 MB limit"})
                return
            raw = self.rfile.read(length)
            try:
                data = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                self._send_json(
                    400,
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}},
                )
                return

            if path == "/semantic-llr":
                if not isinstance(data, dict):
                    self._send_json(400, {"error": "Expected JSON object with 'text' field."})
                    return
                result = parse_semantic_llr(str(data.get("text") or ""))
                self._send_json(200, result, {"Cache-Control": "no-store"})
                return

            if isinstance(data, list):
                resps = [r for r in (handle_rpc_request(m, allow_local_paths=allow_local_paths) for m in data) if r is not None]
                if not resps:
                    self.send_response(202)
                    self._send_cors()
                    self.end_headers()
                    return
                self._send_json(200, resps)
                return

            if not isinstance(data, dict):
                self._send_json(400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}})
                return

            resp = handle_rpc_request(data, allow_local_paths=allow_local_paths)
            if resp is None:
                self.send_response(202)
                self._send_cors()
                self.end_headers()
                return
            self._send_json(200, resp)

    return ThreadingHTTPServer((host, port), _MCPHTTPHandler)


def run_http_server(
    host: str = "127.0.0.1",
    port: int = 8766,
    auth_token: Optional[str] = None,
    basic_users: Optional[Dict[str, str]] = None,
    allow_local_paths: bool = True,
) -> int:
    """Start the Streamable HTTP MCP server until interrupted."""
    srv = create_http_mcp_server(
        host=host,
        port=port,
        auth_token=auth_token,
        basic_users=basic_users,
        allow_local_paths=allow_local_paths,
    )
    sys.stderr.write(
        f"OncoSkills Streamable HTTP MCP v{__version__} listening on http://{host}:{port}/mcp "
        f"(auth={'enabled' if (auth_token or basic_users or os.environ.get('ONCOSKILLS_MCP_TOKEN')) else 'open'}, "
        f"local_paths={'enabled' if allow_local_paths else 'disabled'})\n"
    )
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def run_stdio_server(stdin=None, stdout=None) -> int:
    """Run the MCP JSON-RPC 2.0 server over stdin/stdout until EOF."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout

    while True:
        line = in_stream.readline()
        if not line:
            break
        raw = line.strip()
        if not raw:
            continue
        # Support optional LSP-style Content-Length framing if a client sends it
        if raw.lower().startswith("content-length:"):
            try:
                length = int(raw.split(":", 1)[1].strip())
            except ValueError:
                continue
            # Consume blank header separator line(s)
            while True:
                hdr = in_stream.readline()
                if not hdr or hdr.strip() == "":
                    break
            raw = in_stream.read(length)
            if not raw:
                break

        try:
            msg = json.loads(raw)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write(json.dumps(err) + "\n")
            out_stream.flush()
            continue

        resp = handle_rpc_request(msg)
        if resp is not None:
            out_stream.write(json.dumps(resp) + "\n")
            out_stream.flush()
    return 0


if __name__ == "__main__":
    sys.exit(run_stdio_server())
