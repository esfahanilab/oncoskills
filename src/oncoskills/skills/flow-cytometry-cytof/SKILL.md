---
name: flow-cytometry-cytof
description: Enforces top-journal methodological rigor for multiparameter flow cytometry (FACS / spectral flow) and mass cytometry (CyTOF) in immuno-oncology: bead normalization and fluorescence spillover/compensation QC, assay-specific arcsinh/biexponential transformation (cofactor ~5 for CyTOF, ~150 for conventional flow) before clustering, automated anomaly/doublet/viability cleaning (PeacoQC/flowAI/flowCut), donor-level differential abundance (DA via edgeR/GLMM on cluster counts with total-cell offsets) and differential state (DS via donor-level median expression in diffcyt/limma — strictly banning cell-level pseudoreplication), batch alignment (CytoNorm/Harmony), and BH-FDR control.
version: "1.0.0"
empirical_basis: "Esfahani Lab 21-Journal Cancer Corpus (N=12,813 papers, 2010-2026; Flow Cytometry & CyTOF 5.8% overall, 7.3% in 2022-2026, promoted under >=5% living-engine rule)"
verifier: verify.py
---

# Multiparameter Flow Cytometry & Mass Cytometry (CyTOF) Immune Profiling Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Multiparameter/spectral flow cytometry and mass cytometry (`CATALYST`, `diffcyt`, `FlowSOM`, `PeacoQC`/`flowAI`, `CytoNorm`, `flowCore`/`CytoML`, `cytofWorkflow`, `Scanpy` on arcsinh-transformed matrices).

---

## 1. When to Use / When NOT to Use

| Research Setting | Use This Skill When | Key Setting-Specific Mandates |
|---|---|---|
| **Clinical (PBMC / TIL Immune Monitoring)** | Profiling peripheral blood or tumor-infiltrating immune subsets by CyTOF or spectral flow cytometry across immunotherapy, radiation, or chemo-immunotherapy arms. | Mandate EQ bead normalization (CyTOF) or single-stain spillover compensation (flow), live/singlet/time-stability cleaning (`PeacoQC`), donor-level DA (`diffcyt-DA-edgeR` / `GLMM`) and DS (`diffcyt-DS-limma`) testing, batch-anchor normalization (`CytoNorm`) across acquisition runs, and patient-grouped CV. |
| **Translational (Paired Biopsies / Longitudinal PBMCs)** | Tracking immune remodeling pre- vs. on-treatment across patients with repeated blood draws or tissue resections. | Model paired donor blocking (`~ patient_id + timepoint`), enforce biopsy/draw-time landmarking before associating on-treatment immune shifts with survival (`survival-competing-risks-radonc`), and verify compositional closure (`CLR` / `edgeR` offset) when testing subset percentages. |
| **Pre-Clinical / Mouse & Basic Immunology** | Quantifying tumor-infiltrating T/myeloid remodeling in syngeneic or GEMM models after irradiation or checkpoint blockade. | Require `>= 3` independent biological mice per arm, report absolute event counts and live-cell viability (`>= 50%`), avoid cell-level Wilcoxon tests across pooled mouse cells, and apply BH-FDR across all gated subsets and functional markers. |

### Do NOT Use This Skill When
- **Single-cell RNA-seq / CITE-seq (transcriptome + ADT):** Route to `scrna-integration-annotation` (retaining donor-level pseudobulk rigor).
- **Bulk LC-MS/MS proteomics or plasma Olink/RPPA:** Route to `proteomics-mass-spec`.
- **Spatial multiplex tissue imaging (IMC, MIBI, CODEX):** Route to `spatial-transcriptomics-niche`.

---

## 2. Hard-Stop Failure Modes (Abort Immediately if Violated)

1. **Cell-level pseudoreplication across pooled events:** Testing marker intensity (`DS`) or subset enrichment (`DA`) by treating tens of thousands of single cytometry events from 6–20 donors as independent samples ($n_{\text{cells}} \gg n_{\text{donors}}$) inflates false-positive rates catastrophically. Aggregate to donor-level cluster counts (with total-cell library-size offsets in `edgeR`/`GLMM`) or donor-level cluster medians (`diffcyt-DS-limma`).
2. **Clustering or testing on raw untransformed linear intensities (or wrong arcsinh cofactor):** Raw fluorescence/ion counts span 4–5 orders of magnitude with heteroscedastic noise near zero. Mandate `arcsinh(x / cofactor)` (cofactor `5` for CyTOF; cofactor `150` or biexponential/logicle for conventional/spectral flow) after compensation/bead normalization.
3. **Uncompensated fluorescence spillover, missing CyTOF bead normalization, or uncleaned debris/doublets:** Skipping single-stain compensation, CyTOF EQ-bead drift correction, or doublet/dead-cell gating creates phantom double-positive populations (e.g., CD3+CD19+ doublets) that masquerade as novel immune subsets.
4. **Acquisition-batch confounding without anchor normalization or design adjustment:** When responders and non-responders are acquired on different cytometer days or barcoding plates (`Cramer's V > 0.25`), unadjusted intensity drift produces spurious differential marker expression (`DS`) and misaligned FlowSOM clusters.
5. **Compositional closure distortion or missing BH-FDR:** Testing raw percentages summing to 100% across subsets without library-size offsets (`edgeR`/`GLMM`) or log-ratio transforms (`CLR`) induces negative correlation artifacts whenever one major lineage expands; all multi-subset and multi-marker tests require BH-FDR (`q < 0.05`).

---

## 3. Mandatory Verification Contract

Execute `verify.py` (`verify_cytometry_analysis`) before reporting any differential immune subset abundance (`DA`), marker state (`DS`), or cytometry biomarker claim:
- **Gate 1 (`donor_level_inference`):** Blocks cell-level pseudoreplication (`n_units_tested > n_donors * 1.5` or `used_donor_level_da_ds=False`) and enforces `>= 3` donors per group.
- **Gate 2 (`transform_and_qc_hygiene`):** Enforces arcsinh/logicle transformation with assay-appropriate cofactor, compensation/bead normalization, and doublet/viability cleaning.
- **Gate 3 (`acquisition_batch_control`):** Detects acquisition-batch confounding (`Cramer's V > 0.25`) if batch adjustment or `CytoNorm` anchor normalization is omitted.
- **Gate 4 (`compositional_and_fdr_control`):** Enforces count-offset/CLR compositional handling and BH-FDR multiplicity control.
