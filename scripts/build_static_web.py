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
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OncoSkills · Bayesian Guardrails for AI Oncology (Stanford)</title>
  <meta name="description" content="Empirical-Bayes computational oncology skills, deterministic statistical guardrails, and MCP server from 12,813 flagship cancer papers. 100% browser-local, zero PHI upload." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400;1,6..72,500&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg: #FAF8F4;
      --bg-subtle: #F3EFE8;
      --surface: rgba(255, 255, 255, 0.88);
      --surface-solid: #FFFFFF;
      --ink: #161614;
      --ink-soft: #43413C;
      --muted: #736F68;
      --border: rgba(22, 22, 20, 0.09);
      --border-strong: rgba(22, 22, 20, 0.16);
      --accent: #8C1515;
      --accent-soft: #B83A2D;
      --teal: #0D7A6F;
      --teal-glow: rgba(13, 122, 111, 0.14);
      --amber: #C26B13;
      --amber-glow: rgba(194, 107, 19, 0.14);
      --navy: #1E3A5F;
      --obsidian: #111318;
      --serif: "Newsreader", Georgia, "Times New Roman", serif;
      --sans: "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
      --mono: "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace;
      --shadow-sm: 0 1px 2px rgba(22, 22, 20, 0.04), 0 4px 12px rgba(22, 22, 20, 0.03);
      --shadow-md: 0 8px 30px rgba(22, 22, 20, 0.06), 0 1px 3px rgba(22, 22, 20, 0.04);
      --shadow-lg: 0 20px 60px rgba(22, 22, 20, 0.09), 0 2px 6px rgba(22, 22, 20, 0.04);
    }

    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--ink);
      font-size: 14.5px;
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
      overflow-x: hidden;
    }

    /* Ambient luminous scientific aura behind hero */
    .ambient-bg {
      position: fixed;
      inset: 0;
      pointer-events: none;
      z-index: -1;
      overflow: hidden;
      background:
        radial-gradient(62% 48% at 15% 6%, rgba(140, 21, 21, 0.075), transparent 65%),
        radial-gradient(55% 45% at 86% 10%, rgba(13, 122, 111, 0.09), transparent 64%),
        radial-gradient(48% 42% at 52% 28%, rgba(30, 58, 95, 0.05), transparent 70%),
        var(--bg);
    }
    .ambient-orb {
      position: absolute;
      border-radius: 50%;
      filter: blur(80px);
      opacity: 0.45;
      animation: drift 18s ease-in-out infinite alternate;
    }
    .ambient-orb.one {
      width: 460px; height: 460px; top: -140px; right: -80px;
      background: radial-gradient(circle, rgba(13, 122, 111, 0.24), transparent 70%);
    }
    .ambient-orb.two {
      width: 420px; height: 420px; top: 40px; left: -120px;
      background: radial-gradient(circle, rgba(184, 58, 45, 0.18), transparent 70%);
      animation-delay: -7s;
    }
    @keyframes drift {
      0% { transform: translate3d(0, 0, 0) scale(1); }
      100% { transform: translate3d(28px, 22px, 0) scale(1.08); }
    }

    /* Frosted Glass Sticky Navigation */
    header {
      position: sticky;
      top: 0;
      z-index: 40;
      background: rgba(250, 248, 244, 0.78);
      backdrop-filter: blur(18px);
      -webkit-backdrop-filter: blur(18px);
      border-bottom: 1px solid var(--border);
    }
    .nav-inner {
      max-width: 1140px;
      margin: 0 auto;
      padding: 13px 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      flex-wrap: wrap;
    }
    .brand {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      color: var(--ink);
    }
    .brand-mark {
      width: 28px; height: 28px;
      display: inline-flex; align-items: center; justify-content: center;
      border-radius: 8px;
      background: linear-gradient(135deg, #161614 0%, #3A1D1D 55%, #8C1515 100%);
      box-shadow: 0 2px 8px rgba(140, 21, 21, 0.25);
    }
    .brand-name {
      font-family: var(--serif);
      font-size: 21px;
      font-weight: 600;
      letter-spacing: -0.02em;
      line-height: 1;
    }
    .ver-pill {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 600;
      color: var(--accent);
      background: rgba(140, 21, 21, 0.08);
      border: 1px solid rgba(140, 21, 21, 0.18);
      padding: 2px 8px;
      border-radius: 999px;
      letter-spacing: 0.01em;
    }
    .nav-links {
      display: flex;
      align-items: center;
      gap: 22px;
      flex-wrap: wrap;
    }
    .nav-links a {
      font-size: 13px;
      font-weight: 500;
      color: var(--ink-soft);
      text-decoration: none;
      transition: color 0.18s;
      cursor: pointer;
    }
    .nav-links a:hover { color: var(--ink); }
    .local-pill {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-size: 12px;
      font-weight: 600;
      color: var(--teal);
      background: rgba(13, 122, 111, 0.08);
      border: 1px solid rgba(13, 122, 111, 0.22);
      padding: 5px 11px;
      border-radius: 999px;
    }
    .pulse-dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: var(--teal);
      box-shadow: 0 0 0 0 rgba(13, 122, 111, 0.5);
      animation: pulse-ring 2.4s infinite;
    }
    @keyframes pulse-ring {
      0% { box-shadow: 0 0 0 0 rgba(13, 122, 111, 0.55); }
      70% { box-shadow: 0 0 0 7px rgba(13, 122, 111, 0); }
      100% { box-shadow: 0 0 0 0 rgba(13, 122, 111, 0); }
    }

    /* Main Container */
    main {
      max-width: 1140px;
      margin: 0 auto;
      padding: 44px 24px 88px;
      display: flex;
      flex-direction: column;
      gap: 44px;
    }

    /* Hero Section */
    .hero {
      text-align: center;
      max-width: 820px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
    }
    .hero-eyebrow {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 5px 13px;
      border-radius: 999px;
      background: var(--surface-solid);
      border: 1px solid var(--border);
      box-shadow: var(--shadow-sm);
      font-size: 12px;
      font-weight: 500;
      color: var(--ink-soft);
    }
    .hero-eyebrow strong { color: var(--accent); font-weight: 600; }
    .hero h1 {
      margin: 0;
      font-family: var(--serif);
      font-size: clamp(2.45rem, 5.2vw, 3.85rem);
      font-weight: 500;
      line-height: 1.07;
      letter-spacing: -0.028em;
      color: var(--ink);
    }
    .hero h1 em {
      font-style: italic;
      background: linear-gradient(110deg, #8C1515 0%, #B83A2D 45%, #0D7A6F 100%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    .hero p {
      margin: 0;
      max-width: 660px;
      font-size: 16px;
      line-height: 1.62;
      color: var(--ink-soft);
    }

    /* 4-Metric Bento Proof Strip */
    .metrics-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 14px;
      width: 100%;
    }
    .metric-card {
      background: var(--surface);
      backdrop-filter: blur(12px);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 16px 18px;
      box-shadow: var(--shadow-sm);
      transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    }
    .metric-card:hover {
      transform: translateY(-2px);
      border-color: var(--border-strong);
      box-shadow: var(--shadow-md);
    }
    .metric-val {
      font-family: var(--serif);
      font-size: 28px;
      font-weight: 600;
      line-height: 1.1;
      letter-spacing: -0.02em;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
    }
    .metric-val.teal { color: var(--teal); }
    .metric-val.accent { color: var(--accent); }
    .metric-label {
      margin-top: 4px;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--ink);
    }
    .metric-sub {
      font-size: 11.5px;
      color: var(--muted);
      margin-top: 2px;
    }

    /* Claude-Style Floating Composer Card */
    .studio-shell {
      display: flex;
      flex-direction: column;
      gap: 20px;
    }
    .preset-strip {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: center;
    }
    .preset-pill {
      border: 1px solid var(--border);
      background: rgba(255, 255, 255, 0.75);
      color: var(--ink-soft);
      font-family: var(--sans);
      font-size: 12.2px;
      font-weight: 500;
      padding: 6px 13px;
      border-radius: 999px;
      cursor: pointer;
      transition: all 0.18s ease;
    }
    .preset-pill:hover {
      background: #FFFFFF;
      border-color: var(--border-strong);
      color: var(--ink);
      transform: translateY(-1px);
      box-shadow: var(--shadow-sm);
    }
    .preset-pill.active {
      background: var(--ink);
      border-color: var(--ink);
      color: #FFFFFF;
      box-shadow: 0 4px 14px rgba(22, 22, 20, 0.18);
    }

    .composer {
      background: var(--surface-solid);
      border: 1px solid rgba(22, 22, 20, 0.12);
      border-radius: 22px;
      padding: 20px 22px 18px;
      box-shadow: var(--shadow-lg);
      transition: border-color 0.25s ease, box-shadow 0.25s ease;
    }
    .composer:focus-within {
      border-color: rgba(140, 21, 21, 0.38);
      box-shadow: 0 22px 64px rgba(22, 22, 20, 0.10), 0 0 0 4px rgba(140, 21, 21, 0.07);
    }
    .composer.dragover {
      border-color: var(--teal);
      box-shadow: 0 0 0 4px rgba(13, 122, 111, 0.16);
      background: #F4FBF9;
    }
    .composer-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 10px;
    }
    .composer-label {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--ink-soft);
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    textarea.study-input {
      width: 100%;
      min-height: 98px;
      padding: 4px 2px;
      border: none;
      background: transparent;
      font-family: var(--sans);
      font-size: 15.2px;
      line-height: 1.6;
      resize: vertical;
      color: var(--ink);
    }
    textarea.study-input::placeholder { color: #9C968D; }
    textarea.study-input:focus { outline: none; }

    .table-bar {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px dashed var(--border);
    }
    .upload-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 12px;
      border: 1px solid var(--border-strong);
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      color: var(--ink-soft);
      background: var(--bg);
      cursor: pointer;
      transition: all 0.18s;
    }
    .upload-btn:hover {
      background: #FFFFFF;
      border-color: var(--teal);
      color: var(--teal);
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 11px;
      border-radius: 999px;
      font-size: 11.5px;
      font-family: var(--mono);
      background: rgba(13, 122, 111, 0.08);
      color: var(--teal);
      border: 1px solid rgba(13, 122, 111, 0.22);
    }
    .chip button {
      border: none; background: none; color: inherit; opacity: 0.7; cursor: pointer; font-weight: 700; padding: 0 2px;
    }
    .chip button:hover { opacity: 1; color: var(--accent); }

    .controls-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      flex-wrap: wrap;
      margin-top: 14px;
      padding-top: 14px;
      border-top: 1px solid var(--border);
    }
    .controls-left {
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
    }
    .seg {
      display: inline-flex;
      background: var(--bg-subtle);
      border-radius: 999px;
      padding: 3px;
      gap: 2px;
      border: 1px solid var(--border);
    }
    .seg button {
      border: none;
      background: transparent;
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      color: var(--muted);
      cursor: pointer;
      font-family: var(--sans);
      transition: all 0.18s;
    }
    .seg button.active {
      background: #FFFFFF;
      color: var(--ink);
      box-shadow: 0 1px 4px rgba(22, 22, 20, 0.1);
    }
    .grip-box {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      font-weight: 500;
      color: var(--ink-soft);
      background: var(--bg-subtle);
      border: 1px solid var(--border);
      padding: 5px 12px;
      border-radius: 999px;
    }
    .grip-box input[type=range] { width: 82px; accent-color: var(--accent); cursor: pointer; }
    .grip-val { font-family: var(--mono); font-weight: 700; color: var(--ink); min-width: 30px; font-size: 11.8px; }
    select.example-select {
      border: 1px solid var(--border);
      background: var(--bg-subtle);
      color: var(--ink);
      font-size: 12px;
      font-weight: 500;
      font-family: var(--sans);
      padding: 6px 11px;
      border-radius: 999px;
      cursor: pointer;
    }

    /* Buttons */
    .btn-primary {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: linear-gradient(135deg, #161614 0%, #3C1616 58%, #8C1515 100%);
      color: #FFFFFF;
      border: none;
      border-radius: 999px;
      padding: 10px 22px;
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
      font-family: var(--sans);
      box-shadow: 0 6px 20px rgba(140, 21, 21, 0.24);
      transition: transform 0.18s ease, box-shadow 0.18s ease, filter 0.18s ease;
    }
    .btn-primary:hover {
      transform: translateY(-1px);
      box-shadow: 0 10px 26px rgba(140, 21, 21, 0.30);
      filter: brightness(1.06);
    }
    .btn-outline {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: #FFFFFF;
      color: var(--ink);
      border: 1px solid var(--border-strong);
      border-radius: 999px;
      padding: 7px 14px;
      font-size: 12.2px;
      font-weight: 600;
      cursor: pointer;
      font-family: var(--sans);
      transition: all 0.16s ease;
    }
    .btn-outline:hover { background: var(--bg-subtle); border-color: rgba(22, 22, 20, 0.28); }

    /* Live Split Studio: Posteriors + Interactive Bayesian Constellation */
    .split-grid {
      display: grid;
      grid-template-columns: 1.18fr 0.82fr;
      gap: 18px;
      align-items: stretch;
    }
    .card {
      background: var(--surface);
      backdrop-filter: blur(14px);
      border: 1px solid var(--border);
      border-radius: 20px;
      padding: 22px 24px;
      box-shadow: var(--shadow-sm);
      transition: border-color 0.25s ease, box-shadow 0.25s ease;
    }
    .card.pulse {
      border-color: var(--teal);
      box-shadow: 0 0 0 4px rgba(13, 122, 111, 0.16), var(--shadow-md);
    }
    .row-between { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
    .section-kicker {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--accent);
      margin-bottom: 4px;
    }
    .section-title {
      font-family: var(--serif);
      font-size: 22px;
      font-weight: 500;
      margin: 0;
      letter-spacing: -0.015em;
      color: var(--ink);
    }
    .meta-strip { font-size: 12.2px; color: var(--muted); margin-top: 4px; }

    /* Posterior Skill Rows */
    .skill-list { display: flex; flex-direction: column; gap: 9px; margin-top: 16px; }
    .skill-row {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 14px;
      align-items: center;
      padding: 12px 15px;
      border-radius: 13px;
      border: 1px solid var(--border);
      background: #FFFFFF;
      cursor: pointer;
      transition: transform 0.16s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }
    .skill-row:hover {
      transform: translateY(-1px);
      border-color: var(--border-strong);
      box-shadow: var(--shadow-sm);
    }
    .skill-row.active {
      border-color: rgba(13, 122, 111, 0.35);
      background: linear-gradient(90deg, rgba(13, 122, 111, 0.055) 0%, #FFFFFF 75%);
    }
    .skill-row.emerging-active {
      border-color: rgba(194, 107, 19, 0.38);
      background: linear-gradient(90deg, rgba(194, 107, 19, 0.065) 0%, #FFFFFF 75%);
    }
    .skill-name { font-family: var(--mono); font-size: 12.5px; font-weight: 600; color: var(--ink); }
    .skill-tier {
      font-size: 10.5px; font-weight: 600; padding: 2px 7px; border-radius: 999px; margin-left: 7px;
      background: rgba(30, 58, 95, 0.08); color: var(--navy); font-family: var(--sans); vertical-align: middle;
    }
    .skill-tier.transfer { background: rgba(140, 21, 21, 0.09); color: var(--accent); }
    .skill-tier.emerging { background: rgba(194, 107, 19, 0.12); color: #9A4D06; }
    .skill-ev { font-size: 11.8px; color: var(--muted); margin-top: 3px; }
    .bar-wrap { width: 132px; text-align: right; }
    .bar-pct { font-family: var(--mono); font-size: 13px; font-weight: 700; color: var(--ink); font-variant-numeric: tabular-nums; }
    .skill-row.active .bar-pct { color: var(--teal); }
    .skill-row.emerging-active .bar-pct { color: var(--amber); }
    .bar-bg { height: 6px; background: var(--bg-subtle); border-radius: 999px; overflow: hidden; margin-top: 5px; }
    .bar-fill {
      height: 100%; border-radius: 999px; background: #B8B2A8;
      transition: width 0.35s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .skill-row.active .bar-fill { background: linear-gradient(90deg, #0D7A6F, #14B8A6); }
    .skill-row.emerging-active .bar-fill { background: linear-gradient(90deg, #C26B13, #F59E0B); }

    /* Live Interactive Bayesian Constellation Card */
    .constellation-card {
      background: radial-gradient(circle at 50% 42%, #1D2230 0%, #111318 74%);
      color: #F3F4F6;
      border: 1px solid rgba(255, 255, 255, 0.09);
      border-radius: 20px;
      padding: 20px 20px 16px;
      box-shadow: var(--shadow-md);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      position: relative;
      overflow: hidden;
    }
    .constellation-hdr {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
      z-index: 2;
    }
    .constellation-hdr h3 {
      margin: 0;
      font-family: var(--serif);
      font-size: 19px;
      font-weight: 500;
      color: #FAF8F4;
    }
    .constellation-hdr p {
      margin: 2px 0 0;
      font-size: 11.8px;
      color: #9CA3AF;
    }
    .constellation-stage {
      width: 100%;
      flex: 1;
      min-height: 290px;
      display: flex;
      align-items: center;
      justify-content: center;
      position: relative;
    }
    #constellation-svg { width: 100%; max-width: 380px; height: auto; overflow: visible; }
    .orbit-node { cursor: pointer; transition: transform 0.25s ease; }
    .orbit-node:hover circle.node-dot { stroke: #FFFFFF; stroke-width: 2px; }
    .constellation-legend {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      font-size: 11.2px;
      color: #9CA3AF;
      border-top: 1px solid rgba(255, 255, 255, 0.08);
      padding-top: 10px;
    }
    .leg-item { display: inline-flex; align-items: center; gap: 5px; }
    .leg-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }

    .abstain-box {
      margin-top: 12px; padding: 12px 15px; border-radius: 12px;
      background: #FFFBEB; border: 1px solid #FDE68A; color: #92400E; font-size: 13px;
    }

    /* Output Bundle Tabs & Obsidian Code Window */
    .tabs {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--border);
      margin-top: 16px;
      flex-wrap: wrap;
    }
    .tab-btn {
      border: none;
      background: none;
      padding: 9px 14px;
      font-size: 12.6px;
      font-weight: 600;
      color: var(--muted);
      cursor: pointer;
      border-bottom: 2px solid transparent;
      font-family: var(--sans);
      transition: color 0.16s, border-color 0.16s;
    }
    .tab-btn:hover { color: var(--ink); }
    .tab-btn.active { color: var(--accent); border-bottom-color: var(--accent); }
    pre.code-out {
      margin: 12px 0 0;
      padding: 16px 18px;
      background: var(--obsidian);
      color: #E5E7EB;
      border-radius: 14px;
      border: 1px solid rgba(255, 255, 255, 0.08);
      font-family: var(--mono);
      font-size: 12.1px;
      line-height: 1.55;
      max-height: 440px;
      overflow: auto;
      white-space: pre-wrap;
    }
    .cli-box {
      margin-top: 12px;
      padding: 16px 18px;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 14px;
      font-size: 13px;
      line-height: 1.6;
    }
    .cli-box code {
      font-family: var(--mono);
      font-size: 11.8px;
      background: rgba(22, 22, 20, 0.07);
      padding: 2px 6px;
      border-radius: 5px;
    }

    /* 3-Step Visual Architecture Strip */
    .steps-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 16px;
      margin-top: 18px;
    }
    .step-card {
      background: var(--surface-solid);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 20px 22px;
      box-shadow: var(--shadow-sm);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .step-num {
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      color: var(--teal);
      letter-spacing: 0.08em;
    }
    .step-card h3 {
      margin: 0;
      font-family: var(--serif);
      font-size: 19px;
      font-weight: 500;
      color: var(--ink);
    }
    .step-card p {
      margin: 0;
      font-size: 13px;
      color: var(--ink-soft);
      line-height: 1.55;
    }

    /* Interactive 22-Skill Atlas */
    .atlas-filters { display: flex; gap: 6px; flex-wrap: wrap; }
    .atlas-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-top: 16px;
    }
    .atlas-card {
      background: #FFFFFF;
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 14px 16px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
      transition: transform 0.16s ease, border-color 0.18s ease, box-shadow 0.18s ease;
    }
    .atlas-card:hover {
      transform: translateY(-2px);
      border-color: var(--border-strong);
      box-shadow: var(--shadow-md);
    }
    .atlas-card.hot { border-color: rgba(13, 122, 111, 0.42); background: linear-gradient(180deg, rgba(13, 122, 111, 0.045), #FFFFFF); }
    .atlas-card.hot-em { border-color: rgba(194, 107, 19, 0.42); background: linear-gradient(180deg, rgba(194, 107, 19, 0.05), #FFFFFF); }
    .atlas-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .atlas-slug { font-family: var(--mono); font-size: 11.8px; font-weight: 600; color: var(--ink); word-break: break-word; }
    .atlas-desc { font-size: 12.2px; color: var(--muted); line-height: 1.45; }
    .atlas-foot { display: flex; justify-content: space-between; align-items: center; font-size: 11.2px; color: var(--muted); }

    /* MCP & Developer Hub (Always Visible Editorial Card) */
    .mcp-hub {
      background: linear-gradient(180deg, #FFFFFF 0%, #F7F4EE 100%);
      border: 1px solid rgba(22, 22, 20, 0.11);
      border-radius: 22px;
      padding: 26px 28px;
      box-shadow: var(--shadow-md);
    }
    .snip-row { display: flex; gap: 8px; align-items: flex-start; margin-top: 6px; }
    .snip-row pre.code-out { flex: 1; margin: 0; padding: 11px 14px; }
    .tool-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 10px; }
    .tool-chip {
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--navy);
      background: rgba(30, 58, 95, 0.07);
      border: 1px solid rgba(30, 58, 95, 0.16);
      padding: 4px 10px;
      border-radius: 999px;
    }

    /* Slide-Over Skill Protocol Drawer */
    .drawer-backdrop {
      position: fixed; inset: 0; background: rgba(22, 22, 20, 0.36);
      backdrop-filter: blur(4px); z-index: 60;
      opacity: 0; pointer-events: none; transition: opacity 0.22s ease;
    }
    .drawer-backdrop.open { opacity: 1; pointer-events: auto; }
    .drawer {
      position: fixed; top: 0; right: 0; bottom: 0; width: min(560px, 94vw);
      background: #FAF8F4; border-left: 1px solid var(--border-strong);
      box-shadow: -20px 0 60px rgba(0, 0, 0, 0.16);
      z-index: 61; transform: translateX(100%);
      transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1);
      display: flex; flex-direction: column;
    }
    .drawer.open { transform: translateX(0); }
    .drawer-hdr {
      padding: 20px 24px 16px; border-bottom: 1px solid var(--border);
      background: #FFFFFF; display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;
    }
    .drawer-body { padding: 18px 24px 28px; overflow-y: auto; flex: 1; }

    /* Footer & Toast */
    footer {
      max-width: 1140px;
      margin: 0 auto 44px;
      padding: 22px 24px 0;
      border-top: 1px solid var(--border);
      font-size: 12.5px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
    }
    footer a { color: var(--ink-soft); text-decoration: none; font-weight: 500; }
    footer a:hover { color: var(--accent); text-decoration: underline; }
    .toast {
      position: fixed; bottom: 22px; right: 22px; background: var(--obsidian); color: #FFFFFF;
      padding: 10px 16px; border-radius: 999px; font-size: 12.6px; font-weight: 600;
      box-shadow: 0 12px 32px rgba(0,0,0,0.22);
      opacity: 0; transform: translateY(8px); pointer-events: none; transition: all 0.2s ease; z-index: 70;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 920px) {
      .metrics-grid { grid-template-columns: repeat(2, 1fr); }
      .split-grid { grid-template-columns: 1fr; }
      .steps-grid { grid-template-columns: 1fr; }
      .atlas-grid { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 600px) {
      .atlas-grid { grid-template-columns: 1fr; }
      .nav-inner { padding: 12px 16px; }
      main { padding: 28px 16px 64px; gap: 32px; }
    }
  </style>
</head>
<body>
  <div class="ambient-bg" aria-hidden="true">
    <div class="ambient-orb one"></div>
    <div class="ambient-orb two"></div>
  </div>

  <header>
    <div class="nav-inner">
      <a class="brand" href="#top">
        <span class="brand-mark" aria-hidden="true">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
            <path d="M4 17C7 17 8.5 6 12 6C15.5 6 17 17 20 17" stroke="#FAF8F4" stroke-width="2.2" stroke-linecap="round"/>
            <circle cx="12" cy="6" r="2.2" fill="#5EEAD4"/>
          </svg>
        </span>
        <span class="brand-name">OncoSkills</span>
        <span class="ver-pill">v2026.Q4</span>
      </a>
      <nav class="nav-links">
        <a href="#studio">Studio</a>
        <a href="#atlas">Skill Atlas</a>
        <a href="#architecture">How It Works</a>
        <a href="#mcp" id="toggle-cli-link">MCP &amp; CLI</a>
        <a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GitHub ↗</a>
        <span class="local-pill" title="Empirical-Bayes routing and CSV header inspection run strictly inside local browser RAM. Zero bytes leave your computer.">
          <span class="pulse-dot"></span>Zero-PHI Local
        </span>
      </nav>
    </div>
  </header>

  <main id="top">
    <!-- Hero -->
    <section class="hero">
      <div class="hero-eyebrow">
        <strong>Stanford Radiation Oncology</strong> · Esfahani Lab · Apache 2.0 Open Resource
      </div>
      <h1>Bayesian guardrails for <em>trustworthy</em> AI oncology.</h1>
      <p>
        Empirical-Bayes domain skills and deterministic pre-execution gates learned from 12,813 flagship cancer papers. Compile a study-specific skill bundle in seconds, 100% in your browser or natively via MCP.
      </p>
      <div class="metrics-grid">
        <div class="metric-card">
          <div class="metric-val">12,813</div>
          <div class="metric-label">Cancer Papers Audited</div>
          <div class="metric-sub">21 flagship journals · 2010–2026</div>
        </div>
        <div class="metric-card">
          <div class="metric-val accent">17 + 5</div>
          <div class="metric-label">Validated &amp; Emerging Skills</div>
          <div class="metric-sub">62/62 adversarial traps verified</div>
        </div>
        <div class="metric-card">
          <div class="metric-val teal">100%</div>
          <div class="metric-label">Silent Traps Caught</div>
          <div class="metric-sub">OncoGuard deterministic preflight</div>
        </div>
        <div class="metric-card">
          <div class="metric-val">0 B</div>
          <div class="metric-label">Data Sent to Cloud</div>
          <div class="metric-sub">Browser RAM + local stdio MCP</div>
        </div>
      </div>
    </section>

    <!-- Interactive Studio -->
    <section class="studio-shell" id="studio">
      <!-- Quick Example Pills -->
      <div class="preset-strip" id="preset-pills" role="list" aria-label="Example oncology studies"></div>
      <select id="preset-select" style="display:none;" aria-hidden="true"></select>

      <!-- Claude-Style Floating Prompt Composer -->
      <div class="composer" id="composer-box">
        <div class="composer-top">
          <span class="composer-label">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none"><path d="M12 3v18M3 12h18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
            Posterior Realization Studio
          </span>
          <span style="font-size:12px;color:var(--muted);">Type any oncology study or drag &amp; drop local CSVs below</span>
        </div>

        <textarea id="study-text" class="study-input" placeholder="Describe your assay modality, clinical endpoint, cohort structure, batch/center effects, or external validation design..."></textarea>

        <div class="table-bar">
          <label class="upload-btn">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none"><path d="M12 16V4m0 0l-4 4m4-4l4 4M4 17v2a2 2 0 002 2h12a2 2 0 002-2v-2" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Attach local CSV headers (RAM-only)
            <input type="file" id="csv-input" accept=".csv" multiple style="display:none;" />
          </label>
          <div id="table-chips" style="display:inline-flex;gap:6px;flex-wrap:wrap;"></div>
          <button type="button" class="btn-outline" id="clear-tables-btn" style="display:none;padding:4px 10px;font-size:11.5px;">Clear tables</button>
        </div>

        <div class="controls-bar">
          <div class="controls-left">
            <div class="seg" role="group" aria-label="Certainty threshold preset">
              <button type="button" data-mode="exploratory" title="Exploratory mode (τ = 0.50)">Exploratory</button>
              <button type="button" data-mode="translational" title="Translational mode (τ = 0.33)">Translational</button>
              <button type="button" data-mode="clinical" class="active" title="Clinical mode (τ = 0.20, highest safeguard recall)">Clinical (τ=0.20)</button>
            </div>
            <label class="grip-box" title="Evidence grip γ scales your study text and CSV schema likelihoods relative to the 12,813-paper prior.">
              <span>Grip γ</span>
              <input type="range" id="grip-slider" min="0.25" max="2.0" step="0.05" value="1.00" />
              <span class="grip-val" id="grip-val">1.00</span>
            </label>
            <select id="window-select" class="example-select" aria-label="Literature prior time window" title="Recomputes exact Kish-normalized Beta-Binomial priors in browser RAM">
              <option value="default">Priors: 2010–2026 (λ=0.32)</option>
              <option value="2022-2026">Priors: 2022–2026 (Recent 5y)</option>
              <option value="2019-2026">Priors: 2019–2026 (Modern 8y)</option>
              <option value="2010-2016">Priors: 2010–2016 (Historical)</option>
              <option value="custom">Priors: Custom years…</option>
            </select>
            <span id="custom-year-box" style="display:none;align-items:center;gap:4px;font-size:12px;color:var(--muted);">
              <select id="yr-start" class="example-select" style="padding:4px 8px;font-size:11.8px;"></select>
              <span>–</span>
              <select id="yr-end" class="example-select" style="padding:4px 8px;font-size:11.8px;"></select>
            </span>
          </div>
          <button type="button" class="btn-primary" id="realize-btn">
            Realize Skill Bundle
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none"><path d="M5 12h14m-6-6l6 6-6 6" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
        </div>
      </div>

      <!-- Live Split View: Posteriors List + Interactive Bayesian Orbit Constellation -->
      <div class="split-grid">
        <section class="card" id="post-card">
          <div class="row-between" style="align-items:flex-start;">
            <div style="flex:1;min-width:240px;">
              <div class="section-kicker">Live Empirical-Bayes Inference</div>
              <h2 class="section-title">Activated Study Guardrails</h2>
              <div class="meta-strip" id="meta-strip">Enter a study description or click an example above.</div>
            </div>
            <button type="button" class="btn-outline" id="toggle-all-btn" style="flex-shrink:0;">Show all 22</button>
          </div>
          <div id="abstain-slot"></div>
          <div class="skill-list" id="skill-list"></div>
        </section>

        <aside class="constellation-card" aria-label="Live Bayesian posterior constellation">
          <div class="constellation-hdr">
            <div>
              <h3>Posterior Constellation</h3>
              <p id="constellation-sub">Hover or click any skill node to inspect its guardrails</p>
            </div>
            <span class="ver-pill" style="background:rgba(94,234,212,0.12);color:#5EEAD4;border-color:rgba(94,234,212,0.28);" id="constellation-badge">Live</span>
          </div>
          <div class="constellation-stage">
            <svg id="constellation-svg" viewBox="0 0 430 340" role="img" aria-label="Interactive Bayesian posterior skill orbit"></svg>
          </div>
          <div class="constellation-legend">
            <span class="leg-item"><span class="leg-dot" style="background:#2DD4BF;"></span>Active Core/Transfer</span>
            <span class="leg-item"><span class="leg-dot" style="background:#F59E0B;"></span>Emerging Match</span>
            <span class="leg-item"><span class="leg-dot" style="background:#4B5563;"></span>Inactive Prior</span>
          </div>
        </aside>
      </div>

      <!-- Realized Output Card (Appears on Realize) -->
      <section class="card" id="out-card" style="display:none;">
        <div class="row-between">
          <div>
            <div class="section-kicker">Ready for Your AI Agent</div>
            <h2 class="section-title">Posterior OncoSkill Realization</h2>
            <div class="meta-strip" id="out-meta"></div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="button" class="btn-outline" id="copy-active-btn">Copy Tab</button>
            <button type="button" class="btn-primary" id="dl-core-btn" style="padding:7px 15px;font-size:12.3px;">Download Core + Transfer</button>
            <button type="button" class="btn-outline" id="dl-comp-btn" style="border-color:rgba(194,107,19,0.45);color:#9A4D06;">Comprehensive (+Emerging)</button>
            <button type="button" class="btn-outline" id="dl-verify-btn">verify_posterior.py</button>
          </div>
        </div>

        <div class="tabs" id="out-tabs">
          <button type="button" class="tab-btn active" data-tab="md">Core + Transfer (.md)</button>
          <button type="button" class="tab-btn" data-tab="md_comp">Comprehensive (+Emerging)</button>
          <button type="button" class="tab-btn" data-tab="py">verify_posterior.py</button>
          <button type="button" class="tab-btn" data-tab="json">posterior_manifest.json</button>
          <button type="button" class="tab-btn" data-tab="cli">Use with AI Agents</button>
        </div>
        <div id="tab-content"></div>
      </section>
    </section>

    <!-- How It Works Architecture Strip -->
    <section id="architecture">
      <div class="section-kicker">Methodology</div>
      <h2 class="section-title">From 12,813 flagship cancer papers to deterministic verification</h2>
      <div class="steps-grid">
        <div class="step-card">
          <span class="step-num">01 · EMPIRICAL PRIORS</span>
          <h3>Literature-calibrated baselines</h3>
          <p>Recency-weighted Beta–Binomial priors across 21 oncology journals capture domain prevalence and software lifecycles without manual curation drift.</p>
        </div>
        <div class="step-card">
          <span class="step-num">02 · SEQUENTIAL UPDATING</span>
          <h3>Text + schema Bayesian routing</h3>
          <p>Your study brief and local CSV headers sharpen skill posteriors in real time, composing multi-skill protocols while abstaining cleanly on out-of-scope assays.</p>
        </div>
        <div class="step-card">
          <span class="step-num">03 · HARD-STOP GATES</span>
          <h3>OncoGuard &amp; native MCP</h3>
          <p>Every realized bundle ships with deterministic pre-execution verification (<code>oncoguard check</code>) and dual-transport MCP tools so agents self-repair silent traps before running.</p>
        </div>
      </div>
    </section>

    <!-- Filterable 22-Skill Interactive Atlas -->
    <section class="card" id="atlas">
      <div class="row-between">
        <div>
          <div class="section-kicker">v2026.Q4 Library</div>
          <h2 class="section-title">Computational Oncology Skill Atlas</h2>
          <div class="meta-strip">Click any skill card to inspect its clinical guardrails and live posterior for your study.</div>
        </div>
        <div class="atlas-filters" id="atlas-filters">
          <button type="button" class="preset-pill active" data-filter="all">All (22)</button>
          <button type="button" class="preset-pill" data-filter="core">Core (14)</button>
          <button type="button" class="preset-pill" data-filter="transfer">Transfers (3)</button>
          <button type="button" class="preset-pill" data-filter="emerging">Emerging (5)</button>
        </div>
      </div>
      <div class="atlas-grid" id="atlas-grid"></div>
    </section>

    <!-- First-Class MCP & Developer Hub -->
    <section class="mcp-hub" id="mcp">
      <div class="row-between">
        <div>
          <div class="section-kicker">Agent-Native Protocol</div>
          <h2 class="section-title">Connect via MCP, CLI, or Stanford Sherlock</h2>
          <div class="meta-strip">Pure Python standard library (zero external dependencies) · Supports local zero-PHI <code>stdio</code> and authenticated Streamable HTTP.</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <a href="mcp.json" target="_blank" class="btn-outline" style="text-decoration:none;">mcp.json ↗</a>
          <a href="llms.txt" target="_blank" class="btn-outline" style="text-decoration:none;">llms.txt ↗</a>
        </div>
      </div>

      <div class="tabs" style="margin-top:14px;">
        <button type="button" class="tab-btn active" data-mcp-tab="mcp">Layer 1 · Local MCP (Zero PHI)</button>
        <button type="button" class="tab-btn" data-mcp-tab="remote">Layer 2 · Remote HTTP MCP</button>
        <button type="button" class="tab-btn" data-mcp-tab="cli">Local CLI &amp; Sherlock HPC</button>
      </div>

      <div id="mcp-panel-mcp" class="cli-box">
        <p style="margin-top:0;"><strong>1. Install once</strong> (pure Python stdlib, zero external dependencies):</p>
        <div class="snip-row">
          <pre class="code-out" id="mcp-install-cmd">pip install git+https://github.com/esfahanilab/oncoskills.git</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-install-cmd">Copy</button>
        </div>

        <p style="margin:12px 0 4px;"><strong>2. Claude Code</strong> (1-command registration):</p>
        <div class="snip-row">
          <pre class="code-out" id="mcp-claude-cmd">claude mcp add oncoskills -- oncoskills mcp</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-claude-cmd">Copy</button>
        </div>

        <p style="margin:12px 0 4px;"><strong>3. Universal MCP Config</strong> (Claude Desktop, Cursor <code>.cursor/mcp.json</code>, Gemini CLI, Codex):</p>
        <div class="snip-row">
          <pre class="code-out" id="mcp-json-cfg">{
  "mcpServers": {
    "oncoskills": {
      "command": "oncoskills",
      "args": ["mcp"]
    }
  }
}</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-json-cfg">Copy</button>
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
        <p style="margin-top:0;"><strong>Self-Hosted Streamable HTTP MCP</strong> (Bearer token or Username/Password + filesystem sandboxing):</p>
        <div class="snip-row">
          <pre class="code-out" id="mcp-http-cmd">oncoskills mcp --transport http --host 0.0.0.0 --port 8766 \
  --auth-token "$ONCOSKILLS_MCP_TOKEN" --no-local-paths
# Multi-user HTTP Basic auth:
# oncoskills mcp --transport http --basic-auth collaborator:strongpass --no-local-paths</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-http-cmd">Copy</button>
        </div>
        <p style="margin:12px 0 4px;"><strong>Zero-Cost Cloudflare Worker Edge Deploy</strong> (<code>remote_mcp/cloudflare_worker/</code>):</p>
        <div class="snip-row">
          <pre class="code-out" id="mcp-cf-cmd">cd remote_mcp/cloudflare_worker &amp;&amp; npx wrangler deploy
# Optional Bearer secret: npx wrangler secret put MCP_AUTH_TOKEN</pre>
          <button type="button" class="btn-outline copy-snip-btn" data-copy-target="mcp-cf-cmd">Copy</button>
        </div>
      </div>

      <div id="mcp-panel-cli" class="cli-box" style="display:none;">
        <p style="margin-top:0;">Run directly on your workstation or inside an authenticated Stanford Sherlock / HPC session:</p>
        <pre class="code-out" style="margin-top:6px;">pip install git+https://github.com/esfahanilab/oncoskills.git

# 1. Realize a bespoke posterior skill bundle from study text + local CSV folder
oncoskills realize --text "Early detection cfDNA EM-seq lung cancer classifier" --data ./data --certainty clinical --out ./skills_out

# 2. Run the deterministic structural preflight gate before executing any AI script
oncoguard check ./analysis.py --data ./data

# 3. Install all 17 canonical OncoSkills into Claude Code, Gemini CLI, Codex, or Cursor
oncoskills install-agent --target claude
oncoskills install-agent --target gemini
oncoskills install-agent --target codex
oncoskills install-agent --target cursor</pre>
      </div>
    </section>
  </main>

  <!-- Slide-Over Skill Protocol Drawer -->
  <div class="drawer-backdrop" id="drawer-backdrop"></div>
  <aside class="drawer" id="skill-drawer" aria-hidden="true">
    <div class="drawer-hdr">
      <div>
        <div class="section-kicker" id="drawer-tier">Canonical Skill</div>
        <h2 class="section-title" id="drawer-title" style="font-family:var(--mono);font-size:15.5px;"></h2>
        <div class="meta-strip" id="drawer-meta"></div>
      </div>
      <div style="display:flex;gap:6px;">
        <button type="button" class="btn-outline" id="drawer-copy-btn">Copy</button>
        <button type="button" class="btn-outline" id="drawer-close-btn">✕</button>
      </div>
    </div>
    <div class="drawer-body">
      <pre class="code-out" id="drawer-content" style="margin:0;max-height:none;font-size:12px;"></pre>
    </div>
  </aside>

  <footer>
    <span><strong>Esfahani Lab</strong> · Department of Radiation Oncology, Stanford University School of Medicine</span>
    <span>
      <a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GitHub</a> ·
      <a href="mcp.json" target="_blank">mcp.json</a> ·
      <a href="llms.txt" target="_blank">llms.txt</a> ·
      Apache 2.0 · Zero telemetry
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
        const coreHtml = toShow.map(sp => {
          const sk = SKILLS[sp.slug] || {};
          const tierCls = sk.tier === "transfer" ? "transfer" : "";
          const evLine = sp.schema_evidence.length
            ? sp.schema_evidence.join(" · ")
            : `Prior ${(100 * sp.prior).toFixed(0)}% → Text ${(100 * sp.posterior_text_only).toFixed(0)}%`;
          return `
            <div class="skill-row ${sp.active ? "active" : ""}" data-inspect-skill="${esc(sp.slug)}">
              <div>
                <div><span class="skill-name">${esc(sp.slug)}</span><span class="skill-tier ${tierCls}">${esc(sk.tier || "core")}</span></div>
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
            <div class="skill-row ${e.active ? "emerging-active" : ""}" data-inspect-emerging="${esc(e.slug)}">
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
        list.querySelectorAll("[data-inspect-skill]").forEach(el => {
          el.onclick = () => openSkillDrawer(el.dataset.inspectSkill, false);
        });
        list.querySelectorAll("[data-inspect-emerging]").forEach(el => {
          el.onclick = () => openSkillDrawer(el.dataset.inspectEmerging, true);
        });
      }
      $("toggle-all-btn").textContent = showAll ? "Show active only" : `Show all ${ALL_SKILLS.length + (BUNDLE.emerging_skills || []).length}`;
      renderConstellation(dec, em);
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

    function renderConstellation(dec, em) {
      const svg = $("constellation-svg");
      if (!svg) return;
      const cx = 215, cy = 170;
      const allNodes = [
        ...dec.posteriors.map(p => ({ slug: p.slug, p: p.posterior, active: p.active && !dec.abstained, kind: (SKILLS[p.slug]?.tier === "transfer") ? "transfer" : "core", emerging: false })),
        ...em.map(e => ({ slug: e.slug, p: e.posterior, active: e.active, kind: "emerging", emerging: true })),
      ];
      const activeNodes = allNodes.filter(n => n.active);
      const inactiveNodes = allNodes.filter(n => !n.active);

      $("constellation-badge").textContent = `${activeNodes.length} Active`;
      $("constellation-sub").textContent = `${dec.inferred_setting} · τ=${dec.threshold_tau.toFixed(2)} · γ=${dec.evidence_grip.toFixed(2)} · Click any node`;

      let html = `
        <defs>
          <radialGradient id="coreGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.34"/>
            <stop offset="100%" stop-color="#2DD4BF" stop-opacity="0"/>
          </radialGradient>
          <radialGradient id="centerOrb" cx="35%" cy="30%" r="70%">
            <stop offset="0%" stop-color="#B83A2D"/>
            <stop offset="100%" stop-color="#6B1010"/>
          </radialGradient>
        </defs>
        <circle cx="${cx}" cy="${cy}" r="134" fill="none" stroke="rgba(255,255,255,0.06)" stroke-dasharray="3 5"/>
        <circle cx="${cx}" cy="${cy}" r="78" fill="none" stroke="rgba(45,212,191,0.16)" stroke-dasharray="2 4"/>
        <circle cx="${cx}" cy="${cy}" r="54" fill="url(#coreGlow)"/>
      `;

      // Outer ring: inactive priors
      inactiveNodes.forEach((n, idx) => {
        const ang = (2 * Math.PI * idx) / Math.max(1, inactiveNodes.length) - Math.PI / 2;
        const r = 134;
        const x = cx + r * Math.cos(ang);
        const y = cy + r * Math.sin(ang);
        html += `
          <line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="rgba(255,255,255,0.04)" stroke-width="0.8"/>
          <g class="orbit-node" data-node-slug="${esc(n.slug)}" data-node-em="${n.emerging ? "1" : "0"}">
            <title>${esc(n.slug)} (${(100*n.p).toFixed(0)}%)</title>
            <circle class="node-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.2" fill="#4B5563" opacity="0.72"/>
          </g>
        `;
      });

      // Inner ring: active posterior skills with luminous filaments
      activeNodes.forEach((n, idx) => {
        const ang = (2 * Math.PI * idx) / Math.max(1, activeNodes.length) - Math.PI / 2;
        const r = 74 + (1 - n.p) * 18;
        const x = cx + r * Math.cos(ang);
        const y = cy + r * Math.sin(ang);
        const col = n.emerging ? "#F59E0B" : "#2DD4BF";
        const rad = 6 + n.p * 4.5;
        const cosA = Math.cos(ang), sinA = Math.sin(ang);
        const anchor = cosA > 0.22 ? "start" : (cosA < -0.22 ? "end" : "middle");
        const lx = x + cosA * (rad + 9);
        const ly = y + sinA * (rad + 12) + 3;
        html += `
          <line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${col}" stroke-opacity="${(0.28 + 0.55*n.p).toFixed(2)}" stroke-width="${(1.1 + 2.1*n.p).toFixed(2)}"/>
          <g class="orbit-node" data-node-slug="${esc(n.slug)}" data-node-em="${n.emerging ? "1" : "0"}">
            <title>${esc(n.slug)} — Posterior ${(100*n.p).toFixed(0)}% (click to inspect)</title>
            <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(rad + 5).toFixed(1)}" fill="${col}" opacity="0.16"/>
            <circle class="node-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rad.toFixed(1)}" fill="${col}"/>
            <text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${anchor}" fill="#F3F4F6" font-size="10.2" font-family="JetBrains Mono, monospace" font-weight="600">${esc(shortSlug(n.slug))} ${(100*n.p).toFixed(0)}%</text>
          </g>
        `;
      });

      // Center study nucleus
      html += `
        <circle cx="${cx}" cy="${cy}" r="24" fill="url(#centerOrb)" stroke="rgba(255,255,255,0.28)" stroke-width="1.2"/>
        <text x="${cx}" y="${cy - 2}" text-anchor="middle" fill="#FFFFFF" font-size="9" font-family="Inter, sans-serif" font-weight="700">STUDY</text>
        <text x="${cx}" y="${cy + 10}" text-anchor="middle" fill="#FDE68A" font-size="8.2" font-family="JetBrains Mono, monospace">${activeNodes.length} active</text>
      `;
      svg.innerHTML = html;
      svg.querySelectorAll(".orbit-node").forEach(g => {
        g.onclick = () => openSkillDrawer(g.dataset.nodeSlug, g.dataset.nodeEm === "1");
      });
    }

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
      custom: "Blank",
      cfdna_emseq: "cfDNA EM-seq",
      melanoma_scrna: "Melanoma scRNA",
      radonc_competing: "RadOnc Survival",
      imbalanced_ml: "Early Mortality ML",
      ctdna_mrd: "ctDNA MRD + CHIP",
      spatial_proteomics_fm: "Spatial Prot + FM",
    };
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
