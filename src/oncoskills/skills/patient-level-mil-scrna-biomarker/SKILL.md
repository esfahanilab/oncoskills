---
name: patient-level-mil-scrna-biomarker
description: Cross-modality OncoSkill transferring Digital Pathology Whole-Slide Image (WSI) Attention-Based Multiple-Instance Learning (ABMIL/CLAM/TransMIL) into patient-level single-cell RNA-seq (scRNA-seq/snRNA-seq) outcome, immunotherapy response, and radiation resistance biomarker modeling. Enforces strict patient/donor-grouped nested CV (zero cell-level split leakage), minimum cells-per-donor bag gates, batch-harmonized cell embeddings, attention-weight entropy and technical-artifact hijack audits (doublet/high-MT dominance checks), and patient-level probability calibration (Brier/ECE) + external cohort validation.
version: "1.0.0"
empirical_basis: "N=8,584 Flagship Corpus Cross-Modality Transfer Scout (Pathology WSI -> scRNA-seq, Feasibility 9.3/10, Pure Target Adoption 0.7%)"
verifier: verify.py
---

# Patient-Level Attention-MIL for scRNA-seq Biomarker Prediction

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Cross-Modality Origin:** Digital Pathology WSI Multiple-Instance Learning (`ABMIL`/`CLAM`/`TransMIL`, 3.5% pure Pathology) $\rightarrow$ **scRNA-seq / snRNA-seq** (0.7% pure adoption across 8,584 flagship papers, 2010–2026).

---

## 1. Biophysical & Mathematical Principle
A patient's scRNA-seq biopsy is mathematically isomorphic to a whole-slide pathology image: an unordered **bag** $X_i = \{h_{i,1}, \dots, h_{i,M_i}\}$ of $M_i \in [100, 50{,}000]$ noisy cellular instances mapped to a single **patient-level clinical label** $y_i$ (ICI response, radiation local control, PFS/OS, or toxicity).
- **Why Pseudobulk Fails Alone:** Averaging across all cells dilutes rare resistant subclones or tiny effector niches ($<2\%$ of cells) into background noise.
- **Why Naive Cell-Level Classification Fails:** Assigning $y_i$ to every cell from patient $i$ creates catastrophic pseudoreplication and donor-memorization leakage.
- **Why Attention-MIL Wins:** Gated Attention pooling $z_i = \sum_{m=1}^{M_i} a_{i,m} h_{i,m}$ handles variable cell counts $M_i$, preserves permutation invariance, and surfaces the exact rare cell subpopulations driving clinical outcome without donor leakage.

---

## 2. Mandatory Hard-Stop Rigor Gates (Enforced by `verify.py`)
1. **Strict Patient/Donor-Grouped Nested CV (`CRITICAL`):** Every cell, longitudinal biopsy, and technical replicate from `patient_id` MUST stay in a single fold. Any donor overlap between train and validation/test triggers immediate `BLOCK_CRITICAL`.
2. **Minimum Donor Bag Size Gate (`MAJOR`):** Exclude donors with `< 100` QC-passed cells (default gate; adjustable only with explicit sensitivity analysis) and require $\ge 16$ independent donors for discovery CV.
3. **Attention Technical-Artifact Hijack Audit (`CRITICAL`):** Because attention networks eagerly latch onto any shortcut correlated with outcome batch, audit the top-5% highest-attention cells across held-out patients:
   - Predicted doublet fraction (`scDblFinder`/`DoubletFinder`) in top-attention cells MUST be `<= 15%`.
   - High-mitochondrial stressed cell fraction (`MT% > 15%`) in top-attention cells MUST be `<= 20%`.
   - Normalized attention entropy MUST be `>= 0.15` (preventing single-cell outlier collapse).
4. **Batch-Harmonized Embeddings Fitted on Train Only:** Compute PCA/scVI/Harmony or foundation embeddings (`scGPT`/`Geneformer`) strictly inside training folds (or frozen pre-trained encoder) before MIL pooling — never harmonize train+test using outcome labels.
5. **Patient-Level Calibration & Clinical Utility (`MAJOR`):** Report strictly out-of-fold patient-level AUROC (with bootstrap 95% CI), Brier score (`<= 0.25`), Expected Calibration Error (`ECE <= 0.15`), and incremental value over clinical baseline + donor pseudobulk LASSO.

---

## 3. Setting & Organism Boundaries
- **Clinical / Translational Human Cohorts:** Primary target (paired pre-treatment biopsies for ICI, chemoradiation, or targeted therapy response).
- **Pre-Clinical Mouse / PDX:** Group strictly by **animal ID or independent PDX donor model** — never split serial biopsies or littermates across folds when litter/cage batch confounds treatment.
- **Do NOT Use When:** Cohort has `< 12` independent patients/animals (use donor-level pseudobulk pathway scoring or descriptive single-cell differential abundance `scCODA` instead).
