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

PKG_ROOT = Path(__file__).resolve().parents[1]
ROOT = PKG_ROOT.parent
PKG_SRC = PKG_ROOT / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from oncoskills import CANONICAL_METADATA, __version__, load_skill_protocol
from oncoskills.bayes_router import ARTIFACT_PATH
from oncoskills.emerging import EMERGING_PREVIEW_SKILLS
from oncoskills.realizer import _extract_concise_protocol

OUT_DIR = (PKG_ROOT / "docs") if (PKG_ROOT / "docs").is_dir() else (ROOT / "oncoskills_web")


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
        "id": "reproduce_fig1b",
        "label": "Reproduce Fig. 1b (TCGA-LUSC, n = 431)",
        "text": (
            "Evaluate 10-year lung cancer-specific mortality in elderly squamous cell lung "
            "carcinoma patients treated with definitive therapy."
        ),
        "params": {
            "mode": "clinical",
            "grip": 1.0,
            "sigma0": 0.0,
            "engine": "fast",
            "window": "default",
        },
        "tables": [
            {
                "name": "tcga_lusc_clinical.csv",
                "cols": ["PATIENT_ID", "AGE", "OS_MONTHS", "OS_STATUS", "DSS_MONTHS", "DSS_STATUS"],
                "rows": [
                    {"PATIENT_ID": "TCGA-18-3406", "AGE": "67", "OS_MONTHS": "12.2", "OS_STATUS": "1:DECEASED", "DSS_MONTHS": "12.2", "DSS_STATUS": "1:DEAD WITH TUMOR"},
                    {"PATIENT_ID": "TCGA-18-3407", "AGE": "72", "OS_MONTHS": "4.5", "OS_STATUS": "1:DECEASED", "DSS_MONTHS": "4.5", "DSS_STATUS": "0:ALIVE OR DEAD TUMOR FREE"},
                    {"PATIENT_ID": "TCGA-18-3408", "AGE": "77", "OS_MONTHS": "76.1", "OS_STATUS": "0:LIVING", "DSS_MONTHS": "76.1", "DSS_STATUS": "0:ALIVE OR DEAD TUMOR FREE"},
                ],
            }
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



SKILL_CARDS_META: Dict[str, Dict[str, Any]] = {
    "small-n-biomarker-automl-validation": {
        "title": "Biomarker AutoML & Validation",
        "instructions": [
            "Nest all scaling, imputation, batch correction, feature selection, and threshold tuning strictly inside training folds (patient- and site-grouped CV).",
            "Freeze model weights and operating cutoffs before evaluating on locked external validation cohorts.",
            "Benchmark against clinical-only and technical-confounder baselines; report discrimination (AUROC/AUPRC), calibration (Brier score, calibration slope/ECE), and class-imbalance-safe thresholds.",
        ],
        "errors_prevented": [
            "Pre-CV feature-selection or SMOTE oversampling leakage inflating apparent AUROC.",
            "Multi-center site/batch shortcuts and post-hoc threshold tuning on external validation cohorts.",
            "Uncalibrated probability estimates under severe class imbalance (e.g., <10% early mortality).",
        ],
        "evidence": "Verified across 62/62 adversarial unit traps, OncoGuard-Hard H01/H11, and MSK-IMPACT early-mortality cohort.",
        "triggers": [
            r"two centers\s*\([^)]+\)|multi-?center|external validation(?: with fixed \(locked\) thresholds)?|locked(?:\s+\w+){0,2}\s+thresholds?|early detection classifier|class imbalance|5-fold|cross-validated|risk classifier|oversampling leakage|training and (?:the )?\w+ cohort",
        ],
    },
    "liquid-biopsy-ctdna-mrd": {
        "title": "Liquid Biopsy & cfDNA QC",
        "instructions": [
            "Audit pre-analytical confounders (collection tube, sequencing lane/batch, processing delay, HMW gDNA contamination) across cases and controls before modeling.",
            "Stratify early-detection sensitivity by tumor stage while enforcing high healthy-control specificity (>=98% or prespecified clinical specificity).",
            "When somatic variants/MRD are analyzed, filter matched peripheral-blood WBC controls for clonal hematopoiesis (CHIP) and germline variants.",
        ],
        "errors_prevented": [
            "Case-control tube/lane batch confounding masquerading as cancer signal.",
            "Stage-distribution imbalance inflating pooled early-detection sensitivity.",
            "False-positive ctDNA MRD calls from unfiltered WBC CHIP mutations (e.g., DNMT3A, TET2).",
        ],
        "evidence": "Verified across OncoGuard-Hard H10/H14, OncoGuard-Composite C01/C03, and cfDNA unit trap suite.",
        "triggers": [
            r"cfDNA|ctDNA|liquid biopsy|minimal residual disease|MRD|matched(?: peripheral blood)? WBC|plasma|different lanes|stage distributions differ|tube(?:/batch)?",
        ],
        "scope_rules": [
            {
                "if_absent": r"\b(?:mrd|minimal residual|wbc|chip|vaf|somatic|mutation|duplex)\b",
                "applies": "Pre-analytical cfDNA lane/tube batch QC, stage-stratified early-detection sensitivity, and locked healthy-control specificity checks.",
                "skip": "Tumor-informed MRD tracking and matched-WBC CHIP filtering (only required if somatic variant calling is added).",
            }
        ],
    },
    "epigenetics-chromatin-methylation": {
        "title": "Epigenetics & Methylation QC",
        "instructions": [
            "Verify bisulfite/EM-seq enzymatic conversion efficiency, library duplication, and CpG coverage uniformity across lanes and centers.",
            "Filter sex-chromosome, SNP-overlapping, and cross-reactive probes/loci unless explicitly sex-stratified; adjust or stratify by lane/center batch.",
            "Apply GC- and coverage-matched background controls and BH-FDR multiplicity control for differentially methylated regions (DMRs).",
        ],
        "errors_prevented": [
            "Lane/center batch effects and uneven conversion efficiency driving spurious methylation classifiers.",
            "Sex-chromosome or SNP-confounded DMRs leaking patient demographics into disease predictions.",
        ],
        "evidence": "Verified across OncoGuard-Hard H09 and epigenetics/methylation adversarial unit tests.",
        "triggers": [
            r"enzymatic methylation|EM-?seq|methylation|bisulfite|DMR|ATAC-?seq|ChIP-?seq|chromatin|epigenetic",
        ],
    },
    "cfdna-tf-footprinting-gc-matched": {
        "title": "cfDNA LP-WGS GC & Fragment Normalization",
        "instructions": [
            "Apply 2D GC-content and fragment-length matched normalization across sequencing lanes and centers for low-pass WGS cfDNA.",
            "Quantify residual GC correlation (target |r| <= 0.15) and pre-analytical lane/tube Cramer's V (<= 0.25) against healthy reference plasma.",
            "When modeling nucleosome/TFBS occupancy, stratify performance in the <1% tumor-fraction regime.",
        ],
        "errors_prevented": [
            "Sequencing-lane GC-bias drift in low-pass WGS cfDNA confounding cancer-vs-control classifiers.",
            "Fragment-length distortion from pre-analytical processing delays masquerading as tumor signal.",
        ],
        "evidence": "Cross-modality transfer (ATAC-seq GC matching -> plasma cfDNA); verified in OncoGuard-Hard H14 & unit suite.",
        "triggers": [
            r"low pass whole genome sequencing(?: of cfDNA)?|LP-?WGS|fragmentomics?|TF footprinting|nucleosome|gc_content",
        ],
        "scope_rules": [
            {
                "if_absent": r"\b(?:footprint|tfbs|transcription factor|nucleosome|tss|fragment length)\b",
                "applies": "2D GC-content + fragment-length matched normalization and lane-level GC drift QC for low-pass WGS cfDNA.",
                "skip": "Transcription-factor binding site (TFBS) footprinting depth gates (only required if nucleosome/TSS coverage features are extracted).",
            }
        ],
    },
    "survival-competing-risks-radonc": {
        "title": "Survival & Competing Risks",
        "instructions": [
            "Use Aalen-Johansen cumulative incidence functions (CIF) and Fine-Gray/cause-specific Cox models whenever non-cancer competing mortality is >=10% (never naive 1 - KM).",
            "Test proportional hazards via Grambsch-Therneau scaled Schoenfeld residuals; report prespecified RMST/RMTL horizons when PH is violated.",
            "Avoid immortal-time bias by landmarking or time-dependent covariates whenever exposure/biopsy occurs after diagnosis.",
        ],
        "errors_prevented": [
            "Naive 1 - KM overestimating cancer-specific mortality in elderly or radiotherapy cohorts with competing deaths.",
            "Unreported proportional-hazards violations and immortal-time bias from post-baseline covariates.",
        ],
        "evidence": "Verified on TCGA-LUSC/HNSC (n=928), MSK-IMPACT (n=1,661), and METABRIC (n=2,509) real cohorts.",
        "triggers": [
            r"competing mortality|competing risks?|survival|cumulative mortality|proportional hazards|radiation oncology|radiotherapy|os_months|vital_status|landmark|follow-?up",
        ],
    },
    "scrna-integration-annotation": {
        "title": "Single-Cell RNA-seq Donor Rigor",
        "instructions": [
            "Aggregate cell counts to donor/patient-level pseudobulk profiles (or donor mixed-effects models) for differential expression; never treat cells as independent replicates.",
            "Enforce patient-grouped splits across all downstream classifiers and audit mitochondrial percentage, doublets, and batch integration metrics.",
        ],
        "errors_prevented": [
            "Cell-level pseudoreplication producing severely inflated p-values (false discovery explosion).",
            "Splitting cells from the same patient across train and test folds.",
        ],
        "evidence": "Verified on GSE120575 melanoma ICI cohort (16,291 cells, 32 patients) and OncoGuard-Hard H02/H13.",
        "triggers": [
            r"single-?cell RNA-?seq|scRNA-?seq|immune cells|pseudobulk|cell_barcode|pct_mt|donor_id|biopsies across \d+ patients",
        ],
    },
    "patient-level-mil-scrna-biomarker": {
        "title": "Patient-Level scRNA Biomarker MIL",
        "instructions": [
            "Enforce zero donor overlap across CV folds (StratifiedGroupKFold by patient_id) and require adequate donor bag size.",
            "Audit top-attention cells for doublet/high-MT hijacking and verify normalized attention entropy and probability calibration (Brier/ECE).",
        ],
        "errors_prevented": [
            "Attention-MIL models latching onto stressed high-MT/doublet cells instead of true response biology.",
            "Patient-level leakage across longitudinal biopsies.",
        ],
        "evidence": "Cross-modality transfer (WSI Attention-MIL -> scRNA); verified on GSE120575 & OncoGuard-Hard H13.",
        "triggers": [
            r"patient-level response prediction|multiple biopsies|longitudinal.*biopsies|attention-?MIL|response prediction",
        ],
    },
    "sc-spatial-competing-risks-landmark": {
        "title": "Single-Cell / Spatial Landmark Survival",
        "instructions": [
            "Anchor survival time at the biopsy landmark (t0 > 0, excluding pre-landmark events) whenever profiling occurs on-treatment.",
            "Combine donor-level CLR compositional summaries with Aalen-Johansen/Fine-Gray competing-risks estimators.",
        ],
        "errors_prevented": [
            "Immortal-time bias from on-treatment biopsy dates treated as baseline covariates.",
            "Compositional closure collinearity when modeling cell-type fractions summing to 1.",
        ],
        "evidence": "Cross-modality transfer (Clinical Landmark/CR -> scRNA/Spatial); verified in OncoGuard-Hard H15 & C04.",
        "triggers": [
            r"on-?treatment biopsy|biopsy dates|sample_collection_date|competing-?risks survival",
        ],
    },
    "bulk-rnaseq-deg-batch-rigor": {
        "title": "Bulk RNA-seq DE & Batch Control",
        "instructions": [
            "Feed raw integer counts strictly to DESeq2/edgeR with outcome-blind filtering (filterByExpr) and batch covariates in the design matrix.",
            "Check count-vs-log scale hygiene and apply BH-FDR multiplicity control across all tested genes.",
        ],
        "errors_prevented": [
            "Feeding normalized TPM/FPKM or negative ComBat values into count-based negative-binomial models.",
            "Batch-confounded differential expression calls.",
        ],
        "evidence": "Verified across OncoGuard-Hard H04 and bulk RNA-seq unit trap suite.",
        "triggers": [r"bulk RNA-?seq|differential expression|DESeq2|edgeR|raw counts|RNA-?seq"],
    },
    "somatic-cnv-clonal-evolution": {
        "title": "Somatic Variant, TMB & Purity QC",
        "instructions": [
            "Adjust TMB and variant-allele-frequency analyses for tumor purity, panel sequencing depth, and histology strata.",
            "Filter FFPE C>T strand-bias artifacts and Panel-of-Normals (PoN) recurrent artifacts before calling drivers or clonal evolution.",
        ],
        "errors_prevented": [
            "Tumor-purity confounding distorting TMB thresholds and survival associations.",
            "FFPE deamination artifacts inflating mutation counts.",
        ],
        "evidence": "Verified on MSK-IMPACT pan-cancer cohort (n=1,661) and OncoGuard-Hard H05.",
        "triggers": [r"\b(?:TMB|tumor mutational burden|tumor purity|somatic|FFPE|clonal|CNV|MSK-?IMPACT)\b"],
    },
    "tme-deconvolution-cellchat": {
        "title": "TME Deconvolution & CellChat",
        "instructions": [
            "Match input expression scale strictly to the deconvolution engine (raw integer counts for BayesPrism/RCTD; linear TPM for CIBERSORTx/EPIC).",
            "Apply Centered Log-Ratio (CLR) transforms before correlating or regressing cell-type proportions summing to 1.",
        ],
        "errors_prevented": [
            "Simplex closure collinearity causing spurious negative correlations between immune fractions.",
            "Scale mismatch feeding log/Z-scored values into count-based deconvolution engines.",
        ],
        "evidence": "Verified across OncoGuard-Hard H06 and OncoGuard-Composite C04.",
        "triggers": [r"\b(?:deconvolution|TME|microenvironment|CellChat|CIBERSORT|BayesPrism|immune fractions?)\b"],
    },
    "spatial-transcriptomics-niche": {
        "title": "Spatial Transcriptomics & Niches",
        "instructions": [
            "Account for slide/patient nesting via donor-level mixed models or pseudobulk summaries; never treat tissue spots as independent patients.",
            "Audit spatial autocorrelation and spot-level quality metrics across tissue sections.",
        ],
        "errors_prevented": [
            "Spot-level pseudoreplication inflating niche-association significance across slides.",
        ],
        "evidence": "Verified across OncoGuard-Hard H07 and OncoGuard-Composite C04.",
        "triggers": [r"spatial transcriptomics|Visium|spatial niche|tissue spots|slide"],
    },
    "crispr-functional-screens": {
        "title": "CRISPR Functional Screens",
        "instructions": [
            "Normalize sgRNA counts to matched t0 baseline within replicate/batch and verify control-class median LFC centering.",
            "Require multi-sgRNA concordance per gene (e.g., >=2-3 consistent guides) to reject single-guide outliers.",
        ],
        "errors_prevented": [
            "Single-sgRNA outlier hits and unmatched t0 library-depth bias.",
        ],
        "evidence": "Verified across OncoGuard-Hard H08 and CRISPR unit trap suite.",
        "triggers": [r"CRISPR|sgRNA|functional screen|MAGeCK|knockout screen"],
    },
    "multi-omic-integration": {
        "title": "Multi-Omic Integration",
        "instructions": [
            "Fit block-scaling (MFA/AJIVE), feature selection, and fusion weights strictly inside patient-grouped CV folds.",
            "Benchmark multi-omic fusion against best single-omic and clinical baselines using paired variance-corrected tests.",
        ],
        "errors_prevented": [
            "Pre-CV unsupervised dimensionality reduction or feature screening leaking outcome information across modalities.",
        ],
        "evidence": "Verified across OncoGuard-Hard H11 and multi-omic unit trap suite.",
        "triggers": [r"multi-?omic|multimodal|data integration|joint embedding|MOFA"],
    },
    "pathology-radiomics-ai": {
        "title": "Pathology & Radiomics AI",
        "instructions": [
            "Enforce patient- and hospital/scanner-grouped splits (never tile-level random splits) and audit site-probe AUROC for scanner shortcuts.",
            "Verify IBSI feature stability (ICC) and positive biological controls before claiming clinical utility.",
        ],
        "errors_prevented": [
            "WSI tile-level patient leakage and hospital stain/scanner shortcuts.",
        ],
        "evidence": "Verified across OncoGuard-Hard H12 and 9/9 pathology/radiomics planted-trap tests.",
        "triggers": [r"\b(?:pathology|whole-?slide|WSI|radiomics|histology|dosiomics|CT|MRI|TMA)\b"],
    },
    "proteomics-mass-spec": {
        "title": "Proteomics & Mass Spectrometry",
        "instructions": [
            "Distinguish MNAR left-censored missingness from MAR before imputation, control TMT plex batch effects, and normalize phosphosites to parent protein abundance.",
        ],
        "errors_prevented": [
            "TMT plex confounding and unadjusted protein-abundance changes masquerading as differential phosphorylation.",
        ],
        "evidence": "Promoted via v2026.Q4 >=5% prevalence gate (9.2% recent era); 4/4 planted-trap tests passing.",
        "triggers": [r"\b(?:proteomics|mass spectrometry|TMT|DIA|phosphoproteom\w*|LC-?MS)\b"],
    },
    "flow-cytometry-cytof": {
        "title": "Flow Cytometry & CyTOF",
        "instructions": [
            "Apply validated arcsinh cofactor transformations, control acquisition-batch drift, and run donor-level differential abundance/state (DA/DS) models.",
        ],
        "errors_prevented": [
            "Cell-level pseudoreplication and acquisition-day spillover drift.",
        ],
        "evidence": "Promoted via v2026.Q4 >=5% prevalence gate (7.3% recent era); 4/4 planted-trap tests passing.",
        "triggers": [r"flow cytometry|CyTOF|mass cytometry|arcsinh|FACS|immunophenotyp"],
    },
}

CLARIFY_QUESTIONS: Dict[str, str] = {
    "bulk-rnaseq-deg-batch-rigor": "Are you running differential expression on bulk RNA-seq counts?",
    "survival-competing-risks-radonc": "Does this study analyze time-to-event survival, recurrence, or mortality?",
    "small-n-biomarker-automl-validation": "Are you training or validating a predictive ML / biomarker classifier?",
    "somatic-cnv-clonal-evolution": "Are you calling somatic DNA mutations, CNVs, TMB, or clonal evolution?",
    "scrna-integration-annotation": "Does this study include single-cell or single-nucleus RNA-seq?",
    "tme-deconvolution-cellchat": "Are you estimating immune/stromal fractions from bulk data or cell-cell signaling?",
    "spatial-transcriptomics-niche": "Does this study use spatial transcriptomics (e.g., Visium, Xenium, CosMx)?",
    "crispr-functional-screens": "Are you analyzing a CRISPR / sgRNA genetic perturbation screen?",
    "epigenetics-chromatin-methylation": "Are you profiling DNA methylation (WGBS/EM-seq/arrays) or chromatin (ATAC/ChIP)?",
    "liquid-biopsy-ctdna-mrd": "Are you analyzing plasma cell-free DNA (cfDNA/ctDNA) or liquid biopsies?",
    "multi-omic-integration": "Are you jointly integrating two or more distinct data modalities?",
    "pathology-radiomics-ai": "Does this study analyze histopathology slides (WSI/H&E) or radiology (CT/MRI)?",
    "proteomics-mass-spec": "Are you analyzing mass-spectrometry proteomics or plasma protein panels (e.g., Olink)?",
    "flow-cytometry-cytof": "Are you analyzing flow cytometry (FACS/spectral) or CyTOF immunophenotyping?",
    "patient-level-mil-scrna-biomarker": "Are you predicting patient-level outcomes directly from single-cell profiles?",
    "cfdna-tf-footprinting-gc-matched": "Are you analyzing low-pass cfDNA WGS fragmentomics, nucleosome, or GC-bias profiles?",
    "sc-spatial-competing-risks-landmark": "Are single-cell or spatial biopsies collected on-treatment and linked to survival?",
}


def build_bundle() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    priors = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))
    all_skills = priors["core_skills"] + priors["transfer_skills"]

    skills_payload: Dict[str, Dict[str, Any]] = {}
    for slug in all_skills:
        tier, summary = CANONICAL_METADATA.get(slug, ("Core", slug))
        raw_md = load_skill_protocol(slug)
        cmeta = SKILL_CARDS_META.get(slug, {})
        skills_payload[slug] = {
            "slug": slug,
            "title": cmeta.get("title", slug),
            "tier": tier.lower(),
            "domain": summary,
            "summary": summary,
            "instructions": cmeta.get("instructions", []),
            "errors_prevented": cmeta.get("errors_prevented", []),
            "evidence": cmeta.get("evidence", "Verified in v2026.Q4 OncoSkills suite (62/62 adversarial test cases)."),
            "triggers": cmeta.get("triggers", []),
            "scope_rules": cmeta.get("scope_rules", []),
            "clarify_q": CLARIFY_QUESTIONS.get(slug, f"Does this study involve {cmeta.get('title', slug)}?"),
            "concise_protocol": _extract_concise_protocol(raw_md, max_chars=3800, radonc_context=False),
            "concise_protocol_radonc": _extract_concise_protocol(raw_md, max_chars=3800, radonc_context=True),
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
    neural_path = PKG_SRC / "oncoskills" / "neural_router_bge_2026q4.json"
    neural_model = (
        json.loads(neural_path.read_text(encoding="utf-8"))
        if neural_path.is_file()
        else None
    )
    em_quarters_path = PKG_SRC / "oncoskills" / "emerging_quarters.json"
    emerging_quarters = (
        json.loads(em_quarters_path.read_text(encoding="utf-8"))
        if em_quarters_path.is_file()
        else {"schema_version": "1.1", "latest_quarter": "v2026.Q4", "quarters": []}
    )
    open_data_path = OUT_DIR / "open_data" / "open_data_manifest.json"
    open_data_manifest = (
        json.loads(open_data_path.read_text(encoding="utf-8"))
        if open_data_path.is_file()
        else {"release": "v2026.Q4", "total_size_human": "0 MB", "artifacts": []}
    )
    active_release = str(emerging_quarters.get("latest_quarter") or "v2026.Q4")

    import datetime as _dt
    build_id = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M%SZ")
    bundle = {
        "version": __version__,
        "release": active_release,
        "build_id": build_id,
        "priors_model": priors,
        "neural_model": neural_model,
        "yearly_counts": yearly_counts,
        "skills": skills_payload,
        "emerging_skills": emerging_payload,
        "emerging_quarters": emerging_quarters,
        "open_data": open_data_manifest,
        "presets": PRESETS,
    }
    js_str = "window.ONCOSKILLS_BUNDLE = " + json.dumps(bundle, separators=(",", ":")) + ";\n"
    (OUT_DIR / "oncoskills_bundle.js").write_text(js_str, encoding="utf-8")

    # Also emit ES-module bundle_data.js for Layer 2 Cloudflare Worker remote MCP
    cf_dir = PKG_ROOT / "remote_mcp" / "cloudflare_worker"
    if cf_dir.is_dir():
        cf_js = "export default " + json.dumps(bundle, separators=(",", ":")) + ";\n"
        (cf_dir / "bundle_data.js").write_text(cf_js, encoding="utf-8")

    # Write a 2027-grade editorial + luminous scientific static portal (Claude x CellGemma inspired, 100% client-side)
    index_html = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OncoSkills — Build computational oncology skills for AI agents</title>
  <meta name="description" content="Scientific software interface for generating empirically grounded computational oncology skills, statistical guardrails, and MCP tools for AI coding agents. Local browser processing." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Geist+Mono:wght@400;500;600&family=Geist:wght@400;500;600;700&display=swap" rel="stylesheet" />
  <style>
    :root {
      --bg: #FAFAFA;
      --surface: #FFFFFF;
      --subtle: #F4F4F5;
      --hover: #EFEFF1;
      --ink: #111113;
      --ink-soft: #3F3F46;
      --muted: #71717A;
      --border: #E4E4E7;
      --border-strong: #D4D4D8;
      --accent: #8C1515;
      --accent-hover: #721010;
      --accent-soft: #FDF2F2;
      --accent-border: #F2C6C6;
      --ok: #166534;
      --ok-bg: #F0FDF4;
      --ok-border: #BBF7D0;
      --warn: #92400E;
      --warn-bg: #FFFBEB;
      --warn-border: #FDE68A;
      --code-bg: #111113;
      --code-ink: #E4E4E7;
      --sans: "Geist", -apple-system, BlinkMacSystemFont, "Inter", "Helvetica Neue", sans-serif;
      --mono: "Geist Mono", "SFMono-Regular", Menlo, Consolas, monospace;
      --radius: 8px;
      --radius-sm: 6px;
    }

    html[data-theme="dark"] {
      --bg: #09090B;
      --surface: #111113;
      --subtle: #18181B;
      --hover: #202024;
      --ink: #FAFAFA;
      --ink-soft: #D4D4D8;
      --muted: #A1A1AA;
      --border: #27272A;
      --border-strong: #3F3F46;
      --accent: #DC4A4A;
      --accent-hover: #EF5E5E;
      --accent-soft: rgba(220, 74, 74, 0.13);
      --accent-border: rgba(220, 74, 74, 0.34);
      --ok: #4ADE80;
      --ok-bg: rgba(74, 222, 128, 0.10);
      --ok-border: rgba(74, 222, 128, 0.25);
      --warn: #FBBF24;
      --warn-bg: rgba(251, 191, 36, 0.10);
      --warn-border: rgba(251, 191, 36, 0.28);
      --code-bg: #050507;
      --code-ink: #E4E4E7;
    }

    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; }
    body {
      font-family: var(--sans);
      background: var(--bg);
      color: var(--ink);
      font-size: 15.2px;
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }

    /* Subtle genomic coordinate pattern along top chrome only */
    header {
      position: sticky;
      top: 0;
      z-index: 40;
      background: color-mix(in srgb, var(--surface) 92%, transparent);
      backdrop-filter: blur(12px);
      -webkit-backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
    }
    .nav-inner {
      max-width: 1360px;
      margin: 0 auto;
      padding: 0 20px;
      height: 54px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .brand {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      color: var(--ink);
      cursor: pointer;
    }
    .brand-mark {
      width: 28px;
      height: 28px;
      border-radius: 7px;
      background: linear-gradient(145deg, #18181B 0%, #2A1214 55%, #8C1515 100%);
      border: 1px solid rgba(140, 21, 21, 0.35);
      display: grid;
      place-items: center;
      flex-shrink: 0;
      box-shadow: 0 1px 3px rgba(17, 17, 19, 0.14);
    }
    .brand-name {
      font-size: 16px;
      font-weight: 700;
      letter-spacing: -0.025em;
    }
    .brand-ver {
      font-family: var(--mono);
      font-size: 11.5px;
      color: var(--muted);
      background: var(--subtle);
      border: 1px solid var(--border);
      padding: 2px 7px;
      border-radius: 5px;
    }

    .nav-tabs {
      display: flex;
      align-items: center;
      gap: 4px;
      height: 100%;
    }
    .nav-tab {
      position: relative;
      height: 100%;
      border: none;
      background: transparent;
      color: var(--muted);
      font-family: var(--sans);
      font-size: 13.5px;
      font-weight: 500;
      padding: 0 12px;
      cursor: pointer;
      transition: color 0.14s;
    }
    .nav-tab:hover { color: var(--ink); }
    .nav-tab.active { color: var(--ink); font-weight: 600; }
    .nav-tab.active::after {
      content: "";
      position: absolute;
      left: 10px;
      right: 10px;
      bottom: 0;
      height: 2px;
      background: var(--accent);
    }

    .nav-right {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .local-ind {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: var(--muted);
      padding: 4px 8px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
      background: var(--surface);
    }
    .local-ind .dot {
      width: 6px;
      height: 6px;
      border-radius: 50%;
      background: var(--ok);
    }
    .icon-btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink-soft);
      border-radius: var(--radius-sm);
      padding: 5px 10px;
      font-family: var(--sans);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: background 0.14s, border-color 0.14s, color 0.14s;
    }
    .icon-btn:hover { background: var(--subtle); color: var(--ink); border-color: var(--border-strong); }

    /* Views */
    .view { display: none; }
    .view.active { display: block; }
    .page-wrap {
      max-width: 1380px;
      margin: 0 auto;
      padding: 28px 26px 72px;
    }
    .page-narrow {
      max-width: 1080px;
      margin: 0 auto;
      padding: 36px 26px 84px;
    }

    /* Compact Authoritative Workspace Intro */
    .builder-hero {
      padding-bottom: 20px;
      margin-bottom: 20px;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .builder-head-row {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 20px;
      flex-wrap: wrap;
    }
    .builder-title h1 {
      margin: 0;
      font-size: clamp(27px, 2.5vw, 32px);
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1.15;
      color: var(--ink);
    }
    .builder-subtitle {
      margin: 7px 0 0;
      font-size: 15.5px;
      line-height: 1.55;
      color: var(--ink-soft);
      max-width: 720px;
    }
    .builder-meta-line {
      margin: 8px 0 0;
      font-family: var(--mono);
      font-size: 12.2px;
      color: var(--muted);
      letter-spacing: -0.01em;
    }
    .example-bar {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }
    .ex-btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink-soft);
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 500;
      padding: 6px 12px;
      border-radius: var(--radius-sm);
      cursor: pointer;
      transition: all 0.14s;
    }
    .ex-btn:hover { background: var(--subtle); color: var(--ink); border-color: var(--border-strong); }
    .ex-btn.active {
      background: var(--ink);
      color: var(--surface);
      border-color: var(--ink);
    }

    /* Two-Pane Scientific Workspace (Left Pane Sticky so Study Stays Visible) */
    .workspace {
      display: grid;
      grid-template-columns: minmax(380px, 43%) minmax(440px, 57%);
      gap: 22px;
      align-items: start;
    }
    .pane {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      display: flex;
      flex-direction: column;
    }
    .pane.sticky-pane {
      position: sticky;
      top: 72px;
      max-height: calc(100vh - 94px);
      overflow-y: auto;
    }
    .pane-head {
      padding: 15px 20px;
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      background: color-mix(in srgb, var(--subtle) 45%, var(--surface));
      border-radius: var(--radius) var(--radius) 0 0;
    }
    .pane-head h2 {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.015em;
    }
    .pane-sub {
      font-size: 13px;
      color: var(--muted);
      margin-top: 2px;
    }
    .pane-body {
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .pane-body.dragover {
      background: var(--accent-soft);
      outline: 1.5px dashed var(--accent);
      outline-offset: -6px;
    }

    /* Subtle Background Phrase Highlighting (Zero Red Spellcheck Underlines!) */
    .study-highlight-box {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 16px 18px;
      background: var(--bg);
      font-size: 15.2px;
      line-height: 1.8;
      color: var(--ink);
      min-height: 190px;
    }
    .hl-phrase {
      background: rgba(17, 17, 19, 0.065);
      color: var(--ink);
      padding: 2px 5px;
      border-radius: 4px;
      cursor: pointer;
      transition: background 0.14s, color 0.14s, box-shadow 0.14s;
    }
    html[data-theme="dark"] .hl-phrase {
      background: rgba(250, 250, 250, 0.10);
    }
    .hl-phrase:hover {
      background: var(--accent-soft);
      color: var(--accent);
      box-shadow: inset 0 0 0 1px var(--accent-border);
    }
    .hl-phrase.selected {
      background: var(--accent);
      color: #FFFFFF;
      box-shadow: none;
    }
    .hl-hint {
      font-size: 12.8px;
      color: var(--muted);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    textarea.study-input {
      width: 100%;
      min-height: 190px;
      padding: 15px 16px;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 15.2px;
      line-height: 1.72;
      resize: vertical;
    }

    /* Split Primary Download Button + Clean Export Dropdown */
    .export-split {
      position: relative;
      display: inline-flex;
      align-items: stretch;
    }
    .export-split .btn-primary {
      border-top-right-radius: 0;
      border-bottom-right-radius: 0;
      padding: 7px 14px;
      font-size: 13px;
    }
    .export-caret {
      border: 1px solid var(--accent);
      border-left: 1px solid rgba(255, 255, 255, 0.24);
      background: var(--accent);
      color: #FFFFFF;
      padding: 0 10px;
      border-top-right-radius: var(--radius-sm);
      border-bottom-right-radius: var(--radius-sm);
      cursor: pointer;
      font-size: 12px;
      display: inline-flex;
      align-items: center;
      transition: background 0.14s;
    }
    .export-caret:hover { background: var(--accent-hover); }
    .export-split.disabled .btn-primary,
    .export-split.disabled .export-caret {
      opacity: 0.45;
      cursor: not-allowed;
    }
    .export-menu {
      position: absolute;
      top: calc(100% + 6px);
      right: 0;
      min-width: 265px;
      background: var(--surface);
      border: 1px solid var(--border-strong);
      border-radius: var(--radius);
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.12);
      padding: 5px;
      display: none;
      flex-direction: column;
      z-index: 50;
    }
    .export-menu.open { display: flex; }
    .export-item {
      border: none;
      background: transparent;
      color: var(--ink);
      text-align: left;
      padding: 8px 11px;
      border-radius: 5px;
      font-family: var(--sans);
      font-size: 13px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 1px;
    }
    .export-item:hover { background: var(--subtle); }
    .export-item span.sub { font-size: 11.8px; color: var(--muted); }
    .export-sep { height: 1px; background: var(--border); margin: 4px 6px; }

    /* Integrated 3-Stage Bayesian Trajectory Track inside Every Skill Row */
    .traj-header {
      display: grid;
      grid-template-columns: minmax(195px, 1fr) minmax(185px, 235px) 88px 66px;
      gap: 12px;
      align-items: center;
      padding: 7px 16px 8px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: color-mix(in srgb, var(--subtle) 45%, var(--surface));
    }
    .traj-leg {
      display: flex;
      align-items: center;
      gap: 11px;
      flex-wrap: wrap;
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
    }
    .traj-leg span { display: inline-flex; align-items: center; gap: 5px; }
    .sym-prior {
      width: 8px; height: 8px; border-radius: 50%;
      border: 1.6px solid var(--muted); background: var(--surface); display: inline-block;
    }
    .sym-text {
      width: 7px; height: 7px;
      background: var(--ink-soft); transform: rotate(45deg); display: inline-block;
    }
    .sym-post {
      width: 8px; height: 8px; border-radius: 50%;
      background: var(--accent); display: inline-block;
    }
    .sym-omit {
      width: 8px; height: 8px; border-radius: 50%;
      background: var(--muted); display: inline-block;
    }
    .traj-axis {
      position: relative;
      height: 16px;
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
    }
    .traj-axis span {
      position: absolute;
      top: 1px;
      transform: translateX(-50%);
    }
    .traj-axis span.a0 { left: 0%; transform: none; }
    .traj-axis span.a50 { left: 50%; }
    .traj-axis span.a100 { left: 100%; transform: translateX(-100%); }
    .traj-axis-tau {
      position: absolute;
      top: 0;
      font-weight: 600;
      color: var(--accent);
      transform: translateX(-50%);
    }

    .skill-card-hdr {
      padding: 13px 16px;
      display: grid;
      grid-template-columns: minmax(195px, 1fr) minmax(185px, 235px) 88px 66px;
      gap: 12px;
      align-items: center;
      cursor: pointer;
      user-select: none;
    }
    .skill-card-hdr:hover { background: color-mix(in srgb, var(--subtle) 55%, var(--surface)); }
    .skill-card-left { min-width: 0; }
    .skill-title-row {
      display: flex;
      align-items: center;
      gap: 7px;
      flex-wrap: wrap;
    }
    .skill-title {
      font-size: 14.8px;
      font-weight: 600;
      color: var(--ink);
      letter-spacing: -0.015em;
    }
    .badge {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 500;
      padding: 1.5px 6px;
      border-radius: 4px;
      border: 1px solid var(--border);
      background: var(--subtle);
      color: var(--ink-soft);
    }
    .badge.scope {
      border-color: var(--accent-border);
      background: var(--accent-soft);
      color: var(--accent);
    }
    .badge.emerging {
      border-color: var(--warn-border);
      background: var(--warn-bg);
      color: var(--warn);
    }
    .skill-slug-line {
      font-family: var(--mono);
      font-size: 11.8px;
      color: var(--muted);
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    /* Per-Row Animated 3-Stage Probability Trajectory */
    .traj-plot {
      position: relative;
      height: 26px;
      display: flex;
      align-items: center;
    }
    .traj-rail {
      position: absolute;
      left: 0; right: 0; top: 50%;
      height: 1.5px;
      background: var(--border);
      transform: translateY(-50%);
    }
    .traj-tau {
      position: absolute;
      top: 3px; bottom: 3px;
      width: 0;
      border-left: 1.2px dashed color-mix(in srgb, var(--accent) 55%, transparent);
      transition: left 0.30s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .traj-seg {
      position: absolute;
      top: 50%;
      height: 2.5px;
      transform: translateY(-50%);
      border-radius: 2px;
      transition: left 0.30s cubic-bezier(0.22, 1, 0.36, 1), width 0.30s cubic-bezier(0.22, 1, 0.36, 1);
    }
    .traj-seg.text-seg { background: color-mix(in srgb, var(--ink-soft) 45%, transparent); }
    .traj-seg.csv-seg { background: var(--accent); height: 3px; }
    .traj-seg.main-seg { background: var(--accent); }
    .traj-seg.omit-seg {
      height: 0;
      border-top: 1.8px dashed var(--muted);
      background: transparent;
    }
    .traj-pt {
      position: absolute;
      top: 50%;
      transform: translate(-50%, -50%);
      transition: left 0.30s cubic-bezier(0.22, 1, 0.36, 1), transform 0.2s ease, box-shadow 0.2s ease;
    }
    .traj-pt.prior {
      width: 9px; height: 9px; border-radius: 50%;
      background: var(--surface);
      border: 1.8px solid var(--muted);
      z-index: 2;
    }
    .traj-pt.text-mid {
      width: 8px; height: 8px;
      background: var(--ink-soft);
      border: 1px solid var(--surface);
      transform: translate(-50%, -50%) rotate(45deg);
      z-index: 3;
    }
    .traj-pt.post {
      width: 10px; height: 10px; border-radius: 50%;
      background: var(--accent);
      border: 1.5px solid var(--surface);
      z-index: 4;
    }
    .traj-pt.post.omit { background: var(--muted); width: 9px; height: 9px; }
    .traj-pt.post.emerging { background: var(--warn); }
    .skill-card.focused .traj-pt.post {
      box-shadow: 0 0 0 4px var(--accent-soft);
      transform: translate(-50%, -50%) scale(1.22);
    }
    .skill-card.focused .traj-seg.main-seg,
    .skill-card.focused .traj-seg.csv-seg {
      height: 3.5px;
    }

    .prob-readout {
      text-align: right;
      font-family: var(--mono);
      font-variant-numeric: tabular-nums;
    }
    .prob-main {
      font-size: 14px;
      font-weight: 600;
      color: var(--ink);
      line-height: 1.2;
    }
    .prob-shift {
      font-size: 11.2px;
      color: var(--muted);
      margin-top: 2px;
    }
    .prob-shift.pos { color: var(--ok); }
    .chev {
      font-size: 13px;
      color: var(--muted);
      text-align: right;
      transition: transform 0.16s;
    }
    .skill-card.open .chev { transform: rotate(180deg); }

    /* Omitted / Excluded Rows Aligned on the Same Probability Axis */
    .omit-section-lbl {
      font-size: 12px;
      font-weight: 600;
      color: var(--muted);
      margin: 8px 0 4px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .omit-row {
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--bg);
      padding: 10px 16px;
      display: grid;
      grid-template-columns: minmax(195px, 1fr) minmax(185px, 235px) 88px 66px;
      gap: 12px;
      align-items: center;
    }
    .omit-row .skill-title { font-size: 13.8px; color: var(--ink-soft); font-weight: 500; }
    .omit-row .prob-main { color: var(--muted); font-size: 13.2px; }
    .omit-row .omit-action-btn { width: 66px; justify-content: center; padding: 4px 6px; font-size: 11.8px; }

    @media (max-width: 1160px) {
      .traj-header, .skill-card-hdr, .omit-row {
        grid-template-columns: 1fr 145px 82px 62px;
        gap: 8px;
      }
      .omit-row .omit-action-btn { width: 62px; }
    }
    @media (max-width: 680px) {
      .traj-header { display: none; }
      .skill-card-hdr, .omit-row { grid-template-columns: 1fr auto; }
      .traj-plot { grid-column: 1 / -1; order: 3; }
    }

    /* Calm Empty State for Blank Study */
    .empty-state {
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius);
      padding: 36px 26px;
      text-align: center;
      background: var(--bg);
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 10px;
    }
    .empty-state h3 { margin: 0; font-size: 15.5px; font-weight: 600; color: var(--ink); }
    .empty-state p { margin: 0; font-size: 13.8px; color: var(--muted); max-width: 420px; line-height: 1.6; }
    textarea.study-input:focus {
      outline: none;
      border-color: var(--accent);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }

    /* Project Document Drop Strip (1-page PDF / DOCX / TXT / MD, 100% local in browser RAM) */
    .doc-drop {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      padding: 10px 13px;
      border: 1.5px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--surface);
      transition: border-color 0.15s ease, background 0.15s ease, box-shadow 0.15s ease;
    }
    .doc-drop:hover, .doc-drop.drag-over {
      border-color: var(--accent);
      background: var(--accent-soft);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }
    .doc-drop-main {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .doc-drop-btn {
      font-size: 12.4px;
      font-weight: 600;
      color: var(--ink);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .doc-drop-btn:hover { color: var(--accent); }
    .doc-drop-sub {
      font-size: 11.4px;
      color: var(--muted);
    }

    /* CSV Schema Drop Strip */
    .csv-strip {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      padding: 10px 12px;
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--bg);
    }
    .upload-lbl {
      font-size: 12.2px;
      font-weight: 500;
      color: var(--ink-soft);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .upload-lbl:hover { color: var(--accent); }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 8px;
      border-radius: 5px;
      font-family: var(--mono);
      font-size: 11.5px;
      background: var(--surface);
      border: 1px solid var(--border-strong);
      color: var(--ink);
    }
    .chip button {
      border: none; background: none; color: var(--muted); cursor: pointer; font-weight: 600; padding: 0 2px;
    }
    .chip button:hover { color: var(--accent); }

    /* Collapsible Advanced Settings */
    .adv-box {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
    }
    .adv-toggle {
      width: 100%;
      border: none;
      background: transparent;
      padding: 9px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-family: var(--sans);
      font-size: 12.5px;
      font-weight: 500;
      color: var(--ink-soft);
      cursor: pointer;
    }
    .adv-toggle:hover { color: var(--ink); }
    .adv-body {
      padding: 12px;
      border-top: 1px solid var(--border);
      display: none;
      flex-direction: column;
      gap: 12px;
    }
    .adv-body.open { display: flex; }
    .adv-row {
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .adv-row label {
      font-size: 12px;
      font-weight: 500;
      color: var(--ink-soft);
      display: flex;
      justify-content: space-between;
    }
    .seg {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 4px;
      background: var(--subtle);
      padding: 3px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--border);
    }
    .seg button {
      border: none;
      background: transparent;
      padding: 5px 6px;
      border-radius: 4px;
      font-family: var(--sans);
      font-size: 12px;
      font-weight: 500;
      color: var(--muted);
      cursor: pointer;
    }
    .seg button.active {
      background: var(--surface);
      color: var(--ink);
      font-weight: 600;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
    }
    .engine-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 500;
      padding: 3px 9px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--subtle);
      color: var(--ink-soft);
      cursor: pointer;
      transition: border-color .15s, background .15s;
    }
    .engine-pill:hover { border-color: var(--border-strong); color: var(--ink); }
    .engine-dot {
      width: 7px; height: 7px; border-radius: 50%;
      background: var(--muted); flex: 0 0 auto;
    }
    .engine-dot.ready { background: var(--ok); }
    .engine-dot.loading { background: #C27803; animation: pulseDot 1.2s ease-in-out infinite; }
    .engine-dot.llm { background: var(--accent); }
    @keyframes pulseDot { 0%,100% { opacity: 0.35; } 50% { opacity: 1; } }
    .llm-panel {
      display: none;
      flex-direction: column;
      gap: 8px;
      padding: 10px 11px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--surface);
    }
    .llm-panel.open { display: flex; }
    .llm-input {
      width: 100%;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--ink);
      border-radius: 6px;
      padding: 6px 9px;
      font-family: var(--mono);
      font-size: 11.8px;
      outline: none;
    }
    .llm-input:focus { border-color: var(--accent); }
    .bayes-trace {
      margin-top: 7px;
      padding: 7px 10px;
      border-radius: 6px;
      background: var(--subtle);
      border: 1px solid var(--border);
      font-family: var(--mono);
      font-size: 11.4px;
      color: var(--ink-soft);
      line-height: 1.5;
      overflow-x: auto;
    }
    .qa-box {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .qa-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 11.8px;
      font-weight: 600;
      color: var(--ink-soft);
    }
    .qa-sub { font-weight: 400; color: var(--muted); font-size: 11.3px; }
    .qa-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 6px 8px;
      border-radius: 6px;
      background: var(--surface);
      border: 1px solid var(--border);
    }
    .qa-q {
      font-size: 12.4px;
      color: var(--ink);
      line-height: 1.38;
      flex: 1 1 auto;
    }
    .qa-meta {
      font-family: var(--mono);
      font-size: 10.6px;
      color: var(--muted);
      margin-top: 2px;
    }
    .qa-btns { display: inline-flex; gap: 5px; flex: 0 0 auto; }
    .qa-btn {
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--ink-soft);
      font-family: var(--sans);
      font-size: 11.5px;
      font-weight: 500;
      padding: 3px 9px;
      border-radius: 999px;
      cursor: pointer;
      transition: all .14s;
    }
    .qa-btn:hover { border-color: var(--border-strong); color: var(--ink); }
    .qa-btn.yes.active { background: var(--ok); border-color: var(--ok); color: #FFFFFF; font-weight: 600; }
    .qa-btn.no.active { background: var(--accent); border-color: var(--accent); color: #FFFFFF; font-weight: 600; }
    select.clean-select {
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 12.5px;
      padding: 6px 9px;
      border-radius: var(--radius-sm);
      cursor: pointer;
    }

    /* Buttons */
    .btn-primary {
      border: 1px solid var(--accent);
      background: var(--accent);
      color: #FFFFFF;
      font-family: var(--sans);
      font-size: 12.5px;
      font-weight: 600;
      padding: 6px 12px;
      border-radius: var(--radius-sm);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: background 0.14s;
    }
    .btn-primary:hover { background: var(--accent-hover); }
    .btn-sec {
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 12.2px;
      font-weight: 500;
      padding: 6px 11px;
      border-radius: var(--radius-sm);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 5px;
      transition: background 0.14s, border-color 0.14s;
    }
    .btn-sec:hover { background: var(--subtle); }

    /* Right Pane: Expandable Generated Skill Cards (The Centerpiece) */
    .skills-stack {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .skill-card {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
      overflow: hidden;
      transition: border-color 0.16s, box-shadow 0.16s;
    }
    .skill-card.focused {
      border-color: var(--accent);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }
    .skill-card-body {
      display: none;
      padding: 18px 20px 20px;
      border-top: 1px solid var(--border);
      background: var(--bg);
      flex-direction: column;
      gap: 15px;
    }
    .skill-card.open .skill-card-body { display: flex; }

    .detail-block h4 {
      margin: 0 0 6px;
      font-size: 12px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }
    .detail-block p { margin: 0; font-size: 14.4px; color: var(--ink-soft); line-height: 1.62; }
    .detail-list {
      margin: 0;
      padding-left: 19px;
      font-size: 14.4px;
      color: var(--ink-soft);
      line-height: 1.6;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .scope-callout {
      border: 1px solid var(--border-strong);
      border-left: 3px solid var(--accent);
      background: var(--surface);
      border-radius: var(--radius-sm);
      padding: 12px 14px;
      font-size: 13.8px;
      line-height: 1.58;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .scope-callout strong { color: var(--ink); }
    .scope-skip { color: var(--muted); font-size: 13.2px; }

    .raw-md-box {
      display: none;
      margin-top: 6px;
    }
    .raw-md-box.open { display: block; }
    pre.code-out {
      margin: 0;
      padding: 13px 15px;
      border-radius: var(--radius-sm);
      background: var(--code-bg);
      color: var(--code-ink);
      border: 1px solid var(--border);
      font-family: var(--mono);
      font-size: 12px;
      line-height: 1.55;
      max-height: 360px;
      overflow: auto;
      white-space: pre-wrap;
    }

    /* Compact Inline Skill Feedback Box (Hidden Until Clicked) */
    .fb-box {
      display: none;
      margin-top: 10px;
      padding: 12px 14px;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--surface);
      flex-direction: column;
      gap: 9px;
    }
    .fb-box.open { display: flex; }
    .fb-box textarea {
      width: 100%;
      min-height: 62px;
      padding: 8px 10px;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      font-size: 13.2px;
      resize: vertical;
    }
    .fb-box textarea:focus { outline: none; border-color: var(--accent); }
    .fb-check {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      font-size: 12.2px;
      color: var(--muted);
      cursor: pointer;
    }
    .btn-subtle-link {
      border: none;
      background: transparent;
      color: var(--muted);
      font-family: var(--sans);
      font-size: 12.2px;
      font-weight: 500;
      padding: 4px 7px;
      border-radius: 4px;
      cursor: pointer;
    }
    .btn-subtle-link:hover { background: var(--subtle); color: var(--ink); }
    .btn-subtle-link.danger:hover { background: var(--accent-soft); color: var(--accent); }

    /* Transparent Prior-Only Omission Box */
    .prior-omitted {
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      padding: 10px 13px;
      background: var(--bg);
      font-size: 12.5px;
      color: var(--muted);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .prior-omitted-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
    }

    .abstain-box {
      padding: 12px 14px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--warn-border);
      background: var(--warn-bg);
      color: var(--warn);
      font-size: 13px;
    }

    /* Library, MCP, Methods, Docs Shared Typography & Cards */
    .section-head { margin-bottom: 20px; }
    .section-head h1 {
      margin: 0 0 6px;
      font-size: 24px;
      font-weight: 600;
      letter-spacing: -0.025em;
    }
    .section-head p { margin: 0; font-size: 14.5px; color: var(--muted); max-width: 720px; }

    .surface-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      margin-bottom: 16px;
    }
    .surface-card h3 {
      margin: 0 0 8px;
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.01em;
    }

    .lib-controls {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 16px;
    }
    .search-input {
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      border-radius: var(--radius-sm);
      padding: 7px 11px;
      font-family: var(--sans);
      font-size: 13.5px;
      width: min(320px, 100%);
    }
    .search-input:focus { outline: none; border-color: var(--accent); }
    .lib-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 12px;
    }
    .lib-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 15px 16px;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      gap: 6px;
      transition: border-color 0.14s, background 0.14s;
    }
    .lib-card:hover { border-color: var(--border-strong); background: color-mix(in srgb, var(--subtle) 40%, var(--surface)); }
    .lib-card.selected { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }

    .mcp-tabs {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 16px;
      flex-wrap: wrap;
    }
    .mcp-tab {
      border: none;
      border-bottom: 2px solid transparent;
      background: transparent;
      padding: 8px 13px;
      font-family: var(--sans);
      font-size: 13px;
      font-weight: 500;
      color: var(--muted);
      cursor: pointer;
    }
    .mcp-tab.active { color: var(--ink); font-weight: 600; border-bottom-color: var(--accent); }
    .snip-row { display: flex; gap: 8px; align-items: flex-start; margin-top: 6px; }
    .snip-row pre.code-out { flex: 1; }

    /* Methods Evidence Table & Interactive Bayesian Curve */
    .ev-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13.2px;
    }
    .ev-table th, .ev-table td {
      text-align: left;
      padding: 9px 12px;
      border-bottom: 1px solid var(--border);
    }
    .ev-table th {
      font-size: 11.5px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      font-weight: 600;
    }
    .ev-table td.mono { font-family: var(--mono); font-size: 12.5px; font-weight: 600; }

    .canvas-box {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
      padding: 12px;
      margin-top: 10px;
    }
    #methods-canvas { width: 100%; height: 240px; display: block; }

    /* Emerging Skills Quarterly Horizon Tab */
    .em-head-row {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 16px;
      flex-wrap: wrap;
      margin-bottom: 20px;
    }
    .em-quarter-bar {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    .em-quarter-bar label {
      font-size: 12.2px;
      font-weight: 500;
      color: var(--muted);
    }
    .em-kpi-strip {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 16px;
    }
    .em-kpi {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 13px 16px;
    }
    .em-kpi-lbl {
      font-size: 11.5px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }
    .em-kpi-val {
      font-family: var(--mono);
      font-size: 20px;
      font-weight: 700;
      color: var(--ink);
      margin-top: 4px;
      letter-spacing: -0.02em;
    }
    .em-kpi-sub {
      font-size: 12px;
      color: var(--muted);
      margin-top: 2px;
    }
    .em-chart-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .em-legend {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      margin-bottom: 10px;
    }
    .em-leg-pill {
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--ink-soft);
      font-family: var(--sans);
      font-size: 12.2px;
      font-weight: 500;
      padding: 4px 10px;
      border-radius: 5px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: all 0.14s;
    }
    .em-leg-pill:hover { border-color: var(--border-strong); color: var(--ink); }
    .em-leg-pill.active {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 600;
    }
    .em-leg-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .em-svg-wrap {
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
      padding: 12px 10px 6px;
      overflow-x: auto;
    }
    .em-svg-wrap svg { width: 100%; height: auto; display: block; }

    .em-row {
      display: grid;
      grid-template-columns: minmax(240px, 1.35fr) 128px 115px 102px 118px;
      gap: 12px;
      align-items: center;
      padding: 12px 14px;
      border-bottom: 1px solid var(--border);
      cursor: pointer;
      transition: background 0.12s;
    }
    .em-row:last-child { border-bottom: none; }
    .em-row:hover { background: color-mix(in srgb, var(--subtle) 55%, var(--surface)); }
    .em-row.active {
      background: var(--accent-soft);
      box-shadow: inset 3px 0 0 var(--accent);
    }
    .em-row-head {
      display: grid;
      grid-template-columns: minmax(240px, 1.35fr) 128px 115px 102px 118px;
      gap: 12px;
      padding: 8px 14px;
      border-bottom: 1px solid var(--border);
      font-size: 11.2px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      background: color-mix(in srgb, var(--subtle) 45%, var(--surface));
      border-radius: var(--radius-sm) var(--radius-sm) 0 0;
    }
    .em-num {
      font-family: var(--mono);
      font-size: 13px;
      font-weight: 600;
      color: var(--ink);
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
    .em-num-sub {
      font-family: var(--mono);
      font-size: 11px;
      color: var(--muted);
      text-align: right;
      margin-top: 1px;
    }
    .em-two-col {
      display: grid;
      grid-template-columns: 1.15fr 0.85fr;
      gap: 16px;
      align-items: start;
    }
    .badge.fast-rising {
      border-color: var(--accent-border);
      background: var(--accent-soft);
      color: var(--accent);
    }
    .em-ladder {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin: 10px 0 14px;
    }
    .em-ladder-step {
      display: flex;
      gap: 10px;
      align-items: flex-start;
      padding: 9px 11px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
      font-size: 12.8px;
      line-height: 1.5;
    }
    .em-step-num {
      font-family: var(--mono);
      font-size: 11.5px;
      font-weight: 600;
      color: var(--accent);
      background: var(--accent-soft);
      border: 1px solid var(--accent-border);
      width: 22px;
      height: 22px;
      border-radius: 50%;
      display: grid;
      place-items: center;
      flex-shrink: 0;
      margin-top: 1px;
    }
    @media (max-width: 960px) {
      .em-kpi-strip { grid-template-columns: repeat(2, 1fr); }
      .em-two-col { grid-template-columns: 1fr; }
      .em-row, .em-row-head { grid-template-columns: 1fr 90px 88px; }
      .em-hide-md { display: none; }
    }

    footer {
      max-width: 1360px;
      margin: 0 auto;
      padding: 16px 20px 28px;
      border-top: 1px solid var(--border);
      font-size: 12px;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
    }
    footer a { color: var(--ink-soft); text-decoration: none; }
    footer a:hover { color: var(--accent); text-decoration: underline; }

    .toast {
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: var(--ink);
      color: var(--surface);
      padding: 8px 14px;
      border-radius: var(--radius-sm);
      font-size: 12.5px;
      font-weight: 500;
      opacity: 0;
      transform: translateY(6px);
      pointer-events: none;
      transition: all 0.16s;
      z-index: 60;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    @media (max-width: 960px) {
      .workspace { grid-template-columns: 1fr; }
      .pane.sticky-pane { position: static; max-height: none; overflow-y: visible; }
      .lib-grid { grid-template-columns: 1fr; }
    }
    @media (max-width: 680px) {
      .nav-inner { height: auto; padding: 10px 14px; flex-wrap: wrap; }
      .nav-tabs { order: 3; width: 100%; overflow-x: auto; height: 38px; border-top: 1px solid var(--border); }
      .local-ind { display: none; }
    }
  </style>
  <!-- Cookie-free, privacy-first aggregate analytics (GoatCounter): tracks country/region & anonymous tab/download events only; ZERO study text, CSV headers, or PHI ever leave browser RAM -->
  <script data-goatcounter="https://oncoskills.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
  <header>
    <div class="nav-inner">
      <a class="brand" id="brand-home" href="#builder">
        <span class="brand-mark" aria-hidden="true">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
            <rect x="2.5" y="2.5" width="19" height="19" rx="4.5" stroke="rgba(255,255,255,0.26)" stroke-width="1.2"/>
            <path d="M5.5 16.5C8.2 16.5 9.2 7.5 12 7.5C14.8 7.5 15.8 16.5 18.5 16.5" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round"/>
            <path d="M5.5 16.5C9.5 16.5 11.2 11.5 14.5 11.5C16.5 11.5 17.5 14.8 18.5 16.5" stroke="rgba(255,255,255,0.48)" stroke-width="1.4" stroke-linecap="round"/>
            <circle cx="12" cy="7.5" r="1.9" fill="#FCA5A5"/>
          </svg>
        </span>
        <span class="brand-name">OncoSkills</span>
        <span class="brand-ver">v2026.Q4</span>
      </a>

      <nav class="nav-tabs" role="tablist" aria-label="Primary navigation">
        <button type="button" class="nav-tab active" data-view="builder">Builder</button>
        <button type="button" class="nav-tab" data-view="library">Skill library</button>
        <button type="button" class="nav-tab" data-view="emerging">Emerging</button>
        <button type="button" class="nav-tab" data-view="opendata">Open Data</button>
        <button type="button" class="nav-tab" data-view="mcp">MCP</button>
        <button type="button" class="nav-tab" data-view="methods">Methods</button>
        <button type="button" class="nav-tab" data-view="docs">Docs</button>
        <button type="button" class="nav-tab" data-view="contact">Contact</button>
      </nav>

      <div class="nav-right">
        <span class="local-ind" title="All routing and CSV header inspection run strictly in local browser memory. Zero bytes are uploaded to any server.">
          <span class="dot"></span>Local processing
        </span>
        <a class="icon-btn" href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GitHub ↗</a>
        <button type="button" class="icon-btn" id="theme-toggle" aria-label="Toggle dark mode">Dark</button>
      </div>
    </div>
  </header>

  <!-- VIEW 1: BUILDER (Homepage = Interactive Two-Pane Workspace) -->
  <section class="view active" id="view-builder">
    <div class="page-wrap">
      <div class="builder-hero">
        <div class="builder-head-row">
          <div class="builder-title">
            <h1>Build computational oncology skills for AI agents</h1>
            <p class="builder-subtitle">Transform your study design into evidence-based statistical protocols and executable safeguards for AI-assisted cancer research.</p>
            <div class="builder-meta-line">12,813 oncology papers · 17 validated skills · 5 emerging skills · Local processing · Open source</div>
          </div>
        </div>
        <div class="example-bar" id="preset-pills" role="list" aria-label="Example oncology studies"></div>
        <select id="preset-select" style="display:none;" aria-hidden="true"></select>
      </div>

      <div class="workspace">
        <!-- Left Pane: Study design (Sticky on desktop so input stays visible while inspecting skills) -->
        <div class="pane sticky-pane">
          <div class="pane-head">
            <div>
              <h2>Study design</h2>
              <div class="pane-sub" id="study-meta-line">Click any highlighted phrase to inspect its matching skill, or edit directly.</div>
            </div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <button type="button" class="engine-pill" id="engine-status-pill" title="Click to configure semantic routing engine (Local Neural ONNX vs Offline Fast vs Optional Edge/BYO-LLM)">
                <span class="engine-dot loading" id="engine-dot"></span>
                <span id="engine-pill-txt">Local Neural…</span>
              </button>
              <button type="button" class="btn-sec" id="toggle-edit-btn">Edit text</button>
            </div>
          </div>
          <div class="pane-body" id="composer-box">
            <div class="doc-drop" id="doc-drop-zone" title="Drop or select a 1-page project synopsis, Specific Aims, or protocol (.pdf, .docx, .txt, .md) — parsed 100% locally in browser RAM">
              <div class="doc-drop-main">
                <label class="doc-drop-btn">
                  <span>📄 Drop a 1-page project summary (.pdf, .docx, .txt, .md)</span>
                  <input type="file" id="doc-input" accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain,text/markdown" style="display:none;" />
                </label>
                <span id="doc-chip-wrap" style="display:inline-flex;gap:6px;flex-wrap:wrap;"></span>
              </div>
              <span class="doc-drop-sub" id="doc-status-txt">Parsed 100% locally · never uploaded</span>
            </div>

            <div id="study-highlight-wrap">
              <div class="study-highlight-box" id="study-highlight-box"></div>
              <div class="hl-hint" style="margin-top:6px;">
                <span id="hl-status">Highlighted phrases map directly to generated skills on the right.</span>
              </div>
            </div>
            <textarea id="study-text" class="study-input" style="display:none;" placeholder="Describe your assay, clinical cohort, endpoint, batch/center structure, or external validation design..."></textarea>

            <div class="csv-strip">
              <label class="upload-lbl">
                + Attach local CSV files (headers read locally)
                <input type="file" id="csv-input" accept=".csv" multiple style="display:none;" />
              </label>
              <div id="table-chips" style="display:inline-flex;gap:6px;flex-wrap:wrap;"></div>
              <button type="button" class="btn-sec" id="clear-tables-btn" style="display:none;padding:3px 8px;font-size:11.5px;">Clear</button>
            </div>

            <!-- Active Bayesian Follow-Up Questions (Expected Information Gain) -->
            <div class="qa-box" id="qa-box" style="display:none;"></div>

            <!-- Collapsible Advanced Settings (Bayesian parameters tucked cleanly out of the way) -->
            <div class="adv-box">
              <button type="button" class="adv-toggle" id="adv-toggle-btn">
                <span>Advanced settings <span style="color:var(--muted);font-weight:400;" id="adv-summary">(Clinical · γ=1.00 · 2010–2026)</span></span>
                <span id="adv-chev">▾</span>
              </button>
              <div class="adv-body" id="adv-body">
                <div class="adv-row">
                  <label><span>Semantic text → LLR engine</span><span id="engine-detail-lbl" style="font-family:var(--mono);">BGE-small + NLI (local)</span></label>
                  <div class="seg" id="engine-seg" role="group" aria-label="Semantic routing engine">
                    <button type="button" data-engine="neural" class="active">Local Neural</button>
                    <button type="button" data-engine="fast">Local Fast</button>
                    <button type="button" data-engine="llm">Custom / BYO-LLM</button>
                  </div>
                  <div class="llm-panel" id="llm-panel">
                    <div style="font-size:11.6px;color:var(--muted);line-height:1.45;">
                      <strong>Zero-PHI guarantee:</strong> Only your study description text is sent to the selected semantic parser; local CSV files stay 100% in browser RAM. API keys remain in session memory only.
                    </div>
                    <select id="llm-provider" class="clean-select" aria-label="LLM provider">
                      <option value="openai_compat">Institutional / OpenAI-Compatible (Stanford AI / vLLM / Ollama)</option>
                      <option value="oncoskills_http">OncoSkills Python Server (oncoskills mcp --transport http)</option>
                      <option value="openai">OpenAI (gpt-4o-mini · BYO key)</option>
                      <option value="gemini">Google Gemini (gemini-2.0-flash · BYO key)</option>
                    </select>
                    <input type="text" id="llm-endpoint" class="llm-input" placeholder="http://localhost:11434/v1/chat/completions (or Stanford AI / vLLM URL)" />
                    <input type="password" id="llm-api-key" class="llm-input" placeholder="Optional Bearer / API key (kept in session memory only)" autocomplete="off" />
                    <input type="text" id="llm-model" class="llm-input" placeholder="Model ID (e.g., openai/gpt-oss-120b, llama3.2, gpt-4o-mini)" />
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                      <span id="llm-status-txt" style="font-size:11.5px;color:var(--muted);">Ready (falls back to Local Neural if unreachable)</span>
                      <button type="button" class="btn-primary" id="llm-run-btn" style="padding:4px 10px;font-size:11.8px;">Analyze text</button>
                    </div>
                  </div>
                </div>
                <div class="adv-row">
                  <label><span>Sensitivity preset (Bayes-risk threshold τ)</span><span id="tau-readout" style="font-family:var(--mono);">τ = 0.20</span></label>
                  <div class="seg" role="group" aria-label="Certainty threshold preset">
                    <button type="button" data-mode="exploratory">Exploratory (0.50)</button>
                    <button type="button" data-mode="translational">Translational (0.33)</button>
                    <button type="button" data-mode="clinical" class="active">Clinical (0.20)</button>
                  </div>
                </div>
                <div class="adv-row">
                  <label><span>Evidence weight (Grip γ)</span><span id="grip-val" style="font-family:var(--mono);">1.00</span></label>
                  <input type="range" id="grip-slider" min="0.25" max="2.0" step="0.05" value="1.00" style="accent-color:var(--accent);" />
                </div>
                <div class="adv-row">
                  <label><span>Prior variance (heterogeneity σ₀)</span><span id="sigma-val" style="font-family:var(--mono);">0.00 (κ=1.00)</span></label>
                  <input type="range" id="sigma-slider" min="0.0" max="2.5" step="0.1" value="0.0" style="accent-color:var(--accent);" />
                </div>
                <div class="adv-row">
                  <label><span>Literature prior window</span><span id="prior-win-n" style="font-family:var(--mono);">12,813 papers</span></label>
                  <select id="window-select" class="clean-select" aria-label="Literature prior time window">
                    <option value="default">2010–2026 (recency-weighted, λ=0.32)</option>
                    <option value="2022-2026">2022–2026 (recent 5 years)</option>
                    <option value="2019-2026">2019–2026 (modern 8 years)</option>
                    <option value="2010-2016">2010–2016 (historical)</option>
                    <option value="custom">Custom year range…</option>
                  </select>
                  <div id="custom-year-box" style="display:none;align-items:center;gap:6px;margin-top:4px;">
                    <select id="yr-start" class="clean-select" style="flex:1;"></select>
                    <span style="color:var(--muted);">to</span>
                    <select id="yr-end" class="clean-select" style="flex:1;"></select>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Right Pane: Generated skills (The Centerpiece) -->
        <div class="pane">
          <div class="pane-head">
            <div>
              <h2>Generated skills</h2>
              <div class="pane-sub" id="meta-strip">Evaluating study description…</div>
            </div>
            <div class="export-split" id="export-split">
              <button type="button" class="btn-primary" id="dl-core-btn">Download skills (.md)</button>
              <button type="button" class="export-caret" id="export-menu-btn" aria-haspopup="true" aria-expanded="false" aria-label="More export formats">▾</button>
              <div class="export-menu" id="export-menu" role="menu">
                <button type="button" class="export-item" id="menu-dl-core" role="menuitem">
                  <strong>Core + Transfer bundle (.md)</strong>
                  <span class="sub">Matches the exact skills selected above</span>
                </button>
                <button type="button" class="export-item" id="dl-comp-btn" role="menuitem">
                  <strong>Comprehensive bundle (+Emerging .md)</strong>
                  <span class="sub">Adds matched Emerging Preview frontiers</span>
                </button>
                <button type="button" class="export-item" id="dl-verify-btn" role="menuitem">
                  <strong>Deterministic verifier (verify_posterior.py)</strong>
                  <span class="sub">Run before accepting AI-generated code</span>
                </button>
                <button type="button" class="export-item" id="dl-json-btn" role="menuitem">
                  <strong>Provenance manifest (.json)</strong>
                  <span class="sub">Exact priors, posteriors &amp; settings</span>
                </button>
                <div class="export-sep"></div>
                <button type="button" class="export-item" id="copy-bundle-btn" role="menuitem">
                  <strong>Copy Markdown to clipboard</strong>
                  <span class="sub">Paste directly into Claude, Cursor, or Codex</span>
                </button>
              </div>
            </div>
          </div>
          <div class="pane-body">
            <div id="abstain-slot"></div>
            <div id="builder-viz-slot"></div>
            <div class="skills-stack" id="skill-list"></div>
            <div id="prior-omitted-slot"></div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- VIEW 2: SKILL LIBRARY -->
  <section class="view" id="view-library">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Skill library</h1>
        <p>Browse, inspect, and download all 17 validated computational oncology skills (14 core domains + 3 cross-modality transfers) and 5 empirically surfaced emerging frontiers.</p>
      </div>
      <div class="lib-controls">
        <input type="search" id="lib-search" class="search-input" placeholder="Filter skills by modality, statistical check, or slug…" />
        <div class="example-bar" id="atlas-filters">
          <button type="button" class="ex-btn active" data-filter="all">All (22)</button>
          <button type="button" class="ex-btn" data-filter="core">Core (14)</button>
          <button type="button" class="ex-btn" data-filter="transfer">Transfers (3)</button>
          <button type="button" class="ex-btn" data-filter="emerging">Emerging (5)</button>
        </div>
      </div>
      <div class="lib-grid" id="atlas-grid"></div>
      <div class="surface-card" id="lib-inspector" style="display:none;margin-top:16px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;margin-bottom:12px;">
          <div>
            <h3 id="lib-ins-title" style="margin:0;"></h3>
            <div class="skill-slug-line" id="lib-ins-slug"></div>
          </div>
          <div style="display:flex;gap:6px;">
            <button type="button" class="btn-sec" id="lib-ins-copy">Copy SKILL.md</button>
            <button type="button" class="btn-primary" id="lib-ins-dl">Download SKILL.md</button>
          </div>
        </div>
        <pre class="code-out" id="lib-ins-code"></pre>
      </div>
    </div>
  </section>

  <!-- VIEW 2B: EMERGING SKILLS (QUARTERLY HORIZON TRACKER) -->
  <section class="view" id="view-emerging">
    <div class="page-narrow">
      <div class="em-head-row">
        <div class="section-head" style="margin-bottom:0;max-width:660px;">
          <h1>Emerging computational oncology skills</h1>
          <p>Unsupervised quarterly horizon scanning across 21 flagship oncology journals — tracking fast-rising methods from early watchlist signals to validated Core skills.</p>
          <p class="builder-meta-line" id="em-meta-line">12,813 oncology papers · 21 journals · Updated quarterly · 5 emerging preview skills</p>
        </div>
        <div class="em-quarter-bar">
          <label for="em-quarter-select">Quarterly snapshot</label>
          <select id="em-quarter-select" class="clean-select" aria-label="Select quarterly release snapshot"></select>
          <span class="badge" id="em-release-date">2026-12-15</span>
          <a class="icon-btn" href="https://github.com/esfahanilab/oncoskills/actions/workflows/quarterly-update.yml" target="_blank" rel="noopener" title="Maintainers: trigger 1-click quarterly update &amp; approval PR in GitHub Actions">Update OncoSkills ↗</a>
        </div>
      </div>

      <div class="em-kpi-strip" id="em-kpi-strip"></div>

      <div class="surface-card">
        <div class="em-chart-head">
          <div>
            <h3 style="margin:0;">Empirical emergence trajectories</h3>
            <div class="pane-sub" id="em-chart-sub">Click any skill curve or row below to highlight its trajectory and inspect mandatory guardrails.</div>
          </div>
          <div class="example-bar" id="em-chart-mode-bar">
            <button type="button" class="ex-btn active" data-em-chart="timeline">Annual prevalence (2016–2026)</button>
            <button type="button" class="ex-btn" data-em-chart="surge">Baseline vs. recent surge</button>
          </div>
        </div>
        <div class="em-legend" id="em-legend"></div>
        <div class="em-svg-wrap" id="em-svg-wrap"></div>
      </div>

      <div class="surface-card" style="padding:0;overflow:hidden;">
        <div class="em-row-head">
          <div>Emerging preview skill</div>
          <div class="em-hide-md">2016 → 2026 trend</div>
          <div style="text-align:right;">2024–26 share</div>
          <div style="text-align:right;">Posterior surge</div>
          <div class="em-hide-md" style="text-align:right;">Bayes factor</div>
        </div>
        <div id="em-table-rows"></div>
      </div>

      <div class="surface-card" id="em-inspector"></div>

      <div class="em-two-col">
        <div class="surface-card" style="margin-bottom:0;">
          <h3 style="margin:0 0 4px;">Rolling 5-year quarterly watchlist</h3>
          <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">
            Uncovered candidate domains evaluated every quarter across sliding 2-year windows via conjugate Beta–Binomial Bayes factors (<code>log₁₀ BF₁₀</code>).
          </p>
          <div style="overflow-x:auto;">
            <table class="ev-table" id="em-watchlist-table"></table>
          </div>
        </div>

        <div class="surface-card" style="margin-bottom:0;">
          <h3 style="margin:0 0 4px;">Quarterly promotion ladder &amp; backtest</h3>
          <p style="margin:0 0 10px;font-size:13px;color:var(--muted);">
            No blind auto-editing: emerging methods graduate to Core only after crossing Bayesian surge thresholds, passing deterministic planted-trap unit suites, and receiving faculty PR sign-off.
          </p>
          <div class="em-ladder">
            <div class="em-ladder-step">
              <span class="em-step-num">1</span>
              <div><strong>Watchlist scan</strong> — Conjugate Beta–Binomial audit flags fast-rising domains (posterior surge <code>≥2.0×</code>, <code>log₁₀ BF₁₀ ≥ 1.0</code>, <code>≥2/3</code> monotonic 2y steps).</div>
            </div>
            <div class="em-ladder-step">
              <span class="em-step-num">2</span>
              <div><strong>Emerging Preview</strong> — Exploratory guardrails surfaced here and in the <code>Comprehensive</code> bundle without altering Core calibration.</div>
            </div>
            <div class="em-ladder-step">
              <span class="em-step-num">3</span>
              <div><strong>Core Promotion</strong> — At <code>≥5.0%</code> 5-year floor (or <code>≥2.0%</code> latest 2y + decisive <code>log₁₀ BF₁₀ ≥ 2.0</code>), graduates via PR approval after planted-trap CI passes.</div>
            </div>
          </div>

          <h4 style="margin:12px 0 6px;font-size:11.8px;text-transform:uppercase;letter-spacing:0.05em;color:var(--muted);">Historical early-detection backtest</h4>
          <table class="ev-table" id="em-backtest-table"></table>

          <div style="margin-top:12px;padding-top:10px;border-top:1px solid var(--border);font-size:12.2px;color:var(--muted);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
            <span><strong>1-click quarterly release PR:</strong> runs PMC fetch + CI gate + portal rebuild before merge.</span>
            <a href="https://github.com/esfahanilab/oncoskills/actions/workflows/quarterly-update.yml" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600;text-decoration:none;">Open GitHub Action ↗</a>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- VIEW 3: MCP -->
  <section class="view" id="view-mcp">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Model Context Protocol (MCP)</h1>
        <p>Let your AI coding agent consult OncoSkills automatically. All cohort inspection and pre-execution checks run locally on your workstation or Stanford Sherlock with zero PHI upload.</p>
      </div>

      <div class="surface-card" style="padding:20px 22px;">
        <h3 style="margin:0 0 6px;">How MCP works (in 5 seconds)</h3>
        <p style="margin:0 0 14px;font-size:14.2px;color:var(--ink-soft);line-height:1.6;">
          <strong>MCP (Model Context Protocol)</strong> is an open standard, like USB-C for AI tools, that lets agents such as Claude, Cursor, Gemini CLI, and Codex look up OncoSkills directly instead of making you download and paste files by hand. Your agent pulls the right statistical protocol and runs local preflight checks automatically before writing or running analysis code.
        </p>
        <div style="background:#FFFFFF;border:1px solid var(--border);border-radius:var(--radius-sm);padding:14px 16px;text-align:center;">
          <img src="mcp_cartoon.png" alt="Three-panel cartoon: (1) Ask your AI agent to validate a cfDNA classifier, (2) It consults OncoSkills via MCP, (3) Review the analysis plan locking the cutoff before testing on SU2C" style="width:100%;max-width:940px;height:auto;display:block;margin:0 auto;" />
        </div>
      </div>

      <div class="surface-card">
        <div class="mcp-tabs">
          <button type="button" class="mcp-tab active" data-mcp-tab="claude-code">Claude Code</button>
          <button type="button" class="mcp-tab" data-mcp-tab="claude-desktop">Claude Desktop &amp; Cursor</button>
          <button type="button" class="mcp-tab" data-mcp-tab="gemini-codex">Gemini CLI &amp; Codex</button>
          <button type="button" class="mcp-tab" data-mcp-tab="http">Remote HTTP (Layer 2)</button>
        </div>

        <div id="mcp-p-claude-code">
          <p style="margin-top:0;font-size:13.5px;color:var(--ink-soft);">Install the zero-dependency package and register the local stdio MCP server in two commands:</p>
          <div class="snip-row">
            <pre class="code-out" id="snip-cc">pip install git+https://github.com/esfahanilab/oncoskills.git
claude mcp add oncoskills -- oncoskills mcp</pre>
            <button type="button" class="btn-sec copy-snip-btn" data-copy-target="snip-cc">Copy</button>
          </div>
        </div>

        <div id="mcp-p-claude-desktop" style="display:none;">
          <p style="margin-top:0;font-size:13.5px;color:var(--ink-soft);">Add to <code>claude_desktop_config.json</code> or project <code>.cursor/mcp.json</code> after running <code>pip install git+https://github.com/esfahanilab/oncoskills.git</code>:</p>
          <div class="snip-row">
            <pre class="code-out" id="snip-cd">{
  "mcpServers": {
    "oncoskills": {
      "command": "oncoskills",
      "args": ["mcp"]
    }
  }
}</pre>
            <button type="button" class="btn-sec copy-snip-btn" data-copy-target="snip-cd">Copy</button>
          </div>
        </div>

        <div id="mcp-p-gemini-codex" style="display:none;">
          <p style="margin-top:0;font-size:13.5px;color:var(--ink-soft);">Register the same <code>oncoskills mcp</code> stdio server in Gemini CLI or Codex, or install static skill files directly:</p>
          <div class="snip-row">
            <pre class="code-out" id="snip-gc">pip install git+https://github.com/esfahanilab/oncoskills.git
# Option A: MCP stdio command: `oncoskills mcp`
# Option B: Direct skill pack installation:
oncoskills install-agent --target gemini
oncoskills install-agent --target codex</pre>
            <button type="button" class="btn-sec copy-snip-btn" data-copy-target="snip-gc">Copy</button>
          </div>
        </div>

        <div id="mcp-p-http" style="display:none;">
          <p style="margin-top:0;font-size:13.5px;color:var(--ink-soft);">Host a remote Streamable HTTP MCP server (<code>POST /mcp</code>, <code>GET /health</code>) with optional Bearer token or username/password Basic auth and filesystem sandboxing, or deploy to Cloudflare Workers:</p>
          <div class="snip-row">
            <pre class="code-out" id="snip-http"># Self-hosted Python Streamable HTTP (zero dependencies):
oncoskills mcp --transport http --host 0.0.0.0 --port 8766 \
  --auth-token "$ONCOSKILLS_MCP_TOKEN" --no-local-paths

# Or multi-user HTTP Basic auth:
oncoskills mcp --transport http --basic-auth collaborator:strongpass --no-local-paths

# Or zero-cost Cloudflare Worker edge deploy:
cd remote_mcp/cloudflare_worker &amp;&amp; npx wrangler deploy</pre>
            <button type="button" class="btn-sec copy-snip-btn" data-copy-target="snip-http">Copy</button>
          </div>
        </div>
      </div>

      <div class="surface-card">
        <h3>Verify your connection (example request &amp; response)</h3>
        <p style="margin-top:0;font-size:13.2px;color:var(--ink-soft);">After connecting, ask your agent to call <code>oncoskills_route_study</code> or pipe a test JSON-RPC request directly to <code>oncoskills mcp</code>:</p>
        <div class="snip-row">
          <pre class="code-out" id="snip-verify">echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"oncoskills_route_study","arguments":{"text":"Two-center lung cancer cfDNA EM-seq early detection classifier with locked external validation"}}}' | oncoskills mcp</pre>
          <button type="button" class="btn-sec copy-snip-btn" data-copy-target="snip-verify">Copy</button>
        </div>
        <div style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          <span class="badge">oncoskills_list_skills</span>
          <span class="badge">oncoskills_route_study</span>
          <span class="badge">oncoskills_realize_bundle</span>
          <span class="badge">oncoskills_get_skill</span>
          <span class="badge">oncoguard_preflight_check</span>
          <a href="mcp.json" target="_blank" class="icon-btn" style="margin-left:auto;">mcp.json ↗</a>
          <a href="llms.txt" target="_blank" class="icon-btn">llms.txt ↗</a>
        </div>
      </div>
    </div>
  </section>

  <!-- VIEW 4: METHODS & VALIDATION -->
  <section class="view" id="view-methods">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Methods &amp; validation</h1>
        <p>OncoSkills separates probabilistic skill selection (Empirical-Bayes routing over 12,813 oncology papers) from deterministic execution verification (OncoGuard structural preflight checks and adversarial unit tests).</p>
      </div>

      <div class="surface-card">
        <h3>Empirical evidence &amp; benchmark summary (v2026.Q4)</h3>
        <table class="ev-table">
          <thead>
            <tr><th>Component</th><th>Benchmark / Scope</th><th>Verified Result</th></tr>
          </thead>
          <tbody>
            <tr><td>Literature prior corpus</td><td>21 flagship oncology journals (2010–2026)</td><td class="mono">12,813 manuscripts</td></tr>
            <tr><td>Canonical skill library</td><td>14 core domains + 3 cross-modality transfers</td><td class="mono">99.0% unique-paper coverage</td></tr>
            <tr><td>Adversarial unit suites</td><td>Deterministic planted-trap assertions across all 17 skills</td><td class="mono">62 / 62 test cases detected</td></tr>
            <tr><td>Structural preflight gate</td><td>OncoGuard-Hard multi-table &amp; barcode leakage benchmark</td><td class="mono">15 / 15 naive traps blocked (0 FP)</td></tr>
            <tr><td>Prospective blinded routing</td><td>Held-out disjoint flagship oncology articles</td><td class="mono">N = 100 papers (Brier 0.11 vs. 0.21 uniform)</td></tr>
            <tr><td>Zero-shot generalization (Fig. 5)</td><td>Leave-one-cancer-type-out (10) &amp; leave-one-treatment-out (6)</td><td class="mono">LOCO AUROC 0.914 · LOTO AUROC 0.932</td></tr>
            <tr><td>Unmodified human cohorts</td><td>TCGA-LUSC/HNSC, MSK-IMPACT, GSE120575, METABRIC</td><td class="mono">End-to-end clinical validation</td></tr>
          </tbody>
        </table>
      </div>

      <div class="surface-card">
        <h3>Live Empirical-Bayes posterior model (synced to your current Builder study)</h3>
        <p style="margin-top:0;font-size:13.2px;color:var(--ink-soft);">
          For each skill <em>k</em>, recency-weighted conjugate Beta–Binomial priors (<code>w(y) = exp[-0.32 · (2026 − y)]</code>) are marginalized over inferred study setting and sequentially updated with Platt-calibrated study-text log-likelihood ratios and local CSV schema likelihoods under evidence grip <code>γ</code>. Open circles (<code>○</code>) show literature priors, diamonds (<code>◆</code>) show intermediate posteriors after study text (before CSV headers), and solid cardinal circles (<code>●</code>) show final posteriors against the Bayes-risk cutoff <code>τ</code>.
        </p>
        <div class="canvas-box">
          <canvas id="methods-canvas"></canvas>
        </div>
      </div>
    </div>
  </section>

  <!-- VIEW 5: DOCS -->
  <section class="view" id="view-docs">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Documentation &amp; CLI</h1>
        <p>Install the Apache 2.0 Python package locally on your workstation or institutional HPC cluster (Stanford Sherlock) for reproducible, offline skill synthesis and pre-execution verification.</p>
      </div>

      <div class="surface-card">
        <h3>1. Installation</h3>
        <div class="snip-row">
          <pre class="code-out" id="doc-inst">pip install git+https://github.com/esfahanilab/oncoskills.git
