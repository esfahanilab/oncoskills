---
name: cfdna-tf-footprinting-gc-matched
description: Cross-modality OncoSkill transferring ATAC-seq/ChIP-seq GC- and length-matched background deviation z-scoring and cleavage footprinting (chromVAR/TOBIAS) into plasma cell-free DNA (cfDNA/ctDNA) fragmentomics and transcription-factor (TF) activity inference. Enforces matched GC + fragment-length (90-150 bp vs 167 bp) background bins calibrated against >=20 healthy donor plasma panels, pre-analytical tube/extraction batch-balance audits, residual GC correlation checks (|r| <= 0.15), and low tumor-fraction (<1% ctDNA TF) limit-of-detection stratification.
version: "1.0.0"
empirical_basis: "N=8,584 Flagship Corpus Cross-Modality Transfer Scout (ATAC-seq -> cfDNA, Feasibility 9.2/10, Pure Target Adoption 0.0%)"
verifier: verify.py
---

# GC- & Length-Matched cfDNA Transcription-Factor Footprinting

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Cross-Modality Origin:** Chromatin Accessibility `chromVAR` / `TOBIAS` GC-Matched Background Deviation & Footprinting (12.3% pure ATAC-seq) $\rightarrow$ **cfDNA / ctDNA Liquid Biopsy** (0.0% pure adoption across 8,584 flagship papers, 2010–2026).

---

## 1. Biophysical & Mathematical Principle
Plasma cfDNA is an **in vivo endogenous nuclease-protection assay**: apoptotic nucleosomes protect ~167 bp DNA fragments while active transcription-factor binding sites (TFBS) create sharp coverage dips and short-fragment (`90–150 bp`) cleavage footprints. However, naive coverage depth at TF motifs is severely confounded by PCR GC bias, plasma collection tube (EDTA vs. Streck), DNA extraction kit, and global tumor fraction (TF).
- Importing ATAC-seq's **matched background-bin deviation z-score** (`chromVAR`) with **2D matching on BOTH local GC content AND fragment-length stratum** cancels pre-analytical and sequencing drift at the sample level before cross-patient modeling.

---

## 2. Mandatory Hard-Stop Rigor Gates (Enforced by `verify.py`)
1. **Residual GC-Bias Audit (`CRITICAL`):** Across normalized TFBS footprint z-scores, the absolute Pearson/Spearman correlation between TF motif GC content and sample z-scores MUST satisfy `|r| <= 0.15`. Failure indicates uncalibrated GC drift mimicking chromatin biology.
2. **Pre-Analytical Batch-vs-Case Confounding Gate (`CRITICAL`):** Tube type (Streck vs. EDTA), plasma isolation delay, sequencing center, or extraction batch MUST NOT be confounded with cancer vs. control status (`Cramer's V <= 0.25` and batch-vs-label Fisher/chi2 non-collinear).
3. **Healthy Donor Reference Panel Adequacy (`MAJOR`):** Background nucleosome/fragment-length calibration requires `>= 20` age-balanced healthy control plasma samples processed on the same assay protocol.
4. **Tumor-Fraction (TF) Stratification & Low-TF Sensitivity (`MAJOR`):** Because TFBS depth scales linearly with ctDNA tumor fraction (`ichorCNA` / VAF), report classifier AUROC stratified into **high TF (`>= 5%`)**, **intermediate (`1–5%`)**, and **ultra-low TF (`< 1%`)** bins rather than pooling metastatic high-burden samples with early-stage MRD.

---

## 3. Setting & Organism Boundaries
- **Clinical / Translational Human Liquid Biopsy:** Early detection, molecular subtyping (e.g., SCLC neuroendocrine vs. adenocarcinoma lineage plasticity, AR-null NEPC), and post-RT MRD surveillance.
- **Pre-Clinical Mouse / PDX Plasma:** Separate human xenograft-derived fragments from host murine fragments strictly via competitive dual-genome alignment (`hg38 + mm10`) BEFORE computing TFBS footprint deviations.
- **Do NOT Use When:** Input is ultra-narrow targeted amplicon sequencing (`< 50 kb` panel) lacking genome-wide background bins (route to `liquid-biopsy-ctdna-mrd`).
