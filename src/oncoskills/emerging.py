"""Empirically discovered Emerging Preview OncoSkills (v2026.Q4 Exploratory Tier).

Discovered via unsupervised open-vocabulary emergence scanning across all 12,813
flagship cancer manuscripts (2024-2026 vs. 2010-2021 and sliding 2-year windows
2022-23 -> 2025-26). Kept strictly separate from the 17 validated Core + Transfer
skills so benchmark calibration is untouched, while available via the
`Comprehensive (Core + Transfer + Emerging)` downloadable bundle.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence


@dataclass(frozen=True)
class EmergingSkillSpec:
    slug: str
    tier: str
    domain: str
    empirical_signal: str
    prior_mean: float
    keywords: Sequence[str]
    schema_tokens: Sequence[str]
    concise_protocol: str


EMERGING_PREVIEW_SKILLS: List[EmergingSkillSpec] = [
    EmergingSkillSpec(
        slug="spatial-proteomics-multiplex-imaging",
        tier="Emerging",
        domain="Spatial proteomics, multiplex IF/CODEX/IMC & QuPath tissue quantification",
        empirical_signal="Unsupervised 12.8K scan: 'spatial proteomics' 35.6x (24 papers 2024-26 vs 2 in 2010-21, P=5.8e-4); 'QuPath' 31.2x (P=8.0e-4)",
        prior_mean=0.04,
        keywords=[
            r"\bspatial\s+proteom",
            r"\bqupath\b",
            r"\bcodex\b",
            r"\bmibi(?:-tof)?\b",
            r"\bcycif\b",
            r"\bmultiplex(?:ed)?\s+(?:if|ihc|immunofluorescence|imaging|protein)",
            r"\bimaging\s+mass\s+cytometry\b",
            r"\bmass\s+spectrometry\s+imaging\b",
            r"\bmaldi(?:-msi)?\b",
        ],
        schema_tokens=["fov_id", "tma_core", "centroid_x", "centroid_y", "cell_area", "qupath", "panel_channel"],
        concise_protocol=(
            "## [EMERGING PREVIEW] Spatial Proteomics & Multiplex Tissue Imaging\n"
            "- **Empirical Provenance:** Unsupervised 12,813-paper surge (`spatial proteomics` 35.6x, `QuPath` 31.2x in 2024-2026).\n"
            "- **Mandatory Guardrails:**\n"
            "  1. **Cell-segmentation lateral spillover QC:** Audit co-expression of mutually exclusive lineage markers (e.g., pan-CK + CD3) across touching cells before claiming hybrid phenotypes or ligand-receptor interactions.\n"
            "  2. **Slide / TMA batch & channel normalization:** Apply arcsinh or stain-batch normalization stratified by slide/TMA core and verify channel intensity drift across acquisition rounds.\n"
            "  3. **Donor-level spatial inference:** Aggregate neighborhood enrichment and spatial density metrics to the patient/slide level (mixed-effects or donor-level tests; never treat individual cells or FOVs as independent replicates)."
        ),
    ),
    EmergingSkillSpec(
        slug="single-cell-multiome-cutrun-epigenomics",
        tier="Emerging",
        domain="Single-cell Multiome (snATAC+snRNA), Cell Ranger ARC & CUT&RUN chromatin profiling",
        empirical_signal="Unsupervised 12.8K scan: 'CUT&RUN' 15.6x (P=5.4e-3); 'Cell Ranger ARC' 17.4x (9 in 2025-26 vs 0 in 2010-21); 'snATAC-seq' 10 in 2025-26 vs 0 in 2010-21",
        prior_mean=0.04,
        keywords=[
            r"\bcut\s*&\s*run\b",
            r"\bcut\s*&\s*tag\b",
            r"\bcutrun\b",
            r"\bcuttag\b",
            r"\bsnatac(?:-seq)?\b",
            r"\bscatac(?:-seq)?\b",
            r"\bmultiome\b",
            r"\bcell\s*ranger\s*arc\b",
            r"\barchr\b",
            r"\bsignac\b",
        ],
        schema_tokens=["tss_enrichment", "frip", "nfrags", "peak_region_fragments", "atac_fragments", "spike_in_scale"],
        concise_protocol=(
            "## [EMERGING PREVIEW] Single-Cell Multiome & CUT&RUN Epigenomics\n"
            "- **Empirical Provenance:** Unsupervised 12,813-paper surge (`CUT&RUN` 15.6x, `Cell Ranger ARC` 17.4x, `snATAC-seq` 10 vs 0).\n"
            "- **Mandatory Guardrails:**\n"
            "  1. **Chromatin QC gates:** Enforce TSS enrichment score, FRiP, and nucleosome fragment-size periodicity before peak calling or LSI/TF-IDF embedding.\n"
            "  2. **Spike-in / IgG normalization for CUT&RUN:** Never apply naive library-size/RPM scaling when global chromatin depletion is expected; normalize against exogenous spike-in reads and matched IgG negative controls.\n"
            "  3. **Donor-level peak-to-gene linkage:** Compute cis-regulatory peak-gene correlations and differential accessibility at the donor pseudobulk level to prevent single-cell pseudoreplication."
        ),
    ),
    EmergingSkillSpec(
        slug="microbiome-metagenomics-oncology",
        tier="Emerging",
        domain="Tumor & gut microbiome metagenomics (QIIME2, phyloseq, DADA2, Kraken2) in oncology",
        empirical_signal="Unsupervised 12.8K scan: 'phyloseq' 11.9x (P=5.2e-3); 'DADA2' 5.9x (P=0.012); 'QIIME2' 9 & 'Kraken2' 6 in 2025-26; 3/3 monotonic sliding steps (1.12%->1.79%)",
        prior_mean=0.03,
        keywords=[
            r"\bmicrobiom",
            r"\bmetagenom",
            r"\b16s\s+rrna\b",
            r"\bphyloseq\b",
            r"\bqiime2?\b",
            r"\bdada2\b",
            r"\bkraken2?\b",
            r"\bmetaphlan",
            r"\bintratumoral\s+bacteria",
            r"\bgut\s+microbiota",
        ],
        schema_tokens=["otu_id", "asv_id", "taxon_id", "extraction_blank", "kit_batch", "host_read_frac"],
        concise_protocol=(
            "## [EMERGING PREVIEW] Oncology Microbiome & Metagenomics Rigor\n"
            "- **Empirical Provenance:** Unsupervised 12,813-paper surge (`phyloseq` 11.9x, `DADA2` 5.9x, `QIIME2`, `Kraken2`; 3/3 monotonic sliding steps).\n"
            "- **Mandatory Guardrails:**\n"
            "  1. **Host-DNA & kitome decontamination (critical):** Remove human host reads rigorously against T2T-CHM13/GRCh38 and filter reagent/kit contaminants using extraction blanks and DNA-concentration correlation (`decontam`) before claiming low-biomass intratumoral microbes.\n"
            "  2. **Compositional differential abundance:** Apply Centered Log-Ratio (CLR) or bias-corrected compositional models (ANCOM-BC / ALDEx2); never run naive relative-abundance t-tests.\n"
            "  3. **Sequencing-depth & antibiotic confounding:** Adjust diversity metrics for read depth via rarefaction/SRS and control for antibiotic exposure, hospital center, and batch."
        ),
    ),
    EmergingSkillSpec(
        slug="single-cell-immune-repertoire-tcr-bcr",
        tier="Emerging",
        domain="Single-cell V(D)J TCR/BCR repertoire clonality & antigen-specificity analysis (scRepertoire)",
        empirical_signal="Unsupervised 12.8K scan: 'scRepertoire' 19.2x (11 papers 2024-26 vs 1 in 2010-21, P=0.028)",
        prior_mean=0.03,
        keywords=[
            r"\bscrepertoire\b",
            r"\btcr[\s\-]?(?:seq|repertoire|clon)",
            r"\bbcr[\s\-]?(?:seq|repertoire|clon)",
            r"\bv\(d\)j\b",
            r"\bvdj\b",
            r"\bclonotype",
            r"\bcdr3\b",
            r"\bneoantigen",
            r"\bhla\s+typing\b",
        ],
        schema_tokens=["cdr3", "clonotype_id", "trb_cdr3", "tra_cdr3", "v_gene", "j_gene", "hla_allele"],
        concise_protocol=(
            "## [EMERGING PREVIEW] Single-Cell Immune Repertoire (TCR/BCR) & Neoantigen Rigor\n"
            "- **Empirical Provenance:** Unsupervised 12,813-paper surge (`scRepertoire` 19.2x in 2024-2026).\n"
            "- **Mandatory Guardrails:**\n"
            "  1. **Sampling-depth rarefaction for clonality:** Downsample or rarefy T/B cell counts per donor before comparing Shannon entropy, Gini index, or Morisita overlap across cohorts with unequal cell capture.\n"
            "  2. **Zero clonotype / HLA leakage in prediction:** Group cross-validation splits strictly by patient (and audit shared CDR3 motifs or HLA alleles across train/test splits when training TCR-epitope models).\n"
            "  3. **Donor-level repertoire-phenotype association:** Test clonal expansion against response or survival at the patient level, never by pooling expanded cells across donors."
        ),
    ),
    EmergingSkillSpec(
        slug="foundation-models-biomedical-ai",
        tier="Emerging",
        domain="Biomedical foundation models, pathology/scRNA transformers, scVI & clinical LLMs",
        empirical_signal="Unsupervised 12.8K scan: 'foundation-models-llm' uniquely flagged WATCHLIST_FAST_RISING (0.00%->0.71%, P_BH=3.8e-3); 'PyTorch' 31.7x (P=0.011); 'scVI' 7 vs 0",
        prior_mean=0.03,
        keywords=[
            r"\bfoundation\s+model",
            r"\blarge\s+language\s+model",
            r"\bllm\b",
            r"\bpytorch\b",
            r"\bscvi\b",
            r"\bscgpt\b",
            r"\bgeneformer\b",
            r"\buni\b.*\bpathology\b",
            r"\bvirchow\b",
            r"\bprov-?gigapath\b",
            r"\btransformer\b.*\b(?:pathology|single-cell|genomic|clinical)\b",
            r"\bpre-?trained\s+(?:model|embedding|encoder)",
        ],
        schema_tokens=["embedding_dim", "foundation_model", "scanner_site", "hospital_id", "pretrain_cohort"],
        concise_protocol=(
            "## [EMERGING PREVIEW] Biomedical Foundation Models & Deep Latent Representations\n"
            "- **Empirical Provenance:** Uniquely flagged `WATCHLIST_FAST_RISING` in `v2026.Q4` (`0.00%->0.71%`, P_BH=3.79e-3) alongside `PyTorch` (31.7x) and `scVI`.\n"
            "- **Mandatory Guardrails:**\n"
            "  1. **Pre-training benchmark contamination audit:** Explicitly verify and report whether external validation cohorts (e.g., TCGA, GEO, CPTAC) overlapped with the foundation model's pre-training corpus.\n"
            "  2. **Simple regularized baseline gate:** Benchmark zero-shot or fine-tuned foundation embeddings against patient-grouped L2 logistic regression / pseudobulk baselines on identical folds.\n"
            "  3. **Multi-site calibration & leakage control:** Fit adapters, scaling, and thresholds strictly inside patient- and site-grouped folds; report Brier score and calibration slope on locked external centers."
        ),
    ),
]


def evaluate_emerging_skills(
    text: str,
    table_columns: Sequence[str] = (),
    threshold: float = 0.25,
) -> List[Dict[str, Any]]:
    """Score the 5 empirically discovered Emerging Preview skills strictly separate from the 17 canonical skills."""
    low = (text or "").lower()
    cols_low = {str(c).strip().lower() for c in table_columns}
    out: List[Dict[str, Any]] = []
    for sp in EMERGING_PREVIEW_SKILLS:
        kw_hits = sum(1 for pat in sp.keywords if re.search(pat, low, re.I))
        sch_hits = [tok for tok in sp.schema_tokens if tok in cols_low]
        llr = 0.0
        ev: List[str] = []
        if kw_hits >= 1:
            llr += min(5.2, 2.8 + 1.1 * (kw_hits - 1))
            ev.append(f"{kw_hits} emerging domain cue(s) in study text")
        if sch_hits:
            llr += min(4.5, 3.2 + 0.6 * (len(sch_hits) - 1))
            ev.append(f"schema columns ({', '.join(sch_hits[:3])})")
        prior = sp.prior_mean
        lp = math.log(prior / (1.0 - prior))
        z = lp + llr
        post = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
        out.append({
            "slug": sp.slug,
            "tier": "Emerging",
            "domain": sp.domain,
            "empirical_signal": sp.empirical_signal,
            "prior": prior,
            "llr": round(llr, 4),
            "posterior": round(post, 4),
            "active": post >= threshold and llr > 0.0,
            "evidence": ev,
            "concise_protocol": sp.concise_protocol,
        })
    out.sort(key=lambda x: -x["posterior"])
    return out
