#!/usr/bin/env python3
"""Build a 100% self-contained, zero-server static web site (`oncoskills_web/`) for OncoSkills.

Designed for direct drop-in hosting on:
  - Stanford institutional hosting (`oncoskills.stanford.edu` or `web.stanford.edu/group/esfahanilab/oncoskills/`)
  - GitHub Pages (`docs/` or `gh-pages`)
  - Hugging Face Static Spaces (zero cold-start sleep, zero server upload)
  - Local offline double-click (`file://.../oncoskills_web/index.html`)

Architecture:
  - Zero backend server, zero network calls, zero PHI ever leaves the user's browser RAM.
  - Embeds `bayes_priors_2026q4.json` + all 17 canonical `SKILL.md` concise protocols +
    metadata + demo presets into `oncoskills_bundle.js`.
  - Runs the EXACT same closed-form Empirical-Bayes posterior router (`bayes_router.py`),
    domain-specificity LLR adjustments, and client-side CSV schema inspector in pure JavaScript.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
PKG_SRC = ROOT / "oncoskills_pkg" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from oncoskills import CANONICAL_METADATA, __version__, load_skill_protocol
from oncoskills.bayes_router import ARTIFACT_PATH
from oncoskills.emerging import EMERGING_PREVIEW_SKILLS
from oncoskills.realizer import _extract_concise_protocol

OUT_DIR = ROOT / "oncoskills_web"


PRESETS: List[Dict[str, Any]] = [
    {
        "id": "custom",
        "label": "Custom study (start blank)",
        "text": "",
        "tables": [],
    },
    {
        "id": "cfdna_emseq",
        "label": "Lung Cancer cfDNA EM-seq Early Detection (2-Center)",
        "text": (
            "I have a cohort of patients (>400) from two centers (Stanford and SU2C). "
            "The data is enzymatic methylation profiled by low pass whole genome sequencing "
            "of cfDNA across patients with lung cancer and cancer-free controls. The data "
            "can have batch effects because samples were profiled on different lanes, and "
            "stage distributions differ. I want to use the Stanford cohort for training and "
            "the SU2C cohort, without seeing at all, as external validation with fixed "
            "(locked) thresholds to establish an early detection classifier."
        ),
        "tables": [],
    },
    {
        "id": "melanoma_scrna",
        "label": "Melanoma ICI scRNA-seq + On-Treatment Competing Risks",
        "text": (
            "Single-cell RNA-seq profiling of 16,291 immune cells from 48 longitudinal melanoma "
            "tumor biopsies across 32 patients receiving checkpoint immunotherapy, with on-treatment "
            "biopsy dates and competing non-cancer mortality. Goal: donor-level pseudobulk DE, "
            "patient-level response prediction, and competing-risks survival modeling."
        ),
        "tables": [
            {
                "name": "cells.csv",
                "cols": ["cell_barcode", "donor_id", "n_umi", "n_genes", "pct_mt", "response", "CD38"],
                "rows": [
                    {"cell_barcode": "D01_AAAC01", "donor_id": "D01", "n_umi": "4210", "n_genes": "1420", "pct_mt": "4.2", "response": "1", "CD38": "2.1"},
                    {"cell_barcode": "D01_AAAC02", "donor_id": "D01", "n_umi": "3890", "n_genes": "1310", "pct_mt": "6.1", "response": "1", "CD38": "1.8"},
                    {"cell_barcode": "D02_AAAT01", "donor_id": "D02", "n_umi": "5120", "n_genes": "1680", "pct_mt": "18.5", "response": "0", "CD38": "0.3"},
                    {"cell_barcode": "D02_AAAT02", "donor_id": "D02", "n_umi": "4800", "n_genes": "1590", "pct_mt": "5.4", "response": "0", "CD38": "0.1"},
                ],
            },
            {
                "name": "clinical.csv",
                "cols": ["patient_id", "diagnosis_date", "sample_collection_date", "os_months", "vital_status_detail", "response"],
                "rows": [
                    {"patient_id": "D01", "diagnosis_date": "2022-01-10", "sample_collection_date": "2022-03-15", "os_months": "34.2", "vital_status_detail": "Alive", "response": "1"},
                    {"patient_id": "D02", "diagnosis_date": "2021-11-02", "sample_collection_date": "2022-01-20", "os_months": "14.5", "vital_status_detail": "Dead - Melanoma", "response": "0"},
                    {"patient_id": "D03", "diagnosis_date": "2021-08-19", "sample_collection_date": "2021-10-01", "os_months": "22.1", "vital_status_detail": "Dead - Non-cancer cardiovascular", "response": "0"},
                ],
            },
        ],
    },
    {
        "id": "radonc_competing",
        "label": "Radiation Oncology Competing Risks (TCGA-LUSC / HNSC)",
        "text": (
            "Retrospective radiation oncology survival cohort of 487 lung squamous cell carcinoma "
            "patients (50% elderly age >= 65) with substantial non-cancer competing mortality. "
            "Estimate 10-year cancer-specific cumulative mortality and evaluate proportional hazards."
        ),
        "tables": [
            {
                "name": "clinical_survival.csv",
                "cols": ["patient_id", "age", "radiation_therapy", "os_months", "vital_status_detail"],
                "rows": [
                    {"patient_id": "TCGA-01", "age": "71", "radiation_therapy": "Yes", "os_months": "48.2", "vital_status_detail": "Dead - Cancer"},
                    {"patient_id": "TCGA-02", "age": "76", "radiation_therapy": "Yes", "os_months": "31.5", "vital_status_detail": "Dead - Other Cause"},
                    {"patient_id": "TCGA-03", "age": "68", "radiation_therapy": "No", "os_months": "72.0", "vital_status_detail": "Alive"},
                ],
            }
        ],
    },
    {
        "id": "imbalanced_ml",
        "label": "Imbalanced Pan-Cancer ICI Early-Mortality Classifier (5.9% prev.)",
        "text": (
            "Pan-cancer immunotherapy cohort (n = 1,652) with severe class imbalance (5.9% rapid "
            "early mortality within 1 month), tumor mutational burden (TMB), tumor purity, and "
            "histology covariates. Build a 5-fold cross-validated calibrated risk classifier "
            "avoiding pre-CV oversampling leakage and uncalibrated class weighting."
        ),
        "tables": [],
    },
    {
        "id": "ctdna_mrd",
        "label": "Plasma ctDNA MRD + Matched WBC CHIP Filtering",
        "text": (
            "Ultra-deep targeted plasma ctDNA sequencing for post-treatment minimal residual disease "
            "(MRD) monitoring across 120 localized lung cancer patients with matched peripheral blood "
            "WBC controls and pre-analytical tube/batch tracking."
        ),
        "tables": [
            {
                "name": "wbc_maf.csv",
                "cols": ["patient_id", "variant_id", "plasma_vaf", "wbc_vaf", "duplex_depth"],
                "rows": [
                    {"patient_id": "P01", "variant_id": "DNMT3A_R882H", "plasma_vaf": "0.012", "wbc_vaf": "0.014", "duplex_depth": "3200"},
                    {"patient_id": "P02", "variant_id": "TP53_R175H", "plasma_vaf": "0.004", "wbc_vaf": "0.000", "duplex_depth": "4100"},
                ],
            },
            {
                "name": "preanalytics.csv",
                "cols": ["patient_id", "tube_type", "gc_content", "processing_delay_hr"],
                "rows": [
                    {"patient_id": "P01", "tube_type": "Streck", "gc_content": "0.42", "processing_delay_hr": "4"},
                    {"patient_id": "P02", "tube_type": "EDTA", "gc_content": "0.46", "processing_delay_hr": "18"},
                ],
            },
        ],
    },
    {
        "id": "spatial_proteomics_fm",
        "label": "Spatial Proteomics (QuPath/CODEX) + Foundation Model (Emerging)",
        "text": (
            "Multiplex CODEX spatial proteomics cohort quantified with QuPath across 85 lung "
            "adenocarcinoma TMA cores combined with PyTorch foundation model pathology embeddings "
            "and clinical survival endpoints across two hospital centers. Evaluate spatial immune "
            "niches and build a locked external-validation response classifier."
        ),
        "tables": [
            {
                "name": "codex_cells.csv",
                "cols": ["patient_id", "tma_core", "fov_id", "centroid_x", "centroid_y", "CD3", "panCK"],
                "rows": [
                    {"patient_id": "P01", "tma_core": "TMA1_A1", "fov_id": "F01", "centroid_x": "112", "centroid_y": "240", "CD3": "3.1", "panCK": "0.2"},
                    {"patient_id": "P01", "tma_core": "TMA1_A1", "fov_id": "F01", "centroid_x": "118", "centroid_y": "244", "CD3": "2.9", "panCK": "0.1"},
                ],
            }
        ],
    },
]


def _build_yearly_prior_counts(priors: Dict[str, Any]) -> Dict[str, Any]:
    """Pre-aggregate compact (~4 KB) yearly (setting, skill) integer counts from the
    12,813 training corpus so the browser can recompute exact Kish-normalized
    Beta-Binomial priors for any user-selected [start_year, end_year] with zero server."""
    import gzip
    bayes_dir = ROOT / "oncoskills_10k" / "bayes_router"
    if str(bayes_dir) not in sys.path:
        sys.path.insert(0, str(bayes_dir))
    from fit_and_evaluate_bayes_router import _map_corpus_record_to_skills, _norm_setting

    d10 = ROOT / "oncoskills_10k" / "data"
    years = list(range(2010, 2027))
    yr_idx = {y: i for i, y in enumerate(years)}
    settings = priors["settings"]
    core_skills = priors["core_skills"]

    tierA_by_id: Dict[str, Dict[str, Any]] = {}
    with gzip.open(d10 / "extracted_tierA.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            tierA_by_id[rec["pmcid"]] = rec

    tierB_by_id: Dict[str, Dict[str, Any]] = {}
    with open(d10 / "tierB_gpt_oss_120b.jsonl", "r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            tierB_by_id[rec["pmcid"]] = rec.get("extracted") or {}

    totals: Dict[str, List[int]] = {st: [0] * len(years) for st in settings}
    hits: Dict[str, Dict[str, List[int]]] = {
        st: {sk: [0] * len(years) for sk in core_skills} for st in settings
    }

    with gzip.open(d10 / "corpus_10k.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            pid = rec["pmcid"]
            yr = int(rec.get("year") or 2020)
            if yr not in yr_idx:
                continue
            tA = tierA_by_id.get(pid, {})
            tB = tierB_by_id.get(pid, {})
            st = _norm_setting(tB.get("study_setting") or tA.get("study_setting") or "")
            if st not in totals:
                continue
            yi = yr_idx[yr]
            totals[st][yi] += 1
            skills = _map_corpus_record_to_skills(tA, tB)
            for sk in skills:
                if sk in hits[st]:
                    hits[st][sk][yi] += 1

    return {
        "years": years,
        "totals": totals,
        "hits": hits,
        "transfer_specs": {
            "patient-level-mil-scrna-biomarker": ["scrna-integration-annotation", "small-n-biomarker-automl-validation", 0.35],
            "cfdna-tf-footprinting-gc-matched": ["liquid-biopsy-ctdna-mrd", "epigenetics-chromatin-methylation", 0.50],
            "sc-spatial-competing-risks-landmark": ["scrna-integration-annotation", "survival-competing-risks-radonc", 0.30],
        },
    }


def build_bundle() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    priors = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))
    all_skills = priors["core_skills"] + priors["transfer_skills"]

    skills_payload: Dict[str, Dict[str, Any]] = {}
    for slug in all_skills:
        tier, summary = CANONICAL_METADATA.get(slug, ("Core", slug))
        raw_md = load_skill_protocol(slug)
        skills_payload[slug] = {
            "slug": slug,
            "tier": tier.lower(),
            "domain": summary,
            "summary": summary,
            "concise_protocol": _extract_concise_protocol(raw_md, max_chars=2400),
        }

    emerging_payload = [
        {
            "slug": sp.slug,
            "tier": "emerging",
            "domain": sp.domain,
            "empirical_signal": sp.empirical_signal,
            "prior_mean": sp.prior_mean,
            "keywords": list(sp.keywords),
            "schema_tokens": list(sp.schema_tokens),
            "concise_protocol": sp.concise_protocol,
        }
        for sp in EMERGING_PREVIEW_SKILLS
    ]

    yearly_counts = _build_yearly_prior_counts(priors)

    bundle = {
        "version": __version__,
        "release": "v2026.Q4",
        "priors_model": priors,
        "yearly_counts": yearly_counts,
        "skills": skills_payload,
        "emerging_skills": emerging_payload,
        "presets": PRESETS,
    }
    js_str = "window.ONCOSKILLS_BUNDLE = " + json.dumps(bundle, separators=(",", ":")) + ";\n"
    (OUT_DIR / "oncoskills_bundle.js").write_text(js_str, encoding="utf-8")

    # Also emit ES-module bundle_data.js for Layer 2 Cloudflare Worker remote MCP
    cf_dir = ROOT / "oncoskills_pkg" / "remote_mcp" / "cloudflare_worker"
    if cf_dir.is_dir():
        cf_js = "export default " + json.dumps(bundle, separators=(",", ":")) + ";\n"
        (cf_dir / "bundle_data.js").write_text(cf_js, encoding="utf-8")

    # Write a 2027-grade editorial + luminous scientific static portal (Claude x CellGemma inspired, 100% client-side)
    index_html = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>ONCOSKILLS // Bayesian Guardrails for AI Oncology — Stanford</title>
  <meta name="description" content="Empirical-Bayes computational oncology skills, deterministic statistical guardrails, and dual-transport MCP server learned from 12,813 flagship cancer papers. 100% browser-local." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg: #050811;
      --bg-elev: #0A101F;
      --bg-panel: rgba(11, 18, 34, 0.84);
      --bg-panel-solid: #0B1222;
      --bg-input: #070C18;
      --ink: #F1F5F9;
      --ink-soft: #B6C2D9;
      --muted: #6E7E9B;
      --line: rgba(148, 163, 184, 0.16);
      --line-strong: rgba(148, 163, 184, 0.30);
      --cyan: #22D3EE;
      --emerald: #34D399;
      --laser: #F43F5E;
      --amber: #FBBF24;
      --indigo: #818CF8;
      --grid-dot: rgba(148, 163, 184, 0.10);
      --code-bg: #03060D;
      --code-ink: #DCE7F7;
      --disp: "Space Grotesk", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
      --mono: "IBM Plex Mono", "SFMono-Regular", Menlo, Consolas, monospace;
    }

    html[data-theme="light"] {
      --bg: #F3F6FA;
      --bg-elev: #FFFFFF;
      --bg-panel: rgba(255, 255, 255, 0.92);
      --bg-panel-solid: #FFFFFF;
      --bg-input: #F8FAFC;
      --ink: #0B1220;
      --ink-soft: #334155;
      --muted: #64748B;
      --line: rgba(15, 23, 42, 0.12);
      --line-strong: rgba(15, 23, 42, 0.24);
      --cyan: #0284C7;
      --emerald: #059669;
      --laser: #BE123C;
      --amber: #D97706;
      --indigo: #4F46E5;
      --grid-dot: rgba(15, 23, 42, 0.08);
      --code-bg: #0B1220;
      --code-ink: #E2E8F0;
    }

    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      font-family: var(--disp);
      background-color: var(--bg);
      background-image:
        radial-gradient(circle at 12% 0%, rgba(34, 211, 238, 0.08), transparent 42%),
        radial-gradient(circle at 88% 8%, rgba(244, 63, 94, 0.07), transparent 40%),
        radial-gradient(var(--grid-dot) 1px, transparent 1px);
      background-size: 100% 100%, 100% 100%, 26px 26px;
      color: var(--ink);
      font-size: 14px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }

    /* Architectural Top Instrument Bar */
    header {
      position: sticky;
      top: 0;
      z-index: 40;
      background: color-mix(in srgb, var(--bg) 82%, transparent);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border-bottom: 1px solid var(--line);
    }
    .nav-inner {
      max-width: 1240px;
      margin: 0 auto;
      padding: 0 24px;
      height: 58px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }
    .brand {
      display: inline-flex;
      align-items: center;
      gap: 11px;
      text-decoration: none;
      color: var(--ink);
    }
    .brand-hex {
      width: 28px; height: 28px;
      display: grid; place-items: center;
      border: 1px solid var(--cyan);
      background: rgba(34, 211, 238, 0.08);
      position: relative;
    }
    .brand-hex::after {
      content: "";
      position: absolute;
      inset: -3px;
      border: 1px solid rgba(34, 211, 238, 0.22);
      pointer-events: none;
    }
    .brand-name {
      font-weight: 700;
      font-size: 15.5px;
      letter-spacing: 0.10em;
      text-transform: uppercase;
    }
    .brand-ver {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 600;
      color: var(--cyan);
      border: 1px solid color-mix(in srgb, var(--cyan) 40%, transparent);
      padding: 2px 7px;
      letter-spacing: 0.04em;
    }
    .nav-links {
      display: flex;
      align-items: center;
      gap: 20px;
      flex-wrap: wrap;
    }
    .nav-links a {
      font-family: var(--mono);
      font-size: 11.8px;
      font-weight: 500;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--ink-soft);
      text-decoration: none;
      transition: color 0.16s;
    }
    .nav-links a:hover { color: var(--cyan); }
    .status-led {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--emerald);
      border: 1px solid color-mix(in srgb, var(--emerald) 35%, transparent);
      background: color-mix(in srgb, var(--emerald) 8%, transparent);
      padding: 4px 10px;
      letter-spacing: 0.04em;
    }
    .led-dot {
      width: 6px; height: 6px;
      background: var(--emerald);
      box-shadow: 0 0 10px var(--emerald);
      animation: blink 2.2s ease-in-out infinite;
    }
    @keyframes blink { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }
    .theme-btn {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--ink-soft);
      background: transparent;
      border: 1px solid var(--line-strong);
      padding: 4px 9px;
      cursor: pointer;
      letter-spacing: 0.05em;
      transition: all 0.16s;
    }
    .theme-btn:hover { color: var(--ink); border-color: var(--cyan); }

    /* Main Container */
    main {
      max-width: 1240px;
      margin: 0 auto;
      padding: 36px 24px 80px;
      display: flex;
      flex-direction: column;
      gap: 36px;
    }

    /* Asymmetric Split Hero + Live Probability Spectrum Canvas */
    .hero-grid {
      display: grid;
      grid-template-columns: 1.08fr 0.92fr;
      border: 1px solid var(--line);
      background: var(--bg-panel);
      backdrop-filter: blur(12px);
      position: relative;
    }
    .hero-left {
      padding: 34px 36px 30px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 20px;
      border-right: 1px solid var(--line);
    }
    .coord-tag {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.10em;
      text-transform: uppercase;
      color: var(--cyan);
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .coord-tag span.sep { color: var(--muted); }
    .hero-title {
      margin: 0;
      font-family: var(--disp);
      font-size: clamp(2.2rem, 4.1vw, 3.35rem);
      font-weight: 700;
      line-height: 1.02;
      letter-spacing: -0.04em;
      color: var(--ink);
    }
    .hero-title .grad {
      background: linear-gradient(95deg, var(--cyan) 0%, var(--emerald) 55%, #A7F3D0 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    html[data-theme="light"] .hero-title .grad {
      background: linear-gradient(95deg, #0284C7 0%, #059669 60%, #0F766E 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    .hero-desc {
      margin: 0;
      font-size: 15px;
      line-height: 1.6;
      color: var(--ink-soft);
      max-width: 560px;
    }
    .hero-actions {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .btn-prime {
      display: inline-flex;
      align-items: center;
      gap: 9px;
      font-family: var(--mono);
      font-size: 12.2px;
      font-weight: 700;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      color: #050811;
      background: var(--cyan);
      border: 1px solid var(--cyan);
      padding: 10px 18px;
      cursor: pointer;
      text-decoration: none;
      transition: all 0.16s ease;
    }
    html[data-theme="light"] .btn-prime { color: #FFFFFF; }
    .btn-prime:hover {
      background: var(--emerald);
      border-color: var(--emerald);
      box-shadow: 0 0 24px color-mix(in srgb, var(--emerald) 35%, transparent);
    }
    .btn-laser {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-family: var(--mono);
      font-size: 12.2px;
      font-weight: 700;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      color: #FFFFFF;
      background: var(--laser);
      border: 1px solid var(--laser);
      padding: 10px 18px;
      cursor: pointer;
      text-decoration: none;
      transition: all 0.16s ease;
    }
    .btn-laser:hover {
      filter: brightness(1.12);
      box-shadow: 0 0 24px color-mix(in srgb, var(--laser) 40%, transparent);
    }
    .btn-ghost {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-family: var(--mono);
      font-size: 11.8px;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--ink-soft);
      background: transparent;
      border: 1px solid var(--line-strong);
      padding: 9px 14px;
      cursor: pointer;
      text-decoration: none;
      transition: all 0.16s ease;
    }
    .btn-ghost:hover {
      color: var(--ink);
      border-color: var(--cyan);
      background: color-mix(in srgb, var(--cyan) 7%, transparent);
    }

    /* Hero Right: Live Generative Bayesian Spectrum Canvas */
    .hero-right {
      position: relative;
      background: #04070F;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 330px;
      overflow: hidden;
    }
    .canvas-hud-top {
      position: relative;
      z-index: 2;
      padding: 14px 18px 8px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: var(--mono);
      font-size: 10.8px;
      letter-spacing: 0.06em;
      color: #94A3B8;
      border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    }
    .canvas-hud-top strong { color: #22D3EE; }
    .canvas-wrap {
      position: relative;
      flex: 1;
      width: 100%;
      min-height: 255px;
    }
    #bayes-canvas {
      display: block;
      width: 100%;
      height: 100%;
    }
    .canvas-hud-bot {
      position: relative;
      z-index: 2;
      padding: 9px 18px;
      border-top: 1px solid rgba(148, 163, 184, 0.12);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
      font-family: var(--mono);
      font-size: 10.5px;
      color: #94A3B8;
    }
    .hud-leg { display: inline-flex; align-items: center; gap: 6px; }
    .hud-sw { width: 10px; height: 2px; display: inline-block; }

    /* Hairline Telemetry Strip (Anti-SaaS Ledger) */
    .telemetry-strip {
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      border-top: 1px solid var(--line);
      grid-column: 1 / -1;
      background: color-mix(in srgb, var(--bg-elev) 90%, transparent);
    }
    .tel-cell {
      padding: 13px 18px;
      border-right: 1px solid var(--line);
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .tel-cell:last-child { border-right: none; }
    .tel-k {
      font-family: var(--mono);
      font-size: 10px;
      letter-spacing: 0.09em;
      text-transform: uppercase;
      color: var(--muted);
    }
    .tel-v {
      font-family: var(--mono);
      font-size: 17px;
      font-weight: 700;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
    }
    .tel-v.c { color: var(--cyan); }
    .tel-v.e { color: var(--emerald); }
    .tel-v.l { color: var(--laser); }

    /* Architectural Precision Studio Console */
    .console-frame {
      border: 1px solid var(--line);
      background: var(--bg-panel);
      backdrop-filter: blur(12px);
    }
    .console-frame.pulse {
      border-color: var(--emerald);
      box-shadow: 0 0 0 1px var(--emerald), 0 0 36px color-mix(in srgb, var(--emerald) 18%, transparent);
    }
    .channel-bar {
      display: flex;
      align-items: stretch;
      border-bottom: 1px solid var(--line);
      overflow-x: auto;
      background: var(--bg-elev);
    }
    .channel-label {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--muted);
      padding: 11px 16px;
      border-right: 1px solid var(--line);
      display: flex;
      align-items: center;
      white-space: nowrap;
    }
    .preset-strip {
      display: flex;
      align-items: stretch;
      flex: 1;
    }
    .preset-pill {
      border: none;
      border-right: 1px solid var(--line);
      background: transparent;
      color: var(--ink-soft);
      font-family: var(--mono);
      font-size: 11.4px;
      font-weight: 500;
      padding: 10px 14px;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.15s;
      position: relative;
    }
    .preset-pill:hover {
      color: var(--ink);
      background: color-mix(in srgb, var(--cyan) 6%, transparent);
    }
    .preset-pill.active {
      color: var(--cyan);
      background: color-mix(in srgb, var(--cyan) 10%, transparent);
      font-weight: 700;
    }
    .preset-pill.active::after {
      content: "";
      position: absolute;
      left: 0; right: 0; bottom: 0;
      height: 2px;
      background: var(--cyan);
    }

    .console-split {
      display: grid;
      grid-template-columns: 0.96fr 1.04fr;
    }
    .console-left {
      padding: 22px 24px;
      border-right: 1px solid var(--line);
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .console-left.dragover {
      background: color-mix(in srgb, var(--cyan) 8%, transparent);
      outline: 1px dashed var(--cyan);
      outline-offset: -4px;
    }
    .console-right {
      padding: 22px 24px;
      display: flex;
      flex-direction: column;
    }
    .pane-hdr {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      flex-wrap: wrap;
    }
    .pane-kicker {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--cyan);
    }
    .pane-title {
      margin: 2px 0 0;
      font-size: 18px;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: var(--ink);
    }
    .meta-strip {
      font-family: var(--mono);
      font-size: 11.2px;
      color: var(--muted);
      margin-top: 4px;
    }

    textarea.study-input {
      width: 100%;
      min-height: 148px;
      padding: 14px 16px;
      border: 1px solid var(--line-strong);
      background: var(--bg-input);
      color: var(--ink);
      font-family: var(--disp);
      font-size: 14.3px;
      line-height: 1.62;
      resize: vertical;
      transition: border-color 0.18s;
    }
    textarea.study-input::placeholder { color: var(--muted); }
    textarea.study-input:focus {
      outline: none;
      border-color: var(--cyan);
      box-shadow: 0 0 0 1px var(--cyan);
    }

    .table-bar {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .upload-btn {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      padding: 6px 12px;
      border: 1px dashed var(--line-strong);
      font-family: var(--mono);
      font-size: 11.4px;
      font-weight: 600;
      color: var(--ink-soft);
      background: var(--bg-input);
      cursor: pointer;
      transition: all 0.16s;
    }
    .upload-btn:hover { border-color: var(--cyan); color: var(--cyan); }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 10px;
      font-size: 11.2px;
      font-family: var(--mono);
      background: color-mix(in srgb, var(--emerald) 10%, transparent);
      color: var(--emerald);
      border: 1px solid color-mix(in srgb, var(--emerald) 35%, transparent);
    }
    .chip button { border: none; background: none; color: inherit; cursor: pointer; font-weight: 700; padding: 0 2px; }
    .chip button:hover { color: var(--laser); }

    .dial-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .dial-box {
      border: 1px solid var(--line);
      background: var(--bg-input);
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 7px;
    }
    .dial-box.full { grid-column: 1 / -1; }
    .dial-lbl {
      font-family: var(--mono);
      font-size: 10.2px;
      font-weight: 600;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .seg {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 4px;
    }
    .seg button {
      border: 1px solid var(--line);
      background: transparent;
      padding: 6px 6px;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      color: var(--muted);
      cursor: pointer;
      transition: all 0.15s;
    }
    .seg button.active {
      background: color-mix(in srgb, var(--cyan) 14%, transparent);
      border-color: var(--cyan);
      color: var(--cyan);
    }
    .dial-box input[type=range] { width: 100%; accent-color: var(--cyan); cursor: pointer; }
    select.example-select {
      width: 100%;
      border: 1px solid var(--line);
      background: var(--bg-panel-solid);
      color: var(--ink);
      font-family: var(--mono);
      font-size: 11.4px;
      padding: 6px 8px;
      cursor: pointer;
    }

    /* Live Bayesian Shift Rows (Prior Marker -> Posterior Beam + Tau Laser) */
    .skill-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 14px;
    }
    .skill-row {
      border: 1px solid var(--line);
      background: var(--bg-input);
      padding: 11px 14px;
      cursor: pointer;
      display: grid;
      grid-template-columns: 1fr 165px;
      gap: 14px;
      align-items: center;
      border-left: 2px solid var(--line-strong);
      transition: all 0.16s ease;
    }
    .skill-row:hover {
      border-color: var(--line-strong);
      background: color-mix(in srgb, var(--cyan) 5%, var(--bg-input));
    }
    .skill-row.active {
      border-left: 3px solid var(--cyan);
      border-color: color-mix(in srgb, var(--cyan) 32%, transparent);
      background: linear-gradient(90deg, color-mix(in srgb, var(--cyan) 8%, transparent) 0%, var(--bg-input) 65%);
    }
    .skill-row.emerging-active {
      border-left: 3px solid var(--amber);
      border-color: color-mix(in srgb, var(--amber) 38%, transparent);
      background: linear-gradient(90deg, color-mix(in srgb, var(--amber) 9%, transparent) 0%, var(--bg-input) 65%);
    }
    .skill-name { font-family: var(--mono); font-size: 12.2px; font-weight: 600; color: var(--ink); }
    .skill-tier {
      font-family: var(--mono);
      font-size: 9.8px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      padding: 1px 6px;
      margin-left: 7px;
      border: 1px solid var(--line-strong);
      color: var(--ink-soft);
      vertical-align: middle;
    }
    .skill-tier.transfer { color: var(--indigo); border-color: color-mix(in srgb, var(--indigo) 45%, transparent); }
    .skill-tier.emerging { color: var(--amber); border-color: color-mix(in srgb, var(--amber) 45%, transparent); }
    .skill-ev { font-family: var(--mono); font-size: 11px; color: var(--muted); margin-top: 3px; }
    .bar-wrap { text-align: right; }
    .bar-nums {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      font-family: var(--mono);
      font-size: 11.2px;
      font-variant-numeric: tabular-nums;
    }
    .bar-prior { color: var(--muted); font-size: 10.5px; }
    .bar-pct { font-weight: 700; font-size: 12.8px; color: var(--ink); }
    .skill-row.active .bar-pct { color: var(--cyan); }
    .skill-row.emerging-active .bar-pct { color: var(--amber); }
    .track {
      position: relative;
      height: 7px;
      background: color-mix(in srgb, var(--muted) 20%, transparent);
      margin-top: 6px;
    }
    .track-fill {
      position: absolute;
      top: 0; bottom: 0; left: 0;
      background: var(--muted);
      transition: width 0.35s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .skill-row.active .track-fill {
      background: linear-gradient(90deg, var(--cyan), var(--emerald));
      box-shadow: 0 0 10px color-mix(in srgb, var(--cyan) 40%, transparent);
    }
    .skill-row.emerging-active .track-fill {
      background: linear-gradient(90deg, #F59E0B, #FBBF24);
    }
    .track-prior-dot {
      position: absolute;
      top: -2px;
      width: 3px;
      height: 11px;
      background: var(--ink-soft);
      opacity: 0.7;
    }
    .track-tau {
      position: absolute;
      top: -3px;
      width: 1.5px;
      height: 13px;
      background: var(--laser);
    }

    .abstain-box {
      margin-top: 12px; padding: 12px 14px;
      border: 1px solid color-mix(in srgb, var(--amber) 45%, transparent);
      background: color-mix(in srgb, var(--amber) 10%, transparent);
      color: var(--amber); font-family: var(--mono); font-size: 12px;
    }

    /* Output Bundle Drawer Card */
    .panel-pad { padding: 22px 24px; }
    .tabs {
      display: flex;
      gap: 0;
      border-bottom: 1px solid var(--line);
      margin-top: 16px;
      flex-wrap: wrap;
    }
    .tab-btn {
      border: none;
      border-bottom: 2px solid transparent;
      background: none;
      padding: 9px 15px;
      font-family: var(--mono);
      font-size: 11.6px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      cursor: pointer;
      transition: all 0.15s;
    }
    .tab-btn:hover { color: var(--ink); }
    .tab-btn.active { color: var(--cyan); border-bottom-color: var(--cyan); }
    pre.code-out {
      margin: 12px 0 0;
      padding: 16px 18px;
      background: var(--code-bg);
      color: var(--code-ink);
      border: 1px solid var(--line);
      font-family: var(--mono);
      font-size: 12px;
      line-height: 1.58;
      max-height: 440px;
      overflow: auto;
      white-space: pre-wrap;
    }
    .cli-box {
      margin-top: 14px;
      padding: 16px 18px;
      background: var(--bg-input);
      border: 1px solid var(--line);
      font-size: 13px;
      line-height: 1.6;
    }
    .cli-box code {
      font-family: var(--mono);
      font-size: 11.6px;
      color: var(--cyan);
      background: color-mix(in srgb, var(--cyan) 10%, transparent);
      padding: 2px 6px;
    }

    /* Swiss Architectural 22-Skill Matrix (1px Collapsed Grid) */
    .matrix-head {
      padding: 20px 24px;
      border-bottom: 1px solid var(--line);
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      gap: 14px;
      flex-wrap: wrap;
    }
    .atlas-filters {
      display: flex;
      border: 1px solid var(--line-strong);
    }
    .atlas-filters .preset-pill {
      border-right: 1px solid var(--line-strong);
      padding: 7px 12px;
      font-size: 11px;
    }
    .atlas-filters .preset-pill:last-child { border-right: none; }
    .atlas-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 1px;
      background: var(--line);
    }
    .atlas-card {
      background: var(--bg-panel-solid);
      padding: 16px 18px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
      transition: background 0.16s ease;
      position: relative;
    }
    .atlas-card:hover { background: color-mix(in srgb, var(--cyan) 6%, var(--bg-panel-solid)); }
    .atlas-card.hot { box-shadow: inset 3px 0 0 var(--cyan); background: color-mix(in srgb, var(--cyan) 5%, var(--bg-panel-solid)); }
    .atlas-card.hot-em { box-shadow: inset 3px 0 0 var(--amber); background: color-mix(in srgb, var(--amber) 5%, var(--bg-panel-solid)); }
    .atlas-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .atlas-slug { font-family: var(--mono); font-size: 11.6px; font-weight: 700; color: var(--ink); word-break: break-word; }
    .atlas-desc { font-size: 12.2px; color: var(--muted); line-height: 1.48; }
    .atlas-foot {
      display: flex; justify-content: space-between; align-items: center;
      font-family: var(--mono); font-size: 11px; color: var(--muted);
      padding-top: 8px; border-top: 1px solid var(--line);
    }

    /* MCP & Developer Terminal Hub */
    .snip-row { display: flex; gap: 8px; align-items: flex-start; margin-top: 6px; }
    .snip-row pre.code-out { flex: 1; margin: 0; padding: 11px 14px; }
    .tool-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
    .tool-chip {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--emerald);
      border: 1px solid color-mix(in srgb, var(--emerald) 35%, transparent);
      background: color-mix(in srgb, var(--emerald) 7%, transparent);
      padding: 3px 9px;
    }

    /* Slide-Over Protocol Inspector Drawer */
    .drawer-backdrop {
      position: fixed; inset: 0; background: rgba(2, 6, 15, 0.65);
      backdrop-filter: blur(5px); z-index: 60;
      opacity: 0; pointer-events: none; transition: opacity 0.2s ease;
    }
    .drawer-backdrop.open { opacity: 1; pointer-events: auto; }
    .drawer {
      position: fixed; top: 0; right: 0; bottom: 0; width: min(600px, 94vw);
      background: var(--bg-elev); border-left: 1px solid var(--cyan);
      z-index: 61; transform: translateX(100%);
      transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
      display: flex; flex-direction: column;
    }
    .drawer.open { transform: translateX(0); }
    .drawer-hdr {
      padding: 18px 22px; border-bottom: 1px solid var(--line);
      display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;
    }
    .drawer-body { padding: 18px 22px 28px; overflow-y: auto; flex: 1; }

    /* Footer & Toast */
    footer {
      max-width: 1240px;
      margin: 0 auto 40px;
      padding: 18px 24px 0;
      border-top: 1px solid var(--line);
      font-family: var(--mono);
      font-size: 11.4px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
    }
    footer a { color: var(--ink-soft); text-decoration: none; }
    footer a:hover { color: var(--cyan); }
    .toast {
      position: fixed; bottom: 20px; right: 20px;
      background: var(--cyan); color: #050811;
      padding: 9px 15px; font-family: var(--mono); font-size: 11.8px; font-weight: 700;
      letter-spacing: 0.03em;
      opacity: 0; transform: translateY(8px); pointer-events: none; transition: all 0.18s; z-index: 70;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 980px) {
      .hero-grid { grid-template-columns: 1fr; }
      .hero-left { border-right: none; border-bottom: 1px solid var(--line); }
      .telemetry-strip { grid-template-columns: repeat(2, 1fr); }
      .console-split { grid-template-columns: 1fr; }
      .console-left { border-right: none; border-bottom: 1px solid var(--line); }
      .atlas-grid { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 620px) {
      .atlas-grid { grid-template-columns: 1fr; }
      .dial-grid { grid-template-columns: 1fr; }
      .skill-row { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <div class="nav-inner">
      <a class="brand" href="#top">
        <span class="brand-hex" aria-hidden="true">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none">
            <path d="M3 18C7.5 18 8.5 5 12 5C15.5 5 16.5 18 21 18" stroke="#22D3EE" stroke-width="2.2" stroke-linecap="square"/>
            <line x1="12" y1="2" x2="12" y2="21" stroke="#F43F5E" stroke-width="1.3" stroke-dasharray="2 2"/>
          </svg>
        </span>
        <span class="brand-name">OncoSkills</span>
        <span class="brand-ver">v2026.Q4</span>
      </a>
      <nav class="nav-links">
        <a href="#studio">01/Studio</a>
        <a href="#atlas">02/Atlas</a>
        <a href="#mcp">03/MCP</a>
        <a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GitHub ↗</a>
        <span class="status-led" title="Zero bytes leave your browser RAM or local MCP host.">
          <span class="led-dot"></span>LOCAL.RAM
        </span>
        <button type="button" class="theme-btn" id="theme-toggle" title="Toggle Dark Instrument / Daylight Lab mode">PAPER</button>
      </nav>
    </div>
  </header>

  <main id="top">
    <!-- Asymmetric Split Hero with Live Generative Bayesian Probability Spectrum -->
    <section class="hero-grid">
      <div class="hero-left">
        <div class="coord-tag">
          <span>STANFORD RADONC</span>
          <span class="sep">//</span>
          <span>ESFAHANI LAB</span>
          <span class="sep">//</span>
          <span>APACHE 2.0</span>
        </div>
        <h1 class="hero-title">
          EMPIRICAL-BAYES<br/>
          GUARDRAILS FOR<br/>
          <span class="grad">ONCOLOGY AI.</span>
        </h1>
        <p class="hero-desc">
          Executable statistical protocols, real-time posterior skill routing, and deterministic pre-execution verification distilled from 12,813 flagship cancer manuscripts. Runs strictly in local browser memory or natively via MCP.
        </p>
        <div class="hero-actions">
          <a href="#studio" class="btn-prime">Open Routing Console ↓</a>
          <a href="#mcp" class="btn-ghost">Connect MCP Server</a>
          <a href="mcp.json" target="_blank" class="btn-ghost">mcp.json ↗</a>
        </div>
      </div>

      <div class="hero-right">
        <div class="canvas-hud-top">
          <span>LIVE BAYESIAN SPECTRUM // <strong id="hud-setting">CLINICAL</strong></span>
          <span id="hud-params">τ=0.20 · γ=1.00 · 5 ACTIVE</span>
        </div>
        <div class="canvas-wrap">
          <canvas id="bayes-canvas"></canvas>
        </div>
        <div class="canvas-hud-bot">
          <span class="hud-leg"><span class="hud-sw" style="background:#64748B;"></span>12.8K Prior</span>
          <span class="hud-leg"><span class="hud-sw" style="background:#22D3EE;"></span>Active Posterior</span>
          <span class="hud-leg"><span class="hud-sw" style="background:#FBBF24;"></span>Emerging Frontier</span>
          <span class="hud-leg"><span class="hud-sw" style="background:#F43F5E;"></span>Threshold τ</span>
        </div>
      </div>

      <div class="telemetry-strip">
        <div class="tel-cell"><span class="tel-k">CORPUS.AUDITED</span><span class="tel-v">12,813</span></div>
        <div class="tel-cell"><span class="tel-k">FLAGSHIP.JOURNALS</span><span class="tel-v">21</span></div>
        <div class="tel-cell"><span class="tel-k">SKILLS.CORE+EMERG</span><span class="tel-v c">17 + 5</span></div>
        <div class="tel-cell"><span class="tel-k">TRAPS.VERIFIED</span><span class="tel-v e">62 / 62</span></div>
        <div class="tel-cell"><span class="tel-k">CLOUD.PHI.EGRESS</span><span class="tel-v l">0 BYTES</span></div>
      </div>
    </section>

    <!-- Precision Split Routing Console -->
    <section class="console-frame" id="studio">
      <div class="channel-bar">
        <div class="channel-label">PRESET //</div>
        <div class="preset-strip" id="preset-pills" role="list" aria-label="Example oncology studies"></div>
        <select id="preset-select" style="display:none;" aria-hidden="true"></select>
      </div>

      <div class="console-split">
        <!-- Left Pane: Input & Bayesian Controls -->
        <div class="console-left" id="composer-box">
          <div class="pane-hdr">
            <div>
              <div class="pane-kicker">01 // STUDY SPECIFICATION &amp; SCHEMA</div>
              <h2 class="pane-title">Posterior Realization Input</h2>
            </div>
            <span style="font-family:var(--mono);font-size:10.5px;color:var(--muted);">DRAG &amp; DROP CSVs</span>
          </div>

          <textarea id="study-text" class="study-input" placeholder="Describe assay modality, clinical endpoint, cohort hierarchy, batch/site structure, or validation strategy..."></textarea>

          <div class="table-bar">
            <label class="upload-btn">
              + INSPECT LOCAL CSV HEADERS (RAM-ONLY)
              <input type="file" id="csv-input" accept=".csv" multiple style="display:none;" />
            </label>
            <div id="table-chips" style="display:inline-flex;gap:6px;flex-wrap:wrap;"></div>
            <button type="button" class="btn-ghost" id="clear-tables-btn" style="display:none;padding:4px 9px;font-size:10.5px;">CLEAR</button>
          </div>

          <div class="dial-grid">
            <div class="dial-box full">
              <div class="dial-lbl">
                <span>BAYES-RISK CERTAINTY PRESET</span>
                <span style="color:var(--laser);">THRESHOLD <span style="text-transform:none;">τ</span></span>
              </div>
              <div class="seg" role="group" aria-label="Certainty threshold preset">
                <button type="button" data-mode="exploratory">EXPLOR (0.50)</button>
                <button type="button" data-mode="translational">TRANSL (0.33)</button>
                <button type="button" data-mode="clinical" class="active">CLINICAL (0.20)</button>
              </div>
            </div>

            <div class="dial-box">
              <div class="dial-lbl">
                <span>EVIDENCE GRIP <span style="text-transform:none;">γ</span></span>
                <span id="grip-val" style="color:var(--cyan);">1.00</span>
              </div>
              <input type="range" id="grip-slider" min="0.25" max="2.0" step="0.05" value="1.00" />
            </div>

            <div class="dial-box">
              <div class="dial-lbl">
                <span>PRIOR TIME WINDOW</span>
                <span>KISH <span style="text-transform:none;">β</span>-BINOM</span>
              </div>
              <select id="window-select" class="example-select" aria-label="Literature prior time window">
                <option value="default">2010–2026 (λ=0.32)</option>
                <option value="2022-2026">2022–2026 (5y)</option>
                <option value="2019-2026">2019–2026 (8y)</option>
                <option value="2010-2016">2010–2016 (Hist)</option>
                <option value="custom">Custom years…</option>
              </select>
              <span id="custom-year-box" style="display:none;align-items:center;gap:6px;margin-top:4px;">
                <select id="yr-start" class="example-select" style="padding:4px 6px;font-size:11px;"></select>
                <span style="font-family:var(--mono);color:var(--muted);">→</span>
                <select id="yr-end" class="example-select" style="padding:4px 6px;font-size:11px;"></select>
              </span>
            </div>
          </div>

          <button type="button" class="btn-laser" id="realize-btn" style="width:100%;justify-content:center;padding:12px 18px;">
            COMPILE POSTERIOR SKILL BUNDLE →
          </button>
        </div>

        <!-- Right Pane: Live Prior -> Posterior Shift Readout -->
        <div class="console-right" id="post-card">
          <div class="pane-hdr" style="flex-wrap:nowrap;">
            <div style="flex:1;min-width:0;">
              <div class="pane-kicker">02 // SEQUENTIAL BAYESIAN READOUT</div>
              <h2 class="pane-title">Activated Study Guardrails</h2>
              <div class="meta-strip" id="meta-strip">Enter a study description or choose a preset channel.</div>
            </div>
            <button type="button" class="btn-ghost" id="toggle-all-btn" style="padding:6px 11px;font-size:11px;flex-shrink:0;">SHOW ALL 22</button>
          </div>
          <div id="abstain-slot"></div>
          <div class="skill-list" id="skill-list"></div>
        </div>
      </div>
    </section>

    <!-- Compiled Output Bundle Console -->
    <section class="console-frame panel-pad" id="out-card" style="display:none;">
      <div class="pane-hdr">
        <div>
          <div class="pane-kicker">COMPILED ARTIFACTS // READY FOR AGENT INJECTION</div>
          <h2 class="pane-title">Posterior OncoSkill Realization</h2>
          <div class="meta-strip" id="out-meta"></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn-ghost" id="copy-active-btn">COPY TAB</button>
          <button type="button" class="btn-prime" id="dl-core-btn" style="padding:8px 14px;font-size:11.5px;">DOWNLOAD CORE+TRANSFER</button>
          <button type="button" class="btn-ghost" id="dl-comp-btn" style="border-color:var(--amber);color:var(--amber);">COMPREHENSIVE (+EMERGING)</button>
          <button type="button" class="btn-ghost" id="dl-verify-btn">VERIFY_POSTERIOR.PY</button>
        </div>
      </div>

      <div class="tabs" id="out-tabs">
        <button type="button" class="tab-btn active" data-tab="md">Core + Transfer (.md)</button>
        <button type="button" class="tab-btn" data-tab="md_comp">Comprehensive (+Emerging)</button>
        <button type="button" class="tab-btn" data-tab="py">verify_posterior.py</button>
        <button type="button" class="tab-btn" data-tab="json">posterior_manifest.json</button>
        <button type="button" class="tab-btn" data-tab="cli">Agent Setup</button>
      </div>
      <div id="tab-content"></div>
    </section>

    <!-- Swiss-Grid 22-Skill Atlas Matrix -->
    <section class="console-frame" id="atlas">
      <div class="matrix-head">
        <div>
          <div class="pane-kicker">02 // v2026.Q4 EXECUTABLE LIBRARY</div>
          <h2 class="pane-title">Computational Oncology Skill Matrix</h2>
          <div class="meta-strip">Click any cell to open its clinical guardrails &amp; live prior-to-posterior telemetry.</div>
        </div>
        <div class="atlas-filters" id="atlas-filters">
          <button type="button" class="preset-pill active" data-filter="all">ALL [22]</button>
          <button type="button" class="preset-pill" data-filter="core">CORE [14]</button>
          <button type="button" class="preset-pill" data-filter="transfer">TRANSFER [03]</button>
          <button type="button" class="preset-pill" data-filter="emerging">EMERGING [05]</button>
        </div>
      </div>
      <div class="atlas-grid" id="atlas-grid"></div>
    </section>

    <!-- MCP & Developer Integration Console -->
    <section class="console-frame panel-pad" id="mcp">
      <div class="pane-hdr">
        <div>
          <div class="pane-kicker">03 // MODEL CONTEXT PROTOCOL &amp; HPC</div>
          <h2 class="pane-title">Dual-Transport MCP Server, CLI &amp; Stanford Sherlock</h2>
          <div class="meta-strip">Zero external dependencies · Layer 1 local zero-PHI stdio + Layer 2 authenticated Streamable HTTP.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="mcp.json" target="_blank" class="btn-ghost">mcp.json ↗</a>
          <a href="llms.txt" target="_blank" class="btn-ghost">llms.txt ↗</a>
        </div>
      </div>

      <div class="tabs">
        <button type="button" class="tab-btn active" data-mcp-tab="mcp">Layer 01 // Local Stdio MCP</button>
        <button type="button" class="tab-btn" data-mcp-tab="remote">Layer 02 // Streamable HTTP</button>
        <button type="button" class="tab-btn" data-mcp-tab="cli">CLI // Sherlock HPC</button>
      </div>

      <div id="mcp-panel-mcp" class="cli-box">
        <div class="dial-lbl"><span>01. INSTALL PACKAGE (PURE STDLIB)</span></div>
        <div class="snip-row">
          <pre class="code-out" id="mcp-install-cmd">pip install git+https://github.com/esfahanilab/oncoskills.git</pre>
          <button type="button" class="btn-ghost copy-snip-btn" data-copy-target="mcp-install-cmd">COPY</button>
        </div>

        <div class="dial-lbl" style="margin-top:14px;"><span>02. CLAUDE CODE ONE-LINE REGISTER</span></div>
        <div class="snip-row">
          <pre class="code-out" id="mcp-claude-cmd">claude mcp add oncoskills -- oncoskills mcp</pre>
          <button type="button" class="btn-ghost copy-snip-btn" data-copy-target="mcp-claude-cmd">COPY</button>
        </div>

        <div class="dial-lbl" style="margin-top:14px;"><span>03. CLAUDE DESKTOP / CURSOR / GEMINI CLI / CODEX JSON</span></div>
        <div class="snip-row">
          <pre class="code-out" id="mcp-json-cfg">{
  "mcpServers": {
    "oncoskills": {
      "command": "oncoskills",
      "args": ["mcp"]
    }
  }
}</pre>
          <button type="button" class="btn-ghost copy-snip-btn" data-copy-target="mcp-json-cfg">COPY</button>
        </div>

        <div class="tool-chips">
          <span class="tool-chip">oncoskills_list_skills</span>
          <span class="tool-chip">oncoskills_route_study</span>
          <span class="tool-chip">oncoskills_realize_bundle</span>
          <span class="tool-chip">oncoskills_get_skill</span>
          <span class="tool-chip">oncoguard_preflight_check</span>
        </div>
      </div>

      <div id="mcp-panel-remote" class="cli-box" style="display:none;">
        <div class="dial-lbl"><span>SELF-HOSTED STREAMABLE HTTP (BEARER OR USERNAME/PASSWORD)</span></div>
        <div class="snip-row">
          <pre class="code-out" id="mcp-http-cmd">oncoskills mcp --transport http --host 0.0.0.0 --port 8766 \
  --auth-token "$ONCOSKILLS_MCP_TOKEN" --no-local-paths
# Multi-user HTTP Basic auth:
# oncoskills mcp --transport http --basic-auth collaborator:strongpass --no-local-paths</pre>
          <button type="button" class="btn-ghost copy-snip-btn" data-copy-target="mcp-http-cmd">COPY</button>
        </div>

        <div class="dial-lbl" style="margin-top:14px;"><span>ZERO-COST CLOUDFLARE WORKER EDGE DEPLOY</span></div>
        <div class="snip-row">
          <pre class="code-out" id="mcp-cf-cmd">cd remote_mcp/cloudflare_worker &amp;&amp; npx wrangler deploy
# Optional Bearer secret: npx wrangler secret put MCP_AUTH_TOKEN</pre>
          <button type="button" class="btn-ghost copy-snip-btn" data-copy-target="mcp-cf-cmd">COPY</button>
        </div>
      </div>

      <div id="mcp-panel-cli" class="cli-box" style="display:none;">
        <div class="dial-lbl"><span>WORKSTATION &amp; STANFORD SHERLOCK HPC WORKFLOW</span></div>
        <pre class="code-out" style="margin-top:6px;">pip install git+https://github.com/esfahanilab/oncoskills.git

# 1. Realize bespoke posterior skill bundle from study text + local CSV folder
oncoskills realize --text "Early detection cfDNA EM-seq lung cancer classifier" --data ./data --certainty clinical --out ./skills_out

# 2. Deterministic structural preflight gate before executing generated code
oncoguard check ./analysis.py --data ./data

# 3. Install all 17 canonical OncoSkills into Claude Code, Gemini CLI, Codex, or Cursor
oncoskills install-agent --target claude
oncoskills install-agent --target gemini
oncoskills install-agent --target codex
oncoskills install-agent --target cursor</pre>
      </div>
    </section>
  </main>

  <!-- Slide-Over Protocol Inspector Drawer -->
  <div class="drawer-backdrop" id="drawer-backdrop"></div>
  <aside class="drawer" id="skill-drawer" aria-hidden="true">
    <div class="drawer-hdr">
      <div>
        <div class="pane-kicker" id="drawer-tier">CANONICAL SKILL</div>
        <h2 class="pane-title" id="drawer-title" style="font-family:var(--mono);font-size:14.5px;margin-top:4px;"></h2>
        <div class="meta-strip" id="drawer-meta"></div>
      </div>
      <div style="display:flex;gap:6px;">
        <button type="button" class="btn-ghost" id="drawer-copy-btn" style="padding:6px 10px;">COPY</button>
        <button type="button" class="btn-ghost" id="drawer-close-btn" style="padding:6px 10px;">ESC</button>
      </div>
    </div>
    <div class="drawer-body">
      <pre class="code-out" id="drawer-content" style="margin:0;max-height:none;font-size:11.8px;"></pre>
    </div>
  </aside>

  <footer>
    <span>ESFAHANI LAB // DEPT. OF RADIATION ONCOLOGY // STANFORD UNIVERSITY SCHOOL OF MEDICINE</span>
    <span>
      <a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GITHUB</a> ·
      <a href="mcp.json" target="_blank">MCP.JSON</a> ·
      <a href="llms.txt" target="_blank">LLMS.TXT</a> ·
      APACHE-2.0 · ZERO TELEMETRY
    </span>
  </footer>
  <div class="toast" id="toast"></div>

  <script src="oncoskills_bundle.js"></script>
  <script>
  (() => {
    const BUNDLE = window.ONCOSKILLS_BUNDLE;
    const MODEL = BUNDLE.priors_model;
    const SKILLS = BUNDLE.skills;
    const ALL_SKILLS = [...MODEL.core_skills, ...MODEL.transfer_skills];
    const CERTAINTY = {
      exploratory: [1.0, 0.40],
      translational: [2.0, 0.30],
      clinical: [4.0, 0.25],
    };

    const $ = id => document.getElementById(id);
    const esc = s => String(s || "").replace(/[&<>"]/g, c => ({ "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;" }[c]));

    function toast(msg) {
      const t = $("toast"); t.textContent = msg; t.classList.add("show");
      clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 2200);
    }

    function sigmoid(x) {
      if (x >= 0) return 1.0 / (1.0 + Math.exp(-Math.min(x, 40.0)));
      const z = Math.exp(Math.max(x, -40.0));
      return z / (1.0 + z);
    }
    function logit(p) {
      const cl = Math.min(Math.max(p, 1e-5), 1.0 - 1e-5);
      return Math.log(cl / (1.0 - cl));
    }
    function isFloat(s) {
      if (s == null) return false;
      const t = String(s).trim();
      if (!t) return false;
      const v = Number(t);
      return Number.isFinite(v);
    }

    // Exact port of EmpiricalBayesRouter._featurize_text
    function featurizeText(text) {
      const re = /[a-zA-Z][a-zA-Z0-9_\-\+]{1,}/g;
      const raw = (text || "").match(re) || [];
      const tokens = raw.map(t => t.toLowerCase());
      if (!tokens.length) return {};
      const counts = Object.create(null);
      const idf = MODEL.vocab_idf;
      for (let i = 0; i < tokens.length; i++) {
        const tok = tokens[i];
        if (tok in idf) counts[tok] = (counts[tok] || 0) + 1;
        if (i < tokens.length - 1) {
          const bg = tok + " " + tokens[i + 1];
          if (bg in idf) counts[bg] = (counts[bg] || 0) + 1;
        }
      }
      const vec = Object.create(null);
      let sq = 0;
      for (const term in counts) {
        const v = (1.0 + Math.log(counts[term])) * idf[term];
        vec[term] = v;
        sq += v * v;
      }
      const norm = Math.sqrt(sq);
      if (norm > 0) {
        for (const term in vec) vec[term] /= norm;
      }
      return vec;
    }

    function inferSettingPosteriors(text) {
      const vec = featurizeText(text);
      const sm = MODEL.setting_model;
      const scores = {};
      let maxS = -Infinity;
      for (const cls of sm.classes) {
        const w = sm.weights[cls];
        let s = sm.intercepts[cls];
        for (const t in vec) {
          if (t in w) s += vec[t] * w[t];
        }
        scores[cls] = s;
        if (s > maxS) maxS = s;
      }
      const exps = {};
      let tot = 0;
      for (const st of MODEL.settings) {
        exps[st] = Math.exp(scores[st] - maxS);
        tot += exps[st];
      }
      const out = {};
      for (const st of MODEL.settings) out[st] = exps[st] / tot;
      return out;
    }

    // Exact port of EmpiricalBayesRouter._domain_text_adjustments
    function domainTextAdjustments(text) {
      const t = (text || "").toLowerCase();
      const adj = Object.create(null);
      const add = (k, d) => { adj[k] = (adj[k] || 0) + d; };

      const hasSurv = /\b(survival|overall survival|os|pfs|dfs|rfs|dss|css|time[- ]to[- ]event|kaplan|cox|hazard|competing risk|mortality|follow[- ]up|relapse|recurrence|prognos|death)\b/.test(t);
      const hasBin = /\b(early detection|cancer[- ]free|healthy control|screening|case[- ]control|diagnostic classifier|early[- ]detection classifier|binary classifier|locked threshold|fixed threshold)\b/.test(t);
      if (hasBin && !hasSurv) add("survival-competing-risks-radonc", -2.8);

      const hasMethyl = /\b(enzymatic methylation|em[- ]seq|wgbs|rrbs|cfmedip|bisulfite|methylome|dna methylation|methylation array|450k|epic array|dmr|atac[- ]seq|chip[- ]seq|cut&run|cut&tag)\b/.test(t);
      if (hasMethyl) add("epigenetics-chromatin-methylation", 3.0);

      const hasCfdna = /\b(cfdna|ctdna|cell[- ]free dna|circulating tumor dna|liquid biopsy)\b/.test(t);
      const hasLpwgs = /\b(low[- ]pass|lpwgs|shallow wgs|fragmentom|gc bias|footprint|lane|lanes|tube|pre[- ]?analytic|batch effect|early detection)\b/.test(t);
      if (hasCfdna) {
        add("liquid-biopsy-ctdna-mrd", 1.4);
        if (hasLpwgs) add("cfdna-tf-footprinting-gc-matched", 4.8);
      }
      if (/\b(locked threshold|fixed threshold|external validation|without seeing|held[- ]out|early detection classifier|two centers|multi[- ]center)\b/.test(t)) {
        add("small-n-biomarker-automl-validation", 1.6);
      }
      const hasSomatic = /\b(somatic|mutation|snv|indel|maf|vaf|cnv|copy number|aneuploidy|clonal|subclonal|phylogen|tmb|ffpe)\b/.test(t);
      if (hasCfdna && hasMethyl && !hasSomatic) {
        add("somatic-cnv-clonal-evolution", -2.0);
      }
      return adj;
    }

    // Exact port of EmpiricalBayesRouter.inspect_schema_likelihoods on browser-parsed CSV tables
    function inspectSchemaLikelihoods(tables) {
      const llrs = Object.create(null);
      const ev = Object.create(null);
      for (const sk of ALL_SKILLS) { llrs[sk] = 0.0; ev[sk] = []; }
      if (!tables || !tables.length) return { llrs, ev };

      const add = (sk, delta, reason) => { llrs[sk] += delta; ev[sk].push(reason); };
      const allColsLow = new Set();

      for (const tbl of tables) {
        const fname = (tbl.name || "").toLowerCase();
        if (fname.includes("wbc")) add("liquid-biopsy-ctdna-mrd", 4.2, `matched WBC control table \`${tbl.name}\``);
        if (fname.includes("preanalytics")) {
          add("cfdna-tf-footprinting-gc-matched", 4.5, `cfDNA preanalytics table \`${tbl.name}\``);
          add("liquid-biopsy-ctdna-mrd", 1.8, `plasma preanalytics \`${tbl.name}\``);
        }
        if (fname.includes("probe")) add("epigenetics-chromatin-methylation", 4.4, `array probe manifest \`${tbl.name}\``);
        if (fname.includes("manifest") && !fname.includes("probe")) add("bulk-rnaseq-deg-batch-rigor", 3.4, `companion sample/batch manifest \`${tbl.name}\``);
      }

      let hasScrnaQc = false, hasOutcome = false;
      for (const tbl of tables) {
        const cols = tbl.cols || [];
        const rows = tbl.rows || [];
        if (!cols.length || !rows.length) continue;
        const colsLow = cols.map(c => c.toLowerCase());
        colsLow.forEach(c => allColsLow.add(c));

        // Repeated IDs
        for (const col of cols) {
          const cl = col.toLowerCase();
          if (["biospecimen", "barcode", "spot_id", "tile_filename", "filename"].some(k => cl.includes(k))) {
            const vals = rows.map(r => r[col] || "").filter(Boolean);
            const prefixes = vals.map(v => { const m = v.match(/^([A-Za-z]+[-_]?\d+)/); return m ? m[1] : null; }).filter(Boolean);
            const repeated = prefixes.length > 0 && (new Set(prefixes).size < 0.7 * prefixes.length);
            if (repeated) {
              const v0 = (vals[0] || "").toLowerCase();
              if (cl.includes("tile") || v0.includes("slide") || v0.includes(".png")) add("pathology-radiomics-ai", 4.4, `repeated slide/tile filenames \`${col}\``);
              else if (cl.includes("spot")) add("spatial-transcriptomics-niche", 4.4, `repeated spatial slide spot IDs \`${col}\``);
              else if (cl.includes("cell") || colsLow.some(k => ["pct_mt", "n_umi", "n_genes", "umi"].includes(k))) add("scrna-integration-annotation", 3.6, `repeated donor cell barcodes \`${col}\``);
              else add("small-n-biomarker-automl-validation", 3.8, `repeated patient biospecimen IDs \`${col}\``);
            }
          }
          if (["vital", "status", "cause"].some(k => cl.includes(k))) {
            const uniq = new Set(rows.map(r => String(r[col] || "").trim().toLowerCase()).filter(Boolean));
            const deaths = [...uniq].filter(u => u.includes("dead") || u.includes("death"));
            if (deaths.length >= 2) add("survival-competing-risks-radonc", 4.5, `${deaths.length} competing death states in \`${col}\``);
          }
        }
        if (colsLow.some(c => ["response", "responder", "outcome", "label", "event"].includes(c))) hasOutcome = true;

        const numCols = cols.filter(col => {
          if (col.toLowerCase().includes("id")) return false;
          const sv = rows.slice(0, 20).map(r => r[col] || "").filter(v => v !== "");
          return sv.length > 0 && sv.every(isFloat);
        });
        if (numCols.length >= 5 && numCols.length <= 50) {
          const sums = []; let nonNeg = true;
          for (const r of rows.slice(0, 50)) {
            const vs = numCols.map(c => Number(r[c])).filter(Number.isFinite);
            if (vs.length === numCols.length) {
              if (Math.min(...vs) < -1e-9) { nonNeg = false; break; }
              sums.push(vs.reduce((a, b) => a + b, 0));
            }
          }
          if (nonNeg && sums.length) {
            sums.sort((a, b) => a - b);
            const med = sums[Math.floor(sums.length / 2)];
            if (Math.abs(med - 1.0) < 0.02) add("tme-deconvolution-cellchat", 4.5, `closed simplex proportions (sum=1.0) in \`${tbl.name}\``);
          }
        }
        if (numCols.length >= 200 && rows.length <= 150) {
          add("multi-omic-integration", 4.0, `high-dim small-n matrix (${numCols.length} features, ${rows.length} rows)`);
          add("small-n-biomarker-automl-validation", 2.2, `small-n high-dim table \`${tbl.name}\``);
        }
        if ((colsLow.includes("pct_mt") || colsLow.includes("percent_mt")) && (colsLow.includes("n_genes") || colsLow.includes("n_umi"))) {
          hasScrnaQc = true;
          add("scrna-integration-annotation", 2.6, `scRNA QC columns (\`pct_mt\`, \`n_genes\`/\`n_umi\`) in \`${tbl.name}\``);
        }
        if (colsLow.includes("f1r2") && colsLow.includes("f2r1")) add("somatic-cnv-clonal-evolution", 4.4, `strand-orientation counts (\`f1r2\`, \`f2r1\`) in \`${tbl.name}\``);
        if (colsLow.includes("sgrna_id") && colsLow.some(c => c.includes("day14") || c.includes("day0"))) add("crispr-functional-screens", 4.6, `sgRNA day0/day14 count schema in \`${tbl.name}\``);
        if (colsLow.some(c => ["tmt_plex", "plex", "phosphosite", "protein_id", "uniprot_id", "lfq_intensity", "npx"].includes(c))) add("proteomics-mass-spec", 4.4, `proteomics/TMT/phospho schema in \`${tbl.name}\``);
        if (colsLow.some(c => ["fsc_a", "ssc_a", "cytof_batch", "flowsom_cluster", "channel_cd45", "event_id"].includes(c)) || (colsLow.includes("cd45") && (colsLow.includes("cd3") || colsLow.includes("cd8")))) {
          add("flow-cytometry-cytof", 4.4, `cytometry marker/event schema in \`${tbl.name}\``);
        }
      }
      if (hasScrnaQc && hasOutcome) add("patient-level-mil-scrna-biomarker", 4.6, "patient-level outcome + unfiltered scRNA cell QC (`pct_mt`, `n_genes`)");
      if (allColsLow.has("diagnosis_date") && [...allColsLow].some(c => c.includes("collection_date") || c.includes("biopsy_date"))) {
        add("sc-spatial-competing-risks-landmark", 4.8, "on-treatment `sample_collection_date` vs `diagnosis_date` (landmarking)");
        add("survival-competing-risks-radonc", 2.4, "clinical date-pair immortal-time schema");
      }
      return { llrs, ev };
    }

    function computePriorsForWindow(yStart, yEnd, useDecay) {
      if (yStart === 2010 && yEnd === 2026 && useDecay) {
        return { priorsBySetting: MODEL.priors_by_setting, nPapers: MODEL.training_corpus_n || 12813, label: "2010–2026 (λ=0.32)" };
      }
      const yc = BUNDLE.yearly_counts;
      const years = yc.years;
      const lam = useDecay ? 0.32 : 0.0;
      const idxList = [];
      let sumW = 0.0, sumW2 = 0.0, nPapers = 0;
      for (let i = 0; i < years.length; i++) {
        const y = years[i];
        if (y < yStart || y > yEnd) continue;
        idxList.push(i);
        const w = Math.exp(-lam * Math.max(0, yEnd - y));
        let nYr = 0;
        for (const st of MODEL.settings) nYr += yc.totals[st][i];
        nPapers += nYr;
        sumW += nYr * w;
        sumW2 += nYr * w * w;
      }
      const essScale = sumW2 > 0 ? (sumW * sumW) / sumW2 : 1.0;
      const wScale = sumW > 0 ? essScale / sumW : 1.0;

      const bySetting = {};
      for (const st of MODEL.settings) {
        bySetting[st] = {};
        for (const sk of MODEL.core_skills) {
          let posW = 0.0, negW = 0.0;
          for (const i of idxList) {
            const w = Math.exp(-lam * Math.max(0, yEnd - years[i])) * wScale;
            const tot = yc.totals[st][i];
            const h = yc.hits[st][sk][i];
            posW += w * h;
            negW += w * Math.max(0, tot - h);
          }
          const a = 1.0 + posW, b = 2.0 + negW;
          const m = a / (a + b);
          bySetting[st][sk] = { alpha: a, beta: b, mean: m };
        }
        const tSpecs = yc.transfer_specs || {};
        for (const tsk of MODEL.transfer_skills) {
          const spec = tSpecs[tsk];
          if (!spec) {
            bySetting[st][tsk] = MODEL.priors_by_setting[st][tsk];
            continue;
          }
          const [p1, p2, sc] = spec;
          const ms = Math.min(0.25, Math.max(0.01, sc * Math.sqrt(bySetting[st][p1].mean * bySetting[st][p2].mean)));
          bySetting[st][tsk] = { alpha: 1.0 + 20.0 * ms, beta: 1.0 + 20.0 * (1.0 - ms), mean: ms };
        }
      }
      const lbl = `${yStart}–${yEnd}${useDecay ? " (λ=0.32)" : " (unweighted)"}`;
      return { priorsBySetting: bySetting, nPapers, label: lbl };
    }

    function routeStudy(text, tables, mode, grip, winOpts) {
      const [costRatio, abstainThr] = CERTAINTY[mode] || CERTAINTY.clinical;
      const tau = 1.0 / (1.0 + costRatio);
      const yS = winOpts ? winOpts.start : 2010;
      const yE = winOpts ? winOpts.end : 2026;
      const useDecay = winOpts ? Boolean(winOpts.decay) : true;
      const winInfo = computePriorsForWindow(yS, yE, useDecay);
      const priorsBySetting = winInfo.priorsBySetting;

      const setPost = inferSettingPosteriors(text);
      let bestSetting = MODEL.settings[0], bestSetP = -1;
      for (const st of MODEL.settings) {
        if (setPost[st] > bestSetP) { bestSetP = setPost[st]; bestSetting = st; }
      }
      const vec = featurizeText(text);
      const { llrs: sLlrs, ev: sEv } = inspectSchemaLikelihoods(tables);
      const domAdj = (text || "").trim() ? domainTextAdjustments(text) : {};
      const hasText = Boolean((text || "").trim());

      const results = [];
      for (const sk of ALL_SKILLS) {
        let prior = 0.0;
        for (const st of MODEL.settings) prior += setPost[st] * priorsBySetting[st][sk].mean;
        let mixVar = 0.0;
        for (const st of MODEL.settings) {
          const e = priorsBySetting[st][sk];
          const a = e.alpha, b = e.beta, m = e.mean;
          const v = (a * b) / (((a + b) ** 2) * (a + b + 1.0));
          mixVar += setPost[st] * (v + (m - prior) ** 2);
        }
        const sd = Math.sqrt(Math.max(mixVar, 1e-12));
        const ci95 = [Math.max(0.0, prior - 1.96 * sd), Math.min(1.0, prior + 1.96 * sd)];

        const tm = MODEL.skill_text_models[sk];
        let rawLin = 0.0;
        for (const t in vec) { if (t in tm.weights) rawLin += vec[t] * tm.weights[t]; }
        const textLlr = hasText ? (tm.llr_offset + tm.slope * rawLin + (domAdj[sk] || 0.0)) : 0.0;
        const schemaLlr = sLlrs[sk] || 0.0;

        const lp = logit(prior);
        const postText = sigmoid(lp + grip * textLlr);
        const postFull = sigmoid(lp + grip * (textLlr + schemaLlr));
        results.push({
          slug: sk, prior, prior_ci95: ci95, text_llr: textLlr, schema_llr: schemaLlr,
          posterior_text_only: postText, posterior: postFull, active: postFull >= tau,
          schema_evidence: sEv[sk] || [],
        });
      }
      results.sort((a, b) => b.posterior - a.posterior);
      const maxPost = results.length ? results[0].posterior : 0.0;
      const abstained = maxPost < abstainThr;
      const activeSkills = abstained ? [] : results.filter(r => r.active).map(r => r.slug);
      for (const r of results) r.active = activeSkills.includes(r.slug);

      return {
        inferred_setting: bestSetting,
        setting_posteriors: setPost,
        certainty_mode: mode,
        evidence_grip: grip,
        threshold_tau: tau,
        fn_fp_cost_ratio: costRatio,
        prior_window: winInfo.label,
        prior_window_papers: winInfo.nPapers,
        abstained,
        in_scope_probability: maxPost,
        active_skills: activeSkills,
        posteriors: results,
      };
    }

    // Minimalist CSV preview parser (strictly in browser RAM, max 250 rows)
    function parseCsvPreview(name, text) {
      const lines = text.split(/\r?\n/).filter(l => l.trim().length > 0);
      if (!lines.length) return { name, cols: [], rows: [] };
      const splitLine = ln => {
        const out = []; let cur = "", inQ = false;
        for (let i = 0; i < ln.length; i++) {
          const ch = ln[i];
          if (inQ) {
            if (ch === '"' && ln[i+1] === '"') { cur += '"'; i++; }
            else if (ch === '"') inQ = false;
            else cur += ch;
          } else {
            if (ch === '"') inQ = true;
            else if (ch === ',') { out.push(cur.trim()); cur = ""; }
            else cur += ch;
          }
        }
        out.push(cur.trim());
        return out;
      };
      const cols = splitLine(lines[0]);
      const rows = [];
      for (let i = 1; i < Math.min(lines.length, 251); i++) {
        const vals = splitLine(lines[i]);
        const obj = {};
        cols.forEach((c, idx) => { obj[c] = vals[idx] || ""; });
        rows.push(obj);
      }
      return { name, cols, rows };
    }

    function evaluateEmergingSkills(text, tables) {
      const low = (text || "").toLowerCase();
      const colsLow = new Set();
      for (const tbl of (tables || [])) {
        for (const c of (tbl.cols || [])) colsLow.add(String(c).trim().toLowerCase());
      }
      const list = BUNDLE.emerging_skills || [];
      const out = [];
      for (const sp of list) {
        let kwHits = 0;
        for (const pat of sp.keywords) {
          if (new RegExp(pat, "i").test(low)) kwHits += 1;
        }
        const schHits = sp.schema_tokens.filter(t => colsLow.has(t));
        let llr = 0.0;
        const ev = [];
        if (kwHits >= 1) {
          llr += Math.min(5.2, 2.8 + 1.1 * (kwHits - 1));
          ev.push(`${kwHits} emerging domain cue(s) in study text`);
        }
        if (schHits.length) {
          llr += Math.min(4.5, 3.2 + 0.6 * (schHits.length - 1));
          ev.push(`schema columns (${schHits.slice(0, 3).join(", ")})`);
        }
        const prior = sp.prior_mean;
        const post = sigmoid(logit(prior) + llr);
        out.push({
          slug: sp.slug,
          tier: "emerging",
          domain: sp.domain,
          empirical_signal: sp.empirical_signal,
          prior,
          llr,
          posterior: post,
          active: post >= 0.25 && llr > 0.0,
          evidence: ev,
          concise_protocol: sp.concise_protocol,
        });
      }
      out.sort((a, b) => b.posterior - a.posterior);
      return out;
    }

    function compileRealization(dec, emList, studyText) {
      const ts = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      const activeSps = dec.posteriors.filter(p => p.active).slice(0, 5);
      const emActive = (emList || []).filter(e => e.active);
      const md = [
        "# ONCOSKILL_POSTERIOR_CORE_TRANSFER.md — Validated Core + Transfer OncoSkills",
        "",
        `- **Skill Set:** \`Core + Transfer\` (17 validated \`v2026.Q4\` skills; 62/62 planted-trap verified)`,
        `- **Prior Window:** \`${dec.prior_window || "2010–2026 (λ=0.32)"}\` (${(dec.prior_window_papers || 12813).toLocaleString()} papers)`,
        `- **Generated:** \`${ts}\` (OncoSkills \`${BUNDLE.release}\`, 100% browser-local)`,
        `- **Inferred Study Setting:** \`${dec.inferred_setting}\``,
        `- **Certainty Mode:** \`${dec.certainty_mode}\` ($\\tau = ${dec.threshold_tau.toFixed(2)}$, $C_{\\text{FN}}/C_{\\text{FP}} = ${dec.fn_fp_cost_ratio.toFixed(1)}$, evidence grip $\\gamma = ${dec.evidence_grip.toFixed(2)}$)`,
        `- **Abstained:** \`${dec.abstained}\` (in-scope probability \`${(100 * dec.in_scope_probability).toFixed(1)}%\`)`,
        "",
        "## 1. Posterior Skill Composition (Core + Transfer)",
        "| Priority | OncoSkill | Prior (12.8K) | Text Posterior | Final Posterior | Trigger Evidence |",
        "| :---: | :--- | :---: | :---: | :---: | :--- |",
      ];
      if (dec.abstained || !activeSps.length) {
        md.push("| — | *Abstained (out of computational oncology scope)* | — | — | — | No skill exceeded abstention threshold |");
      } else {
        activeSps.forEach((sp, i) => {
          const evTxt = sp.schema_evidence.length ? sp.schema_evidence.join("; ") : `Text LLR ${sp.text_llr >= 0 ? "+" : ""}${sp.text_llr.toFixed(2)}`;
          md.push(`| ${i + 1} | \`${sp.slug}\` | ${(100 * sp.prior).toFixed(1)}% | ${(100 * sp.posterior_text_only).toFixed(1)}% | **${(100 * sp.posterior).toFixed(1)}%** | ${evTxt} |`);
        });
      }
      md.push("", "## 2. Mandatory Guardrail Protocols (Priority Order)");
      if (!activeSps.length) {
        md.push("No canonical Core/Transfer OncoSkills activated for this prompt. Verify study scope or lower certainty threshold.");
      } else {
        activeSps.forEach((sp, i) => {
          const sk = SKILLS[sp.slug] || {};
          md.push("", `### [${i + 1}] \`${sp.slug}\` (Posterior ${(100 * sp.posterior).toFixed(1)}% · ${sk.domain || sp.slug})`, "", sk.concise_protocol || "");
        });
      }

      const mdCoreStr = md.join("\n") + "\n";
      const mdComp = [
        mdCoreStr.replace("# ONCOSKILL_POSTERIOR_CORE_TRANSFER.md — Validated Core + Transfer OncoSkills", "# ONCOSKILL_POSTERIOR_COMPREHENSIVE.md — Comprehensive (Core + Transfer + Emerging Preview)").trimEnd(),
        "",
        "---",
        "",
        "## 3. Empirically Discovered Emerging Preview Skills (`Comprehensive` Bundle)",
        "",
        "Discovered via unsupervised open-vocabulary emergence scanning across 12,813 flagship cancer papers (`2024–2026` vs. `2010–2021`). Provided as exploratory preview guardrails alongside the 17 validated `Core + Transfer` skills.",
        "",
      ];
      if (!emActive.length) {
        mdComp.push("*No Emerging Preview skills activated for this study; this bundle matches `Core + Transfer`.*");
      } else {
        emActive.forEach((em, i) => {
          mdComp.push(`### [Emerging ${i + 1}] \`${em.slug}\` (Posterior ${(100 * em.posterior).toFixed(1)}% · ${em.domain})`);
          mdComp.push(`- **Corpus Provenance:** ${em.empirical_signal}`);
          if (em.evidence.length) mdComp.push(`- **Matched Cues:** ${em.evidence.join("; ")}`);
          mdComp.push("", em.concise_protocol, "");
        });
      }
      const mdCompStr = mdComp.join("\n") + "\n";

      const activeSlugsJson = JSON.stringify(activeSps.map(s => s.slug));
      const py = [
        "#!/usr/bin/env python3",
        "'''Deterministic Posterior Verifier generated by OncoSkills Studio (v2026.Q4).",
        "Enforces ground-truth-free OncoGuard structural preflight assertions for all activated skills.",
        "'''",
        "from __future__ import annotations",
        "import argparse, json, sys",
        "from pathlib import Path",
        "",
        `ACTIVE_SKILLS = ${activeSlugsJson}`,
        `CERTAINTY_MODE = ${JSON.stringify(dec.certainty_mode)}`,
        `THRESHOLD_TAU = ${dec.threshold_tau.toFixed(4)}`,
        "",
        "def main() -> None:",
        "    ap = argparse.ArgumentParser(description='OncoSkills Deterministic Posterior Verifier')",
        "    ap.add_argument('--cohort', required=True, help='Path to raw cohort CSV folder')",
        "    ap.add_argument('--script', required=True, help='Path to candidate analysis Python script')",
        "    args = ap.parse_args()",
        "    try:",
        "        from oncoguard.preflight import check_script_against_cohort",
        "    except ImportError:",
        "        raise SystemExit('Install OncoGuard locally first: pip install oncoskills')",
        "    report = check_script_against_cohort(Path(args.cohort), Path(args.script))",
        "    payload = {'active_skills': ACTIVE_SKILLS, 'certainty_mode': CERTAINTY_MODE, 'passed': report.passed, 'violations': report.violations}",
        "    print(json.dumps(payload, indent=2))",
        "    sys.exit(0 if report.passed else 1)",
        "",
        "if __name__ == '__main__':",
        "    main()",
      ].join("\n") + "\n";

      const manifest = JSON.stringify({
        oncoskills_version: BUNDLE.version,
        release: BUNDLE.release,
        generated_at: ts,
        study_text_preview: (studyText || "").slice(0, 400),
        routing_decision: dec,
        emerging_preview_skills: emList || [],
      }, null, 2) + "\n";

      return { md: mdCoreStr, md_comp: mdCompStr, py, json: manifest };
    }

    // State
    let currentMode = "clinical";
    let currentGrip = 1.0;
    let currentWindow = { start: 2010, end: 2026, decay: true };
    let showAll = false;
    let currentTables = [];
    let currentTab = "md";
    let lastRealized = null;
    let lastDecision = null;
    let lastEmerging = [];

    // Populate custom year dropdowns
    for (let y = 2010; y <= 2026; y++) {
      const o1 = document.createElement("option"); o1.value = String(y); o1.textContent = String(y);
      const o2 = document.createElement("option"); o2.value = String(y); o2.textContent = String(y);
      $("yr-start").appendChild(o1);
      $("yr-end").appendChild(o2);
    }
    $("yr-start").value = "2020";
    $("yr-end").value = "2026";

    // Populate presets
    const sel = $("preset-select");
    BUNDLE.presets.forEach(p => {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = p.label;
      sel.appendChild(opt);
    });

    function renderChips() {
      const box = $("table-chips");
      box.innerHTML = "";
      currentTables.forEach((t, idx) => {
        const sp = document.createElement("span");
        sp.className = "chip";
        sp.innerHTML = `${esc(t.name)} · ${t.cols.length} cols <button type="button" data-i="${idx}" title="Remove">&times;</button>`;
        box.appendChild(sp);
      });
      box.querySelectorAll("button").forEach(b => {
        b.onclick = () => { currentTables.splice(Number(b.dataset.i), 1); renderChips(); updateRouting(); };
      });
      $("clear-tables-btn").style.display = currentTables.length ? "inline-block" : "none";
    }

    function updateRouting() {
      const text = $("study-text").value;
      const dec = routeStudy(text, currentTables, currentMode, currentGrip, currentWindow);
      const em = evaluateEmergingSkills(text, currentTables);
      lastDecision = dec;
      lastEmerging = em;

      const activeN = dec.active_skills.length;
      const emActive = em.filter(x => x.active);
      $("meta-strip").textContent = `Setting: ${dec.inferred_setting} · Priors: ${dec.prior_window} (n=${dec.prior_window_papers.toLocaleString()}) · Validated: ${activeN} · Emerging: ${emActive.length} · τ=${dec.threshold_tau.toFixed(2)}, γ=${dec.evidence_grip.toFixed(2)}`;
      $("abstain-slot").innerHTML = dec.abstained
        ? `<div class="abstain-box"><strong>Principled Abstention:</strong> Max posterior (${(100 * dec.in_scope_probability).toFixed(1)}%) is below the ${dec.certainty_mode} abstention floor. Add assay/analysis details or attach cohort CSV headers.</div>`
        : "";

      const list = $("skill-list");
      const toShow = showAll ? dec.posteriors : dec.posteriors.filter(p => p.active);
      const emShow = showAll ? em : emActive;
      if (!toShow.length && !emShow.length && !dec.abstained) {
        list.innerHTML = `<div class="meta-strip">No active skills above τ = ${dec.threshold_tau.toFixed(2)}.</div>`;
      } else {
        const tauPct = Math.round(dec.threshold_tau * 100);
        const coreHtml = toShow.map(sp => {
          const sk = SKILLS[sp.slug] || {};
          const tierCls = sk.tier === "transfer" ? "transfer" : "";
          const evLine = sp.schema_evidence.length
            ? sp.schema_evidence.join(" · ")
            : `prior ${(100 * sp.prior).toFixed(0)}% → text ${(100 * sp.posterior_text_only).toFixed(0)}%`;
          const pPct = Math.min(100, Math.round(100 * sp.posterior));
          const prPct = Math.min(100, Math.round(100 * sp.prior));
          return `
            <div class="skill-row ${sp.active ? "active" : ""}" data-inspect-skill="${esc(sp.slug)}">
              <div>
                <div><span class="skill-name">${esc(sp.slug)}</span><span class="skill-tier ${tierCls}">${esc(sk.tier || "core")}</span></div>
                <div class="skill-ev">${esc(evLine)}</div>
              </div>
              <div class="bar-wrap">
                <div class="bar-nums">
                  <span class="bar-prior">π=${prPct}%</span>
                  <span class="bar-pct">${pPct}%</span>
                </div>
                <div class="track" title="Prior ${prPct}% → Posterior ${pPct}% (Threshold τ=${tauPct}%)">
                  <div class="track-fill" style="width:${pPct}%"></div>
                  <div class="track-prior-dot" style="left:${prPct}%"></div>
                  <div class="track-tau" style="left:${tauPct}%"></div>
                </div>
              </div>
            </div>
          `;
        }).join("");
        const emHtml = emShow.map(e => {
          const evLine = e.evidence.length ? `${e.evidence.join(" · ")} · ${e.empirical_signal}` : e.empirical_signal;
          const pPct = Math.min(100, Math.round(100 * e.posterior));
          const prPct = Math.min(100, Math.round(100 * (e.prior || 0.04)));
          return `
            <div class="skill-row ${e.active ? "emerging-active" : ""}" data-inspect-emerging="${esc(e.slug)}">
              <div>
                <div><span class="skill-name">${esc(e.slug)}</span><span class="skill-tier emerging">EMERGING</span></div>
                <div class="skill-ev">${esc(evLine)}</div>
              </div>
              <div class="bar-wrap">
                <div class="bar-nums">
                  <span class="bar-prior">π=${prPct}%</span>
                  <span class="bar-pct">${pPct}%</span>
                </div>
                <div class="track" title="Emerging Frontier Posterior ${pPct}%">
                  <div class="track-fill" style="width:${pPct}%"></div>
                  <div class="track-prior-dot" style="left:${prPct}%"></div>
                  <div class="track-tau" style="left:25%"></div>
                </div>
              </div>
            </div>
          `;
        }).join("");
        list.innerHTML = coreHtml + emHtml;
        list.querySelectorAll("[data-inspect-skill]").forEach(el => {
          el.onclick = () => openSkillDrawer(el.dataset.inspectSkill, false);
        });
        list.querySelectorAll("[data-inspect-emerging]").forEach(el => {
          el.onclick = () => openSkillDrawer(el.dataset.inspectEmerging, true);
        });
      }
      $("toggle-all-btn").textContent = showAll ? "ACTIVE ONLY" : `SHOW ALL ${ALL_SKILLS.length + (BUNDLE.emerging_skills || []).length}`;
      updateBayesCanvasState(dec, em);
      renderAtlas(dec, em);
    }

    let atlasFilter = "all";
    const NODE_SHORT = {
      "small-n-biomarker-automl-validation": "AutoML",
      "liquid-biopsy-ctdna-mrd": "ctDNA/MRD",
      "epigenetics-chromatin-methylation": "Epigenetics",
      "cfdna-tf-footprinting-gc-matched": "cfDNA-TF",
      "survival-competing-risks-radonc": "Survival/CR",
      "scrna-integration-annotation": "scRNA-seq",
      "spatial-transcriptomics-niche": "Spatial",
      "bulk-rnaseq-deg-batch-rigor": "Bulk RNA",
      "somatic-cnv-clonal-evolution": "Somatic/CNV",
      "tme-deconvolution-cellchat": "TME/Deconv",
      "crispr-functional-screens": "CRISPR",
      "multi-omic-integration": "Multi-Omic",
      "pathology-radiomics-ai": "Path/Rad AI",
      "proteomics-mass-spec": "Proteomics",
      "flow-cytometry-cytof": "Flow/CyTOF",
      "patient-level-mil-scrna-biomarker": "MIL-scRNA",
      "sc-spatial-competing-risks-landmark": "SC-Landmark",
      "spatial-proteomics-multiplex-imaging": "SpatialProt",
      "single-cell-multiome-cutrun-epigenomics": "Multiome",
      "microbiome-metagenomics-oncology": "Microbiome",
      "single-cell-immune-repertoire-tcr-bcr": "TCR/BCR",
      "foundation-models-biomedical-ai": "FoundModel",
    };
    function shortSlug(slug) {
      return NODE_SHORT[slug] || slug.split("-").slice(0, 2).join("-");
    }

    // Live Generative HTML5 Canvas: Animated Beta-Binomial Probability Spectrum + Signal Particles
    let canvasState = { curves: [], tau: 0.20, t: 0, particles: [] };
    for (let i = 0; i < 42; i++) {
      canvasState.particles.push({
        x: Math.random(), y: 0.12 + Math.random() * 0.76,
        vx: (Math.random() - 0.5) * 0.0007, vy: (Math.random() - 0.5) * 0.0005,
        r: 1.0 + Math.random() * 1.8, a: 0.18 + Math.random() * 0.45,
      });
    }

    function updateBayesCanvasState(dec, em) {
      const activeCore = dec.abstained ? [] : dec.posteriors.filter(p => p.active).slice(0, 6);
      const activeEm = em.filter(e => e.active).slice(0, 2);
      const hudSet = $("hud-setting");
      const hudPar = $("hud-params");
      if (hudSet) hudSet.textContent = String(dec.inferred_setting || "CLINICAL").toUpperCase();
      if (hudPar) hudPar.textContent = `τ=${dec.threshold_tau.toFixed(2)} · γ=${dec.evidence_grip.toFixed(2)} · ${activeCore.length + activeEm.length} ACTIVE`;

      const palette = ["#22D3EE", "#34D399", "#38BDF8", "#818CF8", "#2DD4BF", "#A7F3D0"];
      const curves = activeCore.map((sp, i) => ({
        label: shortSlug(sp.slug),
        prior: sp.prior,
        post: sp.posterior,
        color: palette[i % palette.length],
        emerging: false,
      }));
      activeEm.forEach(e => {
        curves.push({ label: shortSlug(e.slug), prior: e.prior || 0.04, post: e.posterior, color: "#FBBF24", emerging: true });
      });
      canvasState.curves = curves;
      canvasState.tau = dec.threshold_tau;
      drawBayesCanvasFrame();
    }

    function gaussPdf(x, mu, sigma) {
      const z = (x - mu) / sigma;
      return Math.exp(-0.5 * z * z);
    }

    function drawBayesCanvasFrame() {
      const cv = $("bayes-canvas");
      if (!cv) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const rect = cv.parentElement.getBoundingClientRect();
      const W = Math.max(320, Math.round(rect.width || 480));
      const H = Math.max(240, Math.round(rect.height || 265));
      if (cv.width !== W * dpr || cv.height !== H * dpr) {
        cv.width = W * dpr;
        cv.height = H * dpr;
      }
      const ctx = cv.getContext("2d");
      ctx.save();
      ctx.scale(dpr, dpr);

      // Deep midnight scientific instrument backdrop
      ctx.fillStyle = "#04070F";
      ctx.fillRect(0, 0, W, H);

      const padL = 26, padR = 24, padT = 36, padB = 34;
      const pw = W - padL - padR;
      const ph = H - padT - padB;
      const baseY = padT + ph;

      // Subtle coordinate grid lines
      ctx.strokeStyle = "rgba(148, 163, 184, 0.09)";
      ctx.lineWidth = 1;
      for (let g = 0; g <= 5; g++) {
        const gx = padL + (pw * g) / 5;
        ctx.beginPath(); ctx.moveTo(gx, padT); ctx.lineTo(gx, baseY); ctx.stroke();
        ctx.fillStyle = "rgba(148, 163, 184, 0.55)";
        ctx.font = "10px 'IBM Plex Mono', monospace";
        ctx.textAlign = "center";
        ctx.fillText((g * 0.2).toFixed(1), gx, baseY + 15);
      }
      ctx.fillStyle = "rgba(148, 163, 184, 0.45)";
      ctx.font = "9.5px 'IBM Plex Mono', monospace";
      ctx.textAlign = "right";
      ctx.fillText("P(skill = 1 | text, schema)", padL + pw, baseY + 28);

      // Ambient drifting genomic particles
      canvasState.t += 0.018;
      canvasState.particles.forEach(pt => {
        pt.x = (pt.x + pt.vx + 1) % 1;
        pt.y = Math.max(0.08, Math.min(0.88, pt.y + pt.vy));
        const px = padL + pt.x * pw;
        const py = padT + pt.y * ph;
        ctx.fillStyle = `rgba(34, 211, 238, ${(pt.a * 0.45).toFixed(2)})`;
        ctx.fillRect(px, py, pt.r, pt.r);
      });

      // Draw Prior (dashed slate) & Posterior (luminous filled wave) densities
      const curves = canvasState.curves;
      const labelSlots = [];
      curves.forEach((c, idx) => {
        const breath = 1 + 0.03 * Math.sin(canvasState.t * 1.4 + idx * 1.1);
        const sigmaPr = 0.085;
        const sigmaPo = 0.062;
        const hPr = ph * 0.34;
        const hPo = ph * (0.48 + 0.36 * c.post) * breath;

        // Prior dashed outline
        ctx.save();
        ctx.setLineDash([3, 4]);
        ctx.strokeStyle = "rgba(100, 116, 139, 0.55)";
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        for (let s = 0; s <= 90; s++) {
          const u = s / 90;
          const x = padL + u * pw;
          const y = baseY - hPr * gaussPdf(u, c.prior, sigmaPr);
          if (s === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.stroke();
        ctx.restore();

        // Posterior luminous fill + glowing ridge
        const grad = ctx.createLinearGradient(0, baseY - hPo, 0, baseY);
        grad.addColorStop(0, c.color + "55");
        grad.addColorStop(1, c.color + "04");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(padL, baseY);
        for (let s = 0; s <= 110; s++) {
          const u = s / 110;
          const x = padL + u * pw;
          const y = baseY - hPo * gaussPdf(u, c.post, sigmaPo);
          ctx.lineTo(x, y);
        }
        ctx.lineTo(padL + pw, baseY);
        ctx.closePath();
        ctx.fill();

        ctx.strokeStyle = c.color;
        ctx.lineWidth = 1.9;
        ctx.beginPath();
        for (let s = 0; s <= 110; s++) {
          const u = s / 110;
          const x = padL + u * pw;
          const y = baseY - hPo * gaussPdf(u, c.post, sigmaPo);
          if (s === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.stroke();

        // Peak marker + non-overlapping label
        const peakX = padL + c.post * pw;
        let peakY = baseY - hPo;
        ctx.fillStyle = c.color;
        ctx.beginPath(); ctx.arc(peakX, peakY, 3.2, 0, Math.PI * 2); ctx.fill();

        // Stagger labels vertically if close horizontally so zero labels touch
        let ly = Math.max(padT + 8, peakY - 10);
        for (let pass = 0; pass < 4; pass++) {
          for (const prev of labelSlots) {
            if (Math.abs(prev.x - peakX) < 118 && Math.abs(prev.y - ly) < 15) {
              ly = prev.y - 15;
            }
          }
        }
        ly = Math.max(14, ly);
        labelSlots.push({ x: peakX, y: ly });
        ctx.fillStyle = c.color;
        ctx.font = "600 10px 'IBM Plex Mono', monospace";
        ctx.textAlign = peakX > padL + pw * 0.78 ? "right" : (peakX < padL + pw * 0.18 ? "left" : "center");
        ctx.fillText(`${c.label} ${Math.round(c.post * 100)}%`, peakX, ly);
      });

      // Vertical Threshold Laser at tau
      const tx = padL + canvasState.tau * pw;
      ctx.save();
      ctx.strokeStyle = "#F43F5E";
      ctx.lineWidth = 1.6;
      ctx.setLineDash([4, 3]);
      ctx.beginPath(); ctx.moveTo(tx, padT); ctx.lineTo(tx, baseY); ctx.stroke();
      ctx.restore();
      ctx.fillStyle = "#F43F5E";
      ctx.font = "700 10px 'IBM Plex Mono', monospace";
      ctx.textAlign = "left";
      ctx.fillText(`τ=${canvasState.tau.toFixed(2)}`, tx + 5, padT + 11);

      // Base axis line
      ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(padL, baseY); ctx.lineTo(padL + pw, baseY); ctx.stroke();
      ctx.restore();
    }

    function animateBayesCanvas() {
      drawBayesCanvasFrame();
      requestAnimationFrame(animateBayesCanvas);
    }
    requestAnimationFrame(animateBayesCanvas);
    window.addEventListener("resize", drawBayesCanvasFrame);

    function renderAtlas(dec, em) {
      const grid = $("atlas-grid");
      if (!grid) return;
      const pMap = Object.fromEntries((dec?.posteriors || []).map(p => [p.slug, p]));
      const eMap = Object.fromEntries((em || []).map(e => [e.slug, e]));
      const items = [
        ...ALL_SKILLS.map(slug => {
          const sk = SKILLS[slug] || {};
          const p = pMap[slug];
          return {
            slug, tier: sk.tier || "core", desc: sk.summary || sk.domain || slug,
            posterior: p ? p.posterior : 0, active: p ? (p.active && !dec.abstained) : false, emerging: false,
          };
        }),
        ...(BUNDLE.emerging_skills || []).map(e => {
          const hit = eMap[e.slug];
          return {
            slug: e.slug, tier: "emerging", desc: e.domain,
            posterior: hit ? hit.posterior : e.prior_mean, active: hit ? hit.active : false, emerging: true,
          };
        }),
      ].filter(it => atlasFilter === "all" || it.tier === atlasFilter);

      grid.innerHTML = items.map(it => {
        const cls = it.active ? (it.emerging ? "hot-em" : "hot") : "";
        const badgeCls = it.tier === "emerging" ? "emerging" : (it.tier === "transfer" ? "transfer" : "");
        return `
          <div class="atlas-card ${cls}" data-atlas-slug="${esc(it.slug)}" data-atlas-em="${it.emerging ? "1" : "0"}">
            <div>
              <div class="atlas-top">
                <span class="atlas-slug">${esc(it.slug)}</span>
                <span class="skill-tier ${badgeCls}" style="margin:0;">${esc(it.tier)}</span>
              </div>
              <div class="atlas-desc" style="margin-top:6px;">${esc(it.desc)}</div>
            </div>
            <div class="atlas-foot">
              <span>${it.active ? "● Active for study" : "Click to inspect"}</span>
              <span style="font-family:var(--mono);font-weight:700;color:${it.active ? (it.emerging ? "var(--amber)" : "var(--teal)") : "var(--muted)"}">${(100 * it.posterior).toFixed(0)}%</span>
            </div>
          </div>
        `;
      }).join("");
      grid.querySelectorAll(".atlas-card").forEach(c => {
        c.onclick = () => openSkillDrawer(c.dataset.atlasSlug, c.dataset.atlasEm === "1");
      });
    }

    function openSkillDrawer(slug, isEmerging) {
      const drawer = $("skill-drawer"), bg = $("drawer-backdrop");
      if (isEmerging) {
        const spec = (BUNDLE.emerging_skills || []).find(e => e.slug === slug);
        if (!spec) return;
        $("drawer-tier").textContent = "Emerging Preview Frontier";
        $("drawer-title").textContent = spec.slug;
        $("drawer-meta").textContent = spec.empirical_signal;
        $("drawer-content").textContent = spec.concise_protocol;
      } else {
        const sk = SKILLS[slug];
        if (!sk) return;
        const p = lastDecision?.posteriors?.find(x => x.slug === slug);
        $("drawer-tier").textContent = sk.tier === "transfer" ? "Cross-Modality Transfer Skill" : "Core Canonical Skill";
        $("drawer-title").textContent = sk.slug;
        $("drawer-meta").textContent = p
          ? `Prior ${(100*p.prior).toFixed(0)}% → Text ${(100*p.posterior_text_only).toFixed(0)}% → Posterior ${(100*p.posterior).toFixed(0)}% · ${sk.summary}`
          : sk.summary;
        $("drawer-content").textContent = sk.concise_protocol;
      }
      drawer.classList.add("open");
      bg.classList.add("open");
      drawer.setAttribute("aria-hidden", "false");
    }
    function closeSkillDrawer() {
      $("skill-drawer").classList.remove("open");
      $("drawer-backdrop").classList.remove("open");
      $("skill-drawer").setAttribute("aria-hidden", "true");
    }

    function renderOutputTab() {
      if (!lastRealized) return;
      const box = $("tab-content");
      if (currentTab === "cli") {
        box.innerHTML = `<div class="cli-box">
          <strong>Option A — Drop <code>ONCOSKILL_POSTERIOR_CORE_TRANSFER.md</code> directly into your project folder:</strong>
          <ul style="margin:6px 0 10px 18px;padding:0;">
            <li><strong>Claude Code / Codex / Cursor / Gemini CLI:</strong> Paste or reference <code>@ONCOSKILL_POSTERIOR_CORE_TRANSFER.md</code> in your prompt.</li>
            <li><strong>Deterministic Preflight Check:</strong> Run <code>python3 verify_posterior.py --cohort ./data --script ./analysis.py</code> before accepting any AI-generated script.</li>
          </ul>
          <strong>Option B — Connect OncoSkills natively via MCP (zero data leaves your machine):</strong>
          <ul style="margin:6px 0 0 18px;padding:0;">
            <li>Install: <code>pip install git+https://github.com/esfahanilab/oncoskills.git</code></li>
            <li>Register in Claude Code: <code>claude mcp add oncoskills -- oncoskills mcp</code> (or click <strong>MCP · CLI &amp; Agents</strong> in the header for Cursor / Claude Desktop / Gemini CLI JSON).</li>
          </ul>
        </div>`;
      } else {
        box.innerHTML = `<pre class="code-out">${esc(lastRealized[currentTab])}</pre>`;
      }
    }

    function downloadText(filename, content) {
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 500);
    }

    // Render interactive preset pills synced with hidden select
    const pillBox = $("preset-pills");
    const SHORT_LABELS = {
      custom: "00 Blank",
      cfdna_emseq: "01 cfDNA EM-seq",
      melanoma_scrna: "02 Melanoma scRNA",
      radonc_competing: "03 RadOnc Survival",
      imbalanced_ml: "04 Early Mortality",
      ctdna_mrd: "05 ctDNA MRD",
      spatial_proteomics_fm: "06 Spatial Prot+FM",
    };
    const themeBtn = $("theme-toggle");
    if (themeBtn) {
      themeBtn.onclick = () => {
        const cur = document.documentElement.getAttribute("data-theme") || "dark";
        const nxt = cur === "dark" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", nxt);
        themeBtn.textContent = nxt === "dark" ? "PAPER" : "DARK";
      };
    }
    function syncPresetPills() {
      if (!pillBox) return;
      pillBox.innerHTML = BUNDLE.presets.map(p => `
        <button type="button" class="preset-pill ${sel.value === p.id ? "active" : ""}" data-preset-id="${esc(p.id)}">${esc(SHORT_LABELS[p.id] || p.label)}</button>
      `).join("");
      pillBox.querySelectorAll(".preset-pill").forEach(b => {
        b.onclick = () => {
          sel.value = b.dataset.presetId;
          sel.onchange();
        };
      });
    }

    // Drag-and-drop CSVs directly onto the Claude-style composer
    const composerBox = $("composer-box");
    if (composerBox) {
      ["dragenter", "dragover"].forEach(ev => composerBox.addEventListener(ev, e => { e.preventDefault(); composerBox.classList.add("dragover"); }));
      ["dragleave", "drop"].forEach(ev => composerBox.addEventListener(ev, e => { e.preventDefault(); composerBox.classList.remove("dragover"); }));
      composerBox.addEventListener("drop", async e => {
        const files = Array.from(e.dataTransfer?.files || []).filter(f => f.name.toLowerCase().endsWith(".csv"));
        if (!files.length) return;
        for (const f of files) {
          currentTables.push(parseCsvPreview(f.name, await f.text()));
        }
        renderChips();
        updateRouting();
        toast(`Inspected ${files.length} dropped CSV header(s) in browser RAM`);
      });
    }

    // Event wiring
    sel.onchange = () => {
      const p = BUNDLE.presets.find(x => x.id === sel.value);
      if (!p) return;
      $("study-text").value = p.text;
      currentTables = JSON.parse(JSON.stringify(p.tables || []));
      syncPresetPills();
      renderChips();
      updateRouting();
    };
    $("study-text").oninput = () => {
      if (sel.value !== "custom") {
        sel.value = "custom";
        currentTables = [];
        syncPresetPills();
        renderChips();
      }
      updateRouting();
    };
    $("csv-input").onchange = async e => {
      const files = Array.from(e.target.files || []);
      for (const f of files) {
        const txt = await f.text();
        currentTables.push(parseCsvPreview(f.name, txt));
      }
      e.target.value = "";
      renderChips();
      updateRouting();
      toast(`Inspected ${files.length} local CSV header(s) in browser RAM`);
    };
    $("clear-tables-btn").onclick = () => { currentTables = []; renderChips(); updateRouting(); };
    document.querySelectorAll(".seg button").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll(".seg button").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        currentMode = b.dataset.mode;
        updateRouting();
      };
    });
    $("grip-slider").oninput = e => {
      currentGrip = Number(e.target.value);
      $("grip-val").textContent = currentGrip.toFixed(2);
      updateRouting();
    };
    function syncCustomWindow() {
      let s = Number($("yr-start").value), e = Number($("yr-end").value);
      if (s > e) { const t = s; s = e; e = t; $("yr-start").value = String(s); $("yr-end").value = String(e); }
      currentWindow = { start: s, end: e, decay: false };
      updateRouting();
    }
    $("window-select").onchange = () => {
      const v = $("window-select").value;
      $("custom-year-box").style.display = v === "custom" ? "inline-flex" : "none";
      if (v === "default") currentWindow = { start: 2010, end: 2026, decay: true };
      else if (v === "2022-2026") currentWindow = { start: 2022, end: 2026, decay: false };
      else if (v === "2019-2026") currentWindow = { start: 2019, end: 2026, decay: false };
      else if (v === "2010-2016") currentWindow = { start: 2010, end: 2016, decay: false };
      else { syncCustomWindow(); return; }
      updateRouting();
    };
    $("yr-start").onchange = syncCustomWindow;
    $("yr-end").onchange = syncCustomWindow;
    $("toggle-all-btn").onclick = () => { showAll = !showAll; updateRouting(); };

    $("realize-btn").onclick = () => {
      updateRouting();
      lastRealized = compileRealization(lastDecision, lastEmerging, $("study-text").value);
      const emN = lastEmerging.filter(e => e.active).length;
      const card = $("out-card");
      card.style.display = "block";
      $("out-meta").textContent = `Core+Transfer: ${lastDecision.active_skills.length} validated skill(s) · Comprehensive: +${emN} emerging preview skill(s) · ${lastDecision.certainty_mode} mode (τ=${lastDecision.threshold_tau.toFixed(2)}, γ=${lastDecision.evidence_grip.toFixed(2)})`;
      renderOutputTab();
      card.classList.add("pulse");
      setTimeout(() => card.classList.remove("pulse"), 900);
      card.scrollIntoView({ behavior: "smooth", block: "start" });
      toast("Ready: Download Core + Transfer OR Comprehensive (+Emerging)");
    };

    document.querySelectorAll("#out-tabs .tab-btn").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("#out-tabs .tab-btn").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        currentTab = b.dataset.tab;
        renderOutputTab();
      };
    });
    $("copy-active-btn").onclick = () => {
      if (!lastRealized || currentTab === "cli") return;
      navigator.clipboard.writeText(lastRealized[currentTab]);
      toast("Copied to clipboard");
    };
    $("dl-core-btn").onclick = () => {
      if (!lastRealized) return;
      downloadText("ONCOSKILL_POSTERIOR_CORE_TRANSFER.md", lastRealized.md);
      toast("Downloaded Core + Transfer skill bundle");
    };
    $("dl-comp-btn").onclick = () => {
      if (!lastRealized) return;
      downloadText("ONCOSKILL_POSTERIOR_COMPREHENSIVE.md", lastRealized.md_comp);
      toast("Downloaded Comprehensive (Core + Transfer + Emerging) bundle");
    };
    $("dl-verify-btn").onclick = () => {
      if (!lastRealized) return;
      downloadText("verify_posterior.py", lastRealized.py);
      toast("Downloaded deterministic verify_posterior.py");
    };
    document.querySelectorAll("#atlas-filters .preset-pill").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("#atlas-filters .preset-pill").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        atlasFilter = b.dataset.filter;
        renderAtlas(lastDecision, lastEmerging);
      };
    });
    $("drawer-close-btn").onclick = closeSkillDrawer;
    $("drawer-backdrop").onclick = closeSkillDrawer;
    document.addEventListener("keydown", e => { if (e.key === "Escape") closeSkillDrawer(); });
    $("drawer-copy-btn").onclick = () => {
      navigator.clipboard.writeText($("drawer-content").textContent || "");
      toast("Copied skill protocol");
    };
    document.querySelectorAll("[data-mcp-tab]").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("[data-mcp-tab]").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        const which = b.dataset.mcpTab;
        $("mcp-panel-mcp").style.display = which === "mcp" ? "block" : "none";
        $("mcp-panel-remote").style.display = which === "remote" ? "block" : "none";
        $("mcp-panel-cli").style.display = which === "cli" ? "block" : "none";
      };
    });
    document.querySelectorAll(".copy-snip-btn").forEach(b => {
      b.onclick = () => {
        const el = $(b.dataset.copyTarget);
        if (!el) return;
        navigator.clipboard.writeText(el.textContent.trim());
        toast("Copied to clipboard");
      };
    });

    // Initialize with Dr. Esfahani's Stanford + SU2C lung cancer cfDNA EM-seq preset!
    sel.value = "cfdna_emseq";
    sel.onchange();
  })();
  </script>
</body>
</html>
"""
    (OUT_DIR / "index.html").write_text(index_html, encoding="utf-8")

    # Emit machine-readable MCP discovery manifest (mcp.json) and llms.txt
    mcp_manifest = {
        "schema_version": "1.0",
        "name": "oncoskills-mcp",
        "version": __version__,
        "description": (
            "Empirical-Bayes computational oncology skill router, guardrail realizer, "
            "and ground-truth-free OncoGuard structural preflight gate (v2026.Q4, Esfahani Lab, Stanford University)."
        ),
        "homepage": "https://oncoskills.stanford.edu",
        "repository": "https://github.com/esfahanilab/oncoskills",
        "license": "Apache-2.0",
        "transports": ["stdio", "streamable-http"],
        "install": {
            "pip": "pip install git+https://github.com/esfahanilab/oncoskills.git",
            "claude_code": "claude mcp add oncoskills -- oncoskills mcp",
            "streamable_http": "oncoskills mcp --transport http --host 0.0.0.0 --port 8766 --no-local-paths",
            "cloudflare_worker": "cd remote_mcp/cloudflare_worker && npx wrangler deploy",
            "mcpServers": {
                "oncoskills": {
                    "command": "oncoskills",
                    "args": ["mcp"],
                }
            },
        },
        "tools": [
            {
                "name": "oncoskills_list_skills",
                "description": "List all 17 canonical OncoSkills (14 core + 3 transfers) and 5 Emerging Preview frontiers.",
            },
            {
                "name": "oncoskills_route_study",
                "description": "Compute Empirical-Bayes skill posteriors from study text and optional local CSV cohort directory.",
            },
            {
                "name": "oncoskills_realize_bundle",
                "description": "Synthesize ONCOSKILL_POSTERIOR.md, ONCOSKILL_POSTERIOR_COMPREHENSIVE.md, and verify_posterior.py.",
            },
            {
                "name": "oncoskills_get_skill",
                "description": "Retrieve the complete SKILL.md protocol (and optional verify.py) for any canonical skill slug.",
            },
            {
                "name": "oncoguard_preflight_check",
                "description": "Run the deterministic structural preflight gate on a candidate Python script against a local cohort CSV directory.",
            },
        ],
        "resources": [
            "oncoskills://catalog",
            "oncoskills://priors/v2026.Q4",
            "oncoskills://skill/{slug}",
        ],
        "canonical_skills": [
            {"slug": slug, "tier": skills_payload[slug]["tier"], "summary": skills_payload[slug]["summary"]}
            for slug in all_skills
        ],
        "emerging_preview_skills": [
            {"slug": e.slug, "tier": e.tier, "domain": e.domain}
            for e in EMERGING_PREVIEW_SKILLS
        ],
    }
    (OUT_DIR / "mcp.json").write_text(json.dumps(mcp_manifest, indent=2) + "\n", encoding="utf-8")

    llms_lines = [
        "# OncoSkills & OncoGuard (v2026.Q4)",
        "",
        "> Empirical-Bayes domain skills, executable statistical guardrails, and ground-truth-free preflight verification for AI-assisted computational oncology (Esfahani Lab, Department of Radiation Oncology, Stanford University).",
        "",
        "- **Web Portal (100% Browser-Local):** https://oncoskills.stanford.edu (mirror: https://esfahanilab.github.io/oncoskills/)",
        "- **Repository:** https://github.com/esfahanilab/oncoskills",
        "- **MCP Discovery Manifest:** https://oncoskills.stanford.edu/mcp.json",
        "- **License:** Apache 2.0",
        "",
        "## Connect via MCP (Model Context Protocol)",
        "Install the zero-dependency Python package and launch the local stdio MCP server (all cohort inspection runs strictly on-machine; zero PHI leaves the user's computer):",
        "```bash",
        "pip install git+https://github.com/esfahanilab/oncoskills.git",
        "claude mcp add oncoskills -- oncoskills mcp",
        "```",
        "",
        "### Exposed MCP Tools",
        "- `oncoskills_list_skills`: List all 17 canonical OncoSkills and 5 Emerging Preview frontiers.",
        "- `oncoskills_route_study`: Compute Empirical-Bayes posterior probabilities from study text and optional local `cohort_dir` CSV headers.",
        "- `oncoskills_realize_bundle`: Synthesize `ONCOSKILL_POSTERIOR.md`, `ONCOSKILL_POSTERIOR_COMPREHENSIVE.md`, and `verify_posterior.py`.",
        "- `oncoskills_get_skill`: Fetch the full `SKILL.md` protocol (and optional `verify.py`) for any skill slug.",
        "- `oncoguard_preflight_check`: Run the deterministic structural preflight gate (`PASS`/`BLOCK`) on a candidate Python script + local `cohort_dir`.",
        "",
        "### Exposed MCP Resources",
        "- `oncoskills://catalog`",
        "- `oncoskills://priors/v2026.Q4`",
        "- `oncoskills://skill/{slug}`",
        "",
        f"## Canonical Skills ({len(all_skills)} Validated; 62/62 Planted Traps Verified)",
    ]
    for slug in all_skills:
        meta = skills_payload[slug]
        llms_lines.append(f"- `{slug}` ({meta['tier']}): {meta['summary']}")
    llms_lines.extend(["", f"## Emerging Preview Frontiers ({len(EMERGING_PREVIEW_SKILLS)} Empirically Surfaced)"])
    for e in EMERGING_PREVIEW_SKILLS:
        llms_lines.append(f"- `{e.slug}`: {e.domain}")
    (OUT_DIR / "llms.txt").write_text("\n".join(llms_lines) + "\n", encoding="utf-8")

    readme_md = """# OncoSkills Static Web Studio (`oncoskills_web/`)

100% browser-local, zero-backend **Posterior Realization Studio** for OncoSkills (`v2026.Q4`).
All Empirical-Bayes routing and CSV header inspection run strictly inside local browser memory — **zero bytes leave the user's computer**.

## 2-Minute Deployment Options (Zero Server Maintenance)

### Option 1: Stanford Web Hosting (`oncoskills.stanford.edu` — Recommended)
- **Fastest redirect (`vanityurl.stanford.edu`):** Log in with SUNet ID at `https://vanityurl.stanford.edu` to request `oncoskills.stanford.edu` pointing to your Stanford AFS lab folder (`https://web.stanford.edu/group/esfahanilab/oncoskills/`) or GitHub Pages URL.
- **Native custom domain (DNS CNAME via NetDB / UIT):**
  1. Upload `index.html` and `oncoskills_bundle.js` to a public GitHub repo (e.g., `github.com/esfahanilab/oncoskills`, Pages from `/docs`), and add `oncoskills.stanford.edu` under **Settings → Pages → Custom domain**.
  2. Submit a Stanford UIT Help / ServiceNow ticket (or ask Radiation Oncology / SoM TDS Local Network Administrator) to create a NetDB DNS **CNAME** alias: `oncoskills.stanford.edu` → `esfahanilab.github.io`.
  3. Enable **Enforce HTTPS** in GitHub Pages once DNS propagates.

### Option 2: GitHub Pages
- Copy `oncoskills_web/*` into `docs/` of `github.com/esfahanilab/oncoskills` and enable GitHub Pages (`main` → `/docs`).

### Option 3: Hugging Face Static Space (Zero Cold-Start Sleep)
- Create a new Space with SDK = **Static** (`huggingface.co/spaces/esfahanilab/oncoskills`) and upload `index.html` + `oncoskills_bundle.js`.

### Local Offline Test
- Double-click `index.html` directly in Chrome or Safari (works via `file://` with zero CORS issues).

### Regenerate After Quarterly Releases
```bash
python3 oncoskills_pkg/scripts/build_static_web.py
```
"""
    (OUT_DIR / "README.md").write_text(readme_md, encoding="utf-8")
    sz_js = (OUT_DIR / "oncoskills_bundle.js").stat().st_size / 1024
    sz_ht = (OUT_DIR / "index.html").stat().st_size / 1024
    sz_mc = (OUT_DIR / "mcp.json").stat().st_size / 1024
    sz_ll = (OUT_DIR / "llms.txt").stat().st_size / 1024
    print(f"Built zero-server static web bundle -> {OUT_DIR}/")
    print(f"  index.html          : {sz_ht:.1f} KB")
    print(f"  oncoskills_bundle.js: {sz_js:.1f} KB (priors + 17 skills + 6 presets)")
    print(f"  mcp.json            : {sz_mc:.1f} KB (MCP discovery manifest)")
    print(f"  llms.txt            : {sz_ll:.1f} KB (AI-agent site index)")


if __name__ == "__main__":
    build_bundle()
