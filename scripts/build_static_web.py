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

    # Write clean, airy, minimalist Stanford-styled index.html (100% client-side)
    index_html = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OncoSkills · Posterior Realization Studio (Stanford)</title>
  <style>
    :root {
      --accent: #8C1515;
      --navy: #1B365D;
      --teal: #0F766E;
      --coral: #C2410C;
      --ink: #111827;
      --muted: #6B7280;
      --border: #E5E7EB;
      --bg: #FAFAFA;
      --card: #FFFFFF;
      --sans: -apple-system, BlinkMacSystemFont, "Inter", "Helvetica Neue", Arial, sans-serif;
      --mono: "SFMono-Regular", Menlo, Consolas, monospace;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--ink);
      font-size: 14px;
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }
    header {
      background: var(--card);
      border-bottom: 1px solid var(--border);
      padding: 13px 28px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .logo { display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }
    .logo h1 { margin: 0; font-size: 17px; font-weight: 800; letter-spacing: -0.02em; color: #000000; }
    .logo .ver {
      font-family: var(--mono); font-size: 11px; font-weight: 700; color: var(--accent);
      background: #FEF2F2; border: 1px solid #FECACA; padding: 1px 7px; border-radius: 999px;
    }
    .logo span.sub { font-size: 12.5px; color: var(--muted); }
    .hdr-right { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
    .local-tag {
      font-size: 12px; color: var(--teal); font-weight: 600;
      display: inline-flex; align-items: center; gap: 6px;
      background: #F0FDFA; border: 1px solid #99F6E4; padding: 4px 10px; border-radius: 999px;
    }
    .local-tag::before { content: ""; width: 7px; height: 7px; border-radius: 50%; background: var(--teal); }
    .nav-link { font-size: 12.5px; font-weight: 600; color: var(--navy); text-decoration: none; cursor: pointer; }
    .nav-link:hover { text-decoration: underline; }

    main {
      max-width: 940px;
      margin: 26px auto 64px;
      padding: 0 20px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }
    .hero-note {
      font-size: 13px; color: #374151; margin: 0;
      display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px 24px;
      transition: border-color 0.25s ease, box-shadow 0.25s ease;
    }
    .card.pulse { border-color: var(--teal); box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.14); }
    .row-between { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
    .section-title { font-size: 14px; font-weight: 700; margin: 0; color: #000000; }

    select.example-select {
      border: 1px solid var(--border); background: var(--bg); color: var(--ink);
      font-size: 12.5px; font-family: var(--sans); padding: 6px 10px; border-radius: 7px;
      cursor: pointer; max-width: 380px;
    }
    textarea.study-input {
      width: 100%; min-height: 92px; margin-top: 12px; padding: 12px 14px;
      border: 1px solid #D1D5DB; border-radius: 9px; font-family: var(--sans);
      font-size: 13.6px; line-height: 1.5; resize: vertical; color: var(--ink);
    }
    textarea.study-input:focus { outline: none; border-color: var(--navy); box-shadow: 0 0 0 2px rgba(27,54,93,0.12); }

    .table-bar {
      display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 12px;
    }
    .upload-btn {
      display: inline-flex; align-items: center; gap: 6px; padding: 6px 11px;
      border: 1px dashed #9CA3AF; border-radius: 7px; font-size: 12.2px; font-weight: 600;
      color: var(--navy); background: #F9FAFB; cursor: pointer;
    }
    .upload-btn:hover { background: #EEF3FA; border-color: var(--navy); }
    .chip {
      display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px;
      border-radius: 999px; font-size: 11.8px; font-family: var(--mono);
      background: #EEF3FA; color: var(--navy); border: 1px solid #CBD5E1;
    }
    .chip button {
      border: none; background: none; color: var(--muted); cursor: pointer; font-weight: 700; padding: 0 2px;
    }
    .chip button:hover { color: var(--accent); }

    .controls-bar {
      display: flex; justify-content: space-between; align-items: center; gap: 14px;
      flex-wrap: wrap; margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--border);
    }
    .seg { display: inline-flex; background: #F3F4F6; border-radius: 8px; padding: 3px; gap: 2px; }
    .seg button {
      border: none; background: transparent; padding: 6px 11px; border-radius: 6px;
      font-size: 12.2px; font-weight: 600; color: var(--muted); cursor: pointer; font-family: var(--sans);
    }
    .seg button.active { background: #FFFFFF; color: var(--ink); box-shadow: 0 1px 2px rgba(0,0,0,0.08); }
    .grip-box { display: inline-flex; align-items: center; gap: 8px; font-size: 12.2px; color: var(--muted); }
    .grip-box input[type=range] { width: 92px; accent-color: var(--navy); cursor: pointer; }
    .grip-val { font-family: var(--mono); font-weight: 700; color: var(--ink); min-width: 32px; }

    .btn-primary {
      background: var(--accent); color: #FFFFFF; border: none; border-radius: 8px;
      padding: 9px 18px; font-size: 13.2px; font-weight: 700; cursor: pointer; font-family: var(--sans);
    }
    .btn-primary:hover { background: #731010; }
    .btn-outline {
      background: #FFFFFF; color: var(--ink); border: 1px solid #D1D5DB; border-radius: 7px;
      padding: 6px 12px; font-size: 12.2px; font-weight: 600; cursor: pointer; font-family: var(--sans);
    }
    .btn-outline:hover { background: #F3F4F6; }

    .meta-strip { font-size: 12.3px; color: var(--muted); margin-top: 4px; }
    .skill-list { display: flex; flex-direction: column; gap: 9px; margin-top: 14px; }
    .skill-row {
      display: grid; grid-template-columns: 1fr auto; gap: 12px; align-items: center;
      padding: 10px 13px; border-radius: 9px; border: 1px solid var(--border); background: #FFFFFF;
    }
    .skill-row.active { border-color: #99F6E4; background: #F0FDFA; }
    .skill-name { font-family: var(--mono); font-size: 12.5px; font-weight: 700; color: var(--ink); }
    .skill-tier {
      font-size: 10.5px; font-weight: 700; padding: 1px 6px; border-radius: 4px; margin-left: 6px;
      background: #EEF3FA; color: var(--navy); font-family: var(--sans); vertical-align: middle;
    }
    .skill-tier.emerging {
      background: #FEF3C7; color: #92400E;
    }
    .skill-row.emerging-active { border-color: #FCD34D; background: #FFFBEB; }
    .skill-row.emerging-active .bar-pct { color: #B45309; }
    .skill-row.emerging-active .bar-fill { background: #D97706; }
    .skill-ev { font-size: 11.8px; color: var(--muted); margin-top: 2px; }
    .bar-wrap { width: 140px; text-align: right; }
    .bar-pct { font-family: var(--mono); font-size: 12.5px; font-weight: 700; color: var(--ink); }
    .skill-row.active .bar-pct { color: var(--teal); }
    .bar-bg { height: 6px; background: #E5E7EB; border-radius: 999px; overflow: hidden; margin-top: 4px; }
    .bar-fill { height: 100%; background: #9CA3AF; border-radius: 999px; transition: width 0.25s ease; }
    .skill-row.active .bar-fill { background: var(--teal); }

    .abstain-box {
      margin-top: 12px; padding: 12px 15px; border-radius: 8px;
      background: #FFFBEB; border: 1px solid #FDE68A; color: #92400E; font-size: 13px;
    }

    .tabs { display: flex; gap: 6px; border-bottom: 1px solid var(--border); margin-top: 14px; flex-wrap: wrap; }
    .tab-btn {
      border: none; background: none; padding: 8px 13px; font-size: 12.5px; font-weight: 600;
      color: var(--muted); cursor: pointer; border-bottom: 2px solid transparent; font-family: var(--sans);
    }
    .tab-btn.active { color: var(--navy); border-bottom-color: var(--navy); }
    pre.code-out {
      margin: 12px 0 0; padding: 14px 16px; background: #0F172A; color: #E2E8F0;
      border-radius: 9px; font-family: var(--mono); font-size: 12px; line-height: 1.5;
      max-height: 440px; overflow: auto; white-space: pre-wrap;
    }
    .cli-box {
      margin-top: 12px; padding: 14px 16px; background: #F8FAFC; border: 1px solid var(--border);
      border-radius: 9px; font-size: 12.8px; line-height: 1.55;
    }
    .cli-box code {
      font-family: var(--mono); font-size: 12px; background: #E2E8F0; padding: 2px 6px; border-radius: 4px;
    }
    footer {
      max-width: 940px; margin: 0 auto 36px; padding: 0 20px; font-size: 12px; color: var(--muted);
      display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px;
    }
    .toast {
      position: fixed; bottom: 20px; right: 20px; background: #111827; color: #FFFFFF;
      padding: 9px 14px; border-radius: 8px; font-size: 12.5px; font-weight: 600;
      opacity: 0; pointer-events: none; transition: opacity 0.2s; z-index: 50;
    }
    .toast.show { opacity: 1; }
  </style>
</head>
<body>
  <header>
    <div class="logo">
      <h1>OncoSkills</h1>
      <span class="ver">v2026.Q4 · 17 Skills</span>
      <span class="sub">Posterior Realization Studio</span>
    </div>
    <div class="hdr-right">
      <span class="local-tag" title="Empirical-Bayes routing and CSV header inspection execute strictly in your local browser memory. Zero bytes are uploaded to any server.">100% Browser-Local · Zero PHI Upload</span>
      <a class="nav-link" id="toggle-cli-link">MCP · CLI &amp; Agents</a>
    </div>
  </header>

  <main>
    <p class="hero-note">
      <span>Compile a study-specific <strong>ONCOSKILL_POSTERIOR.md</strong> and deterministic <strong>verify_posterior.py</strong> using Empirical-Bayes priors learned from 12,813 flagship cancer papers.</span>
    </p>

    <!-- Card 1: Study Input -->
    <section class="card">
      <div class="row-between">
        <h2 class="section-title">Describe your study</h2>
        <select id="preset-select" class="example-select" aria-label="Example oncology studies"></select>
      </div>
      <textarea id="study-text" class="study-input" placeholder="Describe your assay modality, clinical endpoint, cohort structure, batch/center effects, or validation plan..."></textarea>

      <div class="table-bar">
        <label class="upload-btn">
          + Attach local CSV tables (header-only in browser RAM)
          <input type="file" id="csv-input" accept=".csv" multiple style="display:none;" />
        </label>
        <div id="table-chips" style="display:inline-flex;gap:6px;flex-wrap:wrap;"></div>
        <button type="button" class="btn-outline" id="clear-tables-btn" style="display:none;padding:4px 9px;font-size:11.5px;">Clear tables</button>
      </div>

      <div class="controls-bar">
        <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;">
          <div class="seg" role="group" aria-label="Certainty threshold preset">
            <button type="button" data-mode="exploratory">Exploratory (τ=0.50)</button>
            <button type="button" data-mode="translational">Translational (τ=0.33)</button>
            <button type="button" data-mode="clinical" class="active">Clinical (τ=0.20)</button>
          </div>
          <label class="grip-box" title="Evidence grip γ scales the weight of your study text and CSV schemas relative to the 12,813-paper literature prior.">
            <span>Grip γ</span>
            <input type="range" id="grip-slider" min="0.25" max="2.0" step="0.05" value="1.00" />
            <span class="grip-val" id="grip-val">1.00</span>
          </label>
          <select id="window-select" class="example-select" style="max-width:215px;font-size:12px;" aria-label="Literature prior time window" title="Recomputes exact Kish-normalized Beta-Binomial priors in browser RAM (zero server)">
            <option value="default">Priors: 2010–2026 (λ=0.32)</option>
            <option value="2022-2026">Priors: 2022–2026 (Recent 5y)</option>
            <option value="2019-2026">Priors: 2019–2026 (Modern 8y)</option>
            <option value="2010-2016">Priors: 2010–2016 (Historical)</option>
            <option value="custom">Priors: Custom years…</option>
          </select>
          <span id="custom-year-box" style="display:none;align-items:center;gap:4px;font-size:12px;color:var(--muted);">
            <select id="yr-start" class="example-select" style="padding:4px 6px;font-size:11.8px;"></select>
            <span>–</span>
            <select id="yr-end" class="example-select" style="padding:4px 6px;font-size:11.8px;"></select>
          </span>
        </div>
        <button type="button" class="btn-primary" id="realize-btn">Realize Skill File</button>
      </div>
    </section>

    <!-- Card 2: Live Empirical-Bayes Posteriors -->
    <section class="card" id="post-card">
      <div class="row-between">
        <div>
          <h2 class="section-title">Selected Skills</h2>
          <div class="meta-strip" id="meta-strip">Enter a study description or choose an example above.</div>
        </div>
        <button type="button" class="btn-outline" id="toggle-all-btn">Show all 17</button>
      </div>
      <div id="abstain-slot"></div>
      <div class="skill-list" id="skill-list"></div>
    </section>

    <!-- Card 3: Realized Outputs -->
    <section class="card" id="out-card" style="display:none;">
      <div class="row-between">
        <div>
          <h2 class="section-title">Posterior OncoSkill Realization</h2>
          <div class="meta-strip" id="out-meta"></div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button type="button" class="btn-outline" id="copy-active-btn">Copy Tab</button>
          <button type="button" class="btn-primary" id="dl-core-btn" style="padding:6px 12px;font-size:12px;">Download Core + Transfer</button>
          <button type="button" class="btn-outline" id="dl-comp-btn" style="padding:6px 12px;font-size:12px;border-color:#D97706;color:#92400E;">Download Comprehensive (+Emerging)</button>
          <button type="button" class="btn-outline" id="dl-verify-btn" style="padding:6px 11px;font-size:12px;">verify_posterior.py</button>
        </div>
      </div>

      <div class="tabs">
        <button type="button" class="tab-btn active" data-tab="md">Core + Transfer (.md)</button>
        <button type="button" class="tab-btn" data-tab="md_comp">Comprehensive (+Emerging)</button>
        <button type="button" class="tab-btn" data-tab="py">verify_posterior.py</button>
        <button type="button" class="tab-btn" data-tab="json">posterior_manifest.json</button>
        <button type="button" class="tab-btn" data-tab="cli">Use with AI Agents</button>
      </div>
      <div id="tab-content"></div>
    </section>

    <!-- Optional Quick MCP & CLI Card -->
    <section class="card" id="cli-card" style="display:none;">
      <div class="row-between">
        <div>
          <h2 class="section-title">MCP Server, Local CLI &amp; Sherlock HPC (100% Local · Zero PHI Upload)</h2>
          <div class="meta-strip">Connect OncoSkills &amp; OncoGuard directly to Claude Code, Claude Desktop, Cursor, Gemini CLI, Codex, or Stanford Sherlock.</div>
        </div>
        <button type="button" class="btn-outline" id="close-cli-btn">Hide</button>
      </div>
      <div class="tabs" style="margin-top:10px;">
        <button type="button" class="tab-btn active" data-mcp-tab="mcp">Local MCP (Zero PHI)</button>
        <button type="button" class="tab-btn" data-mcp-tab="remote">Remote HTTP MCP (Layer 2)</button>
        <button type="button" class="tab-btn" data-mcp-tab="cli">Local CLI &amp; Sherlock HPC</button>
      </div>
      <div id="mcp-panel-mcp" class="cli-box">
        <p style="margin-top:0;"><strong>1. Install once (pure Python stdlib, zero external dependencies):</strong></p>
        <div style="display:flex;gap:8px;align-items:flex-start;">
          <pre class="code-out" id="mcp-install-cmd" style="flex:1;margin:0;padding:8px 10px;">pip install git+https://github.com/esfahanilab/oncoskills.git</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-install-cmd" style="padding:6px 10px;font-size:11.5px;">Copy</button>
        </div>

        <p style="margin:10px 0 4px;"><strong>2. Claude Code (1-command MCP registration):</strong></p>
        <div style="display:flex;gap:8px;align-items:flex-start;">
          <pre class="code-out" id="mcp-claude-cmd" style="flex:1;margin:0;padding:8px 10px;">claude mcp add oncoskills -- oncoskills mcp</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-claude-cmd" style="padding:6px 10px;font-size:11.5px;">Copy</button>
        </div>

        <p style="margin:10px 0 4px;"><strong>3. Universal MCP JSON (Claude Desktop, Cursor <code>.cursor/mcp.json</code>, Gemini CLI, Codex):</strong></p>
        <div style="display:flex;gap:8px;align-items:flex-start;">
          <pre class="code-out" id="mcp-json-cfg" style="flex:1;margin:0;padding:8px 10px;">{
  "mcpServers": {
    "oncoskills": {
      "command": "oncoskills",
      "args": ["mcp"]
    }
  }
}</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-json-cfg" style="padding:6px 10px;font-size:11.5px;">Copy</button>
        </div>

        <p style="margin:10px 0 4px;"><strong>5 Native MCP Tools Exposed Locally:</strong>
          <code>oncoskills_list_skills</code> ·
          <code>oncoskills_route_study</code> ·
          <code>oncoskills_realize_bundle</code> ·
          <code>oncoskills_get_skill</code> ·
          <code>oncoguard_preflight_check</code>
        </p>
        <p style="margin:4px 0 0;font-size:12px;color:var(--muted);">
          Machine-readable discovery files: <a href="mcp.json" target="_blank" style="color:var(--accent);font-weight:600;">mcp.json</a> · <a href="llms.txt" target="_blank" style="color:var(--accent);font-weight:600;">llms.txt</a>
        </p>
      </div>
      <div id="mcp-panel-remote" class="cli-box" style="display:none;">
        <p style="margin-top:0;"><strong>Self-Hosted Streamable HTTP MCP (with optional Bearer token or Username/Password):</strong></p>
        <div style="display:flex;gap:8px;align-items:flex-start;">
          <pre class="code-out" id="mcp-http-cmd" style="flex:1;margin:0;padding:8px 10px;">oncoskills mcp --transport http --host 0.0.0.0 --port 8766 \
  --auth-token "$ONCOSKILLS_MCP_TOKEN" --no-local-paths
# Or multi-user username/password Basic auth:
# oncoskills mcp --transport http --basic-auth collaborator:strongpass --no-local-paths</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-http-cmd" style="padding:6px 10px;font-size:11.5px;">Copy</button>
        </div>
        <p style="margin:10px 0 4px;"><strong>Zero-Cost Cloudflare Worker Edge Deploy (<code>remote_mcp/cloudflare_worker/</code>):</strong></p>
        <div style="display:flex;gap:8px;align-items:flex-start;">
          <pre class="code-out" id="mcp-cf-cmd" style="flex:1;margin:0;padding:8px 10px;">cd remote_mcp/cloudflare_worker &amp;&amp; npx wrangler deploy
# Optional Bearer secret: npx wrangler secret put MCP_AUTH_TOKEN</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-cf-cmd" style="padding:6px 10px;font-size:11.5px;">Copy</button>
        </div>
        <p style="margin:8px 0 0;font-size:12px;color:var(--muted);">
          Exposes <code>POST /mcp</code> (Streamable HTTP JSON-RPC 2.0), <code>GET /health</code>, and <code>GET /mcp.json</code> with CORS enabled and server-side filesystem isolation (<code>--no-local-paths</code>).
        </p>
      </div>
      <div id="mcp-panel-cli" class="cli-box" style="display:none;">
        <p style="margin-top:0;">Run directly from your workstation or inside an authenticated Stanford Sherlock / HPC session:</p>
        <pre class="code-out" style="margin-top:6px;max-height:260px;">pip install git+https://github.com/esfahanilab/oncoskills.git

# 1. Realize a bespoke posterior skill bundle from study text + local CSV folder
oncoskills realize --text "Early detection cfDNA EM-seq lung cancer classifier" --data ./data --certainty clinical --out ./skills_out

# 2. Run the ground-truth-free structural preflight gate before executing any AI script
oncoguard check ./analysis.py --data ./data

# 3. Install all 17 canonical OncoSkills into Claude Code, Gemini CLI, Codex, or Cursor
oncoskills install-agent --target claude
oncoskills install-agent --target gemini
oncoskills install-agent --target codex
oncoskills install-agent --target cursor

# 4. Launch MCP stdio server locally or over VS Code Remote-SSH on Stanford Sherlock
oncoskills mcp</pre>
      </div>
    </section>
  </main>

  <footer>
    <span>Esfahani Lab · Department of Radiation Oncology, Stanford University School of Medicine</span>
    <span><a href="llms.txt" style="color:inherit;">llms.txt</a> · <a href="mcp.json" style="color:inherit;">mcp.json</a> · <a href="https://github.com/esfahanilab/oncoskills" target="_blank" style="color:inherit;">GitHub</a> · Apache 2.0 · Zero telemetry</span>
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
        const coreHtml = toShow.map(sp => {
          const sk = SKILLS[sp.slug] || {};
          const evLine = sp.schema_evidence.length
            ? sp.schema_evidence.join(" · ")
            : `Prior ${(100 * sp.prior).toFixed(0)}% → Text ${(100 * sp.posterior_text_only).toFixed(0)}%`;
          return `
            <div class="skill-row ${sp.active ? "active" : ""}">
              <div>
                <div><span class="skill-name">${esc(sp.slug)}</span><span class="skill-tier">${esc(sk.tier || "core")}</span></div>
                <div class="skill-ev">${esc(evLine)}</div>
              </div>
              <div class="bar-wrap">
                <div class="bar-pct">${(100 * sp.posterior).toFixed(0)}%</div>
                <div class="bar-bg"><div class="bar-fill" style="width:${Math.min(100, Math.round(100 * sp.posterior))}%"></div></div>
              </div>
            </div>
          `;
        }).join("");
        const emHtml = emShow.map(e => {
          const evLine = e.evidence.length ? `${e.evidence.join(" · ")} · ${e.empirical_signal}` : e.empirical_signal;
          return `
            <div class="skill-row ${e.active ? "emerging-active" : ""}">
              <div>
                <div><span class="skill-name">${esc(e.slug)}</span><span class="skill-tier emerging">Emerging · Preview</span></div>
                <div class="skill-ev">${esc(evLine)}</div>
              </div>
              <div class="bar-wrap">
                <div class="bar-pct">${(100 * e.posterior).toFixed(0)}%</div>
                <div class="bar-bg"><div class="bar-fill" style="width:${Math.min(100, Math.round(100 * e.posterior))}%"></div></div>
              </div>
            </div>
          `;
        }).join("");
        list.innerHTML = coreHtml + emHtml;
      }
      $("toggle-all-btn").textContent = showAll ? "Show active only" : `Show all ${ALL_SKILLS.length + (BUNDLE.emerging_skills || []).length}`;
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

    // Event wiring
    sel.onchange = () => {
      const p = BUNDLE.presets.find(x => x.id === sel.value);
      if (!p) return;
      $("study-text").value = p.text;
      currentTables = JSON.parse(JSON.stringify(p.tables || []));
      renderChips();
      updateRouting();
    };
    $("study-text").oninput = () => {
      // Detach preset demo tables cleanly whenever the user edits to a custom study
      if (sel.value !== "custom") {
        sel.value = "custom";
        currentTables = [];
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

    document.querySelectorAll(".tab-btn").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll(".tab-btn").forEach(x => x.classList.remove("active"));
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
    $("toggle-cli-link").onclick = () => {
      const c = $("cli-card");
      c.style.display = c.style.display === "none" ? "block" : "none";
      if (c.style.display === "block") c.scrollIntoView({ behavior: "smooth" });
    };
    $("close-cli-btn").onclick = () => { $("cli-card").style.display = "none"; };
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
