---
name: proteomics-mass-spec
description: Enforces top-journal methodological rigor for LC-MS/MS proteomics (DDA/DIA, TMT/iTRAQ, phosphoproteomics) and proximity-extension / RPPA protein panels (Olink, SomaScan, RPPA): peptide-to-protein razor/unique inference without shared-peptide leakage, MNAR left-censored vs. MAR missingness-aware imputation (never mean/zero imputation across conditions), TMT plex/bridge-channel normalization and batch adjustment without outcome confounding, phosphosite normalization against total protein abundance, DEqMS/limma/MSstats empirical-Bayes testing with BH-FDR, and patient-grouped CV for proteomic biomarkers.
version: "1.0.0"
empirical_basis: "Esfahani Lab 21-Journal Cancer Corpus (N=12,813 papers, 2010-2026; Proteomics & Mass Spectrometry 7.1% overall, 9.2% in 2022-2026, promoted under >=5% living-engine rule)"
verifier: verify.py
---

# Quantitative Proteomics, Phosphoproteomics & Affinity Protein Panel Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Mass-spectrometry proteomics & phosphoproteomics (`DIA-NN`, `FragPipe`/`MSFragger`, `MaxQuant`, `Spectronaut`, `MSstats`/`MSstatsTMT`, `DEqMS`, `limma`, `DEP`, `Perseus`) and targeted affinity proteomics (`OlinkAnalyze`, `SomaScan` ANML QC, `RPPA` median-centered loading control).

---

## 1. When to Use / When NOT to Use

| Research Setting | Use This Skill When | Key Setting-Specific Mandates |
|---|---|---|
| **Clinical (Patient Cohorts / Trials)** | Quantifying tumor biopsy or plasma proteomes (DIA-MS, TMT, Olink, SomaScan) for prognosis, radiation/immunotherapy response, or biomarker stratification. | Include pooled reference/bridge channels across every TMT plex (`MSstatsTMT` / IRS), verify plex-by-outcome balance (`Cramer's V <= 0.25`), separate MNAR vs. MAR missingness, adjust for hemolysis/sample-age/center covariates, and enforce patient-grouped nested CV. |
| **Translational (PDX / Organoids / Phospho-Signaling)** | Mapping kinase signaling cascades, phosphoproteomic resistance after radiation/targeted therapy, or proteogenomic concordance (CPTAC-style). | Normalize phosphosite log2 fold-changes against matched total-protein abundance (distinguishing phosphorylation stoichiometry from expression shifts); filter host-mouse tryptic peptides in PDXs; enforce `<= 1%` PSM and protein-level target-decoy FDR. |
| **Pre-Clinical / Mouse & Basic Cell Lines** | Measuring global proteome remodeling, proximity labeling (BioID/TurboID), or IP-MS interactomes across perturbations. | Require `>= 3` independent biological replicates (never LC-MS technical re-injections as replicates); enforce CRAPome/SAINTexpress background controls for AP-MS; adjust for peptide-count-dependent variance (`DEqMS`). |

### Do NOT Use This Skill When
- **Single-cell suspension protein cytometry (CyTOF / multiparameter FACS):** Route to `flow-cytometry-cytof`.
- **Multiplex spatial tissue imaging (MIBI, IMC, CODEX, CyCIF):** Route to `spatial-transcriptomics-niche`.
- **Bulk RNA-seq without protein measurements:** Route to `bulk-rnaseq-deg-batch-rigor`.

---

## 2. Hard-Stop Failure Modes (Abort Immediately if Violated)

1. **TMT plex / MS-run batch confounding without bridge normalization or design adjustment:** When cases and controls are unequally distributed across TMT plexes or LC-MS injection blocks (`Cramer's V > 0.25`), unadjusted comparisons fabricate global proteome shifts; even with bridge channels, residual plex effects must be modeled in `MSstatsTMT` / `limma` (never drop plex from the model after naive scaling).
2. **Naive mean, median, or zero imputation of MNAR left-censored intensities:** Missing values in LC-MS/MS are predominantly Missing Not At Random (below limit of detection). Replacing missing values with global column means erases true on/off biomarkers, whereas imputing zeros on linear scale or fitting imputation across train+test folds induces severe fold-change distortion and data leakage. Filter high-missingness features (`> 50%` missing in all groups), apply left-censored MNAR imputation (MinProb / QRILC / Perseus down-shifted Gaussian) strictly *inside* CV folds, or use hurdle/missingness-aware models (`msqrob2`, `proDA`).
3. **Un-normalized phosphosite testing (conflating expression with signaling):** Reporting differential phosphosites without auditing or adjusting for matched total-protein abundance mistakes total protein upregulation for kinase activation.
4. **Treating technical LC-MS injections or repeat patient biopsies as independent replicates:** Technical re-injections or longitudinal biopsies from the same patient must be collapsed or modeled via patient-level random effects (`duplicateCorrelation` / `MSstats` subject blocking) and strictly grouped across CV folds.
5. **Unadjusted multiple testing or inflated PSM/protein FDR (`> 1%`):** Enforce target-decoy `<= 1%` peptide and protein FDR at search level and Benjamini–Hochberg FDR (`q < 0.05`) at differential testing level using peptide-count-aware variance moderation (`DEqMS` / `limma-trend`).

---

## 3. Mandatory Verification Contract

Execute `verify.py` (`verify_proteomics_analysis`) before reporting any differential protein, phosphosite, or proteomic biomarker claim:
- **Gate 1 (`tmt_plex_batch_control`):** Flags plex/run confounding (`Cramer's V > 0.25`) if batch/plex adjustment or bridge-channel normalization is omitted.
- **Gate 2 (`mnar_missingness_rigor`):** Blocks naive global mean/zero imputation and un-filtered extreme missingness (`> 50%` across all groups) or train/test imputation leakage.
- **Gate 3 (`phospho_and_replicate_integrity`):** Enforces total-protein normalization for phosphoproteomics and blocks zero-overlap violations for repeated patients/technical injections.
- **Gate 4 (`fdr_and_search_qc`):** Enforces search-level protein FDR `<= 0.01` and BH-FDR multiplicity control (`DEqMS`/`limma`/`MSstats`).