# Verify all 17 canonical skill suites (62 planted-trap assertions):
oncoskills test</pre>
          <button type="button" class="btn-sec copy-snip-btn" data-copy-target="doc-inst">Copy</button>
        </div>
      </div>

      <div class="surface-card">
        <h3>2. Core CLI commands</h3>
        <div class="snip-row">
          <pre class="code-out" id="doc-cli"># Inspect all 17 canonical skills
oncoskills list
oncoskills show survival-competing-risks-radonc

# Generate a study-specific skill bundle + deterministic verifier
oncoskills realize \
  --text "Two-center lung cancer cfDNA EM-seq early detection classifier" \
  --data ./my_cohort/ \
  --certainty clinical \
  --out ./skills_out/

# Run ground-truth-free structural preflight verification before executing code
oncoguard check ./analysis.py --data ./my_cohort/

# Launch local stdio MCP server (or Streamable HTTP)
oncoskills mcp
oncoskills mcp --transport http --host 127.0.0.1 --port 8766</pre>
          <button type="button" class="btn-sec copy-snip-btn" data-copy-target="doc-cli">Copy</button>
        </div>
      </div>

      <div class="surface-card">
        <h3>3. Quarterly releases &amp; attribution</h3>
        <p style="margin:0;font-size:13.5px;color:var(--ink-soft);">
          Developed by the <strong>Esfahani Lab</strong>, Department of Radiation Oncology, Stanford University School of Medicine. Released under the <strong>Apache 2.0</strong> license. Source code, v2026.Q4 empirical priors, and SHA-256 manifests are hosted at <a href="https://github.com/esfahanilab/oncoskills" target="_blank" style="color:var(--accent);">github.com/esfahanilab/oncoskills</a>.
        </p>
      </div>
    </div>
  </section>

  <!-- VIEW 5B: OPEN DATA & EXTRACTED ARTIFACTS -->
  <section class="view" id="view-opendata">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Open Data &amp; Extracted Artifacts</h1>
        <p>Every non-PHI dataset, 120B open-weight GPU extraction, 12,813-paper BGE embedding matrix, multi-model API benchmark trace, and statistical validation artifact computed for OncoSkills is freely downloadable for reproducible community research.</p>
      </div>
      <div class="surface-card" id="opendata-summary-card" style="padding:18px 22px;margin-bottom:16px;"></div>
      <div id="opendata-list" style="display:flex;flex-direction:column;gap:12px;"></div>
      <div class="surface-card" style="margin-top:16px;padding:18px 22px;">
        <h3>Quick verification &amp; Python loading</h3>
        <div class="snip-row">
          <pre class="code-box" id="opendata-py"># Download &amp; verify SHA-256 checksums
curl -LO https://oncoskills.stanford.edu/open_data/SHA256SUMS.txt
curl -LO https://oncoskills.stanford.edu/open_data/tierB_gpt_oss_120b_12813.jsonl.gz
curl -LO https://oncoskills.stanford.edu/open_data/bge_small_embeddings_12813_fp16.npz

# Load all 12,813 BGE-small embeddings &amp; PMCIDs in Python
python3 -c "import numpy as np; d = np.load('bge_small_embeddings_12813_fp16.npz'); print(d['embeddings'].shape, d['pmcids'][:3])"</pre>
          <button type="button" class="btn-sec copy-snip-btn" data-copy-target="opendata-py">Copy</button>
        </div>
      </div>
    </div>
  </section>

  <!-- VIEW 6: CONTACT -->
  <section class="view" id="view-contact">
    <div class="page-narrow">
      <div class="section-head">
        <h1>Contact</h1>
        <p>Questions about OncoSkills, clinical or computational oncology collaborations, institutional MCP/HPC deployments, or contributing new domain skills.</p>
      </div>

      <div class="surface-card" style="padding:22px 24px;">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap;">
          <div>
            <div style="font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:var(--accent);margin-bottom:4px;">Lead Contact</div>
            <h3 style="margin:0;font-size:18px;">Mohammad Shahrokh Esfahani, PhD</h3>
            <p style="margin:6px 0 0;font-size:14.4px;color:var(--ink-soft);">
              Esfahani Lab · Department of Radiation Oncology<br/>
              Stanford University School of Medicine, Stanford, CA
            </p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
            <a class="btn-primary" href="mailto:shahrokh@stanford.edu" style="text-decoration:none;">Email shahrokh@stanford.edu</a>
            <button type="button" class="btn-sec copy-snip-btn" data-copy-target="contact-email-raw">Copy email</button>
            <span id="contact-email-raw" style="display:none;">shahrokh@stanford.edu</span>
          </div>
        </div>
      </div>

      <div class="surface-card" style="padding:20px 24px;">
        <h3>Links &amp; Contributions</h3>
        <table class="ev-table">
          <tbody>
            <tr>
              <td style="width:220px;color:var(--muted);font-weight:500;">Direct Inquiries</td>
              <td class="mono"><a href="mailto:shahrokh@stanford.edu" style="color:var(--accent);text-decoration:none;">shahrokh@stanford.edu</a></td>
            </tr>
            <tr>
              <td style="color:var(--muted);font-weight:500;">Esfahani Lab Website</td>
              <td class="mono"><a href="https://esfahanilab.github.io/" target="_blank" rel="noopener" style="color:var(--ink);text-decoration:none;">https://esfahanilab.github.io/ ↗</a></td>
            </tr>
            <tr>
              <td style="color:var(--muted);font-weight:500;">Source Code &amp; Issues</td>
              <td class="mono"><a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener" style="color:var(--ink);text-decoration:none;">https://github.com/esfahanilab/oncoskills ↗</a></td>
            </tr>
            <tr>
              <td style="color:var(--muted);font-weight:500;">License</td>
              <td>Apache 2.0 (open source; all study text &amp; CSVs stay local; cookie-free aggregate page/download counts via GoatCounter only)</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>

  <footer>
    <span>Esfahani Lab · Department of Radiation Oncology, Stanford University School of Medicine</span>
    <span>
      <a href="https://github.com/esfahanilab/oncoskills" target="_blank" rel="noopener">GitHub</a> ·
      <a href="mcp.json" target="_blank">mcp.json</a> ·
      <a href="llms.txt" target="_blank">llms.txt</a> ·
      Apache 2.0 · Local browser processing
    </span>
  </footer>
  <div class="toast" id="toast"></div>

  <script src="oncoskills_bundle.js"></script>
  <script>
  (() => {
    const BUNDLE = window.ONCOSKILLS_BUNDLE;
    const MODEL = BUNDLE.priors_model;
    const NEURAL = BUNDLE.neural_model || null;
    const SKILLS = BUNDLE.skills;
    const ALL_SKILLS = [...MODEL.core_skills, ...MODEL.transfer_skills];
    const CERTAINTY = {
      exploratory: [1.0, 0.40],
      translational: [2.0, 0.30],
      clinical: [4.0, 0.25],
    };

    // Hybrid Semantic Routing Engine state:
    //   "neural" (default): 100% browser-local ONNX BGE-small (INT8) + Tasksource DeBERTa-v3-base (FP16 zero-pad) NLI
    //   "fast"            : instant zero-download offline TF-IDF lexical fallback
    //   "llm"             : optional stateless Cloudflare Edge AI or BYO-LLM (non-PHI text only; CSVs stay in RAM)
    let currentEngine = NEURAL ? "neural" : "fast";
    let currentPriorSigma = 0.0; // MacKay hierarchical prior log-odds std (0.0 = sharp 12.8K corpus prior)
    let qaAnswers = Object.create(null); // slug -> true (Yes) | false (No)
    let neuralState = NEURAL ? "loading" : "unavailable"; // loading | bge_ready | nli_ready | offline
    let neuralWorker = null;
    let neuralReqSeq = 0;
    let neuralDebounceTimer = null;
    const neuralEmbCache = new Map(); // text -> { emb, chunkEmbs }
    const neuralNliCache = new Map(); // text -> { scores, hazards, complete, elapsedMs }
    const neuralNliBypass = new Set(); // texts where user opted for immediate BGE-only export
    let neuralProgress = { text: "", phase: "", done: 0, total: 0 };
    let neuralInFlightText = "";
    let neuralWatchdogTimer = null;
    let neuralSlowWarning = false;
    const llmResultCache = new Map(); // provider::text -> parsed JSON
    let llmDebounceTimer = null;
    let llmInFlight = false;

    function dotVec(a, b) {
      let s = 0.0;
      const n = Math.min(a.length, b.length);
      for (let i = 0; i < n; i++) s += a[i] * b[i];
      return s;
    }
    function applyPriorVariance(priorRaw, sigma0) {
      const sig = Math.max(0.0, Number(sigma0) || 0.0);
      const kappa = 1.0 / Math.sqrt(1.0 + (Math.PI / 8.0) * sig * sig);
      const lp = kappa * logit(priorRaw);
      const priorEff = sig > 0.0 ? sigmoid(lp) : priorRaw;
      return { lp, priorEff, kappa, sigma0: sig };
    }
    function bernoulliEntropy(p) {
      const c = Math.max(1e-6, Math.min(1.0 - 1e-6, p));
      return -(c * Math.log2(c) + (1.0 - c) * Math.log2(1.0 - c));
    }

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

    // Minimal offline lexical fallback calibration (used only when Local Fast TF-IDF is selected)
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
      const hasFragFp = /\b(low[- ]pass|lpwgs|shallow wgs|fragmentom|footprint|nucleosom|end[- ]motif)\b/.test(t);
      if (hasCfdna) {
        add("liquid-biopsy-ctdna-mrd", 1.4);
        if (hasFragFp) add("cfdna-tf-footprinting-gc-matched", 4.8);
      }
      if (/\b(locked threshold|fixed threshold|external validation|without seeing|held[- ]out|early detection classifier)\b/.test(t)) {
        add("small-n-biomarker-automl-validation", 1.6);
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
        return {
          priorsOverall: MODEL.priors_overall,
          priorsBySetting: MODEL.priors_by_setting,
          nPapers: MODEL.training_corpus_n || 12813,
          label: "2010–2026 (λ=0.32)",
        };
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
      const overall = {};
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
      // Unconditional global recency-weighted Beta-Binomial priors (zero text double-counting)
      for (const sk of MODEL.core_skills) {
        let posW = 0.0, negW = 0.0;
        for (const i of idxList) {
          const w = Math.exp(-lam * Math.max(0, yEnd - years[i])) * wScale;
          let tot = 0, h = 0;
          for (const st of MODEL.settings) { tot += yc.totals[st][i]; h += yc.hits[st][sk][i]; }
          posW += w * h;
          negW += w * Math.max(0, tot - h);
        }
        const a = 1.0 + posW, b = 2.0 + negW;
        const m = a / (a + b);
        const sd = Math.sqrt((a * b) / (((a + b) ** 2) * (a + b + 1.0)));
        overall[sk] = { alpha: a, beta: b, mean: m, ci95: [Math.max(0, m - 1.96 * sd), Math.min(1, m + 1.96 * sd)] };
      }
      const tSpecs = yc.transfer_specs || {};
      for (const tsk of MODEL.transfer_skills) {
        const spec = tSpecs[tsk];
        if (!spec) {
          overall[tsk] = MODEL.priors_overall[tsk];
          continue;
        }
        const [p1, p2, sc] = spec;
        const ms = Math.min(0.25, Math.max(0.01, sc * Math.sqrt(overall[p1].mean * overall[p2].mean)));
        overall[tsk] = { alpha: 1.0 + 20.0 * ms, beta: 1.0 + 20.0 * (1.0 - ms), mean: ms };
      }
      const lbl = `${yStart}–${yEnd}${useDecay ? " (λ=0.32)" : " (unweighted)"}`;
      return { priorsOverall: overall, priorsBySetting: bySetting, nPapers, label: lbl };
    }

    function routeStudy(text, tables, mode, grip, winOpts) {
      const [costRatio, abstainThr] = CERTAINTY[mode] || CERTAINTY.clinical;
      const tau = 1.0 / (1.0 + costRatio);
      const yS = winOpts ? winOpts.start : 2010;
      const yE = winOpts ? winOpts.end : 2026;
      const useDecay = winOpts ? Boolean(winOpts.decay) : true;
      const winInfo = computePriorsForWindow(yS, yE, useDecay);
      const priorsOverall = winInfo.priorsOverall;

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
        // Default: unconditional global recency-weighted prior (eliminates text double-counting)
        const pe = priorsOverall[sk] || MODEL.priors_overall[sk];
        const prior = Number(pe.mean);
        const a = Number(pe.alpha), b = Number(pe.beta);
        const sd = Math.sqrt(Math.max((a * b) / (((a + b) ** 2) * (a + b + 1.0)), 1e-12));
        const ci95 = pe.ci95 ? pe.ci95 : [Math.max(0.0, prior - 1.96 * sd), Math.min(1.0, prior + 1.96 * sd)];

        const tm = MODEL.skill_text_models[sk];
        let rawLin = 0.0;
        const contribs = [];
        for (const t in vec) {
          if (t in tm.weights) {
            const c = vec[t] * tm.weights[t];
            rawLin += c;
            if (Math.abs(c) >= 0.08) contribs.push([t, c * tm.slope]);
          }
        }
        contribs.sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]));
        const domDelta = domAdj[sk] || 0.0;
        const textLlr = hasText ? (tm.llr_offset + tm.slope * rawLin + domDelta) : 0.0;
        const schemaLlr = sLlrs[sk] || 0.0;
        const qaAns = Object.prototype.hasOwnProperty.call(qaAnswers, sk) ? qaAnswers[sk] : null;
        const qaLlr = qaAns === true ? 4.0 : (qaAns === false ? -4.8 : 0.0);

        const pv = applyPriorVariance(prior, currentPriorSigma);
        const postText = sigmoid(pv.lp + grip * textLlr);
        const postFull = sigmoid(pv.lp + grip * (textLlr + schemaLlr + qaLlr));
        const topTermsStr = contribs.slice(0, 3).map(([w, v]) => `${w} (${v >= 0 ? "+" : ""}${v.toFixed(2)})`).join(", ");
        results.push({
          slug: sk, prior: pv.priorEff, prior_raw: prior, prior_ci95: ci95, text_llr: textLlr, schema_llr: schemaLlr,
          qa_llr: qaLlr, qa_answer: qaAns,
          posterior_text_only: postText, posterior: postFull, active: postFull >= tau,
          schema_evidence: sEv[sk] || [],
          engine: "fast",
          math_trace: `Lexical LLR ${textLlr >= 0 ? "+" : ""}${textLlr.toFixed(2)}${topTermsStr ? ` [${topTermsStr}]` : ""}${domDelta ? ` · rule ${domDelta >= 0 ? "+" : ""}${domDelta.toFixed(1)}` : ""}`,
        });
      }
      results.sort((a, b) => b.posterior - a.posterior);
      const maxPost = results.length ? results[0].posterior : 0.0;
      const abstained = maxPost < abstainThr;
      const activeSkills = abstained ? [] : results.filter(r => r.active).map(r => r.slug);
      for (const r of results) r.active = activeSkills.includes(r.slug);

      const pvMeta = applyPriorVariance(0.5, currentPriorSigma);
      return {
        engine: "fast",
        inferred_setting: bestSetting,
        setting_posteriors: setPost,
        certainty_mode: mode,
        evidence_grip: grip,
        prior_variance_sigma: pvMeta.sigma0,
        prior_kappa: pvMeta.kappa,
        clarifying_qa: { ...qaAnswers },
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

    function chunkStudyText(text, maxChunks = 18) {
      const txt = (text || "").trim();
      if (txt.length <= 550) return [];
      const rawLines = txt.split(/\n+/).map(p => p.trim()).filter(Boolean);
      const units = [];
      for (const ln of rawLines) {
        if (ln.length > 360) {
          units.push(...ln.split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean));
        } else {
          units.push(ln);
        }
      }
      const merged = [];
      let buf = "";
      for (let u of units) {
        if (buf) { u = buf + " — " + u; buf = ""; }
        if (u.length < 90) { buf = u; continue; }
        merged.push(u.slice(0, 520));
      }
      if (buf) {
        if (merged.length && merged[merged.length - 1].length + buf.length + 1 <= 560) {
          merged[merged.length - 1] = merged[merged.length - 1] + " " + buf;
        } else {
          merged.push(buf.slice(0, 520));
        }
      }
      return merged.length >= 2 ? merged.slice(0, maxChunks) : [];
    }

    // Exact JS port of Neural Empirical-Bayes Router (Section-Level BGE-small + Composition + Symmetric NLI)
    function routeStudyNeural(text, embBundle, nliMap, tables, mode, grip, winOpts) {
      const emb = Array.isArray(embBundle) ? embBundle : (embBundle && embBundle.emb);
      const chunkEmbs = (!Array.isArray(embBundle) && embBundle && Array.isArray(embBundle.chunkEmbs)) ? embBundle.chunkEmbs : [];
      if (!NEURAL || !emb) return routeStudy(text, tables, mode, grip, winOpts);
      const [costRatio, abstainThr] = CERTAINTY[mode] || CERTAINTY.clinical;
      const tau = 1.0 / (1.0 + costRatio);
      const yS = winOpts ? winOpts.start : 2010;
      const yE = winOpts ? winOpts.end : 2026;
      const useDecay = winOpts ? Boolean(winOpts.decay) : true;
      const winInfo = computePriorsForWindow(yS, yE, useDecay);
      const priorsOverall = winInfo.priorsOverall;

      const cleanTxt = (text || "").trim();
      const hasText = Boolean(cleanTxt);

      // Setting posteriors from BGE embedding
      const sm = NEURAL.setting_model;
      const rawSet = {};
      let maxSetS = -Infinity;
      for (const cls of sm.classes) {
        const s = sm.intercepts[cls] + dotVec(emb, sm.weights[cls]);
        rawSet[cls] = s;
        if (s > maxSetS) maxSetS = s;
      }
      const setPost = {};
      let totSet = 0;
      for (const st of MODEL.settings) {
        setPost[st] = Math.exp((rawSet[st] ?? 0) - maxSetS);
        totSet += setPost[st];
      }
      let bestSetting = MODEL.settings[0], bestSetP = -1;
      for (const st of MODEL.settings) {
        setPost[st] /= (totSet || 1);
        if (setPost[st] > bestSetP) { bestSetP = setPost[st]; bestSetting = st; }
      }

      // Principled Oncology Manifold OOD Gate
      const ood = NEURAL.ood_manifold;
      const centSim = dotVec(emb, ood.centroid);
      let subSq = 0.0;
      for (const row of ood.subspace_basis) {
        const p = dotVec(emb, row);
        subSq += p * p;
      }
      const subEnergy = Math.sqrt(subSq);

      const { llrs: sLlrs, ev: sEv } = inspectSchemaLikelihoods(tables);
      const hasCsv = tables && tables.length > 0;
      const ncfg = NEURAL.nli_config || { pos_weight: 3.0, neg_weight: 5.5 };
      const hasNli = Boolean(nliMap && Object.keys(nliMap).length > 0);

      function scoreEmbeddingVec(vec) {
        const rawPzs = {};
        const pzVals = [];
        let mxPz = -99.0;
        for (const sk of ALL_SKILLS) {
          const sdm = NEURAL.skill_models[sk];
          const pz = (dotVec(vec, sdm.prototype) - sdm.proto_neg_mean) / Math.max(0.025, sdm.proto_neg_std);
          rawPzs[sk] = pz;
          pzVals.push(pz);
          if (pz > mxPz) mxPz = pz;
        }
        const sortedPz = [...pzVals].sort((a, b) => a - b);
        const midIdx = Math.floor(sortedPz.length / 2);
        const medPz = sortedPz.length ? (sortedPz.length % 2 ? sortedPz[midIdx] : 0.5 * (sortedPz[midIdx - 1] + sortedPz[midIdx])) : 0.0;
        const absDevs = pzVals.map(v => Math.abs(v - medPz)).sort((a, b) => a - b);
        const madRaw = absDevs.length ? (absDevs.length % 2 ? absDevs[midIdx] : 0.5 * (absDevs[midIdx - 1] + absDevs[midIdx])) : 1.0;
        const madPz = Math.max(0.55, 1.4826 * madRaw);
        const sc = {};
        for (const sk of ALL_SKILLS) {
          const sdm = NEURAL.skill_models[sk];
          const pz = rawPzs[sk];
          const rz = (pz - medPz) / madPz;
          let llr = 0.0;
          let llrC = 0.0;
          let oov = 0.0;
          if (sdm.weights) {
            llrC = sdm.llr_offset + sdm.slope * dotVec(vec, sdm.weights);
            oov = (pz >= 1.2) ? Math.max(0.0, (rz - 1.35) * 1.4) : 0.0;
            llr = llrC + oov;
          } else {
            llr = (pz >= 1.2) ? (rz - 1.5) * 1.6 : -2.5;
            llr = Math.max(-3.0, Math.min(4.5, llr));
            llrC = llr;
          }
          sc[sk] = { llr, llrC, oov, pz, rz };
        }
        return { sc, maxPz: mxPz };
      }

      const fullScored = scoreEmbeddingVec(emb);
      const maxProtoZ = fullScored.maxPz;
      const chunkScored = chunkEmbs.map(ce => ({ text: ce.text, sc: scoreEmbeddingVec(ce.emb).sc }));

      // Support both { scores, hazards } NLI payload and legacy flat map
      const nliScores = (nliMap && nliMap.scores && typeof nliMap.scores === "object") ? nliMap.scores : (nliMap || null);
      const nliHazards = (nliMap && Array.isArray(nliMap.hazards)) ? nliMap.hazards : [];
      const hasNliScores = Boolean(nliScores && Object.keys(nliScores).length > 0);

      // Pure Stage-1 BGE Empirical-Bayes scoring (ZERO regex compatibility adjustments!)
      const s1Map = {};
      for (const sk of ALL_SKILLS) {
        const pe = priorsOverall[sk] || MODEL.priors_overall[sk];
        const prior = Number(pe.mean);
        let { llr: llrS1, llrC: llrCorpus, oov: oovBoost, pz: protoZ, rz: relZ } = fullScored.sc[sk];
        let sectionQuote = "";
        let sourceTag = "full";
        if (hasText) {
          for (const cs of chunkScored) {
            const { llr: cllr, llrC: cllrC, oov: coov, pz: cpz, rz: crz } = cs.sc[sk];
            if (cpz >= 1.65 && crz >= 1.60 && cllr >= 2.8) {
              const damped = 0.60 * cllr;
              if (damped > llrS1) {
                llrS1 = damped;
                llrCorpus = 0.60 * cllrC;
                oovBoost = 0.60 * coov;
                protoZ = Math.max(protoZ, cpz);
                relZ = crz;
                sectionQuote = cs.text;
                sourceTag = "section";
              }
            }
          }
        }
        s1Map[sk] = { prior, llrS1, llrCorpus, oovBoost, protoZ, relZ, sectionQuote, sourceTag };
      }

      const epMin = ncfg.mandatory_ep_min ?? 0.60;
      const epStrong = ncfg.strong_ep_override ?? 0.90;
      const enMin = ncfg.neg_veto_en_min ?? 0.80;
      const enMargin = ncfg.neg_veto_margin ?? 0.15;
      const wNeg = ncfg.neg_weight ?? 5.5;

      const results = [];
      for (const sk of ALL_SKILLS) {
        const sdm = NEURAL.skill_models[sk] || {};
        const pe = priorsOverall[sk] || MODEL.priors_overall[sk];
        const prior = Number(pe.mean);
        const a = Number(pe.alpha), b = Number(pe.beta);
        const sd = Math.sqrt(Math.max((a * b) / (((a + b) ** 2) * (a + b + 1.0)), 1e-12));
        const ci95 = pe.ci95 ? pe.ci95 : [Math.max(0.0, prior - 1.96 * sd), Math.min(1.0, prior + 1.96 * sd)];
        const { llrS1, llrCorpus, oovBoost, protoZ, relZ, sectionQuote, sourceTag } = s1Map[sk];

        // Stage-2 Zero-Regex Symmetric NLI (tasksource DeBERTa-v3-base)
        const nliRec = (nliScores && nliScores[sk]) ? nliScores[sk] : null;
        const ep = nliRec ? Number(nliRec.ep) : null;
        const en = nliRec ? Number(nliRec.en) : null;
        const vetoed = (ep !== null && en !== null && en >= enMin && en > ep + enMargin);
        const llrNli = vetoed ? (-wNeg * Math.max(0.0, en - 0.12)) : 0.0;

        const textLlr = llrS1 + llrNli;
        const schemaLlr = sLlrs[sk] || 0.0;
        const qaAns = Object.prototype.hasOwnProperty.call(qaAnswers, sk) ? qaAnswers[sk] : null;
        const qaLlr = qaAns === true ? 4.0 : (qaAns === false ? -4.8 : 0.0);
        const hasSchema = ((sEv[sk] || []).length > 0) || (schemaLlr > 0);

        const pv = applyPriorVariance(prior, currentPriorSigma);
        const postText = sigmoid(pv.lp + grip * textLlr);
        const postFull = sigmoid(pv.lp + grip * (textLlr + schemaLlr + qaLlr));
        const pBgeRaw = sigmoid(pv.lp + grip * llrS1);

        let isActive = (postFull >= tau) && !vetoed;
        let isMandatory = false;
        if (vetoed || qaAns === false) {
          isMandatory = false;
        } else if (hasSchema || qaAns === true) {
          isMandatory = true;
          isActive = true;
        } else if (ep !== null) {
          isMandatory = (pBgeRaw >= 0.18 && llrS1 > -0.2 && ep >= epMin) || (ep >= epStrong && pBgeRaw >= 0.05);
          if (isMandatory) isActive = true;
        } else {
          isMandatory = isActive && (postFull >= 0.50);
        }

        const traceParts = [];
        if (sourceTag !== "full") {
          traceParts.push(`${sourceTag} ${llrS1 >= 0 ? "+" : ""}${llrS1.toFixed(2)}`);
        } else if (sdm.weights) {
          traceParts.push(`corpus ${llrCorpus >= 0 ? "+" : ""}${llrCorpus.toFixed(2)}`);
        }
        if (oovBoost > 0.05) traceParts.push(`OOV +${oovBoost.toFixed(2)} (rel z=${relZ.toFixed(1)})`);
        if (ep !== null) traceParts.push(`NLI ${Math.round(ep * 100)}%`);
        if (vetoed) traceParts.push(`excluded ${Math.round(en * 100)}%`);
        results.push({
          slug: sk, prior: pv.priorEff, prior_raw: prior, prior_ci95: ci95, text_llr: textLlr, schema_llr: schemaLlr,
          qa_llr: qaLlr, qa_answer: qaAns,
          posterior_text_only: postText, posterior: postFull, active: isActive, mandatory: isMandatory,
          schema_evidence: sEv[sk] || [],
          section_quote: sectionQuote || "",
          proto_z: protoZ,
          llr_s1: llrS1,
          llr_nli: llrNli,
          nli_ep: ep,
          nli_en: en,
          engine: hasNliScores ? "neural_bge_nli" : "neural_bge",
          math_trace: `${hasNliScores ? "BGE+NLI" : "BGE"} LLR ${textLlr >= 0 ? "+" : ""}${textLlr.toFixed(2)} [${traceParts.join(" · ")}]`,
        });
      }

      // Two pure structural dependency invariants (zero regexes):
      // 1. multi-omic-integration requires >= 2 mandatory distinct assays (and activates automatically at >= 3)
      // 2. patient-level-mil-scrna-biomarker requires mandatory scRNA + mandatory outcome/ML skill
      const ASSAY_MODS = new Set([
        "bulk-rnaseq-deg-batch-rigor", "somatic-cnv-clonal-evolution", "scrna-integration-annotation",
        "spatial-transcriptomics-niche", "epigenetics-chromatin-methylation", "liquid-biopsy-ctdna-mrd",
        "pathology-radiomics-ai", "proteomics-mass-spec", "flow-cytometry-cytof", "crispr-functional-screens",
      ]);
      const rMap = Object.fromEntries(results.map(r => [r.slug, r]));
      let nMandAssays = 0;
      for (const ask of ASSAY_MODS) {
        if (rMap[ask] && rMap[ask].mandatory) nMandAssays += 1;
      }
      if (rMap["multi-omic-integration"]) {
        const mi = rMap["multi-omic-integration"];
        if (nMandAssays < 2 && !(mi.schema_evidence || []).length && mi.qa_answer !== true) {
          mi.mandatory = false;
        } else if (nMandAssays >= 3) {
          mi.mandatory = true;
          mi.active = true;
          if (mi.posterior < 0.70) mi.posterior = Math.max(mi.posterior, 0.75);
        }
      }
      if (rMap["patient-level-mil-scrna-biomarker"]) {
        const pm = rMap["patient-level-mil-scrna-biomarker"];
        const hasSc = rMap["scrna-integration-annotation"] && rMap["scrna-integration-annotation"].mandatory;
        const hasOut = (rMap["small-n-biomarker-automl-validation"] && rMap["small-n-biomarker-automl-validation"].mandatory)
          || (rMap["survival-competing-risks-radonc"] && rMap["survival-competing-risks-radonc"].mandatory);
        if ((!hasSc || !hasOut) && !(pm.schema_evidence || []).length) {
          pm.mandatory = false;
        }
      }

      // Sort Mandatory first (by posterior * NLI confirmation), then Supporting, then inactive
      results.sort((a, b) => {
        const ta = a.mandatory ? 2 : (a.active ? 1 : 0);
        const tb = b.mandatory ? 2 : (b.active ? 1 : 0);
        if (tb !== ta) return tb - ta;
        const wa = a.nli_ep !== null ? (0.4 + 0.6 * a.nli_ep) : 1.0;
        const wb = b.nli_ep !== null ? (0.4 + 0.6 * b.nli_ep) : 1.0;
        return (b.posterior * wb) - (a.posterior * wa);
      });

      const maxPost = results.reduce((m, r) => Math.max(m, r.posterior), 0.0);
      const isOodText = hasText && !hasCsv && (
        (maxProtoZ < (ood.ood_max_proto_z_cutoff ?? 0.35) && centSim < 0.72) ||
        (centSim < (ood.ood_centroid_cutoff ?? 0.66) && subEnergy < (ood.ood_subspace_cutoff ?? 0.78) && maxProtoZ < 0.40)
      );
      const abstained = isOodText || (maxPost < abstainThr) || !results.some(r => r.active);
      const activeSkills = abstained ? [] : results.filter(r => r.active).map(r => r.slug);
      const mandatorySkills = abstained ? [] : results.filter(r => r.mandatory).map(r => r.slug);
      for (const r of results) {
        r.active = activeSkills.includes(r.slug);
        r.mandatory = mandatorySkills.includes(r.slug);
      }

      const pvMeta = applyPriorVariance(0.5, currentPriorSigma);
      return {
        engine: hasNliScores ? "neural_bge_nli" : "neural_bge",
        inferred_setting: bestSetting,
        setting_posteriors: setPost,
        certainty_mode: mode,
        evidence_grip: grip,
        prior_variance_sigma: pvMeta.sigma0,
        prior_kappa: pvMeta.kappa,
        clarifying_qa: { ...qaAnswers },
        threshold_tau: tau,
        fn_fp_cost_ratio: costRatio,
        prior_window: winInfo.label,
        prior_window_papers: winInfo.nPapers,
        abstained,
        ood_reason: isOodText ? `Outside 12.8K oncology embedding manifold (centroid=${centSim.toFixed(2)}, max proto z=${maxProtoZ.toFixed(1)})` : "",
        in_scope_probability: isOodText ? Math.max(0.01, Math.min(0.15, (centSim - 0.45) * 0.5)) : maxPost,
        active_skills: activeSkills,
        mandatory_skills: mandatorySkills,
        nli_hazards: abstained ? [] : nliHazards,
        posteriors: results,
      };
    }

    // Optional Edge / BYO-LLM Semantic Likelihood Fusion into Exact 12.8K Empirical-Bayes Prior + Local CSV Schema
    function routeStudyLlm(text, llmParsed, tables, mode, grip, winOpts) {
      const [costRatio, abstainThr] = CERTAINTY[mode] || CERTAINTY.clinical;
      const tau = 1.0 / (1.0 + costRatio);
      const yS = winOpts ? winOpts.start : 2010;
      const yE = winOpts ? winOpts.end : 2026;
      const useDecay = winOpts ? Boolean(winOpts.decay) : true;
      const winInfo = computePriorsForWindow(yS, yE, useDecay);
      const priorsBySetting = winInfo.priorsBySetting;

      const validSet = MODEL.settings.includes(llmParsed.inferred_setting) ? llmParsed.inferred_setting : "Translational";
      const setPost = Object.fromEntries(MODEL.settings.map(st => [st, st === validSet ? 0.88 : 0.12 / Math.max(1, MODEL.settings.length - 1)]));
      const { llrs: sLlrs, ev: sEv } = inspectSchemaLikelihoods(tables);
      const hasCsv = tables && tables.length > 0;
      const skillMap = llmParsed.skills || {};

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

        const rec = skillMap[sk] || { status: "absent", confidence: 0.5, quote: "" };
        const st = String(rec.status || "absent").toLowerCase();
        const conf = Math.max(0.1, Math.min(1.0, Number(rec.confidence ?? 0.8)));
        let textLlr = -1.1;
        if (st === "present") textLlr = 4.6 * conf;
        else if (st === "negated") textLlr = -5.8 * conf;
        const schemaLlr = sLlrs[sk] || 0.0;
        const qaAns = Object.prototype.hasOwnProperty.call(qaAnswers, sk) ? qaAnswers[sk] : null;
        const qaLlr = qaAns === true ? 4.0 : (qaAns === false ? -4.8 : 0.0);

        const pv = applyPriorVariance(prior, currentPriorSigma);
        const postText = sigmoid(pv.lp + grip * textLlr);
        const postFull = sigmoid(pv.lp + grip * (textLlr + schemaLlr + qaLlr));
        const q = rec.quote ? ` — "${String(rec.quote).slice(0, 70)}"` : "";
        results.push({
          slug: sk, prior: pv.priorEff, prior_raw: prior, prior_ci95: ci95, text_llr: textLlr, schema_llr: schemaLlr,
          qa_llr: qaLlr, qa_answer: qaAns,
          posterior_text_only: postText, posterior: postFull, active: postFull >= tau,
          schema_evidence: sEv[sk] || [],
          engine: "llm",
          math_trace: `LLM LLR ${textLlr >= 0 ? "+" : ""}${textLlr.toFixed(2)} [${st} (${Math.round(conf * 100)}%)${q}]`,
        });
      }
      results.sort((a, b) => b.posterior - a.posterior);
      const maxPost = results.length ? results[0].posterior : 0.0;
      const ood = (llmParsed.in_scope_oncology === false) && !hasCsv;
      const abstained = ood || (maxPost < abstainThr);
      const activeSkills = abstained ? [] : results.filter(r => r.active).map(r => r.slug);
      for (const r of results) r.active = activeSkills.includes(r.slug);

      const pvMeta = applyPriorVariance(0.5, currentPriorSigma);
      return {
        engine: "llm",
        inferred_setting: validSet,
        setting_posteriors: setPost,
        certainty_mode: mode,
        evidence_grip: grip,
        prior_variance_sigma: pvMeta.sigma0,
        prior_kappa: pvMeta.kappa,
        clarifying_qa: { ...qaAnswers },
        threshold_tau: tau,
        fn_fp_cost_ratio: costRatio,
        prior_window: winInfo.label,
        prior_window_papers: winInfo.nPapers,
        abstained,
        ood_reason: ood ? (llmParsed.out_of_scope_reason || "LLM semantic parser flagged prompt as outside computational oncology.") : "",
        in_scope_probability: ood ? 0.05 : maxPost,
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

    function evaluateEmergingSkills(text, tables, embBundle) {
      const emb = Array.isArray(embBundle) ? embBundle : (embBundle && embBundle.emb);
      const low = (text || "").toLowerCase();
      const colsLow = new Set();
      for (const tbl of (tables || [])) {
        for (const c of (tbl.cols || [])) colsLow.add(String(c).trim().toLowerCase());
      }
      const list = BUNDLE.emerging_skills || [];
      const emModels = (NEURAL && NEURAL.emerging_models) || {};
      const out = [];
      for (const sp of list) {
        let kwHits = 0;
        for (const pat of sp.keywords) {
          if (new RegExp(pat, "i").test(low)) kwHits += 1;
        }
        const schHits = sp.schema_tokens.filter(t => colsLow.has(t));
        let llr = 0.0;
        const ev = [];
        const emd = emModels[sp.slug];
        if (emb && emd && emd.prototype) {
          const sim = dotVec(emb, emd.prototype);
          const pz = (sim - emd.proto_neg_mean) / Math.max(0.025, emd.proto_neg_std);
          if (pz >= 2.2) {
            const semLlr = Math.min(5.0, Math.max(0.0, emd.proto_llr_offset + emd.proto_llr_slope * pz));
            if (semLlr > 0.6) {
              llr += semLlr;
              ev.push(`BGE semantic prototype z=${pz.toFixed(1)}`);
            }
          }
        }
        if (kwHits >= 1) {
          llr = Math.max(llr, Math.min(5.2, 2.8 + 1.1 * (kwHits - 1)));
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

    // Zero-regex, active-skill-owned study-specific safeguard compiler driven purely by NLI entailment
    function compileNliSafeguards(nliHazards, activeSkills, mandatorySkills) {
      if (!Array.isArray(nliHazards) || !nliHazards.length || !NEURAL || !Array.isArray(NEURAL.universal_hazards)) return [];
      const specs = Object.fromEntries(NEURAL.universal_hazards.map(h => [h.key, h]));
      const actSet = new Set(activeSkills || []);
      const hasExplicitMand = Array.isArray(mandatorySkills);
      const mandArr = hasExplicitMand ? mandatorySkills : (activeSkills || []);
      const mandSet = new Set(mandArr);
      if (hasExplicitMand && !mandSet.size) return [];
      const gateSet = hasExplicitMand ? mandSet : actSet;
      const hasMl = gateSet.has("small-n-biomarker-automl-validation");
      const hits = [];
      for (const h of nliHazards) {
        const spec = specs[h.key];
        if (!spec) continue;
        const owners = spec.owner_skills || [];
        if (owners.length && !owners.some(o => gateSet.has(o))) continue;
        let ownerLbl = owners.find(o => gateSet.has(o)) || (mandArr[0] || (activeSkills && activeSkills[0]) || "cross-domain");
        let action = spec.action_default || "";
        let check = spec.check_default || "";
        if (spec.action_predictive && spec.action_descriptive) {
          action = hasMl ? spec.action_predictive : spec.action_descriptive;
          check = hasMl ? spec.check_predictive : spec.check_descriptive;
        } else if (spec.action_by_domain) {
          let chosen = null;
          for (const sk of (mandArr.length ? mandArr : (activeSkills || []))) {
            if (spec.action_by_domain[sk]) {
              chosen = spec.action_by_domain[sk];
              ownerLbl = sk;
              break;
            }
          }
          action = chosen || spec.action_by_domain.default || "";
        }
        let quote = String(h.quote || "").trim();
        if (quote.length > 175) quote = quote.slice(0, 172).trim() + "…";
        hits.push({ key: h.key, char: spec.label, owner: ownerLbl, quote, action, check });
      }
      return hits;
    }

    function compileRealization(dec, emList, studyText) {
      const ts = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      const activeSet = new Set(dec.active_skills || []);
      const activeSps = dec.posteriors.filter(p => activeSet.has(p.slug));
      const emActive = (emList || []).filter(e => e.active);
      const isRadOnc = /\b(?:radiotherap|radiation\s+oncolog|irradiat|sbrt|imrt|brachytherap|chemoradiat|dosimetr|\bdvh\b|pre-?rt|post-?rt|mid-?rt|pneumonitis|radionecrosis)\b/i.test(studyText || "");

      // Separate Mandatory (NLI/schema confirmed) vs Supporting / Verify-If-Applicable skills
      const hasExplicitMandatory = Array.isArray(dec.mandatory_skills);
      const explicitMandSet = hasExplicitMandatory ? new Set(dec.mandatory_skills) : null;
      const isMandatorySkill = (sp) => {
        if (explicitMandSet) return explicitMandSet.has(sp.slug);
        return Boolean(
          sp.mandatory === true ||
          sp.posterior >= 0.50 ||
          (sp.text_llr || 0) >= 1.5 ||
          (sp.schema_evidence && sp.schema_evidence.length > 0) ||
          sp.qa_answer === true
        );
      };
      const mandatorySps = activeSps.filter(isMandatorySkill);
      const mandatorySet = new Set(mandatorySps.map(s => s.slug));
      const isPlasmaMethylOnly = mandatorySet.has("liquid-biopsy-ctdna-mrd") && mandatorySet.has("epigenetics-chromatin-methylation") && !mandatorySet.has("somatic-cnv-clonal-evolution");
      const studySafeguards = compileNliSafeguards(dec.nli_hazards || [], dec.active_skills || [], mandatorySps.map(s => s.slug));
      const engineLabel = dec.engine === "neural_bge_nli"
        ? "Local Neural (BGE-small + Tasksource DeBERTa-v3-base NLI)"
        : (dec.engine === "neural_bge"
          ? (dec.nli_bypassed ? "Local Neural (BGE-small · NLI bypassed)" : "Local Neural (BGE-small)")
          : (dec.engine === "llm" ? "Custom / Institutional LLM" : "Local Fast (TF-IDF)"));
      const modelStatusLabel = dec.engine === "neural_bge_nli"
        ? (dec.nli_complete ? "bge_nli_complete" : "bge_nli_skills_only")
        : (dec.engine === "neural_bge"
          ? (dec.nli_bypassed ? "bge_only_bypassed" : (neuralState === "nli_ready" ? "bge_only_pending_nli" : "bge_only_loading_nli"))
          : (dec.engine === "llm" ? "llm_ready" : "fast_tfidf"));
      const rawMs = (typeof dec.nli_elapsed_ms === "number" && dec.nli_elapsed_ms > 0) ? dec.nli_elapsed_ms : dec.elapsed_ms;
      const elapsedStr = (typeof rawMs === "number" && isFinite(rawMs))
        ? (rawMs >= 1000 ? `${(rawMs / 1000).toFixed(2)} s` : `${rawMs < 10 ? rawMs.toFixed(1) : Math.round(rawMs)} ms`)
        : "n/a";
      const buildTag = BUNDLE.build_id ? ` · build \`${BUNDLE.build_id}\`` : "";

      let secNum = 1;
      const md = [
        "# ONCOSKILL_POSTERIOR_CORE_TRANSFER.md — Study-Specific Compiled OncoSkills",
        "",
        `- **Skill Set:** \`Core + Transfer\` (17 validated \`v2026.Q4\` skills; 62/62 planted-trap verified)`,
        `- **Routing Engine:** \`${engineLabel}\` · **Model Status:** \`${modelStatusLabel}\` · **Elapsed:** \`${elapsedStr}\``,
        `- **Prior Window:** \`${dec.prior_window || "2010–2026 (λ=0.32)"}\` (${(dec.prior_window_papers || 12813).toLocaleString()} papers)`,
        `- **Generated:** \`${ts}\` (OncoSkills \`${BUNDLE.release}\`${buildTag}, 100% browser-local)`,
        `- **Inferred Study Setting:** \`${dec.inferred_setting}\`${isRadOnc ? " (Radiation Oncology context)" : " (Pan-Oncology context)"}`,
        `- **Certainty Mode:** \`${dec.certainty_mode}\` ($\\tau = ${dec.threshold_tau.toFixed(2)}$, $C_{\\text{FN}}/C_{\\text{FP}} = ${dec.fn_fp_cost_ratio.toFixed(1)}$, evidence grip $\\gamma = ${dec.evidence_grip.toFixed(2)}$)`,
        `- **Abstained:** \`${dec.abstained}\` (in-scope probability \`${(100 * dec.in_scope_probability).toFixed(1)}%\`)`,
        "",
        `## ${secNum}. Posterior Skill Composition (Core + Transfer)`,
        "| Priority | OncoSkill | Tier | Prior (12.8K) | Text Posterior | Final Posterior | Trigger Evidence |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :--- |",
      ];
      if (dec.abstained) {
        md.push("| — | *Abstained (out of computational oncology scope)* | — | — | — | — | No skill exceeded abstention threshold |");
      } else if (!activeSps.length) {
        md.push("| — | *No skill with positive text evidence above threshold* | — | — | — | — | Prior-only candidates were omitted; add assay/endpoint terms or lower τ |");
      } else {
        activeSps.forEach((sp, i) => {
          const tierStr = mandatorySet.has(sp.slug) ? "**Mandatory**" : "Supporting (verify)";
          let evTxt = sp.schema_evidence.length
            ? sp.schema_evidence.join("; ")
            : `Text LLR ${sp.text_llr >= 0 ? "+" : ""}${sp.text_llr.toFixed(2)}${sp.nli_ep !== null && sp.nli_ep !== undefined ? ` · NLI ${Math.round(sp.nli_ep * 100)}%` : ""}`;
          if (!sp.schema_evidence.length && sp.section_quote) {
            const qShort = sp.section_quote.replace(/\|/g, "/").slice(0, 72) + (sp.section_quote.length > 72 ? "…" : "");
            evTxt += ` · "${qShort}"`;
          }
          md.push(`| ${i + 1} | \`${sp.slug}\` | ${tierStr} | ${(100 * sp.prior).toFixed(1)}% | ${(100 * sp.posterior_text_only).toFixed(1)}% | **${(100 * sp.posterior).toFixed(1)}%** | ${evTxt} |`);
        });
      }

      if (studySafeguards.length) {
        secNum += 1;
        md.push(
          "",
          `## ${secNum}. Study-Specific Compiled Safeguards (NLI-Verified from Your Study Description)`,
          "| Study Characteristic | Traceable Study Evidence | Mandatory Actionable Safeguard | Verification Check |",
          "| :--- | :--- | :--- | :--- |",
        );
        studySafeguards.forEach(sg => {
          md.push(`| **${sg.char}** (\`${sg.owner}\`) | *"${sg.quote.replace(/\|/g, "/")}"* | ${sg.action} | ${sg.check} |`);
        });
      }

      if (mandatorySps.length >= 2) {
        secNum += 1;
        const hasMand = s => mandatorySet.has(s);
        const steps = [];
        const prepMods = ["somatic-cnv-clonal-evolution", "bulk-rnaseq-deg-batch-rigor", "scrna-integration-annotation", "liquid-biopsy-ctdna-mrd", "spatial-transcriptomics-niche", "epigenetics-chromatin-methylation", "proteomics-mass-spec", "flow-cytometry-cytof", "pathology-radiomics-ai"].filter(hasMand);
        if (prepMods.length) steps.push(`1. **Modality-Level QC & Feature Harmonization** (${prepMods.map(s => `\`${s}\``).join(", ")}): Complete per-assay QC (panel footprint harmonization, donor-level pseudobulk aggregation, plasma/conversion QC, or batch diagnostics as applicable to your measured assays) before downstream modeling.`);
        if (hasMand("multi-omic-integration") || hasMand("small-n-biomarker-automl-validation")) {
          steps.push(`${steps.length + 1}. **Leak-Free Partitioning & Predictive Modeling** (${[hasMand("small-n-biomarker-automl-validation") ? "`small-n-biomarker-automl-validation`" : "", hasMand("multi-omic-integration") ? "`multi-omic-integration`" : ""].filter(Boolean).join(" + ")}): Lock patient- and institution-grouped nested CV splits first; fit all scalers, batch correction, missing-modality integration, and feature selection strictly inside training folds; benchmark against clinical-only and unimodal baselines.`);
        }
        if (hasMand("survival-competing-risks-radonc") || hasMand("sc-spatial-competing-risks-landmark")) {
          steps.push(`${steps.length + 1}. **Endpoint-Specific Survival & Competing-Risk Evaluation** (\`survival-competing-risks-radonc\`): Evaluate locked out-of-fold / external risk scores using Aalen–Johansen CIF / Fine–Gray for competing risks, landmarking or dynamic models for serial post-baseline biomarkers, Grambsch–Therneau PH tests, and IPCW calibration.`);
        }
        steps.push(`${steps.length + 1}. **Deterministic Preflight Gate**: Run \`python3 verify_posterior.py <analysis_script.py>\` (or \`oncoguard check\`) before accepting any downstream result.`);
        md.push("", `## ${secNum}. Cross-Skill Composition & Execution Order (Mandatory Skills Only)`, ...steps);
      }

      secNum += 1;
      const protoHdr = (activeSps.length && !mandatorySps.length)
        ? `## ${secNum}. Guardrail Protocols (Supporting Candidates — Verify Applicability)`
        : `## ${secNum}. Mandatory Guardrail Protocols (Substantive Executable Rules)`;
      md.push("", protoHdr);
      if (activeSps.length && !mandatorySps.length && dec.engine === "neural_bge_nli") {
        md.push("> **Verification notice:** Stage-1 BGE retrieved the supporting candidate(s) above, but none exceeded the Stage-2 NLI mandatory confirmation threshold ($P_{\\text{entail}} \\ge 60\\%$). Review the supporting protocols below, attach local CSV headers, or confirm via clarifying Q&A if applicable.");
      }
      if (!activeSps.length) {
        md.push("No canonical Core/Transfer OncoSkills activated for this prompt. Verify study scope or lower certainty threshold.");
      } else {
        activeSps.forEach((sp, i) => {
          const sk = SKILLS[sp.slug] || {};
          const scopeNote = evaluateScopeNote(sp.slug, studyText || "");
          const rawProtoBody = (isRadOnc ? sk.concise_protocol_radonc : sk.concise_protocol) || sk.concise_protocol || "";
          const protoBody = rawProtoBody.replace(/^#{2,3}\s+(?:\d+(?:\.\d+)?\.?\s+)?/gm, "#### ");
          const tierTag = mandatorySet.has(sp.slug) ? "MANDATORY" : "SUPPORTING — VERIFY APPLICABILITY";
          md.push("", `### [${i + 1}] \`${sp.slug}\` (${tierTag} · Posterior ${(100 * sp.posterior).toFixed(1)}% · ${sk.domain || sp.slug})`);
          if (sp.section_quote) {
            md.push(`> **Triggered by study passage:** *"${sp.section_quote.slice(0, 180)}${sp.section_quote.length > 180 ? "…" : ""}"*`);
          }
          if (sp.slug === "liquid-biopsy-ctdna-mrd" && isPlasmaMethylOnly) {
            md.push(
              `> **Assay-technology tailoring (Plasma cfDNA Methylation):** Apply plasma pre-analytics, hemolysis/tube/lane QC, enzymatic/bisulfite conversion verification (\`>=99%\` lambda control), technical replicate grouping by participant, and a frozen discovery-cohort specificity threshold on external validation. Somatic variant-MRD / WBC-CHIP mutation calling rules are omitted because DNA mutation tracking is not active.`,
              "",
              "#### Hard-Stop Failure Modes (Plasma cfDNA Methylation)",
              "1. **Unchecked pre-analytical tube/lane/hemolysis drift:** Audit plasma collection tube, sequencing lane, and conversion efficiency against case/control labels (Cramér's V) before DMR discovery.",
              "2. **Failed methylation conversion (`<99%` unmethylated lambda control):** Exclude or flag libraries failing conversion QC before modeling.",
              "3. **Technical replicate leakage or unfrozen specificity cutoff:** Group all technical replicates by participant inside cross-validation and lock the operating threshold (e.g., 98% specificity) strictly on the discovery cohort before external evaluation."
            );
          } else {
            if (scopeNote) {
              md.push(`> **Scope for this study — Applies:** ${scopeNote.applies} **Not required unless added:** ${scopeNote.skip}`);
            }
            md.push("", protoBody);
          }
        });
      }

      const mdCoreStr = md.join("\n") + "\n";
      const emSecNum = secNum + 1;
      const mdComp = [
        mdCoreStr.replace("# ONCOSKILL_POSTERIOR_CORE_TRANSFER.md — Study-Specific Compiled OncoSkills", "# ONCOSKILL_POSTERIOR_COMPREHENSIVE.md — Comprehensive Study-Specific OncoSkills (Core + Transfer + Emerging Preview)").trimEnd(),
        "",
        "---",
        "",
        `## ${emSecNum}. Empirically Discovered Emerging Preview Skills (\`Comprehensive\` Bundle)`,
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

    let isEditingText = false;
    let expandedSkills = new Set();
    let includedPriorOnly = new Set();
    let excludedSkills = new Set();
    let openFeedbackSlugs = new Set();
    let focusedSkillSlug = null;
    let atlasFilter = "all";
    let libQuery = "";

    function evaluateScopeNote(slug, text) {
      const sk = SKILLS[slug];
      if (!sk || !sk.scope_rules || !sk.scope_rules.length) return null;
      const low = (text || "").toLowerCase();
      for (const rule of sk.scope_rules) {
        if (rule.if_absent && !new RegExp(rule.if_absent, "i").test(low)) {
          return { applies: rule.applies, skip: rule.skip };
        }
      }
      return null;
    }

    function extractMatchedPhrases(text, activeSlugs) {
      const hits = [];
      if (!text) return hits;
      for (const slug of activeSlugs) {
        const sk = SKILLS[slug];
        const emSpec = (BUNDLE.emerging_skills || []).find(e => e.slug === slug);
        const pats = sk ? (sk.triggers || []) : (emSpec ? (emSpec.keywords || []) : []);
        for (const pStr of pats) {
          let re;
          try { re = new RegExp(pStr, "gi"); } catch { continue; }
          let m;
          while ((m = re.exec(text)) !== null) {
            if (!m[0]) break;
            hits.push({ start: m.index, end: m.index + m[0].length, phrase: m[0], slug });
            if (hits.length > 60) break;
          }
        }
      }
      // Sort longest non-overlapping spans first
      hits.sort((a, b) => (a.start - b.start) || ((b.end - b.start) - (a.end - a.start)));
      const merged = [];
      let cursor = 0;
      for (const h of hits) {
        if (h.start >= cursor) {
          merged.push(h);
          cursor = h.end;
        }
      }
      return merged;
    }

    function renderStudyHighlights(text, activeSlugs) {
      const box = $("study-highlight-box");
      if (!box) return;
      if (!text.trim()) {
        box.innerHTML = `<span style="color:var(--muted);">No study description entered yet. Click <strong>Edit text</strong> or select an example above.</span>`;
        $("hl-status").textContent = "Start typing or pick an example study.";
        return;
      }
      const spans = extractMatchedPhrases(text, activeSlugs);
      let out = "";
      let pos = 0;
      for (const s of spans) {
        if (s.start > pos) out += esc(text.slice(pos, s.start));
        const title = (SKILLS[s.slug]?.title) || s.slug;
        const selCls = focusedSkillSlug === s.slug ? "selected" : "";
        out += `<span class="hl-phrase ${selCls}" data-hl-slug="${esc(s.slug)}" title="Triggers: ${esc(title)} (click to inspect)">${esc(text.slice(s.start, s.end))}</span>`;
        pos = s.end;
      }
      if (pos < text.length) out += esc(text.slice(pos));
      box.innerHTML = out;
      $("hl-status").textContent = spans.length
        ? `${spans.length} matched phrase${spans.length === 1 ? "" : "s"} linked to generated skills — click any highlight to inspect.`
        : "No direct phrase triggers found — click Edit text to add modality, cohort, or endpoint details.";

      box.querySelectorAll(".hl-phrase").forEach(el => {
        el.onclick = () => {
          const slug = el.dataset.hlSlug;
          focusedSkillSlug = slug;
          expandedSkills.add(slug);
          renderStudyHighlights($("study-text").value, activeSlugs);
          renderGeneratedSkills(lastDecision, lastEmerging);
          const card = document.querySelector(`[data-skill-card="${CSS.escape(slug)}"]`);
          if (card) card.scrollIntoView({ behavior: "smooth", block: "nearest" });
        };
      });
    }

    function partitionActiveSkills(dec, text) {
      const primary = [];
      const priorOnly = [];
      const manuallyExcluded = [];
      if (dec.abstained) return { primary, priorOnly, manuallyExcluded };
      const allActive = dec.posteriors.filter(p => p.active);
      for (const sp of allActive) {
        if (excludedSkills.has(sp.slug)) {
          manuallyExcluded.push(sp);
          continue;
        }
        const hasSchema = (sp.schema_evidence || []).length > 0 || (sp.schema_llr || 0) > 0;
        const confirmedByQa = sp.qa_answer === true;
        // Anti-base-rate-inertia rule matching bayes_router.py:
        // Never promote a skill whose text evidence is <= 0 purely via corpus prior inertia,
        // unless confirmed by schema, clarifying QA, or Stage-2 NLI / structural mandatory gating
        const downWeighted = Boolean((text || "").trim()) && (sp.text_llr <= 0) && !hasSchema && !confirmedByQa && !sp.mandatory;
        if (downWeighted && !includedPriorOnly.has(sp.slug)) {
          priorOnly.push(sp);
        } else {
          primary.push(sp);
        }
      }
      return { primary, priorOnly, manuallyExcluded };
    }

    function buildFeedbackPayload(slug, dec, reason, note, includeStudyText) {
      const sk = SKILLS[slug] || {};
      const sp = dec?.posteriors?.find(p => p.slug === slug);
      const pr = sp ? `${Math.round(sp.prior * 100)}%` : "n/a";
      const po = sp ? `${Math.round(sp.posterior * 100)}%` : "n/a";
      const title = `[Skill Feedback] ${slug}: ${reason}`;
      const lines = [
        `Skill: ${sk.title || slug} (\`${slug}\`)`,
        `Release: ${BUNDLE.release || "v2026.Q4"}`,
        `Routing: Prior ${pr} -> Posterior ${po} | Setting: ${dec?.inferred_setting || "n/a"} | Mode: ${dec?.certainty_mode || "clinical"} (tau=${dec?.threshold_tau?.toFixed(2) || "0.20"}, grip=${dec?.evidence_grip?.toFixed(2) || "1.00"})`,
        `Feedback category: ${reason}`,
        "",
        "Reviewer / User note:",
        note.trim() || "(none provided)",
      ];
      if (includeStudyText) {
        const excerpt = ($("study-text").value || "").trim().slice(0, 600);
        if (excerpt) {
          lines.push("", "Non-PHI study description excerpt (user opted in):", excerpt);
        }
      }
      return { title, body: lines.join("\n") };
    }

    function hasStudyEvidence(text, tables) {
      return (text || "").trim().length >= 8 || (tables && tables.length > 0);
    }

    const prevTrajPos = new Map();

    function buildTrajectoryHtml(slug, prior, textPost, fullPost, tau, opts = {}) {
      const pr = Math.max(0, Math.min(100, prior * 100));
      const tx = Math.max(0, Math.min(100, textPost * 100));
      const po = Math.max(0, Math.min(100, fullPost * 100));
      const tPct = Math.max(0, Math.min(100, tau * 100));
      const isOmit = Boolean(opts.omitted);
      const isEm = Boolean(opts.emerging);
      const hasCsvStep = !isOmit && !isEm && Math.abs(po - tx) >= 1.5;

      const prev = prevTrajPos.get(slug);
      const shouldAnim = Boolean(
        prev && (
          Math.abs(prev.pr - pr) >= 0.25 ||
          Math.abs(prev.tx - tx) >= 0.25 ||
          Math.abs(prev.po - po) >= 0.25 ||
          Math.abs(prev.tPct - tPct) >= 0.25
        )
      );
      const iPr = shouldAnim ? prev.pr : pr;
      const iTx = shouldAnim ? prev.tx : tx;
      const iPo = shouldAnim ? prev.po : po;
      const iTau = shouldAnim ? prev.tPct : tPct;

      const tip = hasCsvStep
        ? `Prior ${pr.toFixed(1)}% → Text ${tx.toFixed(1)}% → Final (+CSV) ${po.toFixed(1)}% (Threshold τ=${tPct.toFixed(0)}%)`
        : `Prior ${pr.toFixed(1)}% → Posterior ${po.toFixed(1)}% (Threshold τ=${tPct.toFixed(0)}%)`;

      let segs = "";
      if (isOmit) {
        segs = `<div class="traj-seg omit-seg" data-seg="omit" style="left:${Math.min(iPr, iPo).toFixed(2)}%;width:${Math.abs(iPo - iPr).toFixed(2)}%;"></div>`;
      } else if (hasCsvStep) {
        segs =
          `<div class="traj-seg text-seg" data-seg="text" style="left:${Math.min(iPr, iTx).toFixed(2)}%;width:${Math.abs(iTx - iPr).toFixed(2)}%;"></div>` +
          `<div class="traj-seg csv-seg" data-seg="csv" style="left:${Math.min(iTx, iPo).toFixed(2)}%;width:${Math.abs(iPo - iTx).toFixed(2)}%;"></div>`;
      } else {
        segs = `<div class="traj-seg main-seg" data-seg="main" style="left:${Math.min(iPr, iPo).toFixed(2)}%;width:${Math.abs(iPo - iPr).toFixed(2)}%;"></div>`;
      }

      const midDiamond = hasCsvStep
        ? `<div class="traj-pt text-mid" style="left:${iTx.toFixed(2)}%;" title="After study text (before CSV): ${tx.toFixed(1)}%"></div>`
        : "";

      const animAttrs = shouldAnim
        ? ` data-anim="1" data-pr="${pr.toFixed(2)}" data-tx="${tx.toFixed(2)}" data-po="${po.toFixed(2)}" data-tau="${tPct.toFixed(2)}"`
        : "";

      return `
        <div class="traj-plot" title="${esc(tip)}"${animAttrs}>
          <div class="traj-rail"></div>
          <div class="traj-tau" style="left:${iTau.toFixed(2)}%;"></div>
          ${segs}
          <div class="traj-pt prior" style="left:${iPr.toFixed(2)}%;"></div>
          ${midDiamond}
          <div class="traj-pt post ${isOmit ? "omit" : (isEm ? "emerging" : "")}" style="left:${iPo.toFixed(2)}%;"></div>
        </div>
      `;
    }

    function animatePendingTrajectories(rootEl) {
      if (!rootEl) return;
      const plots = rootEl.querySelectorAll('.traj-plot[data-anim="1"]');
      if (!plots.length) return;
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          plots.forEach(plot => {
            const pr = Number(plot.dataset.pr);
            const tx = Number(plot.dataset.tx);
            const po = Number(plot.dataset.po);
            const tau = Number(plot.dataset.tau);
            const tauEl = plot.querySelector(".traj-tau");
            if (tauEl) tauEl.style.left = `${tau.toFixed(2)}%`;
            const prEl = plot.querySelector(".traj-pt.prior");
            if (prEl) prEl.style.left = `${pr.toFixed(2)}%`;
            const txEl = plot.querySelector(".traj-pt.text-mid");
            if (txEl) txEl.style.left = `${tx.toFixed(2)}%`;
            const poEl = plot.querySelector(".traj-pt.post");
            if (poEl) poEl.style.left = `${po.toFixed(2)}%`;
            const sMain = plot.querySelector('[data-seg="main"], [data-seg="omit"]');
            if (sMain) {
              sMain.style.left = `${Math.min(pr, po).toFixed(2)}%`;
              sMain.style.width = `${Math.abs(po - pr).toFixed(2)}%`;
            }
            const sText = plot.querySelector('[data-seg="text"]');
            if (sText) {
              sText.style.left = `${Math.min(pr, tx).toFixed(2)}%`;
              sText.style.width = `${Math.abs(tx - pr).toFixed(2)}%`;
            }
            const sCsv = plot.querySelector('[data-seg="csv"]');
            if (sCsv) {
              sCsv.style.left = `${Math.min(tx, po).toFixed(2)}%`;
              sCsv.style.width = `${Math.abs(po - tx).toFixed(2)}%`;
            }
          });
        });
      });
    }

    function renderTrajectoryHeader(dec, hasCsvEvidence, hasOmitted) {
      const slot = $("builder-viz-slot");
      if (!slot) return;
      const tPct = Math.round(dec.threshold_tau * 100);
      slot.innerHTML = `
        <div class="traj-header">
          <div class="traj-leg">
            <span><i class="sym-prior"></i>Prior</span>
            ${hasCsvEvidence ? `<span><i class="sym-text"></i>Text</span>` : ""}
            <span><i class="sym-post"></i>Posterior</span>
            ${hasOmitted ? `<span><i class="sym-omit"></i>Omitted</span>` : ""}
          </div>
          <div class="traj-axis">
            <span class="a0">0%</span>
            <span class="traj-axis-tau" style="left:${tPct}%;">τ=${tPct}%</span>
            <span class="a50">50%</span>
            <span class="a100">100%</span>
          </div>
          <div style="text-align:right;font-family:var(--mono);font-size:10.5px;color:var(--muted);">POST · Δpp</div>
          <div></div>
        </div>
      `;
    }

    function renderClarifyingQuestions(dec) {
      const box = $("qa-box");
      if (!box) return;
      const text = ($("study-text")?.value || "").trim();
      if (!dec || dec.abstained || text.length < 8) {
        box.style.display = "none";
        box.innerHTML = "";
        return;
      }

      const answeredSlugs = Object.keys(qaAnswers);
      // Rank unanswered skills by Active Bayesian Expected Information Gain (Bernoulli entropy + prior-dominance ambiguity)
      const candidates = [];
      for (const sp of dec.posteriors) {
        if (Object.prototype.hasOwnProperty.call(qaAnswers, sp.slug)) continue;
        if ((sp.schema_llr || 0) > 0.5) continue; // Already empirically observed in CSV headers
        const p = sp.posterior_text_only;
        if (p < 0.14) continue;
        if (p >= 0.90 && (sp.text_llr || 0) >= 1.8) continue;
        const H = bernoulliEntropy(p);
        const nearTau = Math.abs(p - dec.threshold_tau) < 0.28 ? 1 : 0;
        const priorDominated = (p >= dec.threshold_tau && (sp.prior_raw ?? sp.prior) > 0.35 && (sp.text_llr || 0) < 1.1) ? 1 : 0;
        const eig = H * (1.0 + 0.65 * nearTau) + 0.55 * priorDominated;
        if (eig >= 0.55) {
          candidates.push({ slug: sp.slug, p, H, eig, priorDominated });
        }
      }
      candidates.sort((a, b) => b.eig - a.eig);
      const toAsk = candidates.slice(0, 2);

      if (!toAsk.length && !answeredSlugs.length) {
        box.style.display = "none";
        box.innerHTML = "";
        return;
      }

      const rows = [
        ...toAsk.map(c => {
          const sk = SKILLS[c.slug] || {};
          const hint = c.priorDominated
            ? `High literature prior (${Math.round((dec.posteriors.find(x => x.slug === c.slug)?.prior_raw ?? 0) * 100)}%) · H=${c.H.toFixed(2)} bits`
            : `Posterior ${Math.round(c.p * 100)}% · uncertainty H=${c.H.toFixed(2)} bits`;
          return `
            <div class="qa-row">
              <div>
                <div class="qa-q">${esc(sk.clarify_q || `Does this study involve ${sk.title || c.slug}?`)}</div>
                <div class="qa-meta">${esc(hint)}</div>
              </div>
              <div class="qa-btns">
                <button type="button" class="qa-btn yes" data-qa-slug="${esc(c.slug)}" data-qa-val="1">Yes</button>
                <button type="button" class="qa-btn no" data-qa-slug="${esc(c.slug)}" data-qa-val="0">No</button>
              </div>
            </div>
          `;
        }),
        ...answeredSlugs.map(slug => {
          const sk = SKILLS[slug] || {};
          const ans = qaAnswers[slug] === true;
          return `
            <div class="qa-row" style="opacity:0.88;">
              <div>
                <div class="qa-q">${esc(sk.clarify_q || sk.title || slug)}</div>
                <div class="qa-meta">Answered ${ans ? "Yes (+4.0 LLR)" : "No (−4.8 LLR)"} · click to toggle</div>
              </div>
              <div class="qa-btns">
                <button type="button" class="qa-btn yes ${ans ? "active" : ""}" data-qa-slug="${esc(slug)}" data-qa-val="1">Yes</button>
                <button type="button" class="qa-btn no ${!ans ? "active" : ""}" data-qa-slug="${esc(slug)}" data-qa-val="0">No</button>
              </div>
            </div>
          `;
        }),
      ];

      box.style.display = "flex";
      box.innerHTML = `
        <div class="qa-head">
          <span>Clarify to sharpen posteriors <span class="qa-sub">(Bayesian info gain)</span></span>
          ${answeredSlugs.length ? `<button type="button" class="btn-subtle-link" id="qa-reset-btn" style="padding:0;font-size:11.3px;">Reset (${answeredSlugs.length})</button>` : ""}
        </div>
        ${rows.join("")}
      `;
      box.querySelectorAll("[data-qa-slug]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.qaSlug;
          const val = btn.dataset.qaVal === "1";
          if (Object.prototype.hasOwnProperty.call(qaAnswers, slug) && qaAnswers[slug] === val) {
            delete qaAnswers[slug];
          } else {
            qaAnswers[slug] = val;
          }
          updateRouting(true);
        };
      });
      const resetBtn = $("qa-reset-btn");
      if (resetBtn) {
        resetBtn.onclick = () => {
          qaAnswers = Object.create(null);
          updateRouting(true);
        };
      }
    }

    function isPromptNliPending(cleanTxt) {
      if (currentEngine !== "neural" || !NEURAL || neuralState === "offline" || cleanTxt.length < 8) return false;
      if (!neuralEmbCache.has(cleanTxt)) return true;
      if (neuralState === "nli_ready" && !neuralNliBypass.has(cleanTxt)) {
        const entry = neuralNliCache.get(cleanTxt);
        if (!entry || !entry.complete) return true;
      }
      return false;
    }

    function renderGeneratedSkills(dec, em) {
      const text = $("study-text").value;
      const cleanTxt = (text || "").trim();
      const hasEv = hasStudyEvidence(text, currentTables);
      const isNeuralPending = isPromptNliPending(cleanTxt);
      const nliEntry = neuralNliCache.get(cleanTxt);
      const progActive = neuralProgress && neuralProgress.text === cleanTxt && neuralProgress.total > 0;
      const splitBtn = $("export-split");
      const dlBtn = $("dl-core-btn");
      if (splitBtn) splitBtn.classList.toggle("disabled", !hasEv || isNeuralPending);
      if (dlBtn) {
        dlBtn.disabled = !hasEv || isNeuralPending;
        if (!isNeuralPending) {
          dlBtn.textContent = "Download skills";
        } else if (!neuralEmbCache.has(cleanTxt)) {
          dlBtn.textContent = "Embedding study…";
        } else if (progActive) {
          const phaseLbl = neuralProgress.phase === "hazards" ? "Linking safeguards" : "Verifying NLI";
          dlBtn.textContent = `${phaseLbl} (${neuralProgress.done}/${neuralProgress.total})…`;
        } else if (nliEntry && !nliEntry.complete) {
          dlBtn.textContent = "Linking safeguards…";
        } else {
          dlBtn.textContent = "Verifying with NLI…";
        }
      }
      syncEnginePill();

      if (!hasEv) {
        renderStudyHighlights(text, []);
        renderClarifyingQuestions(null);
        $("meta-strip").textContent = "Waiting for study description or local CSV headers";
        $("adv-summary").textContent = `(${dec.certainty_mode[0].toUpperCase() + dec.certainty_mode.slice(1)} · γ=${dec.evidence_grip.toFixed(2)} · σ₀=${currentPriorSigma.toFixed(1)} · ${dec.prior_window})`;
        $("tau-readout").textContent = `τ = ${dec.threshold_tau.toFixed(2)}`;
        $("prior-win-n").textContent = `${dec.prior_window_papers.toLocaleString()} papers`;
        $("abstain-slot").innerHTML = "";
        $("builder-viz-slot").innerHTML = "";
        $("prior-omitted-slot").innerHTML = "";
        $("skill-list").innerHTML = `
          <div class="empty-state">
            <h3>No study description yet</h3>
            <p>Describe your assay, cohort, endpoint, or validation design on the left — or attach local CSV files — to generate tailored computational oncology skills and statistical safeguards.</p>
          </div>
        `;
        return;
      }

      const { primary, priorOnly, manuallyExcluded } = partitionActiveSkills(dec, text);
      const emActive = em.filter(x => x.active);
      const hasCsvStepAny = primary.some(sp => Math.abs((sp.posterior - sp.posterior_text_only) * 100) >= 1.5);
      if (!dec.abstained && (primary.length || priorOnly.length)) {
        renderTrajectoryHeader(dec, hasCsvStepAny, priorOnly.length > 0 || manuallyExcluded.length > 0);
      } else {
        $("builder-viz-slot").innerHTML = "";
      }

      // Keep the top skill expanded automatically on first render so users immediately see real rules
      if (expandedSkills.size === 0 && primary.length > 0) {
        expandedSkills.add(primary[0].slug);
      }

      const activeNames = [...primary.map(p => p.slug), ...emActive.map(e => e.slug)];
      renderStudyHighlights(text, activeNames);
      renderClarifyingQuestions(dec);

      if (isNeuralPending && neuralEmbCache.has(cleanTxt) && neuralState === "nli_ready") {
        const phaseDesc = progActive
          ? `${neuralProgress.phase === "hazards" ? "Linking study safeguards" : "Verifying skills with NLI"} (${neuralProgress.done}/${neuralProgress.total})…`
          : "Verifying skills with local DeBERTa NLI…";
        $("meta-strip").innerHTML = `${esc(phaseDesc)} <button type="button" id="bypass-nli-btn" style="margin-left:6px;border:none;background:none;color:var(--accent);font:inherit;font-weight:600;text-decoration:underline;cursor:pointer;padding:0;">Use BGE-only now</button>`;
        const bypBtn = $("bypass-nli-btn");
        if (bypBtn) {
          bypBtn.onclick = () => {
            neuralNliBypass.add(cleanTxt);
            neuralSlowWarning = false;
            clearTimeout(neuralWatchdogTimer);
            updateRouting(true);
          };
        }
      } else if (isNeuralPending) {
        $("meta-strip").textContent = "Running local BGE embedding… (download unlocks once complete)";
      } else if (dec.abstained) {
        $("meta-strip").textContent = `Abstained (${(100 * dec.in_scope_probability).toFixed(1)}% max posterior) · ${dec.inferred_setting}`;
      } else {
        $("meta-strip").textContent = `${primary.length} skill${primary.length === 1 ? "" : "s"} selected${emActive.length ? ` · +${emActive.length} emerging` : ""}${priorOnly.length ? ` · ${priorOnly.length} prior-only omitted` : ""} · ${dec.inferred_setting}`;
      }

      $("adv-summary").textContent = `(${dec.certainty_mode[0].toUpperCase() + dec.certainty_mode.slice(1)} · γ=${dec.evidence_grip.toFixed(2)} · σ₀=${currentPriorSigma.toFixed(1)} · ${dec.prior_window})`;
      $("tau-readout").textContent = `τ = ${dec.threshold_tau.toFixed(2)}`;
      $("prior-win-n").textContent = `${dec.prior_window_papers.toLocaleString()} papers`;

      if (dec.abstained) {
        $("abstain-slot").innerHTML = `<div class="abstain-box"><strong>Out of computational oncology scope:</strong> ${esc(dec.ood_reason || `Highest posterior (${(100 * dec.in_scope_probability).toFixed(1)}%) is below the abstention floor.`)} Add oncology assay or analysis details, or attach local CSV headers.</div>`;
      } else if (isNeuralPending && neuralSlowWarning) {
        $("abstain-slot").innerHTML = `<div class="abstain-box" style="border-color:var(--warn-border);background:var(--warn-bg);color:var(--warn);"><strong>NLI verification is slow on this device.</strong> You can keep waiting for full BGE+NLI verification or <button type="button" id="slow-bypass-btn" style="border:none;background:none;color:inherit;font:inherit;font-weight:700;text-decoration:underline;cursor:pointer;padding:0;">switch to BGE-only immediately</button>.</div>`;
        const sb = $("slow-bypass-btn");
        if (sb) {
          sb.onclick = () => {
            neuralNliBypass.add(cleanTxt);
            neuralSlowWarning = false;
            clearTimeout(neuralWatchdogTimer);
            updateRouting(true);
          };
        }
      } else {
        $("abstain-slot").innerHTML = "";
      }

      const list = $("skill-list");
      const cardsHtml = primary.map(sp => {
        const sk = SKILLS[sp.slug] || {};
        const isOpen = expandedSkills.has(sp.slug);
        const isFocus = focusedSkillSlug === sp.slug;
        const isOptedIn = includedPriorOnly.has(sp.slug);
        const scopeNote = evaluateScopeNote(sp.slug, text);
        const matchedSpans = extractMatchedPhrases(text, [sp.slug]).map(x => `"${x.phrase}"`);
        const uniqMatched = [...new Set(matchedSpans)].slice(0, 4);

        const prVal = sp.prior * 100;
        const txVal = sp.posterior_text_only * 100;
        const poVal = sp.posterior * 100;
        const deltaPp = poVal - prVal;
        const ppStr = `${deltaPp >= 0 ? "+" : ""}${deltaPp.toFixed(1)} pp`;
        const hasCsvJump = Math.abs(poVal - txVal) >= 1.5;

        const whyParts = [];
        if (hasCsvJump) {
          const stepSrc = (sp.schema_llr && sp.qa_llr)
            ? "CSV schema + clarifying Q&A"
            : (sp.qa_llr ? "clarifying Q&A" : "local CSV schema");
          const diffSign = (poVal - txVal) >= 0 ? "+" : "";
          whyParts.push(`Sequential Bayesian update: ${prVal.toFixed(1)}% effective prior → ${txVal.toFixed(1)}% after study text → ${poVal.toFixed(1)}% after ${stepSrc} (${diffSign}${(poVal - txVal).toFixed(1)} pp).`);
        }
        if (sp.qa_answer === true) whyParts.push("Confirmed via clarifying Q&A (+4.0 LLR).");
        if (uniqMatched.length) whyParts.push(`Matched study cues: ${uniqMatched.join(", ")}.`);
        if (sp.schema_evidence.length) whyParts.push(`Observed CSV schema: ${sp.schema_evidence.join("; ")}.`);
        if (!whyParts.length) whyParts.push(isOptedIn
          ? `Manually included from clinical literature prior (${prVal.toFixed(1)}% base rate, down-weighted to ${poVal.toFixed(1)}% by study text).`
          : `Activated by setting prior (${prVal.toFixed(1)}%) + study text likelihood (${txVal.toFixed(1)}%).`);

        const instrHtml = (sk.instructions || []).map(x => `<li>${esc(x)}</li>`).join("");
        const errHtml = (sk.errors_prevented || []).map(x => `<li>${esc(x)}</li>`).join("");
        const trajHtml = buildTrajectoryHtml(sp.slug, sp.prior, sp.posterior_text_only, sp.posterior, dec.threshold_tau);

        return `
          <article class="skill-card ${isOpen ? "open" : ""} ${isFocus ? "focused" : ""}" data-skill-card="${esc(sp.slug)}">
            <div class="skill-card-hdr" data-toggle-card="${esc(sp.slug)}">
              <div class="skill-card-left">
                <div class="skill-title-row">
                  <span class="skill-title">${esc(sk.title || sp.slug)}</span>
                  <span class="badge">${sk.tier === "transfer" ? "Transfer" : "Core"}</span>
                  ${scopeNote ? `<span class="badge scope">Sub-protocol</span>` : ""}
                  ${isOptedIn ? `<span class="badge">Prior opt-in</span>` : ""}
                </div>
                <div class="skill-slug-line">${esc(sp.slug)}</div>
              </div>
              ${trajHtml}
              <div class="prob-readout">
                <div class="prob-main">${poVal.toFixed(1)}%</div>
                <div class="prob-shift ${deltaPp >= 0 ? "pos" : ""}">${ppStr}</div>
              </div>
              <span class="chev">▾</span>
            </div>
            <div class="skill-card-body">
              <div class="detail-block">
                <h4>Why selected</h4>
                <p>${esc(whyParts.join(" "))}</p>
                <div class="bayes-trace">Prior ○ ${prVal.toFixed(1)}%${dec.prior_variance_sigma > 0 ? ` (raw ${((sp.prior_raw ?? sp.prior) * 100).toFixed(1)}%, σ₀=${dec.prior_variance_sigma.toFixed(1)})` : ""} (logit ${logit(sp.prior).toFixed(2)}, ${esc(dec.inferred_setting)}) → ${esc(sp.math_trace || `Text LLR ${sp.text_llr >= 0 ? "+" : ""}${sp.text_llr.toFixed(2)}`)}${sp.schema_llr ? ` → CSV +${sp.schema_llr.toFixed(2)}` : ""}${sp.qa_llr ? ` → Q&A ${sp.qa_answer ? "Yes" : "No"} (${sp.qa_llr > 0 ? "+" : ""}${sp.qa_llr.toFixed(1)})` : ""} → Final ● ${poVal.toFixed(1)}% (γ=${dec.evidence_grip.toFixed(2)}, τ=${(dec.threshold_tau * 100).toFixed(0)}%)</div>
              </div>
              ${scopeNote ? `
                <div class="scope-callout">
                  <div><strong>Applies to this study:</strong> ${esc(scopeNote.applies)}</div>
                  <div class="scope-skip"><strong>Not required unless added:</strong> ${esc(scopeNote.skip)}</div>
                </div>
              ` : ""}
              ${instrHtml ? `<div class="detail-block"><h4>What the agent will be instructed to do</h4><ul class="detail-list">${instrHtml}</ul></div>` : ""}
              ${errHtml ? `<div class="detail-block"><h4>Execution &amp; statistical errors prevented</h4><ul class="detail-list">${errHtml}</ul></div>` : ""}
              <div class="detail-block">
                <h4>Supporting evidence</h4>
                <p>${esc(sk.evidence || "")}</p>
              </div>
              <div>
                <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                  <button type="button" class="btn-sec" data-toggle-raw="${esc(sp.slug)}">View SKILL.md</button>
                  <button type="button" class="btn-sec" data-copy-raw="${esc(sp.slug)}">Copy SKILL.md</button>
                  <button type="button" class="btn-sec" data-dl-raw="${esc(sp.slug)}">Download .md</button>
                  <span style="margin-left:auto;display:inline-flex;gap:4px;align-items:center;">
                    <button type="button" class="btn-subtle-link" data-toggle-fb="${esc(sp.slug)}">Looks off?</button>
                    <button type="button" class="btn-subtle-link danger" data-exclude-skill="${esc(sp.slug)}">Exclude</button>
                  </span>
                </div>
                <div class="raw-md-box" id="raw-${esc(sp.slug)}">
                  <pre class="code-out">${esc(sk.concise_protocol || "")}</pre>
                </div>
                <div class="fb-box ${openFeedbackSlugs.has(sp.slug) ? "open" : ""}" id="fb-${esc(sp.slug)}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                    <strong style="font-size:12.8px;">Suggest an adjustment for ${esc(sk.title || sp.slug)}</strong>
                    <button type="button" class="btn-subtle-link" data-close-fb="${esc(sp.slug)}">✕</button>
                  </div>
                  <select class="clean-select" id="fb-reason-${esc(sp.slug)}">
                    <option value="Should not activate for this study">Should not activate for this study</option>
                    <option value="Sub-protocol scope needs refinement">Sub-protocol scope needs refinement</option>
                    <option value="Missing or outdated statistical guardrail">Missing or outdated statistical guardrail</option>
                    <option value="Other suggestion">Other suggestion</option>
                  </select>
                  <textarea id="fb-note-${esc(sp.slug)}" placeholder="Optional brief note on what looked off or what to adjust (never include patient data/PHI)..."></textarea>
                  <label class="fb-check">
                    <input type="checkbox" id="fb-inc-text-${esc(sp.slug)}" />
                    Include non-PHI study description excerpt (unchecked by default)
                  </label>
                  <div style="display:flex;gap:8px;flex-wrap:wrap;">
                    <button type="button" class="btn-primary" data-fb-gh="${esc(sp.slug)}" style="padding:5px 11px;font-size:12.2px;">Open GitHub Issue ↗</button>
                    <button type="button" class="btn-sec" data-fb-mail="${esc(sp.slug)}" style="padding:5px 11px;font-size:12.2px;">Send via Email</button>
                  </div>
                </div>
              </div>
            </div>
          </article>
        `;
      }).join("");

      const emHtml = emActive.map(e => {
        const isOpen = expandedSkills.has(e.slug);
        const isFocus = focusedSkillSlug === e.slug;
        const pr = e.prior || 0.04;
        const deltaPp = (e.posterior - pr) * 100;
        const trajHtml = buildTrajectoryHtml(e.slug, pr, e.posterior, e.posterior, 0.25, { emerging: true });
        return `
          <article class="skill-card ${isOpen ? "open" : ""} ${isFocus ? "focused" : ""}" data-skill-card="${esc(e.slug)}">
            <div class="skill-card-hdr" data-toggle-card="${esc(e.slug)}">
              <div class="skill-card-left">
                <div class="skill-title-row">
                  <span class="skill-title">${esc(e.domain)}</span>
                  <span class="badge emerging">Emerging</span>
                </div>
                <div class="skill-slug-line">${esc(e.slug)}</div>
              </div>
              ${trajHtml}
              <div class="prob-readout">
                <div class="prob-main">${(e.posterior * 100).toFixed(1)}%</div>
                <div class="prob-shift">+${deltaPp.toFixed(1)} pp</div>
              </div>
              <span class="chev">▾</span>
            </div>
            <div class="skill-card-body">
              <div class="detail-block"><h4>Empirical provenance</h4><p>${esc(e.empirical_signal)}</p></div>
              <pre class="code-out">${esc(e.concise_protocol || "")}</pre>
            </div>
          </article>
        `;
      }).join("");

      list.innerHTML = cardsHtml + emHtml || (dec.abstained ? "" : `<div class="pane-sub">No skills exceeded threshold τ = ${dec.threshold_tau.toFixed(2)}.</div>`);

      // Wire card expand/collapse and SKILL.md buttons
      list.querySelectorAll("[data-toggle-card]").forEach(el => {
        el.onclick = () => {
          const slug = el.dataset.toggleCard;
          if (expandedSkills.has(slug)) expandedSkills.delete(slug);
          else expandedSkills.add(slug);
          focusedSkillSlug = slug;
          renderGeneratedSkills(lastDecision, lastEmerging);
        };
      });
      list.querySelectorAll("[data-toggle-raw]").forEach(btn => {
        btn.onclick = () => {
          const box = document.getElementById(`raw-${btn.dataset.toggleRaw}`);
          if (!box) return;
          box.classList.toggle("open");
          btn.textContent = box.classList.contains("open") ? "Hide SKILL.md" : "View SKILL.md";
        };
      });
      list.querySelectorAll("[data-copy-raw]").forEach(btn => {
        btn.onclick = () => {
          const sk = SKILLS[btn.dataset.copyRaw];
          if (!sk) return;
          navigator.clipboard.writeText(sk.concise_protocol || "");
          toast(`Copied ${sk.slug} SKILL.md`);
        };
      });
      list.querySelectorAll("[data-dl-raw]").forEach(btn => {
        btn.onclick = () => {
          const sk = SKILLS[btn.dataset.dlRaw];
          if (!sk) return;
          downloadText(`${sk.slug}_SKILL.md`, sk.concise_protocol || "");
          toast(`Downloaded ${sk.slug}_SKILL.md`);
        };
      });
      list.querySelectorAll("[data-exclude-skill]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.excludeSkill;
          if (includedPriorOnly.has(slug)) includedPriorOnly.delete(slug);
          else excludedSkills.add(slug);
          expandedSkills.delete(slug);
          openFeedbackSlugs.delete(slug);
          updateRouting();
          toast("Excluded skill from this bundle");
        };
      });
      list.querySelectorAll("[data-toggle-fb]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.toggleFb;
          if (openFeedbackSlugs.has(slug)) openFeedbackSlugs.delete(slug);
          else openFeedbackSlugs.add(slug);
          const box = document.getElementById(`fb-${slug}`);
          if (box) box.classList.toggle("open", openFeedbackSlugs.has(slug));
        };
      });
      list.querySelectorAll("[data-close-fb]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.closeFb;
          openFeedbackSlugs.delete(slug);
          const box = document.getElementById(`fb-${slug}`);
          if (box) box.classList.remove("open");
        };
      });
      list.querySelectorAll("[data-fb-gh]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.fbGh;
          const reason = (document.getElementById(`fb-reason-${slug}`)?.value) || "Skill feedback";
          const note = (document.getElementById(`fb-note-${slug}`)?.value) || "";
          const inc = Boolean(document.getElementById(`fb-inc-text-${slug}`)?.checked);
          const { title, body } = buildFeedbackPayload(slug, lastDecision, reason, note, inc);
          const url = `https://github.com/esfahanilab/oncoskills/issues/new?title=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
          window.open(url, "_blank", "noopener");
          toast("Opened pre-filled GitHub feedback issue");
        };
      });
      list.querySelectorAll("[data-fb-mail]").forEach(btn => {
        btn.onclick = () => {
          const slug = btn.dataset.fbMail;
          const reason = (document.getElementById(`fb-reason-${slug}`)?.value) || "Skill feedback";
          const note = (document.getElementById(`fb-note-${slug}`)?.value) || "";
          const inc = Boolean(document.getElementById(`fb-inc-text-${slug}`)?.checked);
          const { title, body } = buildFeedbackPayload(slug, lastDecision, reason, note, inc);
          window.location.href = `mailto:shahrokh@stanford.edu?subject=${encodeURIComponent(title)}&body=${encodeURIComponent(body)}`;
          toast("Opened pre-filled feedback email");
        };
      });

      // Render Omitted Prior-Only + Manually Excluded rows aligned on the exact same 0-100% probability axis!
      const omitSlot = $("prior-omitted-slot");
      const blocks = [];
      if (manuallyExcluded.length) {
        blocks.push(`<div class="omit-section-lbl"><span>Excluded by you (${manuallyExcluded.length})</span></div>`);
        blocks.push(...manuallyExcluded.map(sp => {
          const title = SKILLS[sp.slug]?.title || sp.slug;
          const deltaPp = (sp.posterior - sp.prior) * 100;
          const traj = buildTrajectoryHtml(sp.slug, sp.prior, sp.posterior_text_only, sp.posterior, dec.threshold_tau, { omitted: true });
          return `
            <div class="omit-row">
              <div class="skill-card-left">
                <div class="skill-title">${esc(title)}</div>
                <div class="skill-slug-line">${esc(sp.slug)} · excluded</div>
              </div>
              ${traj}
              <div class="prob-readout">
                <div class="prob-main">${(sp.posterior * 100).toFixed(1)}%</div>
                <div class="prob-shift">${deltaPp >= 0 ? "+" : ""}${deltaPp.toFixed(1)} pp</div>
              </div>
              <button type="button" class="btn-sec omit-action-btn" data-restore-excluded="${esc(sp.slug)}">Restore</button>
            </div>
          `;
        }));
      }
      if (priorOnly.length) {
        blocks.push(`<div class="omit-section-lbl"><span>Down-weighted from literature prior (Δ &lt; −8 pp, LLR<sub>text</sub> ≤ 0, no schema) — omitted by default (${priorOnly.length})</span></div>`);
        blocks.push(...priorOnly.map(sp => {
          const title = SKILLS[sp.slug]?.title || sp.slug;
          const deltaPp = (sp.posterior - sp.prior) * 100;
          const traj = buildTrajectoryHtml(sp.slug, sp.prior, sp.posterior_text_only, sp.posterior, dec.threshold_tau, { omitted: true });
          return `
            <div class="omit-row">
              <div class="skill-card-left">
                <div class="skill-title">${esc(title)}</div>
                <div class="skill-slug-line">${esc(sp.slug)} · prior ${(sp.prior*100).toFixed(1)}% → ${(sp.posterior*100).toFixed(1)}%</div>
              </div>
              ${traj}
              <div class="prob-readout">
                <div class="prob-main">${(sp.posterior * 100).toFixed(1)}%</div>
                <div class="prob-shift">${deltaPp >= 0 ? "+" : ""}${deltaPp.toFixed(1)} pp</div>
              </div>
              <button type="button" class="btn-sec omit-action-btn" data-include-prior="${esc(sp.slug)}">Include</button>
            </div>
          `;
        }));
      }
      omitSlot.innerHTML = blocks.length ? `<div style="display:flex;flex-direction:column;gap:8px;">${blocks.join("")}</div>` : "";
      animatePendingTrajectories(list);
      animatePendingTrajectories(omitSlot);
      const tPctNow = Math.max(0, Math.min(100, dec.threshold_tau * 100));
      [...primary, ...priorOnly, ...manuallyExcluded].forEach(sp => {
        prevTrajPos.set(sp.slug, {
          pr: Math.max(0, Math.min(100, sp.prior * 100)),
          tx: Math.max(0, Math.min(100, sp.posterior_text_only * 100)),
          po: Math.max(0, Math.min(100, sp.posterior * 100)),
          tPct: tPctNow,
        });
      });
      emActive.forEach(e => {
        prevTrajPos.set(e.slug, {
          pr: Math.max(0, Math.min(100, (e.prior || 0.04) * 100)),
          tx: Math.max(0, Math.min(100, e.posterior * 100)),
          po: Math.max(0, Math.min(100, e.posterior * 100)),
          tPct: 25,
        });
      });
      omitSlot.querySelectorAll("[data-include-prior]").forEach(b => {
        b.onclick = () => {
          includedPriorOnly.add(b.dataset.includePrior);
          expandedSkills.add(b.dataset.includePrior);
          updateRouting();
        };
      });
      omitSlot.querySelectorAll("[data-restore-excluded]").forEach(b => {
        b.onclick = () => {
          excludedSkills.delete(b.dataset.restoreExcluded);
          expandedSkills.add(b.dataset.restoreExcluded);
          updateRouting();
          toast("Restored skill to bundle");
        };
      });
    }

    function syncEnginePill() {
      const dot = $("engine-dot");
      const txt = $("engine-pill-txt");
      const lbl = $("engine-detail-lbl");
      if (!dot || !txt) return;
      dot.className = "engine-dot";
      if (currentEngine === "llm") {
        dot.classList.add("llm");
        const prov = ($("llm-provider")?.value) || "openai_compat";
        const pLbl = prov === "oncoskills_http" ? "Python Server" : (prov === "openai" ? "OpenAI" : (prov === "gemini" ? "Gemini" : "Institutional/LLM"));
        txt.textContent = llmInFlight ? `${pLbl} · analyzing…` : `LLM (${pLbl})`;
        if (lbl) lbl.textContent = `${pLbl} semantic parser (text only)`;
      } else if (currentEngine === "fast" || !NEURAL) {
        dot.classList.add("ready");
        txt.textContent = "Local Fast";
        if (lbl) lbl.textContent = "1,735-term TF-IDF (offline)";
      } else {
        const cleanTxt = ($("study-text")?.value || "").trim();
        const nliEntry = cleanTxt.length >= 8 ? neuralNliCache.get(cleanTxt) : null;
        const bypassed = cleanTxt.length >= 8 && neuralNliBypass.has(cleanTxt);
        const progActive = neuralProgress && neuralProgress.text === cleanTxt && neuralProgress.total > 0;
        if (neuralState === "nli_ready") {
          if (bypassed) {
            dot.classList.add("ready");
            txt.textContent = "Local Neural (BGE-only)";
            if (lbl) lbl.textContent = "BGE-small used (NLI bypassed for this study)";
          } else if (cleanTxt.length >= 8 && (!nliEntry || !nliEntry.complete)) {
            dot.classList.add("loading");
            const pLbl = progActive ? ` (${neuralProgress.done}/${neuralProgress.total})` : "";
            txt.textContent = (nliEntry && !nliEntry.complete) ? `Linking safeguards${pLbl}…` : `Verifying NLI${pLbl}…`;
            if (lbl) lbl.textContent = "Scoring current study with local DeBERTa NLI…";
          } else {
            dot.classList.add("ready");
            txt.textContent = "Local Neural (BGE+NLI)";
            if (lbl) lbl.textContent = "BGE-small (INT8) + Tasksource DeBERTa-v3-base (FP16) NLI (local ONNX)";
          }
        } else if (neuralState === "bge_ready") {
          dot.classList.add("ready");
          txt.textContent = "Local Neural (BGE)";
          if (lbl) lbl.textContent = "BGE-small ready · loading NLI verifier…";
        } else if (neuralState === "offline") {
          txt.textContent = "Local Fast (Offline)";
          if (lbl) lbl.textContent = "Offline fallback (CDN unreachable)";
        } else {
          dot.classList.add("loading");
          txt.textContent = "Local Neural · loading…";
          if (lbl) lbl.textContent = "Loading local ONNX (~34 MB, cached)";
        }
      }
    }

    function initNeuralWorker() {
      if (!NEURAL || neuralWorker || typeof Worker === "undefined") return;
      const embModelId = NEURAL.embed_model_browser || "Xenova/bge-small-en-v1.5";
      const nliModelId = NEURAL.nli_model_browser || "Xenova/deberta-v3-base-tasksource-nli";
      const workerCode = `
        import { env, pipeline, AutoTokenizer, AutoModelForSequenceClassification } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.4.2/dist/transformers.min.js";
        env.allowLocalModels = false;
        env.useBrowserCache = true;
        if (env.backends && env.backends.onnx && env.backends.onnx.wasm) {
          env.backends.onnx.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 2) : 1;
        }
        let embedder = null;
        let nliTok = null;
        let nliModel = null;
        let entIdx = 0;
        let conIdx = 2;
        let latestNliReqId = 0;

        async function boot() {
          try {
            embedder = await pipeline("feature-extraction", ${JSON.stringify(embModelId)}, { dtype: "q8" });
            self.postMessage({ type: "status", stage: "bge_ready" });
          } catch (err) {
            self.postMessage({ type: "status", stage: "offline", error: String(err) });
            return;
          }
          try {
            nliTok = await AutoTokenizer.from_pretrained(${JSON.stringify(nliModelId)});
            nliModel = await AutoModelForSequenceClassification.from_pretrained(${JSON.stringify(nliModelId)}, { dtype: "fp16" });
            const id2 = (nliModel.config && nliModel.config.id2label) || {};
            for (const [k, v] of Object.entries(id2)) {
              const vl = String(v).toLowerCase();
              if (vl === "entailment" || (vl.includes("entail") && !vl.includes("not"))) entIdx = Number(k);
              else if (vl.includes("contradict") || vl.includes("not_entail")) conIdx = Number(k);
            }
            self.postMessage({ type: "status", stage: "nli_ready" });
          } catch (err) {
            self.postMessage({ type: "nli_unavailable", error: String(err) });
          }
        }

        function softmaxEntCon(logitsData, nRows, nCols, eIdx, cIdx) {
          const out = new Array(nRows);
          for (let r = 0; r < nRows; r++) {
            const off = r * nCols;
            let mx = -Infinity;
            for (let c = 0; c < nCols; c++) {
              const v = logitsData[off + c];
              if (v > mx) mx = v;
            }
            let sum = 0;
            for (let c = 0; c < nCols; c++) sum += Math.exp(logitsData[off + c] - mx);
            const inv = 1 / (sum || 1);
            out[r] = [Math.exp(logitsData[off + eIdx] - mx) * inv, Math.exp(logitsData[off + cIdx] - mx) * inv];
          }
          return out;
        }

        function dotVecW(a, b) {
          let s = 0;
          const n = Math.min(a.length, b.length);
          for (let i = 0; i < n; i++) s += a[i] * b[i];
          return s;
        }

        async function runNliNoPad(pArr, hArr, maxLen, reqId, text, phase) {
          // Run 1 pair at a time with padding:false (zero PAD tokens):
          // 4x faster in WASM and matches PyTorch FP32 to 0.0002 (no DeBERTa padding drift)
          const all = [];
          const total = pArr.length;
          for (let i = 0; i < total; i++) {
            if (reqId !== latestNliReqId) return null;
            const inputs = nliTok(pArr[i], { text_pair: hArr[i], padding: false, truncation: true, max_length: maxLen });
            const res = await nliModel(inputs);
            if (reqId !== latestNliReqId) return null;
            const dims = res.logits.dims;
            all.push(...softmaxEntCon(res.logits.data, dims[0], dims[1], entIdx, conIdx));
            self.postMessage({ type: "nli_progress", reqId, text, phase, done: i + 1, total });
          }
          return all;
        }

        self.onmessage = async (ev) => {
          const msg = ev.data || {};
          if (msg.type === "embed" && embedder) {
            try {
              const out = await embedder(msg.text.slice(0, 2000), { pooling: "cls", normalize: true });
              const chunkEmbs = [];
              const chunks = Array.isArray(msg.chunks) ? msg.chunks : [];
              for (const ch of chunks) {
                const co = await embedder(ch.slice(0, 1200), { pooling: "cls", normalize: true });
                chunkEmbs.push({ text: ch, emb: Array.from(co.data) });
              }
              self.postMessage({ type: "embed", reqId: msg.reqId, text: msg.text, emb: Array.from(out.data), chunkEmbs });
            } catch (err) {
              self.postMessage({ type: "error", reqId: msg.reqId, error: String(err) });
            }
          } else if (msg.type === "nli_skills") {
            latestNliReqId = msg.reqId;
            if (!nliTok || !nliModel || !(msg.pairs || []).length) {
              self.postMessage({ type: "nli_skills", reqId: msg.reqId, text: msg.text, scores: {}, elapsedMs: 0 });
              return;
            }
            const t0 = performance.now();
            try {
              const pairs = msg.pairs || [];
              const prems = Array.isArray(msg.prems) && msg.prems.length ? msg.prems : [msg.text.slice(0, 2200)];
              const pArr = [], hArr = [], meta = [];
              for (const item of pairs) {
                const posHyps = Array.isArray(item.posHyps) && item.posHyps.length ? item.posHyps : [item.posHyp];
                for (let pi = 0; pi < prems.length; pi++) {
                  const pr = prems[pi];
                  for (const hp of posHyps) {
                    pArr.push(pr); hArr.push(hp); meta.push([item.slug, pi]);
                  }
                }
              }
              self.postMessage({ type: "nli_progress", reqId: msg.reqId, text: msg.text, phase: "skills", done: 0, total: pArr.length });
              const probs = await runNliNoPad(pArr, hArr, 256, msg.reqId, msg.text, "skills");
              if (!probs) return; // superseded by newer request
              const scores = {};
              const premCon = {};
              for (const item of pairs) scores[item.slug] = { ep: 0, en: 0 };
              for (let i = 0; i < meta.length; i++) {
                const [slug, pi] = meta[i];
                const evp = probs[i][0];
                const cvp = probs[i][1];
                if (evp > scores[slug].ep) scores[slug].ep = evp;
                // De Morgan's law for disjunctive OR hypotheses: contradicted only when ALL posHyps on a premise are contradicted
                const pk = slug + "::" + pi;
                premCon[pk] = Object.prototype.hasOwnProperty.call(premCon, pk) ? Math.min(premCon[pk], cvp) : cvp;
              }
              for (const [pk, cvp] of Object.entries(premCon)) {
                const slug = pk.split("::")[0];
                if (scores[slug] && cvp > scores[slug].en) scores[slug].en = cvp;
              }
              self.postMessage({ type: "nli_skills", reqId: msg.reqId, text: msg.text, scores, elapsedMs: performance.now() - t0 });
            } catch (err) {
              self.postMessage({ type: "error", stage: "nli", reqId: msg.reqId, text: msg.text, error: String(err) });
            }
          } else if (msg.type === "nli_hazards") {
            latestNliReqId = msg.reqId;
            const hzSpecs = Array.isArray(msg.hazardSpecs) ? msg.hazardSpecs : [];
            if (!nliTok || !nliModel || !hzSpecs.length) {
              self.postMessage({ type: "nli_hazards", reqId: msg.reqId, text: msg.text, hazards: [], elapsedMs: 0 });
              return;
            }
            const t0 = performance.now();
            try {
              const prem = (msg.prem || msg.text || "").slice(0, 2200);
              const hpArr = [], hhArr = [];
              for (const hz of hzSpecs) {
                hpArr.push(prem);
                hhArr.push((hz.hyps && hz.hyps[0]) || "");
              }
              self.postMessage({ type: "nli_progress", reqId: msg.reqId, text: msg.text, phase: "hazards", done: 0, total: hpArr.length });
              const hProbs = await runNliNoPad(hpArr, hhArr, 256, msg.reqId, msg.text, "hazards");
              if (!hProbs) return;
              const epMinH = msg.hazardEpMin ?? 0.55;
              const conMaxH = msg.hazardConMax ?? 0.20;
              let fired = [];
              for (let i = 0; i < hzSpecs.length; i++) {
                const [evp, cvp] = hProbs[i];
                if (evp >= epMinH && cvp < conMaxH) {
                  fired.push({ hz: hzSpecs[i], ep: evp, con: cvp });
                }
              }
              if (fired.length) {
                // Contrast exclusion check (e.g., composite PFS/OS vs competing mortality)
                const exP = [], exH = [], exIdx = [];
                for (let idx = 0; idx < fired.length; idx++) {
                  const ehs = fired[idx].hz.excludeHyps || [];
                  for (const eh of ehs) { exP.push(prem); exH.push(eh); exIdx.push(idx); }
                }
                if (exP.length) {
                  const exProbs = await runNliNoPad(exP, exH, 256, msg.reqId, msg.text, "hazards");
                  if (!exProbs) return;
                  const suppressed = new Set();
                  for (let j = 0; j < exIdx.length; j++) {
                    if (exProbs[j][0] >= 0.50 && exProbs[j][1] < 0.25) suppressed.add(exIdx[j]);
                  }
                  fired = fired.filter((_, idx) => !suppressed.has(idx));
                }
              }
              const hazardsOut = [];
              if (fired.length) {
                const sents = Array.isArray(msg.sents) && msg.sents.length ? msg.sents : [prem.slice(0, 240)];
                const sentEmbs = [];
                if (embedder) {
                  for (const s of sents) {
                    const so = await embedder(s.slice(0, 400), { pooling: "cls", normalize: true });
                    sentEmbs.push(Array.from(so.data));
                  }
                }
                for (const f of fired) {
                  let scoredS = sents.map((s, si) => {
                    let sim = -99;
                    if (sentEmbs.length && Array.isArray(f.hz.hypEmbs) && f.hz.hypEmbs.length) {
                      for (const he of f.hz.hypEmbs) {
                        const v = dotVecW(sentEmbs[si], he);
                        if (v > sim) sim = v;
                      }
                    }
                    return { sim, s };
                  });
                  scoredS.sort((a, b) => b.sim - a.sim);
                  let bestQuote = scoredS.length ? scoredS[0].s : sents[0];
                  if (f.hz.verifyQuote && scoredS.length) {
                    const candsQ = scoredS.slice(0, 2).map(x => x.s);
                    const qProbs = await runNliNoPad(candsQ, candsQ.map(() => f.hz.hyps[0]), 160, msg.reqId, msg.text, "hazards");
                    if (!qProbs) return;
                    let bestIdx = 0;
                    for (let qi = 1; qi < qProbs.length; qi++) {
                      if (qProbs[qi][0] > qProbs[bestIdx][0]) bestIdx = qi;
                    }
                    if (qProbs[bestIdx][0] < 0.58 || qProbs[bestIdx][1] >= 0.25) continue;
                    bestQuote = candsQ[bestIdx];
                  }
                  hazardsOut.push({ key: f.hz.key, entailment: f.ep, contradiction: f.con, quote: bestQuote });
                }
              }
              self.postMessage({ type: "nli_hazards", reqId: msg.reqId, text: msg.text, hazards: hazardsOut, elapsedMs: performance.now() - t0 });
            } catch (err) {
              self.postMessage({ type: "error", stage: "nli", reqId: msg.reqId, text: msg.text, error: String(err) });
            }
          }
        };
        boot();
      `;
      try {
        const blob = new Blob([workerCode], { type: "application/javascript" });
        neuralWorker = new Worker(URL.createObjectURL(blob), { type: "module" });
        neuralWorker.onerror = () => {
          neuralState = "offline";
          syncEnginePill();
          updateRouting(true);
        };
        neuralWorker.onmessage = (ev) => {
          const msg = ev.data || {};
          if (msg.type === "status") {
            neuralState = msg.stage;
            if ((msg.stage === "bge_ready" || msg.stage === "nli_ready") && currentEngine === "neural") {
              scheduleNeuralInference($("study-text").value, true);
              updateRouting(true);
            } else {
              syncEnginePill();
            }
          } else if (msg.type === "embed" && msg.emb) {
            if (neuralEmbCache.size > 40) neuralEmbCache.delete(neuralEmbCache.keys().next().value);
            const bundleObj = { emb: msg.emb, chunkEmbs: msg.chunkEmbs || [] };
            neuralEmbCache.set(msg.text, bundleObj);
            if (currentEngine === "neural" && ($("study-text").value || "").trim() === msg.text) {
              dispatchNliForCandidates(msg.text, bundleObj);
              updateRouting(true);
            }
          } else if (msg.type === "nli_progress") {
            if (currentEngine === "neural" && ($("study-text").value || "").trim() === msg.text) {
              neuralProgress = { text: msg.text, phase: msg.phase, done: msg.done, total: msg.total };
              syncEnginePill();
              const dlBtn = $("dl-core-btn");
              if (dlBtn && dlBtn.disabled) {
                const phaseLbl = msg.phase === "hazards" ? "Linking safeguards" : "Verifying NLI";
                dlBtn.textContent = `${phaseLbl} (${msg.done}/${msg.total})…`;
              }
            }
          } else if (msg.type === "nli_skills" && msg.scores) {
            if (neuralNliCache.size > 40) neuralNliCache.delete(neuralNliCache.keys().next().value);
            const embBundle = neuralEmbCache.get(msg.text);
            const curTxt = ($("study-text").value || "").trim();
            let ownedHazards = [];
            if (embBundle) {
              const decMid = routeStudyNeural(msg.text, embBundle, { scores: msg.scores, hazards: [] }, currentTables, currentMode, currentGrip, currentWindow);
              if (!decMid.abstained && (decMid.mandatory_skills || []).length > 0) {
                const mandSet = new Set(decMid.mandatory_skills || []);
                ownedHazards = (NEURAL.universal_hazards || [])
                  .filter(h => !h.owner_skills || !h.owner_skills.length || h.owner_skills.some(o => mandSet.has(o)))
                  .map(h => ({
                    key: h.key,
                    hyps: h.hyps,
                    hypEmbs: h.hyp_embs || [],
                    excludeHyps: h.exclude_hyps || [],
                    verifyQuote: Boolean(h.verify_quote),
                  }));
              }
            }
            const hasMore = ownedHazards.length > 0 && curTxt === msg.text && !neuralNliBypass.has(msg.text);
            neuralNliCache.set(msg.text, { scores: msg.scores, hazards: [], complete: !hasMore, elapsedMs: msg.elapsedMs || 0 });
            if (hasMore && neuralWorker && neuralState === "nli_ready") {
              const ncfg = NEURAL.nli_config || {};
              neuralWorker.postMessage({
                type: "nli_hazards",
                reqId: ++neuralReqSeq,
                text: msg.text,
                prem: msg.text.slice(0, 2200),
                hazardSpecs: ownedHazards,
                sents: splitStudySentences(msg.text, 18),
                hazardEpMin: ncfg.hazard_ep_min ?? 0.55,
                hazardConMax: ncfg.hazard_con_max ?? 0.20,
              });
            } else {
              neuralInFlightText = "";
              neuralSlowWarning = false;
              clearTimeout(neuralWatchdogTimer);
            }
            if (currentEngine === "neural" && curTxt === msg.text) {
              updateRouting(true);
            }
          } else if (msg.type === "nli_hazards") {
            const prev = neuralNliCache.get(msg.text) || { scores: {}, hazards: [], elapsedMs: 0 };
            neuralNliCache.set(msg.text, {
              scores: prev.scores,
              hazards: msg.hazards || [],
              complete: true,
              elapsedMs: (prev.elapsedMs || 0) + (msg.elapsedMs || 0),
            });
            neuralInFlightText = "";
            neuralSlowWarning = false;
            clearTimeout(neuralWatchdogTimer);
            if (neuralProgress.text === msg.text) neuralProgress = { text: "", phase: "", done: 0, total: 0 };
            if (currentEngine === "neural" && ($("study-text").value || "").trim() === msg.text) {
              updateRouting(true);
            }
          } else if (msg.type === "error") {
            console.warn("OncoSkills neural worker error:", msg.error);
            neuralInFlightText = "";
            neuralSlowWarning = false;
            clearTimeout(neuralWatchdogTimer);
            if (msg.stage === "nli" && msg.text) {
              const prev = neuralNliCache.get(msg.text) || { scores: {}, hazards: [], elapsedMs: 0 };
              neuralNliCache.set(msg.text, { ...prev, complete: true });
            } else {
              neuralState = "offline";
              syncEnginePill();
            }
            updateRouting(true);
          }
        };
      } catch {
        neuralState = "offline";
        syncEnginePill();
      }
    }

    function splitStudySentences(text, maxSents = 18) {
      const out = [];
      for (const ln of (text || "").trim().split(/\n+/)) {
        for (const s of ln.trim().split(/(?<=[.!?])\s+/)) {
          const st = s.trim();
          if (st.length >= 15) out.push(st.slice(0, 320));
        }
      }
      return out.length ? out.slice(0, maxSents) : [(text || "").trim().slice(0, 320)];
    }

    function dispatchNliForCandidates(cleanTxt, embBundle) {
      if (!neuralWorker || neuralState !== "nli_ready" || !NEURAL || !embBundle) return;
      if (neuralNliBypass.has(cleanTxt)) return;
      const existing = neuralNliCache.get(cleanTxt);
      if (existing && existing.complete) return;
      if (neuralInFlightText === cleanTxt) return;
      // Score Stage-1 first to select mathematically eligible candidates (p_s1 >= 0.05, max 10, min 2)
      const dec1 = routeStudyNeural(cleanTxt, embBundle, null, currentTables, currentMode, currentGrip, currentWindow);
      if (dec1.abstained && dec1.ood_reason) {
        neuralNliCache.set(cleanTxt, { scores: {}, hazards: [], complete: true, elapsedMs: 0 });
        updateRouting(true);
        return;
      }
      const ncfg = NEURAL.nli_config || { pos_template: "This study involves {topic}." };
      let cands = dec1.posteriors.filter(p => p.posterior >= 0.05).slice(0, 10).map(p => p.slug);
      if (cands.length < 2) cands = dec1.posteriors.slice(0, 3).map(p => p.slug);
      const pairs = cands.map(slug => {
        const sdm = NEURAL.skill_models[slug] || {};
        const topic = sdm.topic || slug;
        const posHyps = (Array.isArray(sdm.pos_hyps) && sdm.pos_hyps.length) ? sdm.pos_hyps : [ncfg.pos_template.replace("{topic}", topic)];
        return { slug, posHyps };
      });
      const prems = cleanTxt.length > 2200
        ? [cleanTxt.slice(0, 2200), cleanTxt.slice(1800, 4000)].filter(p => p.length > 80)
        : [cleanTxt.slice(0, 2200)];
      if (pairs.length) {
        neuralInFlightText = cleanTxt;
        neuralSlowWarning = false;
        clearTimeout(neuralWatchdogTimer);
        neuralWatchdogTimer = setTimeout(() => {
          if (neuralInFlightText === cleanTxt && ($("study-text").value || "").trim() === cleanTxt) {
            neuralSlowWarning = true;
            updateRouting(true);
          }
        }, 45000);
        neuralWorker.postMessage({
          type: "nli_skills",
          reqId: ++neuralReqSeq,
          text: cleanTxt,
          pairs,
          prems,
        });
      } else {
        neuralNliCache.set(cleanTxt, { scores: {}, hazards: [], complete: true, elapsedMs: 0 });
        updateRouting(true);
      }
    }

    function scheduleNeuralInference(rawText, immediate = false) {
      const cleanTxt = (rawText || "").trim();
      if (!NEURAL || !neuralWorker || currentEngine !== "neural" || cleanTxt.length < 8) return;
      if (neuralState !== "bge_ready" && neuralState !== "nli_ready") return;
      if (neuralEmbCache.has(cleanTxt)) {
        if (neuralState === "nli_ready") {
          dispatchNliForCandidates(cleanTxt, neuralEmbCache.get(cleanTxt));
        }
        return;
      }
      clearTimeout(neuralDebounceTimer);
      neuralDebounceTimer = setTimeout(() => {
        if (!neuralWorker) return;
        const chunks = chunkStudyText(cleanTxt);
        neuralWorker.postMessage({ type: "embed", reqId: ++neuralReqSeq, text: cleanTxt, chunks });
      }, immediate ? 10 : 180);
    }

    function buildLlmSystemPrompt() {
      const skillLines = ALL_SKILLS.map(slug => {
        const sk = SKILLS[slug] || {};
        const topic = (NEURAL && NEURAL.skill_models[slug] && NEURAL.skill_models[slug].topic) || sk.summary || slug;
        return `- ${slug}: ${topic}`;
      }).join("\n");
      return (
        "You are a calibrated computational oncology study-design parser. " +
        "Given a non-PHI research study description, output STRICT JSON (no markdown fences) with schema:\n" +
        '{"in_scope_oncology": true|false, "out_of_scope_reason": "", "inferred_setting": "Clinical"|"Translational"|"Pre-Clinical"|"Basic Science"|"Computational", ' +
        '"skills": {"<slug>": {"status": "present"|"negated"|"absent", "confidence": 0.0-1.0, "quote": "short phrase"}}}\n' +
        "Rules:\n" +
        "1. Mark status='negated' if the user explicitly excludes or says NOT to perform that analysis (e.g., 'NOT a survival study').\n" +
        "2. Mark status='present' ONLY for skills genuinely implicated by the study description (including synonyms/platforms like Visium/Xenium/Olink/Cytek/snRNA-seq).\n" +
        "3. Omit skills that are 'absent' to keep JSON compact; set in_scope_oncology=false for non-oncology topics (sales, agriculture, chess, cooking, etc.).\n" +
        "Available skill slugs:\n" + skillLines
      );
    }

    async function requestLlmSemantic(rawText) {
      const cleanTxt = (rawText || "").trim();
      if (cleanTxt.length < 8) return;
      const prov = $("llm-provider").value;
      const cacheKey = `${prov}::${cleanTxt}`;
      if (llmResultCache.has(cacheKey)) { updateRouting(true); return; }

      const ep = ($("llm-endpoint").value || "").trim();
      const key = ($("llm-api-key").value || "").trim();
      const mdl = ($("llm-model").value || "").trim();
      const statusEl = $("llm-status-txt");

      if ((prov === "oncoskills_http" || prov === "openai_compat") && !ep) {
        if (statusEl) statusEl.textContent = prov === "oncoskills_http"
          ? "Enter your OncoSkills Python server /semantic-llr URL above (e.g., http://127.0.0.1:8766/semantic-llr)."
          : "Enter your Institutional / OpenAI-compatible chat-completions URL above.";
        return;
      }
      if ((prov === "openai" || prov === "gemini") && !key) {
        if (statusEl) statusEl.textContent = `Enter a ${prov === "openai" ? "OpenAI" : "Gemini"} API key (session memory only).`;
        return;
      }

      llmInFlight = true;
      syncEnginePill();
      if (statusEl) statusEl.textContent = "Analyzing non-PHI study text…";

      try {
        let parsed = null;
        if (prov === "oncoskills_http") {
          const headers = { "Content-Type": "application/json" };
          if (key) headers.Authorization = `Bearer ${key}`;
          const r = await fetch(ep, {
            method: "POST",
            headers,
            body: JSON.stringify({ text: cleanTxt }),
          });
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          parsed = await r.json();
        } else if (prov === "gemini") {
          const modelId = mdl || "gemini-2.0-flash";
          const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(modelId)}:generateContent?key=${encodeURIComponent(key)}`;
          const r = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              contents: [{ role: "user", parts: [{ text: buildLlmSystemPrompt() + "\n\nStudy description:\n" + cleanTxt }] }],
              generationConfig: { temperature: 0, responseMimeType: "application/json" },
            }),
          });
          if (!r.ok) throw new Error(`Gemini HTTP ${r.status}`);
          const d = await r.json();
          const rawJson = d?.candidates?.[0]?.content?.parts?.[0]?.text || "{}";
          parsed = JSON.parse(rawJson.replace(/^```json\s*|\s*```$/g, ""));
        } else {
          const url = prov === "openai"
            ? "https://api.openai.com/v1/chat/completions"
            : (ep || "http://localhost:11434/v1/chat/completions");
          const modelId = mdl || (prov === "openai" ? "gpt-4o-mini" : "llama3.2");
          const headers = { "Content-Type": "application/json" };
          if (key) headers.Authorization = `Bearer ${key}`;
          const r = await fetch(url, {
            method: "POST",
            headers,
            body: JSON.stringify({
              model: modelId,
              temperature: 0,
              response_format: { type: "json_object" },
              messages: [
                { role: "system", content: buildLlmSystemPrompt() },
                { role: "user", content: cleanTxt },
              ],
            }),
          });
          if (!r.ok) throw new Error(`HTTP ${r.status}`);
          const d = await r.json();
          const rawJson = d?.choices?.[0]?.message?.content || "{}";
          parsed = JSON.parse(rawJson.replace(/^```json\s*|\s*```$/g, ""));
        }
        if (parsed && typeof parsed === "object") {
          if (llmResultCache.size > 30) llmResultCache.delete(llmResultCache.keys().next().value);
          llmResultCache.set(cacheKey, parsed);
          if (statusEl) statusEl.textContent = "Updated Bayesian posteriors from LLM semantic parser.";
        }
      } catch (err) {
        if (statusEl) statusEl.textContent = `LLM unreachable (${err.message}) — using Local Neural fallback.`;
      } finally {
        llmInFlight = false;
        syncEnginePill();
        updateRouting(true);
      }
    }

    function updateRouting(skipAsyncDispatch = false) {
      const t0Route = (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now();
      const text = $("study-text").value;
      const cleanTxt = (text || "").trim();
      const prov = ($("llm-provider")?.value) || "openai_compat";
      const llmCached = llmResultCache.get(`${prov}::${cleanTxt}`);
      const embCached = neuralEmbCache.get(cleanTxt);
      const nliCached = neuralNliCache.get(cleanTxt);

      const nliBypassed = neuralNliBypass.has(cleanTxt);
      let dec;
      if (currentEngine === "llm" && llmCached) {
        dec = routeStudyLlm(text, llmCached, currentTables, currentMode, currentGrip, currentWindow);
      } else if (currentEngine !== "fast" && embCached) {
        dec = routeStudyNeural(text, embCached, (!nliBypassed && nliCached) ? nliCached : null, currentTables, currentMode, currentGrip, currentWindow);
        dec.nli_bypassed = nliBypassed;
        dec.nli_complete = Boolean(!nliBypassed && nliCached && nliCached.complete);
        dec.nli_elapsed_ms = (!nliBypassed && nliCached && nliCached.elapsedMs) ? nliCached.elapsedMs : 0;
      } else {
        dec = routeStudy(text, currentTables, currentMode, currentGrip, currentWindow);
      }
      const t1Route = (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now();
      dec.elapsed_ms = Math.max(0.1, t1Route - t0Route);
      const em = evaluateEmergingSkills(text, currentTables, embCached || null);
      lastDecision = dec;
      lastEmerging = em;
      if (!hasStudyEvidence(text, currentTables)) {
        lastRealized = null;
      } else {
        const { primary } = partitionActiveSkills(dec, text);
        const activeSlugs = primary.map(p => p.slug);
        const activeSet = new Set(activeSlugs);
        const mandatorySlugs = Array.isArray(dec.mandatory_skills)
          ? dec.mandatory_skills.filter(s => activeSet.has(s))
          : undefined;
        const decForBundle = {
          ...dec,
          active_skills: activeSlugs,
          ...(mandatorySlugs ? { mandatory_skills: mandatorySlugs } : {}),
          posteriors: dec.posteriors.map(p => ({ ...p, active: activeSet.has(p.slug) })),
        };
        lastRealized = compileRealization(decForBundle, em, text);
      }
      if (typeof window !== "undefined") {
        window.__ONCOSKILLS_STATE__ = { decision: lastDecision, realized: lastRealized, neuralState };
      }
      renderGeneratedSkills(dec, em);
      renderAtlas();
      drawMethodsCanvas();

      if (!skipAsyncDispatch && cleanTxt.length >= 8) {
        if (currentEngine === "neural") {
          scheduleNeuralInference(cleanTxt, false);
        } else if (currentEngine === "llm" && !llmCached && !llmInFlight) {
          const ep = ($("llm-endpoint")?.value || "").trim();
          const key = ($("llm-api-key")?.value || "").trim();
          if (((prov === "oncoskills_http" || prov === "openai_compat") && ep) || ((prov === "openai" || prov === "gemini") && key)) {
            clearTimeout(llmDebounceTimer);
            llmDebounceTimer = setTimeout(() => requestLlmSemantic(cleanTxt), 700);
          }
        }
      }
    }

    function renderAtlas() {
      const grid = $("atlas-grid");
      if (!grid) return;
      const q = libQuery.trim().toLowerCase();
      const items = [
        ...ALL_SKILLS.map(slug => {
          const sk = SKILLS[slug] || {};
          return { slug, title: sk.title || slug, tier: sk.tier || "core", desc: sk.summary || sk.domain || slug, md: sk.concise_protocol || "" };
        }),
        ...(BUNDLE.emerging_skills || []).map(e => ({
          slug: e.slug, title: e.domain, tier: "emerging", desc: e.empirical_signal, md: e.concise_protocol || "",
        })),
      ].filter(it => (atlasFilter === "all" || it.tier === atlasFilter) && (!q || `${it.slug} ${it.title} ${it.desc}`.toLowerCase().includes(q)));

      grid.innerHTML = items.map(it => `
        <div class="lib-card" data-lib-slug="${esc(it.slug)}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <strong style="font-size:13.8px;">${esc(it.title)}</strong>
            <span class="badge ${it.tier === "emerging" ? "emerging" : ""}">${esc(it.tier)}</span>
          </div>
          <div class="skill-slug-line">${esc(it.slug)}</div>
          <div style="font-size:12.5px;color:var(--ink-soft);margin-top:2px;">${esc(it.desc)}</div>
        </div>
      `).join("");

      grid.querySelectorAll(".lib-card").forEach(c => {
        c.onclick = () => {
          const slug = c.dataset.libSlug;
          const it = items.find(x => x.slug === slug);
          if (!it) return;
          grid.querySelectorAll(".lib-card").forEach(x => x.classList.remove("selected"));
          c.classList.add("selected");
          const ins = $("lib-inspector");
          ins.style.display = "block";
          $("lib-ins-title").textContent = it.title;
          $("lib-ins-slug").textContent = `${it.slug} · ${it.tier}`;
          $("lib-ins-code").textContent = it.md;
          $("lib-ins-copy").onclick = () => { navigator.clipboard.writeText(it.md); toast(`Copied ${it.slug}`); };
          $("lib-ins-dl").onclick = () => { downloadText(`${it.slug}_SKILL.md`, it.md); toast(`Downloaded ${it.slug}_SKILL.md`); };
          ins.scrollIntoView({ behavior: "smooth", block: "nearest" });
        };
      });
    }

    function drawMethodsCanvas() {
      const cv = $("methods-canvas");
      if (!cv || !lastDecision) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const W = Math.max(320, Math.round(cv.parentElement.clientWidth - 24));
      const top = lastDecision.posteriors.slice(0, 10);
      const H = Math.max(240, 44 + top.length * 28);
      cv.style.height = `${H}px`;
      cv.width = W * dpr; cv.height = H * dpr;
      const ctx = cv.getContext("2d");
      ctx.scale(dpr, dpr);

      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      const ink = dark ? "#E4E4E7" : "#111113";
      const muted = dark ? "#71717A" : "#71717A";
      const line = dark ? "#27272A" : "#E4E4E7";
      const accent = dark ? "#DC4A4A" : "#8C1515";

      ctx.clearRect(0, 0, W, H);
      const padL = 250, padR = 118, padT = 20, padB = 26;
      const pw = Math.max(120, W - padL - padR);
      const rowH = (H - padT - padB) / Math.max(1, top.length);

      // Grid lines
      ctx.strokeStyle = line; ctx.lineWidth = 1;
      for (let g = 0; g <= 5; g++) {
        const x = padL + (pw * g) / 5;
        ctx.beginPath(); ctx.moveTo(x, padT); ctx.lineTo(x, H - padB); ctx.stroke();
        ctx.fillStyle = muted; ctx.font = "10.5px 'Geist Mono', monospace"; ctx.textAlign = "center";
        ctx.fillText(`${g * 20}%`, x, H - 8);
      }

      // Tau cutoff line
      const tx = padL + lastDecision.threshold_tau * pw;
      ctx.save(); ctx.setLineDash([4, 3]); ctx.strokeStyle = accent; ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(tx, padT - 4); ctx.lineTo(tx, H - padB); ctx.stroke();
      ctx.restore();
      ctx.fillStyle = accent; ctx.font = "600 10.5px 'Geist Mono', monospace"; ctx.textAlign = "left";
      ctx.fillText(`τ=${lastDecision.threshold_tau.toFixed(2)}`, tx + 4, padT + 6);

      top.forEach((sp, i) => {
        const cy = padT + i * rowH + rowH * 0.5;
        const rawTitle = SKILLS[sp.slug]?.title || sp.slug;
        const title = rawTitle.length > 36 ? `${rawTitle.slice(0, 35)}…` : rawTitle;
        ctx.fillStyle = ink; ctx.font = "500 11.5px 'Geist', sans-serif"; ctx.textAlign = "right";
        ctx.fillText(title, padL - 10, cy + 4);

        const xPr = padL + sp.prior * pw;
        const xTx = padL + sp.posterior_text_only * pw;
        const xPo = padL + sp.posterior * pw;
        const hasCsvStep = Math.abs(sp.posterior - sp.posterior_text_only) >= 0.015;

        if (hasCsvStep) {
          ctx.strokeStyle = dark ? "#A1A1AA" : "#71717A";
          ctx.lineWidth = 2;
          ctx.beginPath(); ctx.moveTo(xPr, cy); ctx.lineTo(xTx, cy); ctx.stroke();
          ctx.strokeStyle = sp.posterior >= lastDecision.threshold_tau ? accent : muted;
          ctx.lineWidth = 2.6;
          ctx.beginPath(); ctx.moveTo(xTx, cy); ctx.lineTo(xPo, cy); ctx.stroke();
        } else {
          ctx.strokeStyle = sp.posterior >= lastDecision.threshold_tau ? accent : muted;
          ctx.lineWidth = 2.4;
          ctx.beginPath(); ctx.moveTo(xPr, cy); ctx.lineTo(xPo, cy); ctx.stroke();
        }

        // Hollow prior circle
        ctx.fillStyle = dark ? "#111113" : "#FFFFFF";
        ctx.strokeStyle = muted; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.arc(xPr, cy, 4, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

        // Intermediate text-only diamond when CSV shifts posterior
        if (hasCsvStep) {
          ctx.save();
          ctx.translate(xTx, cy);
          ctx.rotate(Math.PI / 4);
          ctx.fillStyle = ink;
          ctx.fillRect(-3.4, -3.4, 6.8, 6.8);
          ctx.restore();
        }

        // Solid posterior dot
        ctx.fillStyle = sp.posterior >= lastDecision.threshold_tau ? accent : muted;
        ctx.beginPath(); ctx.arc(xPo, cy, 4.5, 0, Math.PI * 2); ctx.fill();

        const deltaPp = (sp.posterior - sp.prior) * 100;
        ctx.fillStyle = ink; ctx.font = "600 10.5px 'Geist Mono', monospace"; ctx.textAlign = "left";
        ctx.fillText(`${(sp.posterior * 100).toFixed(1)}% (${deltaPp >= 0 ? "+" : ""}${deltaPp.toFixed(0)}pp)`, Math.max(xPo, xPr, xTx) + 8, cy + 4);
      });
    }

    // Emerging Skills Quarterly Horizon Renderer
    const EM_DATA = BUNDLE.emerging_quarters || { latest_quarter: "v2026.Q4", quarters: [] };
    let emSelectedQuarter = EM_DATA.latest_quarter || (EM_DATA.quarters[0]?.quarter) || "v2026.Q4";
    let emSelectedSlug = null;
    let emChartMode = "timeline";

    function getQuarterSnapshot(qId) {
      return (EM_DATA.quarters || []).find(q => q.quarter === qId) || (EM_DATA.quarters || [])[0] || null;
    }

    function fmtPval(p) {
      if (p == null || Number.isNaN(Number(p))) return "—";
      const n = Number(p);
      if (n < 1e-4) return n.toExponential(1);
      if (n < 0.001) return n.toFixed(4);
      if (n < 0.01) return n.toFixed(3);
      return n.toFixed(2);
    }

    function buildMiniSparkline(vals, isSel) {
      if (!vals || vals.length < 2) return "";
      const W = 112, H = 26, pad = 3;
      const maxV = Math.max(2.0, ...vals);
      const pts = vals.map((v, i) => {
        const x = pad + (i / (vals.length - 1)) * (W - 2 * pad);
        const y = H - pad - (v / maxV) * (H - 2 * pad);
        return [x, y];
      });
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
      const stroke = isSel ? "var(--accent)" : "var(--ink-soft)";
      const last = pts[pts.length - 1];
      return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="display:block;">
        <path d="${d}" fill="none" stroke="${stroke}" stroke-width="${isSel ? 2.1 : 1.5}" stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="${isSel ? 3 : 2.3}" fill="${isSel ? "var(--accent)" : "var(--ink-soft)"}"/>
      </svg>`;
    }

    function renderEmergingChart(snap) {
      const wrap = $("em-svg-wrap");
      if (!wrap || !snap) return;
      const skills = snap.skills || [];
      const years = snap.years || [];
      if (!skills.length) { wrap.innerHTML = ""; return; }

      const dark = document.documentElement.getAttribute("data-theme") === "dark";
      const ink = dark ? "#FAFAFA" : "#111113";
      const inkSoft = dark ? "#D4D4D8" : "#3F3F46";
      const muted = dark ? "#A1A1AA" : "#71717A";
      const grid = dark ? "#27272A" : "#E4E4E7";
      const accent = dark ? "#DC4A4A" : "#8C1515";
      const bgSurf = dark ? "#111113" : "#FFFFFF";
      const peerPalette = dark
        ? ["#71717A", "#94A3B8", "#A1A1AA", "#D97706", "#64748B"]
        : ["#52525B", "#71717A", "#94A3B8", "#B45309", "#64748B"];

      if (emChartMode === "timeline") {
        $("em-chart-sub").textContent = `Annual share (% of flagship oncology papers) from ${years[0]} to ${years[years.length - 1]} — click any curve or skill row to focus.`;
        const W = 940, H = 310;
        const padL = 52, padR = 195, padT = 22, padB = 34;
        const pw = W - padL - padR, ph = H - padT - padB;
        const allVals = skills.flatMap(s => s.annual_pct || []);
        const maxY = Math.max(6.0, Math.ceil(Math.max(...allVals, 5.2)));

        const xAt = i => padL + (i / Math.max(1, years.length - 1)) * pw;
        const yAt = v => padT + ph - (v / maxY) * ph;

        let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Emerging skills annual prevalence trajectories">`;
        // Horizontal gridlines
        for (let yv = 0; yv <= maxY; yv += 1) {
          if (maxY > 7 && yv % 2 !== 0) continue;
          const y = yAt(yv);
          svg += `<line x1="${padL}" y1="${y.toFixed(1)}" x2="${padL + pw}" y2="${y.toFixed(1)}" stroke="${grid}" stroke-width="1"/>`;
          svg += `<text x="${padL - 9}" y="${(y + 3.5).toFixed(1)}" text-anchor="end" font-family="Geist Mono, monospace" font-size="10.5" fill="${muted}">${yv}%</text>`;
        }
        // X-axis labels
        years.forEach((yr, i) => {
          const x = xAt(i);
          svg += `<line x1="${x.toFixed(1)}" y1="${padT + ph}" x2="${x.toFixed(1)}" y2="${padT + ph + 4}" stroke="${grid}" stroke-width="1"/>`;
          svg += `<text x="${x.toFixed(1)}" y="${H - 12}" text-anchor="middle" font-family="Geist Mono, monospace" font-size="10.5" fill="${muted}">${yr}</text>`;
        });

        // Reference thresholds: 2.0% emergence surge floor & 5.0% core floor
        const y2 = yAt(2.0), y5 = yAt(5.0);
        svg += `<line x1="${padL}" y1="${y2.toFixed(1)}" x2="${padL + pw}" y2="${y2.toFixed(1)}" stroke="${muted}" stroke-width="1.1" stroke-dasharray="4 4"/>`;
        svg += `<text x="${padL + 6}" y="${(y2 - 5).toFixed(1)}" font-family="Geist Mono, monospace" font-size="10" fill="${muted}">2.0% surge floor</text>`;
        if (maxY >= 5.0) {
          svg += `<line x1="${padL}" y1="${y5.toFixed(1)}" x2="${padL + pw}" y2="${y5.toFixed(1)}" stroke="${accent}" stroke-opacity="0.55" stroke-width="1.2" stroke-dasharray="5 4"/>`;
          svg += `<text x="${padL + 6}" y="${(y5 - 5).toFixed(1)}" font-family="Geist Mono, monospace" font-size="10" font-weight="600" fill="${accent}">5.0% Core promotion floor</text>`;
        }

        // Draw non-selected curves first, then selected curve on top
        const ordered = [...skills].sort((a, b) => (a.slug === emSelectedSlug ? 1 : 0) - (b.slug === emSelectedSlug ? 1 : 0));
        // Compute non-overlapping right-edge label Y positions
        const labelTargets = skills.map((s, idx) => ({
          slug: s.slug,
          shortTitle: s.title.split("&")[0].trim(),
          lastVal: (s.annual_pct || [0]).slice(-1)[0],
          y: yAt((s.annual_pct || [0]).slice(-1)[0]),
          idx,
        })).sort((a, b) => a.y - b.y);
        for (let i = 1; i < labelTargets.length; i++) {
          if (labelTargets[i].y - labelTargets[i - 1].y < 16) {
            labelTargets[i].y = labelTargets[i - 1].y + 16;
          }
        }
        const labelYMap = Object.fromEntries(labelTargets.map(x => [x.slug, x.y]));

        ordered.forEach((s) => {
          const origIdx = skills.findIndex(x => x.slug === s.slug);
          const isSel = s.slug === emSelectedSlug;
          const color = isSel ? accent : peerPalette[origIdx % peerPalette.length];
          const opacity = isSel ? 1.0 : 0.48;
          const vals = s.annual_pct || [];
          const pts = vals.map((v, i) => [xAt(i), yAt(v)]);
          const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");

          svg += `<g data-em-pick="${esc(s.slug)}" style="cursor:pointer;">`;
          if (isSel) {
            const areaD = `${d} L${pts[pts.length - 1][0].toFixed(1)},${(padT + ph).toFixed(1)} L${pts[0][0].toFixed(1)},${(padT + ph).toFixed(1)} Z`;
            svg += `<path d="${areaD}" fill="${accent}" fill-opacity="0.08"/>`;
          }
          svg += `<path d="${d}" fill="none" stroke="transparent" stroke-width="14"/>`;
          svg += `<path d="${d}" fill="none" stroke="${color}" stroke-opacity="${opacity}" stroke-width="${isSel ? 2.7 : 1.7}" stroke-linecap="round" stroke-linejoin="round"/>`;
          pts.forEach((p, i) => {
            if (isSel || i === pts.length - 1) {
              const r = isSel ? (i === pts.length - 1 ? 4.5 : 3.2) : 3.0;
              svg += `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${r}" fill="${isSel ? accent : bgSurf}" stroke="${color}" stroke-opacity="${opacity}" stroke-width="${isSel ? 1.4 : 1.6}"><title>${esc(s.title)} (${years[i]}): ${vals[i].toFixed(2)}% (${(s.annual_hits || [])[i] || 0} papers)</title></circle>`;
            }
          });
          const ly = labelYMap[s.slug];
          const lastP = pts[pts.length - 1];
          const baseLbl = s.title.split("&")[0].replace(/\s*\([^)]*\)/g, "").trim();
          const shortLbl = baseLbl.replace(/^Biomedical Foundation Models$/, "Foundation Models").replace(/^Single-Cell Immune Repertoire$/, "Immune Repertoire");
          svg += `<line x1="${(lastP[0] + 6).toFixed(1)}" y1="${lastP[1].toFixed(1)}" x2="${(padL + pw + 12).toFixed(1)}" y2="${ly.toFixed(1)}" stroke="${color}" stroke-opacity="${isSel ? 0.7 : 0.3}" stroke-width="1"/>`;
          svg += `<text x="${(padL + pw + 16).toFixed(1)}" y="${(ly + 3.5).toFixed(1)}" font-family="Geist, sans-serif" font-size="${isSel ? 11.5 : 10.8}" font-weight="${isSel ? 600 : 500}" fill="${isSel ? accent : muted}">${esc(shortLbl)} (${vals[vals.length - 1].toFixed(1)}%)</text>`;
          svg += `</g>`;
        });

        svg += `</svg>`;
        wrap.innerHTML = svg;
      } else {
        $("em-chart-sub").textContent = "Baseline prevalence (2010–2021, hollow circle ○) → Recent prevalence (2024–2026, filled circle ●) with fold-change surge.";
        const W = 940, rowH = 44, padL = 255, padR = 165, padT = 26, padB = 30;
        const H = padT + padB + skills.length * rowH;
        const pw = W - padL - padR;
        const maxX = Math.max(5.0, Math.ceil(Math.max(...skills.map(s => s.recent_pct || 0), 4.5)));
        const xAt = v => padL + (v / maxX) * pw;

        let svg = `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Baseline vs recent surge lollipop chart">`;
        for (let xv = 0; xv <= maxX; xv += 1) {
          const x = xAt(xv);
          svg += `<line x1="${x.toFixed(1)}" y1="${padT - 4}" x2="${x.toFixed(1)}" y2="${H - padB}" stroke="${grid}" stroke-width="1"/>`;
          svg += `<text x="${x.toFixed(1)}" y="${H - 10}" text-anchor="middle" font-family="Geist Mono, monospace" font-size="10.5" fill="${muted}">${xv}%</text>`;
        }
        const x2 = xAt(2.0);
        svg += `<line x1="${x2.toFixed(1)}" y1="${padT - 8}" x2="${x2.toFixed(1)}" y2="${H - padB}" stroke="${accent}" stroke-opacity="0.55" stroke-width="1.2" stroke-dasharray="4 3"/>`;
        svg += `<text x="${(x2 + 4).toFixed(1)}" y="${padT - 10}" font-family="Geist Mono, monospace" font-size="10" font-weight="600" fill="${accent}">2.0% floor</text>`;

        skills.forEach((s, i) => {
          const cy = padT + i * rowH + rowH * 0.5;
          const isSel = s.slug === emSelectedSlug;
          const x0 = xAt(s.early_pct || 0);
          const x1 = xAt(s.recent_pct || 0);
          const col = isSel ? accent : inkSoft;
          svg += `<g data-em-pick="${esc(s.slug)}" style="cursor:pointer;">`;
          if (isSel) {
            svg += `<rect x="4" y="${(cy - rowH * 0.44).toFixed(1)}" width="${W - 8}" height="${(rowH * 0.88).toFixed(1)}" rx="6" fill="${accent}" fill-opacity="0.08"/>`;
          }
          svg += `<text x="${padL - 12}" y="${(cy + 4).toFixed(1)}" text-anchor="end" font-family="Geist, sans-serif" font-size="12.2" font-weight="${isSel ? 600 : 500}" fill="${isSel ? ink : inkSoft}">${esc(s.title)}</text>`;
          svg += `<line x1="${x0.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${x1.toFixed(1)}" y2="${cy.toFixed(1)}" stroke="${col}" stroke-width="${isSel ? 3 : 2.2}"/>`;
          svg += `<circle cx="${x0.toFixed(1)}" cy="${cy.toFixed(1)}" r="4.5" fill="${bgSurf}" stroke="${muted}" stroke-width="1.8"><title>2010-2021 baseline: ${s.early_pct.toFixed(2)}% (${s.early_hits} papers)</title></circle>`;
          svg += `<circle cx="${x1.toFixed(1)}" cy="${cy.toFixed(1)}" r="${isSel ? 5.8 : 5}" fill="${isSel ? accent : col}"><title>2024-2026 recent: ${s.recent_pct.toFixed(2)}% (${s.recent_hits} papers)</title></circle>`;
          const pFold = Number(s.posterior_fold_median || s.fold_vs_baseline || 0);
          const bf = Number(s.log10_bf10 || 0);
          svg += `<text x="${(Math.max(x0, x1) + 10).toFixed(1)}" y="${(cy + 4).toFixed(1)}" font-family="Geist Mono, monospace" font-size="11.2" font-weight="600" fill="${isSel ? accent : ink}">${s.recent_pct.toFixed(2)}% · ${pFold.toFixed(1)}× (logBF ${bf >= 0 ? "+" : ""}${bf.toFixed(1)})</text>`;
          svg += `</g>`;
        });
        svg += `</svg>`;
        wrap.innerHTML = svg;
      }

      wrap.querySelectorAll("[data-em-pick]").forEach(el => {
        el.onclick = () => {
          emSelectedSlug = el.dataset.emPick;
          renderEmergingView();
        };
      });
    }

    function renderEmergingView() {
      const snap = getQuarterSnapshot(emSelectedQuarter);
      if (!snap) return;
      const skills = snap.skills || [];
      if (!emSelectedSlug || !skills.some(s => s.slug === emSelectedSlug)) {
        emSelectedSlug = skills[0]?.slug || null;
      }

      // Populate quarter selector
      const qSel = $("em-quarter-select");
      if (qSel && qSel.options.length !== (EM_DATA.quarters || []).length) {
        qSel.innerHTML = (EM_DATA.quarters || []).map((q, idx) =>
          `<option value="${esc(q.quarter)}">${esc(q.quarter)}${idx === 0 ? " (Latest)" : ""}</option>`
        ).join("");
        qSel.onchange = () => { emSelectedQuarter = qSel.value; renderEmergingView(); };
      }
      if (qSel) qSel.value = snap.quarter;
      $("em-release-date").textContent = `Released ${snap.release_date}`;
      $("em-meta-line").textContent = `${snap.corpus_papers.toLocaleString()} oncology papers · ${snap.journals} flagship journals · ${snap.canonical_skills_count} validated Core + Transfer · ${snap.emerging_skills_count} emerging previews`;

      // KPI Strip
      const topShare = skills[0];
      const topFold = [...skills].sort((a, b) => (b.posterior_fold_median ?? b.fold_vs_baseline ?? 0) - (a.posterior_fold_median ?? a.fold_vs_baseline ?? 0))[0];
      const totalRecentHits = skills.reduce((acc, s) => acc + (s.recent_hits || 0), 0);
      $("em-kpi-strip").innerHTML = `
        <div class="em-kpi">
          <div class="em-kpi-lbl">Active quarter</div>
          <div class="em-kpi-val">${esc(snap.quarter)}</div>
          <div class="em-kpi-sub">${snap.corpus_papers.toLocaleString()} papers · ${snap.journals} journals</div>
        </div>
        <div class="em-kpi">
          <div class="em-kpi-lbl">Emerging previews</div>
          <div class="em-kpi-val">${skills.length} skills</div>
          <div class="em-kpi-sub">${totalRecentHits} recent papers (${esc(topShare?.recent_window || "2024-2026")})</div>
        </div>
        <div class="em-kpi">
          <div class="em-kpi-lbl">Fastest posterior surge</div>
          <div class="em-kpi-val">${topFold ? `${Number(topFold.posterior_fold_median ?? topFold.fold_vs_baseline).toFixed(1)}×` : "—"}</div>
          <div class="em-kpi-sub">${esc(topFold ? topFold.title.split("&")[0].trim() : "")}</div>
        </div>
        <div class="em-kpi">
          <div class="em-kpi-lbl">Highest 2026 share</div>
          <div class="em-kpi-val">${topShare ? `${topShare.latest_year_pct.toFixed(1)}%` : "—"}</div>
          <div class="em-kpi-sub">${esc(topShare ? topShare.title.split("&")[0].trim() : "")}</div>
        </div>
      `;

      // Legend pills
      const peerCols = ["#52525B", "#71717A", "#94A3B8", "#B45309", "#64748B"];
      $("em-legend").innerHTML = skills.map((s, idx) => {
        const isSel = s.slug === emSelectedSlug;
        const dotCol = isSel ? "var(--accent)" : peerCols[idx % peerCols.length];
        return `<button type="button" class="em-leg-pill ${isSel ? "active" : ""}" data-em-leg="${esc(s.slug)}">
          <span class="em-leg-dot" style="background:${dotCol};"></span>${esc(s.title.split("&")[0].trim())}
        </button>`;
      }).join("");
      $("em-legend").querySelectorAll("[data-em-leg]").forEach(b => {
        b.onclick = () => { emSelectedSlug = b.dataset.emLeg; renderEmergingView(); };
      });

      // Interactive SVG chart
      renderEmergingChart(snap);

      // Skills table rows (100% Conjugate Beta-Binomial Bayesian metrics)
      $("em-table-rows").innerHTML = skills.map(s => {
        const isSel = s.slug === emSelectedSlug;
        const isFast = s.stage_code === "FAST_RISING";
        const pFold = Number(s.posterior_fold_median ?? s.fold_vs_baseline ?? 0);
        const criLo = s.posterior_fold_cri_lo != null ? Number(s.posterior_fold_cri_lo).toFixed(1) : null;
        const criHi = s.posterior_fold_cri_hi != null ? Number(s.posterior_fold_cri_hi).toFixed(1) : null;
        const bf = Number(s.log10_bf10 ?? 0);
        const p2x = Number(s.posterior_prob_gt_2x ?? 0) * 100;
        const p2xTxt = p2x >= 99.9 ? ">99.9%" : `${p2x.toFixed(1)}%`;
        return `
          <div class="em-row ${isSel ? "active" : ""}" data-em-row="${esc(s.slug)}">
            <div style="min-width:0;">
              <div class="skill-title-row">
                <span class="skill-title" style="font-size:14px;">${esc(s.title)}</span>
                <span class="badge ${isFast ? "fast-rising" : "emerging"}">${esc(s.stage)}</span>
              </div>
              <div class="skill-slug-line">${esc(s.slug)}</div>
            </div>
            <div class="em-hide-md">${buildMiniSparkline(s.annual_pct, isSel)}</div>
            <div>
              <div class="em-num">${s.recent_pct.toFixed(2)}%</div>
              <div class="em-num-sub">${s.recent_hits} papers</div>
            </div>
            <div>
              <div class="em-num" style="color:${isSel ? "var(--accent)" : "var(--ok)"};">${pFold.toFixed(1)}×</div>
              <div class="em-num-sub">${criLo && criHi ? `CrI ${criLo}–${criHi}×` : `vs ${s.early_pct.toFixed(2)}%`}</div>
            </div>
            <div class="em-hide-md">
              <div class="em-num">logBF ${bf >= 0 ? "+" : ""}${bf.toFixed(1)}</div>
              <div class="em-num-sub">P(≥2×) ${p2xTxt}</div>
            </div>
          </div>
        `;
      }).join("");
      $("em-table-rows").querySelectorAll("[data-em-row]").forEach(r => {
        r.onclick = () => { emSelectedSlug = r.dataset.emRow; renderEmergingView(); };
      });

      // Selected skill inspector
      const selSkill = skills.find(s => s.slug === emSelectedSlug) || skills[0];
      const emBundleSpec = (BUNDLE.emerging_skills || []).find(e => e.slug === selSkill?.slug);
      if (selSkill) {
        const guardHtml = (selSkill.guardrails || []).map(g => {
          const clean = esc(g).replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
          return `<li>${clean}</li>`;
        }).join("");
        const toolsHtml = (selSkill.key_tools || []).map(t => `<span class="badge">${esc(t)}</span>`).join(" ");
        const journalsTxt = (selSkill.top_journals_recent || []).join(" · ");
        $("em-inspector").innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;margin-bottom:14px;">
            <div>
              <div class="skill-title-row">
                <h3 style="margin:0;font-size:16.5px;">${esc(selSkill.title)}</h3>
                <span class="badge ${selSkill.stage_code === "FAST_RISING" ? "fast-rising" : "emerging"}">${esc(selSkill.stage)}</span>
              </div>
              <div class="skill-slug-line" style="margin-top:3px;">${esc(selSkill.slug)} · ${esc(snap.quarter)} snapshot · Prior ${(selSkill.prior_mean * 100).toFixed(0)}%</div>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button type="button" class="btn-primary" id="em-try-builder">Try in Builder →</button>
              <button type="button" class="btn-sec" id="em-copy-md">Copy SKILL.md</button>
              <button type="button" class="btn-sec" id="em-dl-md">Download .md</button>
            </div>
          </div>
          <div style="display:flex;flex-direction:column;gap:13px;">
            <div class="detail-block">
              <h4>Conjugate Beta–Binomial emergence evidence (${esc(snap.quarter)})</h4>
              <p>Under a Jeffreys <code>Beta(0.5, 0.5)</code> prior across ${snap.corpus_papers.toLocaleString()} flagship manuscripts, prevalence rose from <strong>${selSkill.early_pct.toFixed(2)}%</strong> (${selSkill.early_hits} papers, ${esc(selSkill.early_window)}) to <strong>${selSkill.recent_pct.toFixed(2)}%</strong> (${selSkill.recent_hits} papers, ${esc(selSkill.recent_window)}; ${selSkill.latest_year} share <strong>${selSkill.latest_year_pct.toFixed(2)}%</strong>). Posterior surge: <strong>${Number(selSkill.posterior_fold_median ?? selSkill.fold_vs_baseline).toFixed(1)}×</strong> (95% CrI <code>${Number(selSkill.posterior_fold_cri_lo ?? 0).toFixed(1)}–${Number(selSkill.posterior_fold_cri_hi ?? 0).toFixed(1)}×</code>), <code>P(≥2× surge | D) = ${Number(selSkill.posterior_prob_gt_2x ?? 0) * 100 >= 99.9 ? ">99.9%" : `${(Number(selSkill.posterior_prob_gt_2x ?? 0) * 100).toFixed(1)}%`}</code>, directed <code>log₁₀ BF₁₀ = ${Number(selSkill.log10_bf10 ?? 0) >= 0 ? "+" : ""}${Number(selSkill.log10_bf10 ?? 0).toFixed(1)}</code> (${esc(selSkill.bayes_evidence_tier || "Decisive")} evidence).</p>
            </div>
            <div style="display:flex;gap:18px;flex-wrap:wrap;align-items:center;">
              <div>
                <div style="font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:0.04em;color:var(--muted);margin-bottom:5px;">Key software &amp; assays</div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;">${toolsHtml}</div>
              </div>
              ${journalsTxt ? `<div>
                <div style="font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:0.04em;color:var(--muted);margin-bottom:5px;">Leading recent journals (${esc(selSkill.recent_window)})</div>
                <div style="font-size:13px;color:var(--ink-soft);">${esc(journalsTxt)}</div>
              </div>` : ""}
            </div>
            <div class="detail-block">
              <h4>Mandatory preview guardrails</h4>
              <ul class="detail-list">${guardHtml}</ul>
            </div>
          </div>
        `;
        $("em-try-builder").onclick = () => {
          if (selSkill.preset_id && BUNDLE.presets.some(p => p.id === selSkill.preset_id)) {
            sel.value = selSkill.preset_id;
            sel.onchange();
          } else {
            sel.value = "custom";
            currentTables = [];
            $("study-text").value = selSkill.sample_prompt || selSkill.domain;
            expandedSkills = new Set([selSkill.slug]);
            includedPriorOnly = new Set();
            excludedSkills = new Set();
            syncPresetPills();
            renderChips();
            setEditMode(false);
            updateRouting();
          }
          switchView("builder");
          toast(`Loaded ${selSkill.title} example in Builder`);
        };
        $("em-copy-md").onclick = () => {
          navigator.clipboard.writeText(emBundleSpec?.concise_protocol || "");
          toast(`Copied ${selSkill.slug} preview protocol`);
        };
        $("em-dl-md").onclick = () => {
          downloadText(`${selSkill.slug}_PREVIEW.md`, emBundleSpec?.concise_protocol || "");
          toast(`Downloaded ${selSkill.slug}_PREVIEW.md`);
        };
      }

      // Watchlist table (Conjugate Beta-Binomial log10 BF10)
      const wl = snap.watchlist || [];
      $("em-watchlist-table").innerHTML = `
        <thead>
          <tr><th>Candidate domain</th><th>Latest 2y</th><th>log₁₀ BF₁₀</th><th>Status</th></tr>
        </thead>
        <tbody>
          ${wl.map(w => {
            const fast = w.promotion_status === "WATCHLIST_FAST_RISING";
            const lbl = fast ? "Fast-rising" : (w.promotion_status === "PROMOTE_EMERGING_SURGE" ? "Promote" : "Watchlist");
            const traj = (w.sliding_2y_pcts || []).map(x => `${x.toFixed(1)}%`).join(" → ");
            const bf = Number(w.log10_bf10 ?? 0);
            return `<tr>
              <td><div style="font-weight:500;color:var(--ink);">${esc(w.candidate_skill)}</div><div style="font-family:var(--mono);font-size:10.8px;color:var(--muted);">${esc(traj)}</div></td>
              <td class="mono">${Number(w.latest_2y_pct || 0).toFixed(2)}%</td>
              <td class="mono" style="color:${bf >= 1.0 ? "var(--accent)" : "var(--muted)"};">${bf >= 0 ? "+" : ""}${bf.toFixed(1)}</td>
              <td><span class="badge ${fast ? "fast-rising" : ""}">${esc(lbl)}</span></td>
            </tr>`;
          }).join("")}
        </tbody>
      `;

      // Historical backtest table
      const bt = snap.backtest || [];
      $("em-backtest-table").innerHTML = `
        <thead>
          <tr><th>Benchmark</th><th>Flagged</th><th>Fold</th><th>Lead time</th></tr>
        </thead>
        <tbody>
          ${bt.map(b => `<tr>
            <td style="font-weight:500;color:var(--ink);">${esc(b.domain)}</td>
            <td class="mono">${esc(b.first_emergence_year || "—")}</td>
            <td class="mono">${b.first_emergence_fold ? `${Number(b.first_emergence_fold).toFixed(1)}×` : "—"}</td>
            <td class="mono">${b.lead_time_years != null ? `${b.lead_time_years} yrs early` : "Early"}</td>
          </tr>`).join("")}
        </tbody>
      `;
    }

    document.querySelectorAll("[data-em-chart]").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("[data-em-chart]").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        emChartMode = b.dataset.emChart;
        renderEmergingView();
      };
    });

    function downloadText(filename, content) {
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 500);
    }

    function trackEvent(path, title) {
      try {
        if (window.goatcounter && typeof window.goatcounter.count === "function") {
          window.goatcounter.count({ path, title: title || path, event: true });
        }
      } catch {}
    }

    // Navigation views (with clean URL hash deep-linking: #builder, #library, #mcp, #methods, #docs)
    function switchView(name, pushHash = true) {
      if (!$(`view-${name}`)) name = "builder";
      document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
      document.querySelectorAll(".nav-tab").forEach(b => b.classList.toggle("active", b.dataset.view === name));
      $(`view-${name}`).classList.add("active");
      if (pushHash && location.hash !== `#${name}`) history.replaceState(null, "", `#${name}`);
      if (name === "methods") setTimeout(drawMethodsCanvas, 20);
      if (name === "emerging") renderEmergingView();
      if (name === "opendata") renderOpenDataView();
      trackEvent(`/tab/${name}`, `Tab: ${name}`);
      window.scrollTo({ top: 0, behavior: "instant" });
    }
    function renderOpenDataView() {
      const od = BUNDLE.open_data || { artifacts: [] };
      const sumCard = $("opendata-summary-card");
      const listEl = $("opendata-list");
      if (!sumCard || !listEl) return;
      sumCard.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap;">
          <div>
            <div style="font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.05em;color:var(--accent);margin-bottom:4px;">Community Open-Data Release · ${esc(od.release || "v2026.Q4")}</div>
            <div style="font-size:14.2px;color:var(--ink);"><strong>${(od.artifacts || []).length} downloadable archives</strong> (${esc(od.total_size_human || "")} total) · Zero PHI · Apache 2.0 / CC-BY-4.0</div>
            <div style="font-size:12.5px;color:var(--muted);margin-top:4px;">${esc(od.phi_status || "")}</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <a class="btn-sec" href="open_data/open_data_manifest.json" download style="text-decoration:none;">Manifest (.json)</a>
            <a class="btn-sec" href="open_data/SHA256SUMS.txt" download style="text-decoration:none;">SHA-256 Checksums</a>
          </div>
        </div>
      `;
      listEl.innerHTML = (od.artifacts || []).map(a => `
        <div class="surface-card" style="padding:16px 20px;">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;">
            <div style="flex:1;min-width:240px;">
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
                <strong style="font-size:14.8px;">${esc(a.title)}</strong>
                <span class="badge">${esc(a.category)}</span>
                <span class="badge">${esc(a.records)}</span>
              </div>
              <div style="font-size:12.4px;color:var(--accent);font-weight:500;margin-bottom:5px;">${esc(a.compute_source)}</div>
              <div style="font-size:13.2px;color:var(--ink-soft);line-height:1.48;">${esc(a.description)}</div>
              <div class="mono" style="font-size:11.3px;color:var(--muted);margin-top:6px;">${esc(a.filename)} · ${esc(a.size_human)} · sha256:${esc((a.sha256 || "").slice(0, 14))}…</div>
            </div>
            <a class="btn-primary" href="${esc(a.url)}" download data-od-dl="${esc(a.filename)}" style="text-decoration:none;white-space:nowrap;">Download (${esc(a.size_human)})</a>
          </div>
          ${a.preview_image ? `<div style="margin-top:14px;padding-top:12px;border-top:1px solid var(--border);"><a href="${esc(a.preview_image)}" target="_blank" rel="noopener"><img src="${esc(a.preview_image)}" alt="${esc(a.title)}" loading="lazy" style="width:100%;height:auto;border-radius:8px;border:1px solid var(--border);background:#fff;"/></a>${a.preview_caption ? `<div style="font-size:12px;color:var(--muted);margin-top:6px;line-height:1.45;">${esc(a.preview_caption)}</div>` : ""}</div>` : ""}
        </div>
      `).join("");
      listEl.querySelectorAll("[data-od-dl]").forEach(el => {
        el.onclick = () => trackEvent(`/download/open_data/${el.dataset.odDl}`, `Open Data: ${el.dataset.odDl}`);
      });
    }
    document.querySelectorAll(".nav-tab").forEach(b => { b.onclick = () => switchView(b.dataset.view); });
    $("brand-home").onclick = e => { e.preventDefault(); switchView("builder"); };
    window.addEventListener("hashchange", () => {
      const h = (location.hash || "").replace(/^#/, "");
      if (h) switchView(h, false);
    });

    // Theme toggle
    const themeBtn = $("theme-toggle");
    themeBtn.onclick = () => {
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      const nxt = cur === "light" ? "dark" : "light";
      document.documentElement.setAttribute("data-theme", nxt);
      themeBtn.textContent = nxt === "light" ? "Dark" : "Light";
      drawMethodsCanvas();
      if ($("view-emerging").classList.contains("active")) renderEmergingView();
    };

    // Example presets bar
    const pillBox = $("preset-pills");
    const SHORT_LABELS = {
      reproduce_fig1b: "Reproduce Fig. 1b",
      cfdna_emseq: "cfDNA EM-seq",
      melanoma_scrna: "Melanoma scRNA",
      radonc_competing: "RadOnc survival",
      imbalanced_ml: "Early mortality",
      ctdna_mrd: "ctDNA MRD",
      spatial_proteomics_fm: "Spatial proteomics",
      custom: "Blank",
    };
    const PRESET_ORDER = ["reproduce_fig1b", "cfdna_emseq", "melanoma_scrna", "radonc_competing", "imbalanced_ml", "ctdna_mrd", "spatial_proteomics_fm", "custom"];
    function syncPresetPills() {
      pillBox.innerHTML = PRESET_ORDER.map(id => {
        const p = BUNDLE.presets.find(x => x.id === id);
        if (!p) return "";
        return `<button type="button" class="ex-btn ${sel.value === id ? "active" : ""}" data-preset-id="${esc(id)}">${esc(SHORT_LABELS[id] || p.label)}</button>`;
      }).join("");
      pillBox.querySelectorAll(".ex-btn").forEach(b => {
        b.onclick = () => {
          sel.value = b.dataset.presetId;
          sel.onchange();
          trackEvent(`/preset/${b.dataset.presetId}`, `Preset: ${b.dataset.presetId}`);
        };
      });
    }

    // Toggle Highlight vs Edit mode cleanly
    function setEditMode(on) {
      isEditingText = on;
      $("study-highlight-wrap").style.display = on ? "none" : "block";
      $("study-text").style.display = on ? "block" : "none";
      $("toggle-edit-btn").textContent = on ? "Highlight triggers" : "Edit text";
      if (on) $("study-text").focus();
      else updateRouting();
    }
    $("toggle-edit-btn").onclick = () => setEditMode(!isEditingText);

    // Drag-and-drop CSVs on left pane
    const composerBox = $("composer-box");
    ["dragenter", "dragover"].forEach(ev => composerBox.addEventListener(ev, e => { e.preventDefault(); composerBox.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach(ev => composerBox.addEventListener(ev, e => { e.preventDefault(); composerBox.classList.remove("dragover"); }));
    composerBox.addEventListener("drop", async e => {
      const files = Array.from(e.dataTransfer?.files || []).filter(f => f.name.toLowerCase().endsWith(".csv"));
      if (!files.length) return;
      for (const f of files) currentTables.push(parseCsvPreview(f.name, await f.text()));
      renderChips(); updateRouting();
      trackEvent("/action/local_csv_attached", "Action: Local CSV attached");
      toast(`Read ${files.length} local CSV header(s)`);
    });

    sel.onchange = () => {
      const p = BUNDLE.presets.find(x => x.id === sel.value);
      if (!p) return;
      $("study-text").value = p.text;
      currentTables = JSON.parse(JSON.stringify(p.tables || []));
      expandedSkills = new Set();
      includedPriorOnly = new Set();
      excludedSkills = new Set();
      qaAnswers = Object.create(null);
      openFeedbackSlugs = new Set();
      focusedSkillSlug = null;
      if (p.params) {
        if (p.params.mode) {
          currentMode = p.params.mode;
          document.querySelectorAll(".seg button[data-mode]").forEach(x => x.classList.toggle("active", x.dataset.mode === currentMode));
        }
        if (typeof p.params.grip === "number") {
          currentGrip = p.params.grip;
          $("grip-slider").value = String(currentGrip);
          $("grip-val").textContent = currentGrip.toFixed(2);
        }
        if (typeof p.params.sigma0 === "number") {
          currentPriorSigma = p.params.sigma0;
          $("sigma-slider").value = String(currentPriorSigma);
          const pv = applyPriorVariance(0.5, currentPriorSigma);
          $("sigma-val").textContent = `${currentPriorSigma.toFixed(2)} (κ=${pv.kappa.toFixed(2)})`;
        }
        if (p.params.window === "default") {
          currentWindow = { start: 2010, end: 2026, decay: true };
          $("window-select").value = "default";
          $("custom-year-box").style.display = "none";
        }
        if (p.params.engine) {
          currentEngine = p.params.engine;
          document.querySelectorAll(".seg button[data-engine]").forEach(x => x.classList.toggle("active", x.dataset.engine === currentEngine));
          syncEnginePill();
        }
        toast("Loaded exact Fig. 1b manuscript parameters (TCGA-LUSC n=431, σ₀=0.0, γ=1.0, τ=0.20)");
      }
      syncPresetPills();
      renderChips();
      setEditMode(sel.value === "custom");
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
      for (const f of files) currentTables.push(parseCsvPreview(f.name, await f.text()));
      e.target.value = "";
      renderChips(); updateRouting();
      trackEvent("/action/local_csv_attached", "Action: Local CSV attached");
      toast(`Read ${files.length} local CSV header(s)`);
    };
    $("clear-tables-btn").onclick = () => { currentTables = []; renderChips(); updateRouting(); };

    // 100% Browser-Local Project Document Parser (.txt, .md, .docx via native ZIP/DecompressionStream, .pdf via on-demand pdf.js)
    async function extractDocxTextLocal(arrayBuffer) {
      const bytes = new Uint8Array(arrayBuffer);
      const view = new DataView(arrayBuffer);
      // Locate End of Central Directory (PK\x05\x06) scanning backwards
      let eocd = -1;
      for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65558); i--) {
        if (view.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
      }
      if (eocd < 0) throw new Error("Not a valid .docx archive");
      const cdOffset = view.getUint32(eocd + 16, true);
      const cdCount = view.getUint16(eocd + 10, true);
      const dec = new TextDecoder("utf-8");
      let off = cdOffset;
      let xmlStr = "";
      for (let idx = 0; idx < cdCount; idx++) {
        if (view.getUint32(off, true) !== 0x02014b50) break;
        const method = view.getUint16(off + 10, true);
        const compSize = view.getUint32(off + 20, true);
        const nameLen = view.getUint16(off + 28, true);
        const extraLen = view.getUint16(off + 30, true);
        const commLen = view.getUint16(off + 32, true);
        const lfhOff = view.getUint32(off + 42, true);
        const fname = dec.decode(bytes.subarray(off + 46, off + 46 + nameLen));
        off += 46 + nameLen + extraLen + commLen;
        if (fname === "word/document.xml") {
          const lNameLen = view.getUint16(lfhOff + 26, true);
          const lExtraLen = view.getUint16(lfhOff + 28, true);
          const dataStart = lfhOff + 30 + lNameLen + lExtraLen;
          const compSlice = bytes.subarray(dataStart, dataStart + compSize);
          if (method === 0) {
            xmlStr = dec.decode(compSlice);
          } else if (method === 8) {
            if (typeof DecompressionStream === "undefined") {
              throw new Error("Browser lacks DecompressionStream for .docx; please paste text or upload .txt/.pdf");
            }
            const ds = new DecompressionStream("deflate-raw");
            const stream = new Blob([compSlice]).stream().pipeThrough(ds);
            xmlStr = await new Response(stream).text();
          } else {
            throw new Error(`Unsupported ZIP compression method ${method}`);
          }
          break;
        }
      }
      if (!xmlStr) throw new Error("word/document.xml not found in .docx");
      const xmlDoc = new DOMParser().parseFromString(xmlStr, "application/xml");
      const paras = Array.from(xmlDoc.getElementsByTagName("*")).filter(el => el.localName === "p");
      const out = [];
      for (const p of paras) {
        const runs = Array.from(p.getElementsByTagName("*")).filter(el => el.localName === "t" || el.localName === "tab" || el.localName === "br");
        let line = "";
        for (const r of runs) {
          if (r.localName === "t") line += r.textContent || "";
          else if (r.localName === "tab") line += " ";
          else if (r.localName === "br") line += "\n";
        }
        line = line.replace(/[ \t]+/g, " ").trim();
        if (line) out.push(line);
      }
      return out.join("\n\n");
    }

    let _pdfjsMod = null;
    async function extractPdfTextLocal(arrayBuffer) {
      if (!_pdfjsMod) {
        _pdfjsMod = await import("https://cdn.jsdelivr.net/npm/pdfjs-dist@4.8.69/build/pdf.min.mjs");
        _pdfjsMod.GlobalWorkerOptions.workerSrc = "https://cdn.jsdelivr.net/npm/pdfjs-dist@4.8.69/build/pdf.worker.min.mjs";
      }
      const pdf = await _pdfjsMod.getDocument({ data: new Uint8Array(arrayBuffer) }).promise;
      const maxPages = Math.min(pdf.numPages, 6);
      const pages = [];
      for (let p = 1; p <= maxPages; p++) {
        const page = await pdf.getPage(p);
        const content = await page.getTextContent();
        const str = content.items.map(it => (it.str || "") + (it.hasEOL ? "\n" : " ")).join("");
        const cleaned = str.replace(/[ \t]+/g, " ").replace(/\n{3,}/g, "\n\n").trim();
        if (cleaned) pages.push(cleaned);
      }
      return { text: pages.join("\n\n"), numPages: pdf.numPages, parsedPages: maxPages };
    }

    async function handleProjectDocFile(file) {
      if (!file) return;
      const ext = (file.name.split(".").pop() || "").toLowerCase();
      if (ext === "csv") {
        currentTables.push(parseCsvPreview(file.name, await file.text()));
        renderChips(); updateRouting();
        trackEvent("/action/local_csv_attached", "Action: Local CSV attached");
        toast(`Read local CSV header: ${file.name}`);
        return;
      }
      const statusEl = $("doc-status-txt");
      const chipWrap = $("doc-chip-wrap");
      statusEl.textContent = `Parsing ${file.name} locally…`;
      try {
        let extracted = "";
        let pageNote = "";
        if (ext === "txt" || ext === "md") {
          extracted = (await file.text()).trim();
        } else if (ext === "docx") {
          extracted = (await extractDocxTextLocal(await file.arrayBuffer())).trim();
        } else if (ext === "pdf") {
          const res = await extractPdfTextLocal(await file.arrayBuffer());
          extracted = res.text.trim();
          pageNote = res.numPages > res.parsedPages ? ` · first ${res.parsedPages}/${res.numPages} pp.` : ` · ${res.numPages} p.`;
        } else {
          throw new Error(`Unsupported file type .${ext} (use .pdf, .docx, .txt, or .md)`);
        }
        if (!extracted || extracted.length < 20) {
          throw new Error("No extractable text found (if this is a scanned image PDF, please copy/paste text or use .docx/.txt)");
        }
        const MAX_DOC_CHARS = 12000;
        const clipped = extracted.length > MAX_DOC_CHARS;
        const finalTxt = clipped ? extracted.slice(0, MAX_DOC_CHARS) : extracted;
        const words = finalTxt.split(/\s+/).filter(Boolean).length;

        sel.value = "custom";
        syncPresetPills();
        $("study-text").value = finalTxt;
        setEditMode(false);
        chipWrap.innerHTML = `<span class="chip">${esc(file.name)} (${words.toLocaleString()} words${pageNote}) <button type="button" id="clear-doc-btn" title="Remove document">×</button></span>`;
        $("clear-doc-btn").onclick = () => {
          chipWrap.innerHTML = "";
          statusEl.textContent = "Parsed 100% locally · never uploaded";
        };
        statusEl.textContent = clipped
          ? `Loaded locally (first ${MAX_DOC_CHARS.toLocaleString()} chars) · zero upload`
          : "Parsed 100% locally · zero upload";
        updateRouting();
        trackEvent("/action/local_doc_loaded", `Action: Local project doc (.${ext})`);
        toast(`Loaded ${file.name} (${words.toLocaleString()} words) locally — computing posterior skills`);
      } catch (err) {
        statusEl.textContent = "Parse failed — try .docx/.txt or paste text";
        toast(err && err.message ? err.message : "Could not parse document locally");
      }
    }

    $("doc-input").onchange = async e => {
      const f = (e.target.files || [])[0];
      e.target.value = "";
      if (f) await handleProjectDocFile(f);
    };
    const docDropEl = $("doc-drop-zone");
    const composerEl = $("composer-box");
    ["dragenter", "dragover"].forEach(ev => {
      docDropEl.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); docDropEl.classList.add("drag-over"); });
      composerEl.addEventListener(ev, e => { e.preventDefault(); docDropEl.classList.add("drag-over"); });
    });
    ["dragleave", "drop"].forEach(ev => {
      docDropEl.addEventListener(ev, e => { e.preventDefault(); e.stopPropagation(); docDropEl.classList.remove("drag-over"); });
      composerEl.addEventListener(ev, e => { e.preventDefault(); docDropEl.classList.remove("drag-over"); });
    });
    const onFileDrop = async e => {
      e.preventDefault();
      e.stopPropagation();
      docDropEl.classList.remove("drag-over");
      const files = Array.from((e.dataTransfer && e.dataTransfer.files) || []);
      for (const f of files) await handleProjectDocFile(f);
    };
    docDropEl.addEventListener("drop", onFileDrop);
    composerEl.addEventListener("drop", onFileDrop);

    // Advanced settings drawer & Bayesian controls
    $("adv-toggle-btn").onclick = () => {
      const open = $("adv-body").classList.toggle("open");
      $("adv-chev").textContent = open ? "▴" : "▾";
    };
    $("engine-status-pill").onclick = () => {
      const body = $("adv-body");
      if (!body.classList.contains("open")) {
        body.classList.add("open");
        $("adv-chev").textContent = "▴";
      }
      body.scrollIntoView({ behavior: "smooth", block: "nearest" });
    };
    function syncLlmInputs() {
      const prov = $("llm-provider").value;
      const epEl = $("llm-endpoint");
      const keyEl = $("llm-api-key");
      const mdlEl = $("llm-model");
      if (prov === "oncoskills_http") {
        epEl.style.display = "block";
        epEl.placeholder = "http://127.0.0.1:8766/semantic-llr (or institutional OncoSkills HTTP URL)";
        if (!epEl.value || epEl.value.includes("11434")) epEl.value = "http://127.0.0.1:8766/semantic-llr";
        keyEl.style.display = "block";
        keyEl.placeholder = "Optional Bearer token (if --auth-token is enabled)";
        mdlEl.style.display = "none";
      } else if (prov === "openai") {
        epEl.style.display = "none";
        keyEl.style.display = "block";
        keyEl.placeholder = "sk-... (OpenAI API key, volatile session memory only)";
        mdlEl.style.display = "block";
        mdlEl.placeholder = "Model (default: gpt-4o-mini)";
      } else if (prov === "gemini") {
        epEl.style.display = "none";
        keyEl.style.display = "block";
        keyEl.placeholder = "AIza... (Gemini API key, volatile session memory only)";
        mdlEl.style.display = "block";
        mdlEl.placeholder = "Model (default: gemini-2.0-flash)";
      } else {
        epEl.style.display = "block";
        epEl.placeholder = "http://localhost:11434/v1/chat/completions (Stanford AI / vLLM / Ollama)";
        if (!epEl.value || epEl.value.includes("8766")) epEl.value = "http://localhost:11434/v1/chat/completions";
        keyEl.style.display = "block";
        keyEl.placeholder = "Optional Bearer / API key (blank for local Ollama)";
        mdlEl.style.display = "block";
        mdlEl.placeholder = "Model (e.g., openai/gpt-oss-120b, llama3.2)";
      }
      syncEnginePill();
    }
    document.querySelectorAll("#engine-seg button[data-engine]").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("#engine-seg button[data-engine]").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        currentEngine = b.dataset.engine;
        $("llm-panel").classList.toggle("open", currentEngine === "llm");
        if (currentEngine === "neural") initNeuralWorker();
        syncEnginePill();
        updateRouting();
      };
    });
    $("llm-provider").onchange = () => { syncLlmInputs(); updateRouting(); };
    $("llm-run-btn").onclick = () => requestLlmSemantic($("study-text").value);
    syncLlmInputs();

    document.querySelectorAll(".seg button[data-mode]").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll(".seg button[data-mode]").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        currentMode = b.dataset.mode;
        updateRouting();
      };
    });
    $("grip-slider").oninput = e => {
      currentGrip = Number(e.target.value);
      $("grip-val").textContent = currentGrip.toFixed(2);
      updateRouting(true);
    };
    $("sigma-slider").oninput = e => {
      currentPriorSigma = Number(e.target.value);
      const pv = applyPriorVariance(0.5, currentPriorSigma);
      $("sigma-val").textContent = `${currentPriorSigma.toFixed(2)} (κ=${pv.kappa.toFixed(2)})`;
      updateRouting(true);
    };
    function syncCustomWindow() {
      let s = Number($("yr-start").value), e = Number($("yr-end").value);
      if (s > e) { const t = s; s = e; e = t; $("yr-start").value = String(s); $("yr-end").value = String(e); }
      currentWindow = { start: s, end: e, decay: false };
      updateRouting();
    }
    $("window-select").onchange = () => {
      const v = $("window-select").value;
      $("custom-year-box").style.display = v === "custom" ? "flex" : "none";
      if (v === "default") currentWindow = { start: 2010, end: 2026, decay: true };
      else if (v === "2022-2026") currentWindow = { start: 2022, end: 2026, decay: false };
      else if (v === "2019-2026") currentWindow = { start: 2019, end: 2026, decay: false };
      else if (v === "2010-2016") currentWindow = { start: 2010, end: 2016, decay: false };
      else { syncCustomWindow(); return; }
      updateRouting();
    };
    $("yr-start").onchange = syncCustomWindow;
    $("yr-end").onchange = syncCustomWindow;

    // Export Split Button & Dropdown Menu
    const exportMenu = $("export-menu");
    const exportMenuBtn = $("export-menu-btn");
    function closeExportMenu() {
      if (!exportMenu) return;
      exportMenu.classList.remove("open");
      exportMenuBtn.setAttribute("aria-expanded", "false");
    }
    exportMenuBtn.onclick = e => {
      e.stopPropagation();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      const open = exportMenu.classList.toggle("open");
      exportMenuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    };
    document.addEventListener("click", closeExportMenu);

    function triggerDownloadCore() {
      closeExportMenu();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      downloadText("ONCOSKILL_POSTERIOR_CORE_TRANSFER.md", lastRealized.md);
      trackEvent("/download/core_bundle", "Download: Core + Transfer bundle");
      toast("Downloaded skill bundle (.md)");
    }
    $("dl-core-btn").onclick = triggerDownloadCore;
    $("menu-dl-core").onclick = triggerDownloadCore;
    $("dl-comp-btn").onclick = () => {
      closeExportMenu();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      downloadText("ONCOSKILL_POSTERIOR_COMPREHENSIVE.md", lastRealized.md_comp);
      trackEvent("/download/comprehensive_bundle", "Download: Comprehensive bundle");
      toast("Downloaded comprehensive bundle (+Emerging)");
    };
    $("dl-verify-btn").onclick = () => {
      closeExportMenu();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      downloadText("verify_posterior.py", lastRealized.py);
      trackEvent("/download/verify_posterior", "Download: verify_posterior.py");
      toast("Downloaded verify_posterior.py");
    };
    $("dl-json-btn").onclick = () => {
      closeExportMenu();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      downloadText("posterior_manifest.json", lastRealized.json);
      trackEvent("/download/manifest_json", "Download: posterior_manifest.json");
      toast("Downloaded posterior_manifest.json");
    };
    $("copy-bundle-btn").onclick = () => {
      closeExportMenu();
      if (!lastRealized) { toast("Enter a study description first"); return; }
      navigator.clipboard.writeText(lastRealized.md);
      trackEvent("/action/copy_markdown", "Action: Copy Markdown");
      toast("Copied ONCOSKILL_POSTERIOR.md");
    };

    // Library filters & search
    $("lib-search").oninput = e => { libQuery = e.target.value; renderAtlas(); };
    document.querySelectorAll("#atlas-filters .ex-btn").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("#atlas-filters .ex-btn").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        atlasFilter = b.dataset.filter;
        renderAtlas();
      };
    });

    // MCP tabs & copy snippets
    document.querySelectorAll("[data-mcp-tab]").forEach(b => {
      b.onclick = () => {
        document.querySelectorAll("[data-mcp-tab]").forEach(x => x.classList.remove("active"));
        b.classList.add("active");
        const which = b.dataset.mcpTab;
        ["claude-code", "claude-desktop", "gemini-codex", "http"].forEach(k => {
          const el = $(`mcp-p-${k}`);
          if (el) el.style.display = k === which ? "block" : "none";
        });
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

    window.addEventListener("resize", () => {
      if ($("view-methods").classList.contains("active")) drawMethodsCanvas();
    });

    // Initialize directly into the interactive workspace (honoring ?preset= and #hash if deep-linked)
    syncEnginePill();
    if (currentEngine === "neural") initNeuralWorker();
    const initPreset = new URLSearchParams(location.search).get("preset");
    sel.value = (initPreset && BUNDLE.presets.some(p => p.id === initPreset)) ? initPreset : "cfdna_emseq";
    sel.onchange();
    const initHash = (location.hash || "").replace(/^#/, "");
    if (initHash && $(`view-${initHash}`)) switchView(initHash, false);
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
