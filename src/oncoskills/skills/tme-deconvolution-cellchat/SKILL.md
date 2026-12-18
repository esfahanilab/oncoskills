---
name: tme-deconvolution-cellchat
description: Enforces top-journal methodological rigor for reference-based bulk/spatial TME deconvolution (BayesPrism, InstaPrism, CIBERSORTx, EPIC/quanTIseq, Cell2location, RCTD) and ligand-receptor cell-cell communication (CellChat v2, LIANA+, Tensor-cell2cell, COMMOT, MultiNicheNet, DIALOGUE) with engine-specific scale hygiene, mRNA-vs-cell-count unit calibration, spillover/collinearity controls, tumor-purity decoupling, donor-level differential testing, platform-stratified spatial proximity & segmentation-bleed controls, and BH-FDR/permutation null guardrails.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; TME Deconvolution & Cell-Cell Interaction archetype n=4 [7.1%])"
verifier: verify.py
---

# Tumor Microenvironment Deconvolution & Cell-Cell Communication Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Reference-based bulk and spatial TME deconvolution (`BayesPrism`, `InstaPrism`, `CIBERSORTx`, `EPIC`/`quanTIseq`, `Cell2location`, `RCTD`) with engine-specific scale hygiene, mRNA-vs-cell-count calibration, spillover/collinearity controls, and tumor-purity decoupling; plus ligand-receptor cell-cell communication (`CellChat v2`, `LIANA+`, `Tensor-cell2cell`, `COMMOT`, `MultiNicheNet`, `DIALOGUE`) with donor-level differential testing, platform-stratified spatial proximity and segmentation-bleed controls, and BH-FDR / permutation null calibration.

---

## 1. When to Use / When NOT to Use

### Use This Skill When
- Estimating cell-type abundances or compartment-specific gene expression from **bulk tumor RNA-seq** (`BayesPrism`, `InstaPrism`, `CIBERSORTx`, `EPIC`, `quanTIseq`) or **multi-cell spot spatial transcriptomics** (10x Visium, Slide-seq via `Cell2location`, `RCTD`, `Tangram`).
- Assigning cell types and inferring **ligand-receptor (L-R) signaling axes**, downstream receiver transcriptional activity, or multicellular spatial programs (`LIANA+`, `CellChat v2`, `Tensor-cell2cell`, `COMMOT`, `MultiNicheNet`, `DIALOGUE`) from scRNA-seq, snRNA-seq, segmented **Visium HD** (`Bin2Cell`/`StarDist`/`Baysor`/`ProSeg`), or imaging spatial omics (Xenium, CosMx, MERFISH, CODEX/MIBI).
- Testing **differential TME composition or differential L-R communication** across radiation oncology phenotypes (paired pre- vs. post-RT biopsies, RT-sensitive vs. RT-resistant, irradiated vs. unirradiated/abscopal lesions, RT+ICI responders vs. non-responders, colonized vs. benign lymph nodes).

### Do NOT Use This Skill When
- **Bulk tumor differential gene expression / pathway enrichment without deconvolution:** Route to `bulk-rnaseq-deg-batch-rigor`.
- **Time-to-event / competing-risks prognostic modeling of deconvolved TME scores (LR, DM, OS):** Route to `survival-competing-risks-radonc`. Never naively dichotomize censored survival into binary `"immune-inflamed responder"` labels.
- **Supervised ML prediction from TME fractions or L-R features:** Route to `small-n-biomarker-automl-validation` (requires nested cross-validation and leak-free scaling).
- **Applying spot deconvolvers (`Cell2location`/`RCTD`) directly to subcellular 2 µm Visium HD bins:** Statistically invalid and computationally intractable at millions of subcellular bins; segment nuclei/cells first (`Bin2Cell`, `StarDist`, `Baysor`, `ProSeg`).
- **Immune-only PBMC signatures on unpurified solid tumors for absolute claims:** Never run relative-mode PBMC signatures (`CIBERSORT` LM22 relative mode) on solid tumors while claiming absolute immune abundance—unmodeled malignant, CAF, and endothelial compartments force severe spillover and denominator distortion.
- **Claiming physical juxtacrine contact from dissociated scRNA-seq/snRNA-seq alone:** Dissociated assays destroy tissue geometry; L-R co-expression indicates *putative signaling potential*, not physical proximity.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Inference Immediately)
1. **Engine-specific scale mismatch in deconvolution:** Passing TPM, CPM, `log2(TPM+1)`, `sqrt`, `vst`, or negative `ComBat` values into **count-based probabilistic engines** (`BayesPrism`, `InstaPrism`, `Cell2location`, `RCTD` — require raw non-negative integer counts); OR passing raw unnormalized counts, log-transformed, or Z-scored values into **linear regression/SVR engines** (`EPIC`, `quanTIseq`, `CIBERSORTx` — require gene-length-normalized linear TPM summing to `1e6 ± 1%`).
2. **Severe signature-bulk gene loss or missing dominant tissue compartment:** Overall reference-bulk signature overlap `< 70%`, OR `< 50%` overlap for any cell type's top 50 **specificity-ranked** markers (`log2FC` vs. next-highest cell type / Tau $\tau$), OR omitting malignant/parenchymal/stromal compartments on unpurified solid tumors.
3. **Signature collinearity or spillover collapse:** Signature matrix condition number $\kappa(S) > 50$, pairwise off-diagonal Pearson $r > 0.85$ between distinct lineages without hierarchical collapsing, pure-lineage held-out pseudobulk spillover `> 15%`, OR unmodeled-compartment spillover `> 15%` into target lineages.
4. **Single-cell / spot-level pseudoreplication:** Pooling cells across donors into condition-level matrices and using cell-level `CellChat`/`CellPhoneDB` p-values as differential evidence (`< 3` donors/group), OR treating thousands of spatially autocorrelated Visium/spatial spots as i.i.d. observations in Spearman correlations (`p < 1e-50` artifact).
5. **Platform-violated spatial contact claims, NaN/truncated BH-FDR, or double-dipping:** Claiming juxtacrine contact without platform-stratified distance + density-controlled spatial enrichment (`<= 100 µm` 1-ring for Visium; `<= 15–25 µm` / Voronoi contact for single-cell imaging), applying `p = 0.0` without Phipson–Smyth correction, pre-filtering L-R pairs on outcome labels before testing, or truncating/NaN-padding the tested quadruple table prior to BH-FDR.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that **TME Deconvolution & Cell-Cell Interaction** represents **4/56 papers (7.1%)**. Across the full `N = 56` corpus, core statistical and reproducibility safeguards remain strikingly sparse:

| Rigor Indicator | All Corpus (`N = 56` Papers, 15 Journals) | Risk in TME Deconvolution & Cell-Cell Communication |
|---|---:|---|
| Multiple-testing correction | **21.4%** | Testing thousands of `(sender, receiver, ligand, receptor)` quadruples at raw `p < 0.05` produces dozens of spurious signaling axes |
| Code or data availability | **16.1%** | Unreproducible custom L-R databases, filtering cutoffs, and deconvolution references |
| External validation cohort | **8.9%** | Cohort-specific purity, dissociation, or spatial capture artifacts mistaken for universal niches |
| Batch correction addressed | **5.4%** | Cross-donor or cross-platform reference-vs-bulk shifts driving phantom cell-type differences |
| PH check / competing risks | **5.4%** | Invalid clinical prognostic claims from deconvolved immune/stromal scores |
| Cross-validation used | **0.0%** | Overfit spatial niche or TME-signature classifiers without out-of-sample validation |

Top software tools reported in the TME Deconvolution & Cell-Cell Interaction cluster (`n = 4`) are `GraphPad Prism`, `Trim Galore`, `plotly`, `RStudio`, `FlowJo`, `Living Image`, `dittoSeq`, and `Cell2location`—highlighting widespread reliance on GUI gating/plotting tools alongside emerging spatial deconvolution adoption, with few explicit statistical verification frameworks.

### Corpus Exemplars & Documented Failure Modes
- **Spatial Niche External Validation Exemplar — `PMC13289805` (`PMID: 41616773`, *Cancer Cell*, 2026):** *Lymph node colonization induces tissue remodeling via immunosuppressive fibroblast-myeloid cell niches supporting metastatic tolerance.* Validates CODEX-derived spatial cellular neighborhoods and CAF–macrophage–plasma cell interactions across an independent external HNSCC cohort (Stanford discovery `n = 78`; Mainz validation `n = 6`) plus non-cancer control lymph nodes (`n = 27`), setting a strong multi-cohort spatial benchmark—though the available methods excerpt ends before detailing spatial computational parameters or multiple-testing correction.
- **Multi-Modal Spatial Deconvolution & CCC Stack — `PMC12994606` (`PMID: 41576930`, *Cancer Cell*, 2026):** *IGSF11-VISTA is a critical and targetable immune checkpoint axis in diffuse midline glioma.* Pairs snRNA-seq (`Seurat`, `scanpy`, `DoubletFinder`, `Numbat`) with 10x Visium spatial transcriptomics via spatial deconvolution and communication tools (`Cell2location`, `Tangram`, `CellCharter`, `Squidpy`, `COMMOT`, `CellChat`, `decoupleR`) and deposits new data on Zenodo—yet generates no original analysis code and omits statistical testing details in the available excerpt.
- **Donor-Controlled Multicellular Programs — `PMC9547813` (`PMID: 35513526`, *Nature Biotechnology*, 2022):** *DIALOGUE maps multicellular programs in tissue from single-cell or spatial transcriptomics data.* Combines penalized matrix decomposition with permutation-based hyperparameter tuning and multilevel hierarchical modeling (controlling for sex, compartment, and cell subtypes) to uncover coordinated cross-cell-type programs—though the truncated excerpt lacks explicit batch-effect correction and code/data availability statements.
- **Bulk + scRNA-seq Code-Reproducibility Gap — `PMC12416865` (`PMID: 40645187`, *Cancer Cell*, 2025):** *TIM3+ breast cancer cells license immune evasion during micrometastasis outbreak.* Deposits newly generated bulk RNA-seq and CD45+ scRNA-seq datasets in GEO (`GSE260480`–`GSE260482`), but explicitly generates no reusable analysis code and lists only basic gating/plotting software (`FlowJo`, `plotly`, `GraphPad Prism`, `RStudio`) in the available methods excerpt.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Never substitute legacy heuristics when a modern maintained standard applies.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Bulk Deconvolution (Matched scRNA/snRNA Reference) | `CIBERSORT` LM22 relative mode; feeding TPM to count models; treating mRNA fractions as `% cells` | **`BayesPrism`** or **`InstaPrism`** on **raw unnormalized integer counts** with matched tissue scRNA/snRNA reference (`cell.type` + `cell.state`). Explicitly declare output as **`mrna_fraction`** (convert to `cell_count_fraction` only with validated per-lineage mRNA-content scaling factors) |
| Bulk Deconvolution (No Matched scRNA Reference) | `ESTIMATE` alone; feeding raw counts to TPM-based SVR/regression | **`EPIC`** or **`quanTIseq`** (explicit uncharacterized compartment + built-in cell-size scaling -> `cell_count_fraction`) or **`CIBERSORTx` Absolute mode** (`S-mode`/`B-mode` batch correction -> `mrna_fraction`), strictly on **gene-length-normalized linear TPM** (`colSum = 1e6 ± 1%`) |
| Spatial Deconvolution & Subcellular Assignment | `Cell2location`/`RCTD` on 2 µm Visium HD bins; naive spot-level Spearman correlation | **Multi-cell spots (Visium/Slide-seq):** **`Cell2location`** (raw integer counts; H&E nuclei-calibrated `N_cells_per_location`, `detection_alpha = 20` or `200`; conservative `q05` posterior) or **`RCTD` (`spacexr`)** after **`SpotClean`** lateral-diffusion correction. **Visium HD (2 µm bins):** nuclei-guided cell segmentation (`Bin2Cell`, `StarDist`, `Baysor`, `ProSeg`) before cell-level assignment |
| Reference QC, Leakage Prevention & Spillover | Legacy `DoubletFinder` alone; expression-only `inferCNV` on cycling/stromal cells; clustering/marker selection before holding out benchmark donors | Ambient decontamination (**`CellBender`/`SoupX`**), doublets (**`scDblFinder`** in R / **`Scrublet`/`SOLO`** in Python), allele-aware malignancy (**`Numbat`** or `CopyKAT`/`SCEVAN` with diploid baseline + ChrY excluded). Hold out benchmark donors **before** clustering/signature extraction; enforce specificity-ranked marker overlap `>= 50%/lineage` (`>= 75%` overall), $\kappa(S) \le 30$, pairwise $r \le 0.80$, pure & unmodeled-compartment spillover `<= 10%` |
| Compositional & Purity-Decoupled Testing | Mann-Whitney on raw proportions; `speckle::propeller` on continuous bulk fractions; uncalibrated FACETS DNA purity comparison | **Bulk deconvolution fractions:** multiplicative zero replacement (`zCompositions::cmultRepl` + pseudocount sensitivity) -> **CLR + `limma`**, **Dirichlet/beta regression**, **inverse-variance/posterior-weighted models** (`theta.cv`), or **`scCODA`** (with justified invariant reference compartment). Restrict **`speckle::propeller`** strictly to **discrete single-cell / CODEX / imaging cell counts**. Decouple `tumor_purity` from `theta_k / (1 - purity)` and adjust DNA purity for tumor ploidy ($\psi_T$) before cross-modal comparison |
| Dissociated scRNA/snRNA L-R Inference | Single-tool pooled `CellChat`; unmaintained `Connectome`/`SingleCellSignalR`; outcome-aware L-R pre-filtering | Multi-method consensus via **`LIANA+` (`liana-py`)** (`CellChat v2` + `CellPhoneDB v5` + `NATMI` / expression-product) + **`Tensor-cell2cell`** (multi-donor factorization) + **`MultiNicheNet`** (donor-level pseudobulk + ligand-target `aupr_corrected >= 0.05`) + **`decoupleR`** (concordant receiver pathway/TF `padj < 0.05`) + **`DIALOGUE`** (`PMC9547813`) for multilevel multicellular programs |
| Spatial Cell-Cell Communication | Uniform `<= 50–100 µm` cutoffs across platforms; raw distance without density control; ignoring segmentation bleed | **`COMMOT`** (collective optimal transport) or **`CellChat v2` spatial mode** with **assay-stratified distances**: Visium same-spot / 1-ring (`<= 100 µm` pitch) vs. imaging single-cell (`<= 15–25 µm` centroid or Voronoi shared boundary); `<= 200–500 µm` secreted. Mandate **density-controlled spatial enrichment** (Ripley's cross-K/L, $g(r)$, or niche-stratified permutation `padj < 0.05`), autocorrelation-preserving nulls, and **nuclear-only vs. expanded-mask** bleed sensitivity |
| Differential CCC & Multiplicity Control | Pooled cell-level permutation p-values; `B = 1,000` BH-adjusted across `M = 10,000`; `p = 0.0`; NaN-padding | **Donor-level analytical models** (`n >= 3` donors/group; `>= 5` recommended): **`MultiNicheNet`** (`edgeR`/`limma`), per-donor LMM (`~ condition + covariates + (1 | donor_id)`), or **paired within-patient models** (`~ timepoint + (1 | patient_id)`). If permutation p-values are directly BH-adjusted, use Phipson–Smyth `(b+1)/(B+1)` with $B \ge \max(10{,}000,\; \lceil 20M/\alpha \rceil)$. Enforce BH-FDR across **all tested quadruples** with zero NaN-padding |

### Step-by-Step Execution Order
1. **Engine-Specific Input Hygiene, Decontamination & Assay Routing:**
   - **Count-based probabilistic engines (`BayesPrism`, `InstaPrism`, `Cell2location`, `RCTD`):** Verify raw, unnormalized, non-negative **exact integer counts** (`allclose(vals, round(vals))`, `min >= 0`). Never feed TPM/CPM/log/ComBat data.
   - **Linear/SVR engines (`EPIC`, `quanTIseq`, `CIBERSORTx`):** Verify gene-length-normalized **linear TPM** (`min >= 0`, per-sample column sum within `1e6 ± 1%`, linear non-log skewness).
   - **scRNA/snRNA Reference & CCC Input:** Decontaminate ambient RNA (`CellBender`/`SoupX`), remove doublets (`scDblFinder` in R; `Scrublet`/`SOLO` in Python), and call malignant cells via **allele-aware `Numbat`** (preferred over expression-only `inferCNV`, which false-positives on high-expression stromal/cycling states; exclude ChrY and verify diploid immune baseline).
   - **Spatial Pre-Processing:** On Visium, run **`SpotClean`** to correct lateral mRNA diffusion. On **Visium HD (`2 µm` bins)**, run nuclei-guided segmentation (`Bin2Cell`, `StarDist`, `Baysor`, `ProSeg`) before cell-level typing—never feed `2 µm` bins to `Cell2location`/`RCTD`.
2. **Leak-Free Reference Curation, Specificity Overlap & Spillover Stress Tests:**
   - **Hold out benchmark donors FIRST:** Split reference donors into training vs. benchmark holdout **before** clustering, cell-state refinement, or marker selection (zero feature-selection leakage).
   - Strip ribosomal (`RPS*`/`RPL*`), mitochondrial (`MT-*`), `MALAT1`, sex-chromosome (`XIST`/`RPS4Y1`), and cell-cycle genes from deconvolution signatures.
   - Audit **reference-bulk overlap:** require `>= 75%` overall (hard-stop `< 70%`) AND `>= 50%` overlap of each cell type's **top 50 specificity-ranked markers** (`log2((ct + 1) / (max_other + 1))` or Tau $\tau \ge 0.75$—never raw highest-expression genes like `ACTB`/`B2M`).
   - Audit **collinearity & two-part spillover benchmark:** require $\kappa(S) \le 30$ (hard-stop `> 50`) and max pairwise signature $r \le 0.80$ (hard-stop `> 0.85`). On held-out donor pseudobulks (`>= 20` Dirichlet mixtures + pure-lineage mixtures + **unmodeled-compartment mixtures** containing 20–30% omitted lineage), require per-lineage Pearson `r >= 0.80`, `RMSE <= 0.10`, pure-lineage spillover `<= 10%` (hard-stop `> 15%`), and unmodeled-compartment bleed into target lineages `<= 15%`.
3. **Deconvolution Execution, Uncertainty Cutoffs & Balanced Exclusion Audit:**
   - Declare explicit `output_unit` (`mrna_fraction` for `BayesPrism`/`InstaPrism`/`CIBERSORTx` vs. `cell_count_fraction` for `EPIC`/`quanTIseq` or explicitly cell-size-scaled `BayesPrism`).
   - Enforce concrete quantitative fit/uncertainty cutoffs:
     - **`BayesPrism`:** Collapse fine states with median `theta.cv > 0.50`; flag major lineages with median `theta.cv > 0.10`.
     - **`Cell2location`:** Flag low-confidence spot calls with `q05 / mean < 0.50` or `q05 < 0.5` cells/spot.
     - **Sample-level goodness-of-fit:** Flag low-fit samples (`reconstructed bulk r < 0.75` or `CIBERSORTx p >= 0.05`), verify exclusion rates **do not differ across clinical arms (Fisher's exact `p > 0.05`)**, and report an **intention-to-treat (ITT) sensitivity analysis** retaining all samples.
4. **Tumor-Purity Decoupling & Statistically Valid Compositional Modeling:**
   - Report (i) `tumor_purity` (with explicit unit: mRNA fraction vs. **ploidy-adjusted** DNA cell fraction $p_{\text{cell}} = \frac{2 \cdot \text{purity}_{\text{DNA}}}{\psi_T(1 - \text{purity}_{\text{DNA}}) + 2 \cdot \text{purity}_{\text{DNA}}}$), (ii) full-tissue fractions, and (iii) **within-non-malignant / within-immune relative fractions** (`theta_k / (1 - tumor_purity)`).
   - **Multi-group purity confounding check:** Test `purity` across groups using **Kruskal-Wallis / ANOVA ($\eta^2 \ge 0.09$)** and **max pairwise `|Cliff's delta| > 0.30`** (never Spearman on arbitrary integer-encoded nominal arm labels!).
   - **Compositional inference:** For **bulk deconvolution fractions**, apply multiplicative zero replacement (`zCompositions::cmultRepl` + sensitivity across `1e-4` vs. `1e-3` pseudocounts) followed by **CLR + `limma`**, **Dirichlet/beta regression**, **posterior-variance-weighted models** (`1 / theta.cv^2`), or **`scCODA`** (justifying an invariant reference compartment and checking stability across `>= 2` reference choices). Reserve **`speckle::propeller`** exclusively for **discrete single-cell / CODEX / imaging cell counts**.
   - For **paired longitudinal / multi-lesion RT cohorts**, mandate paired models (`~ timepoint + (1 | patient_id)`). For cell-type-intrinsic expression shifts from bulk RNA-seq, analyze `BayesPrism` deconvolved `Z`.
5. **Outcome-Blind Consensus L-R Inference & Downstream Signaling Corroboration:**
   - **Strict ban on double-dipping:** Perform all candidate L-R filtering **outcome-blind** (`min_cells >= 10` [target `>= 20`] per cell type per donor; `expr_prop >= 0.10` across ligand and **all required receptor subunits**). Never pre-filter L-R pairs by condition-level DE before donor-level testing.
   - Run **`LIANA+` (`liana-py`)** consensus across `>= 3` orthogonal methods (`CellChat v2`, `CellPhoneDB v5`, `NATMI` / expression-product) + **`Tensor-cell2cell`** for multi-donor factor decomposition. Require headline axes to achieve RRA **`specificity_rank < 0.05` AND `magnitude_rank < 0.05`**.
   - Corroborate downstream receiver activation via **`MultiNicheNet` (`aupr_corrected >= 0.05` or ligand-activity permutation `padj < 0.05`)** AND **`decoupleR` (PROGENy pathway / CollecTRI TF `padj < 0.05` with directionally concordant sign)**.
6. **Platform-Stratified Spatial Proximity, Density-Controlled Enrichment & Bleed Audit:**
   - Partition every L-R pair by modality (`Cell-Cell Contact`, `ECM-Receptor`, `Secreted Signaling`).
   - Enforce **platform-stratified contact cutoffs** + **density-controlled spatial enrichment** (never raw distance alone, which fails in dense tumor cores/lymph nodes):
     - **10x Visium (55 µm spot, 100 µm pitch):** Same-spot (`0 µm`) or **1-ring immediate adjacency (`<= 100 µm` pitch)** + density-controlled niche enrichment (`spatial_enrich_padj < 0.05`).
     - **Imaging single-cell / segmented Visium HD (Xenium, CosMx, MERFISH, CODEX):** **`<= 15–25 µm` cell-centroid distance** OR **shared-boundary Voronoi/Delaunay contact** + **Ripley's cross-K/L ($L_{ij}(r) - r > 0$), pair correlation $g_{ij}(r) > 1$, or niche-stratified permutation `padj < 0.05`**.
     - **Secreted signaling:** `COMMOT` collective optimal transport (`dis_thr = 200–500 µm`) or `CellChat v2` spatial mode (`interaction.range = 250 µm`).
   - **Eliminate spot autocorrelation pseudoreplication:** Never run i.i.d. spot-level Spearman correlations on `Cell2location` outputs. Test spatial co-occurrence via **Moran spectral randomization (MSR)**, **variogram-matched spatial surrogates**, or **domain-stratified block/torus permutations**, replicated across **`n >= 3` independent donors/sections**.
   - **Segmentation-bleed sensitivity (imaging / segmented Visium HD):** Re-score juxtacrine L-R hits on **nuclear-only masks vs. expanded cell masks**; require `>= 70%` directional concordance (`< 30%` enrichment attenuation) and `< 5%` mutually exclusive lineage transcript bleed (e.g., `EPCAM`/`KRT` inside T cells).
7. **Donor-Level Differential CCC Testing, Permutation Resolution & Hardened Verification:**
   - Use **analytical donor-level models** (`MultiNicheNet` pseudobulk `edgeR`/`limma`, or per-donor LMM `~ condition + batch + (1 | donor_id)` / paired `~ timepoint + (1 | patient_id)`) across `n >= 3` donors/group (`>= 5` recommended), or multilevel **`DIALOGUE`** (`PMC9547813`).
   - When permutation p-values are directly BH-adjusted across $M$ quadruples, use **Phipson–Smyth** $p = (b + 1) / (B + 1)$ (never `p = 0.0`) with **$B \ge \max(10{,}000,\; \lceil 20M / \alpha \rceil)$** so `BH-FDR < 0.05` remains mathematically reachable without pre-truncating $M$.
   - Compute BH-FDR across **all tested `(sender, receiver, ligand, receptor)` quadruples** with **zero NaN-padding**, then run Section 4 controls and the hardened verifier audit before emitting any claim.

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

### Mandatory Pre-Flight, Positive & Negative Control Checklist
- [ ] **Positive Control 1 — Strictly Held-Out Orthogonal Deconvolution Anchors (Zero Circularity):** Validate deconvolved fractions ONLY against **held-out lineage markers strictly excluded from signature matrix $S$** (`set(val_markers) & set(S.index) == empty`) OR orthogonal non-transcriptomic assays (CODEX/mIF, IHC, flow cytometry, DNA methylation, or **ploidy-adjusted** DNA purity calibrated for cell-size mRNA content). Never validate against markers inside $S$.
- [ ] **Positive Control 2 — Constitutive / Canonical L-R Axes:** Confirm recovery of known tissue-constitutive interactions (`PECAM1–PECAM1` endothelial homotypic, `HLA-A/B/C–CD8A` MHC-I signaling, `CXCL12–CXCR4` CAF–immune, or tissue-validated checkpoints such as `IGSF11–VISTA` in glioma [`PMC12994606`]).
- [ ] **Negative Control 1 — Leak-Free Pure-Lineage & Unmodeled-Compartment Spillover Null:** Using **held-out reference donors** excluded before signature building, test (a) 100% pure single-lineage pseudobulks (target recovery `>= 85%`, max off-target spillover **`<= 10%`**, hard-stop `> 15%`) and (b) mixtures containing **20–30% of an unmodeled cell type** absent from $S$ (spillover into target immune/stromal lineages **`<= 15%`**).
- [ ] **Negative Control 2 — Autocorrelation-Preserving Spatial & Bleed Null:** For spatial co-localization/CCC, run **`>= 1,000` autocorrelation-preserving surrogates** (Moran spectral randomization, variogram-matched surrogates, or domain-stratified block permutations — never naive i.i.d. spot shuffling) AND **nuclear-only vs. expanded-mask segmentation-bleed sensitivity** (`>= 70%` concordance, `< 5%` mutually exclusive lineage bleed).
- [ ] **Negative Control 3 — Expression-Matched Decoy & Spatially Segregated Contact Null:** Evaluate (a) randomly paired expression-matched non-interacting intracellular decoys and (b) `Cell-Cell Contact` L-R pairs evaluated exclusively between spatially segregated non-adjacent domains (`> 250 µm` apart). **Pass criteria:** decoy/segregated BH-FDR `> 0.10` and median score `< 5th` percentile of true contact hits.
- [ ] **Negative Control 4 — Design-Respecting Donor-Level Shuffle Null (Differential CCC):** Permute condition labels at the **donor level** (and strictly **within-patient** for paired pre-/post-RT or irradiated-vs.-abscopal multi-lesion cohorts!) across `>= 100` permutations (or exact enumeration when unique permutations `< 100`). **Pass criteria:** median permuted differential L-R hits at `FDR < 0.05` equals **`0`**.

### Executable Enforcement (`verify.py` Unification & Anti-Bypass Hardening Gates)
> [!IMPORTANT]
> **v1 `verify.py` Drift & Anti-Bypass Contract:** Legacy v1 `verify.py` (`verify_tme_deconv_and_cci`) enforces only 3 weak checks (accepting `signature_overlap_frac >= 0.50` with an unsafe `0.85` default, `row_sum ± 0.05`, boolean self-attestation flags, and omitting its own advertised Gate 4 spatial check, engine-specific scale hygiene, $\kappa(S)$, spillover, multi-group purity decoupling, and exact BH-FDR verification). Every AI agent executing this skill **MUST** run `run_hardened_tme_ccc_audit` below (which wraps v1 compatibility and enforces all data-derived v2 gates without silent-PASS or boolean self-attestation loopholes) until v2 replaces `verify.py` in code.

| Gate Name | Severity | Data-Derived Hardened Rule (Zero Silent-PASS / Zero Self-Attestation) | Failure Remediation |
|---|---|---|---|
| `mode_completeness` | **CRITICAL** | Require explicit `analysis_mode in {"bulk_deconv", "spatial_deconv", "ccc_dissociated", "ccc_spatial", "combined"}`; hard-fail immediately if any required data artifact for that mode is missing (`None`) | Supply all mandatory data tables for the declared analysis mode; no partial silent-PASS allowed |
| `deconv_scale_hygiene` | **CRITICAL** | Require `deconv_engine_type in {"count_probabilistic", "tpm_linear"}`. For `count_probabilistic`: verify non-negative exact integers (`frac_int >= 0.999`, `min >= 0`). For `tpm_linear`: verify non-negative linear TPM (`colSum` in `[9.9e5, 1.01e6]`, `max > 1000`, `skew > 2.0`, rejecting log/sqrt/Z-score) | Pass raw integer counts to `BayesPrism`/`InstaPrism`/`Cell2location`/`RCTD`; pass length-normalized TPM to `EPIC`/`quanTIseq`/`CIBERSORTx` |
| `signature_overlap_specificity` | **CRITICAL** | Overall signature-bulk overlap **`>= 70%`** (`WARN < 80%`) AND **`>= 50%`** overlap of each cell type's **top 50 specificity-ranked markers** (`log2((ct+1)/(max_other+1))`) | Harmonize gene IDs, restrict to panel-complete genes, or rebuild reference signature |
| `signature_collinearity_spillover` | **CRITICAL** | Compute directly from `sig_matrix_df` & `pseudobulk_spillover_df`: **$\kappa(S) \le 50$** (`WARN > 30`), max off-diagonal signature **$r \le 0.85$**, pure-lineage spillover **`<= 15%`** (`WARN > 10%`), and unmodeled-compartment spillover **`<= 15%`** | Collapse collinear states into parent lineages; strip MT/ribosomal/cell-cycle/EMT genes; add missing resident compartments |
| `simplex_unit_purity_coda` | **CRITICAL** | Verify `output_unit in {"mrna_fraction", "cell_count_fraction"}`; fractions in `[0, 1]`; full-tissue row-sum `1.0 ± 0.02`; actual `malignant_col` column present in `deconv_frac_df` for solid tumors; multi-group purity confounding via **Kruskal-Wallis $\eta^2 \ge 0.09$ or max pairwise `|Cliff's delta| > 0.30`** requires actual `non_malignant_rel_df` matching `theta_k / (1 - purity)` and valid `compositional_transform` (`propeller` rejected on bulk fractions!) | Declare exact unit; include malignant/uncharacterized compartment; decouple `theta_k / (1 - purity)`; use CLR-limma/Dirichlet/beta/`scCODA` for bulk fractions |
| `ccc_donor_replication` | **CRITICAL** | Verify directly from `donor_cell_counts_df` and `donor_lr_scores_df` (no boolean flag!): `>= 3` donors/group, `min_cells_per_donor_celltype >= 10`, and `ccc_df` quadruples present in per-donor `donor_lr_scores_df` (plus `patient_id` pairing check if longitudinal/multi-lesion) | Aggregate per-donor L-R scores (`MultiNicheNet`/LMM); use paired models for repeated patients; mark `< 3` donors/group descriptive-only |
| `ccc_spatial_proximity_guard` | **CRITICAL** | Require `spatial_platform in {"visium", "imaging_single_cell", "dissociated"}`. For `dissociated`: every `Cell-Cell Contact` row must have `spatial_status == "putative_non_spatial"`. For spatial platforms: every `Cell-Cell Contact` row must have **non-NA** `median_min_dist_um` (`<= 100.0` Visium 1-ring; `<= 25.0` imaging single-cell) **AND non-NA** density-controlled `spatial_enrich_padj < 0.05` (no NaN-bypass!) | Run `COMMOT`/`CellChat v2` spatial mode with assay-calibrated distance + Ripley's K/L or niche-stratified permutation enrichment; downgrade dissociated hits |
| `ccc_multiple_testing_fdr` | **CRITICAL** | Require zero NaN rows in `p_value`/`fdr` (blocking NaN-padding), `min(p_value) > 0.0` (enforcing Phipson–Smyth/analytical p-values), `len(ccc_df) == n_tested_quadruples`, and exact BH-FDR recomputation **`max(|fdr - bh_expected|) < 1e-4`** | Run analytical donor-level models or `B >= max(10000, ceil(20*M/alpha))` Phipson–Smyth permutations; compute BH-FDR across full tested quadruple space |

**Required Executable Agent Audit Block (Data-Derived, Anti-Bypass Hardened Verifier):**
```python
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

def _cliffs_delta(x, y):
    u, _ = stats.mannwhitneyu(x, y, alternative="two-sided")
    return float(2.0 * u / (len(x) * len(y)) - 1.0)

def _kruskal_eta_sq(groups):
    n = sum(len(g) for g in groups)
    k = len(groups)
    if k < 2 or n <= k:
        return 0.0
    h_stat, _ = stats.kruskal(*groups)
    return float(max(0.0, (h_stat - k + 1.0) / (n - k)))

def run_hardened_tme_ccc_audit(
    analysis_mode,
    # Deconvolution artifacts
    bulk_expr_df=None,
    deconv_engine_type=None,          # "count_probabilistic" | "tpm_linear"
    sig_matrix_df=None,
    pseudobulk_spillover_df=None,     # rows=true_lineage (incl. optional 'unmodeled'), cols=estimated_lineage
    deconv_frac_df=None,
    output_unit=None,                 # "mrna_fraction" | "cell_count_fraction"
    malignant_col=None,
    non_malignant_rel_df=None,
    meta_df=None,
    group_col=None,
    purity_col=None,
    compositional_transform=None,     # bulk: "clr"|"dirichlet"|"beta_reg"|"sccoda"; sc/imaging: +"propeller"
    abundance_data_type="bulk_deconv",# "bulk_deconv" | "single_cell_counts"
    # CCC artifacts
    ccc_df=None,
    n_tested_quadruples=None,
    donor_cell_counts_df=None,        # columns: donor_id, group, cell_type, n_cells (optional: patient_id)
    donor_lr_scores_df=None,          # columns: donor_id, sender, receiver, ligand, receptor, score
    spatial_platform=None,            # "visium" | "imaging_single_cell" | "dissociated"
    paired_patients=False,
    paired_model_formula=None,
):
    valid_modes = {"bulk_deconv", "spatial_deconv", "ccc_dissociated", "ccc_spatial", "combined"}
    assert analysis_mode in valid_modes, f"CRITICAL mode_completeness: invalid analysis_mode '{analysis_mode}'."
    failures, warnings = [], []

    need_deconv = analysis_mode in {"bulk_deconv", "spatial_deconv", "combined"}
    need_ccc = analysis_mode in {"ccc_dissociated", "ccc_spatial", "combined"}

    # --- 1. MODE COMPLETENESS (NO SILENT PASS) ---
    if need_deconv:
        for name, obj in [
            ("bulk_expr_df", bulk_expr_df),
            ("sig_matrix_df", sig_matrix_df),
            ("pseudobulk_spillover_df", pseudobulk_spillover_df),
            ("deconv_frac_df", deconv_frac_df),
        ]:
            if obj is None:
                failures.append(f"CRITICAL mode_completeness: '{name}' is mandatory for mode '{analysis_mode}'.")
    if need_ccc:
        for name, obj in [
            ("ccc_df", ccc_df),
            ("n_tested_quadruples", n_tested_quadruples),
            ("donor_cell_counts_df", donor_cell_counts_df),
            ("donor_lr_scores_df", donor_lr_scores_df),
            ("spatial_platform", spatial_platform),
        ]:
            if obj is None:
                failures.append(f"CRITICAL mode_completeness: '{name}' is mandatory for mode '{analysis_mode}'.")

    # --- 2. DECONVOLUTION GATES ---
    if bulk_expr_df is not None:
        vals = bulk_expr_df.values.astype(float)
        if np.isnan(vals).any() or np.isinf(vals).any():
            failures.append("CRITICAL deconv_scale_hygiene: NaN/Inf detected in expression matrix.")
        elif float(np.min(vals)) < -1e-6:
            failures.append(f"CRITICAL deconv_scale_hygiene: negative values (min={np.min(vals):.3f}) invalid for deconvolution.")
        elif deconv_engine_type == "count_probabilistic":
            frac_int = float(np.mean(np.isclose(vals, np.round(vals), atol=1e-6)))
            if frac_int < 0.999:
                failures.append(f"CRITICAL deconv_scale_hygiene: count_probabilistic engine requires integer counts (integer_frac={frac_int:.4f}).")
        elif deconv_engine_type == "tpm_linear":
            col_sums = bulk_expr_df.sum(axis=0).values.astype(float)
            max_rel_dev = float(np.max(np.abs(col_sums - 1e6) / 1e6))
            skew_val = float(stats.skew(vals[vals > 0])) if np.any(vals > 0) else 0.0
            if max_rel_dev > 0.01:
                failures.append(f"CRITICAL deconv_scale_hygiene: TPM column sums deviate by {max_rel_dev:.2%} (> 1% from 1e6).")
            if float(np.max(vals)) <= 1000.0 or skew_val <= 2.0:
                failures.append(f"CRITICAL deconv_scale_hygiene: TPM matrix appears log/sqrt-compressed (max={np.max(vals):.1f}, skew={skew_val:.2f}).")
        else:
            failures.append("CRITICAL deconv_scale_hygiene: deconv_engine_type must be 'count_probabilistic' or 'tpm_linear'.")

    if bulk_expr_df is not None and sig_matrix_df is not None:
        bulk_genes = set(bulk_expr_df.index)
        sig_genes = set(sig_matrix_df.index)
        overlap = len(bulk_genes & sig_genes) / max(len(sig_genes), 1)
        if overlap < 0.70:
            failures.append(f"CRITICAL signature_overlap_specificity: overall overlap={overlap:.1%} < 70%.")
        elif overlap < 0.80:
            warnings.append(f"WARN signature_overlap_specificity: overall overlap={overlap:.1%} (< 80% target).")

        # Specificity-ranked top-50 marker overlap per cell type (prevents housekeeping ACTB/B2M bias)
        if sig_matrix_df.shape[1] >= 2:
            for ct in sig_matrix_df.columns:
                other_max = sig_matrix_df.drop(columns=[ct]).max(axis=1)
                spec_lfc = np.log2((sig_matrix_df[ct].astype(float) + 1.0) / (other_max.astype(float) + 1.0))
                top_spec = set(spec_lfc.nlargest(min(50, len(sig_matrix_df))).index)
                ct_ov = len(top_spec & bulk_genes) / max(len(top_spec), 1)
                if ct_ov < 0.50:
                    failures.append(f"CRITICAL signature_overlap_specificity: '{ct}' top-50 specific marker overlap={ct_ov:.1%} < 50%.")

        S_sub = sig_matrix_df.loc[sorted(sig_genes & bulk_genes)].values.astype(float)
        if S_sub.shape[0] >= S_sub.shape[1] and S_sub.shape[1] >= 2:
            S_norm = S_sub / (np.linalg.norm(S_sub, axis=0, keepdims=True) + 1e-12)
            cond_num = float(np.linalg.cond(S_norm))
            if cond_num > 50.0:
                failures.append(f"CRITICAL signature_collinearity_spillover: kappa(S)={cond_num:.1f} > 50.")
            elif cond_num > 30.0:
                warnings.append(f"WARN signature_collinearity_spillover: kappa(S)={cond_num:.1f} > 30.")
            corr = np.corrcoef(S_sub, rowvar=False)
            np.fill_diagonal(corr, 0.0)
            max_r = float(np.nanmax(corr))
            if max_r > 0.85:
                failures.append(f"CRITICAL signature_collinearity_spillover: max pairwise signature r={max_r:.3f} > 0.85.")

    if pseudobulk_spillover_df is not None:
        for true_ct in pseudobulk_spillover_df.index:
            row = pseudobulk_spillover_df.loc[true_ct]
            if str(true_ct).lower() == "unmodeled":
                # Exclude explicit uncharacterized/other sink column when checking bleed into target lineages
                target_cols = [c for c in row.index if str(c).lower() not in {"other", "uncharacterized", "othercells"}]
                max_unmod = float(row[target_cols].max()) if target_cols else 0.0
                if max_unmod > 0.15:
                    failures.append(f"CRITICAL signature_collinearity_spillover: unmodeled-compartment bleed={max_unmod:.1%} > 15%.")
            else:
                off_cols = [c for c in row.index if c != true_ct]
                max_sp = float(row[off_cols].max()) if off_cols else 0.0
                if max_sp > 0.15:
                    failures.append(f"CRITICAL signature_collinearity_spillover: pure '{true_ct}' spillover={max_sp:.1%} > 15%.")
                elif max_sp > 0.10:
                    warnings.append(f"WARN signature_collinearity_spillover: pure '{true_ct}' spillover={max_sp:.1%} > 10%.")

    if deconv_frac_df is not None:
        if output_unit not in {"mrna_fraction", "cell_count_fraction"}:
            failures.append("CRITICAL simplex_unit_purity_coda: output_unit must be 'mrna_fraction' or 'cell_count_fraction'.")
        fvals = deconv_frac_df.values.astype(float)
        if np.isnan(fvals).any() or float(np.min(fvals)) < -1e-4 or float(np.max(fvals)) > 1.0 + 1e-4:
            failures.append("CRITICAL simplex_unit_purity_coda: fractions contain NaN or fall outside [0, 1].")
        if analysis_mode in {"bulk_deconv", "combined"} and (not malignant_col or malignant_col not in deconv_frac_df.columns):
            failures.append("CRITICAL simplex_unit_purity_coda: solid-tumor deconv_frac_df must include explicit malignant/uncharacterized column.")
        if float(np.max(np.abs(deconv_frac_df.sum(axis=1) - 1.0))) > 0.02:
            warnings.append("WARN simplex_unit_purity_coda: row sums deviate > 0.02 from 1.0 (verify absolute vs. simplex scale).")
        if abundance_data_type == "bulk_deconv" and compositional_transform == "propeller":
            failures.append("CRITICAL simplex_unit_purity_coda: speckle::propeller is prohibited on continuous bulk deconvolution fractions (use CLR-limma/Dirichlet/beta/scCODA).")

        if meta_df is not None and group_col and purity_col and group_col in meta_df and purity_col in meta_df:
            common = deconv_frac_df.index.intersection(meta_df.index)
            grps = [meta_df.loc[common][meta_df.loc[common, group_col] == g][purity_col].dropna().astype(float).values
                    for g in meta_df.loc[common, group_col].dropna().unique()]
            grps = [g for g in grps if len(g) > 0]
            eta_sq = _kruskal_eta_sq(grps)
            max_delta = max((abs(_cliffs_delta(grps[i], grps[j])) for i in range(len(grps)) for j in range(i + 1, len(grps))), default=0.0)
            if eta_sq >= 0.09 or max_delta > 0.30:
                valid_tx = {"clr", "dirichlet", "beta_reg", "sccoda"} if abundance_data_type == "bulk_deconv" else {"clr", "propeller", "sccoda"}
                if compositional_transform not in valid_tx or non_malignant_rel_df is None:
                    failures.append(
                        f"CRITICAL simplex_unit_purity_coda: multi-group purity confounding (KW eta^2={eta_sq:.2f}, max |Cliff delta|={max_delta:.2f}) "
                        f"requires non_malignant_rel_df and compositional_transform in {sorted(valid_tx)}."
                    )

    # --- 3. CELL-CELL COMMUNICATION GATES ---
    if need_ccc and ccc_df is not None and donor_cell_counts_df is not None and donor_lr_scores_df is not None:
        # Data-derived donor & cell-count verification
        grp_donors = donor_cell_counts_df.groupby("group")["donor_id"].nunique()
        if len(grp_donors) < 2 or int(grp_donors.min()) < 3:
            failures.append(f"CRITICAL ccc_donor_replication: min donors/group={int(grp_donors.min()) if len(grp_donors) else 0} < 3.")
        min_cells = int(donor_cell_counts_df["n_cells"].min())
        if min_cells < 10:
            failures.append(f"CRITICAL ccc_donor_replication: min_cells per donor/cell_type={min_cells} < 10.")
        key_cols = ["sender", "receiver", "ligand", "receptor"]
        if all(c in ccc_df.columns and c in donor_lr_scores_df.columns for c in key_cols):
            donors_per_lr = donor_lr_scores_df.groupby(key_cols)["donor_id"].nunique()
            if int(donors_per_lr.min()) < 3:
                failures.append(f"CRITICAL ccc_donor_replication: L-R quadruples present in < 3 donors (min={int(donors_per_lr.min())}).")
        else:
            failures.append(f"CRITICAL ccc_donor_replication: both ccc_df and donor_lr_scores_df require columns {key_cols}.")
        if paired_patients and (not paired_model_formula or "patient" not in paired_model_formula.lower()):
            failures.append("CRITICAL ccc_donor_replication: paired_patients=True requires explicit patient random/fixed effect in paired_model_formula.")

        # Platform-stratified spatial proximity & density-controlled enrichment (zero NaN bypass)
        if spatial_platform not in {"visium", "imaging_single_cell", "dissociated"}:
            failures.append("CRITICAL ccc_spatial_proximity_guard: invalid spatial_platform.")
        elif "annotation" in ccc_df.columns:
            contact = ccc_df[ccc_df["annotation"].astype(str).str.contains("Contact", case=False, na=False)]
            if len(contact) > 0:
                if spatial_platform == "dissociated":
                    if "spatial_status" not in contact.columns or not (contact["spatial_status"] == "putative_non_spatial").all():
                        failures.append("CRITICAL ccc_spatial_proximity_guard: dissociated Cell-Cell Contact rows must set spatial_status='putative_non_spatial'.")
                else:
                    max_um = 100.0 if spatial_platform == "visium" else 25.0
                    req_cols = {"median_min_dist_um", "spatial_enrich_padj"}
                    if not req_cols.issubset(contact.columns):
                        failures.append(f"CRITICAL ccc_spatial_proximity_guard: spatial Contact hits require columns {sorted(req_cols)}.")
                    elif contact["median_min_dist_um"].isna().any() or contact["spatial_enrich_padj"].isna().any():
                        failures.append("CRITICAL ccc_spatial_proximity_guard: NaN distance or spatial_enrich_padj prohibited on spatial Contact hits.")
                    elif (contact["median_min_dist_um"] > max_um).any() or (contact["spatial_enrich_padj"] >= 0.05).any():
                        failures.append(f"CRITICAL ccc_spatial_proximity_guard: spatial Contact hits must satisfy median_min_dist_um <= {max_um} um AND spatial_enrich_padj < 0.05.")

        # Exact BH-FDR, zero NaN-padding, & Phipson-Smyth p > 0 check
        fdr_col = "fdr" if "fdr" in ccc_df.columns else ("padj" if "padj" in ccc_df.columns else None)
        if fdr_col is None or "p_value" not in ccc_df.columns:
            failures.append("CRITICAL ccc_multiple_testing_fdr: ccc_df requires both 'p_value' and 'fdr'/'padj'.")
        else:
            if len(ccc_df) != int(n_tested_quadruples):
                failures.append(f"CRITICAL ccc_multiple_testing_fdr: rows ({len(ccc_df)}) != n_tested_quadruples ({n_tested_quadruples}).")
            if ccc_df["p_value"].isna().any() or ccc_df[fdr_col].isna().any():
                failures.append("CRITICAL ccc_multiple_testing_fdr: NaN p_value/FDR detected (prohibits NaN-padding denominator spoofing).")
            else:
                pvals = ccc_df["p_value"].values.astype(float)
                if float(np.min(pvals)) <= 0.0:
                    failures.append("CRITICAL ccc_multiple_testing_fdr: illegal p_value <= 0.0 detected (enforce Phipson-Smyth (b+1)/(B+1) or analytical p-values).")
                bh_exp = multipletests(pvals, method="fdr_bh")[1]
                max_diff = float(np.max(np.abs(ccc_df[fdr_col].values.astype(float) - bh_exp)))
                if max_diff >= 1e-4:
                    failures.append(f"CRITICAL ccc_multiple_testing_fdr: max |FDR - BH| = {max_diff:.4g} >= 1e-4.")

    assert not failures, "HARDENED TME/CCC RIGOR AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Post-RT Tumor Purity Collapse, mRNA-Content Scaling & Collider Bias:** Ionizing radiation kills tumor cells and causes acute edema/necrosis, frequently collapsing `tumor_purity` from `~0.70` pre-RT to `~0.25` post-RT. Because malignant cells also carry 3–10× more mRNA than resting T cells, raw `BayesPrism` mRNA fractions and simplex proportions mechanically inflate surviving immune lineages even with zero cellular influx.
   - **Required protocol:** Report (a) declared unit (`mrna_fraction` vs. `cell_count_fraction`) + ploidy-adjusted DNA purity, (b) **within-immune relative proportions** (`theta_k / sum(theta_immune)`), (c) **absolute cellularity anchors** (H&E nuclei/mm², CD45+ flow, or CODEX density), and (d) **`BayesPrism` deconvolved cell-type-intrinsic expression (`Z`)**. Adjust for `tumor_purity` in *pre-RT baseline* contrasts, but **never** linearly adjust for post-RT purity in pre- vs. post-RT models (post-RT purity is a treatment-induced mediator/collider).
2. **Paired Longitudinal & Multi-Lesion RT Modeling:** Pre- vs. post-RT biopsies and irradiated vs. unirradiated/abscopal lesions collected from the same patient are statistically paired. Mandate mixed-effects / paired designs (`~ timepoint + (1 | patient_id)` or `~ lesion_rt_status + (1 | patient_id)`) AND **within-patient restricted permutations** in Negative Control 4—naive across-donor shuffling destroys pairing and invalidates the null.
3. **CHIP, Male Immune ChrY Loss (LOY) & CNV-Caller Misclassification:** Elderly and previously irradiated cancer patients frequently harbor clonal hematopoiesis (**CHIP**: `DNMT3A`, `TET2`, `ASXL1`, radiation-selected `PPM1D`/`TP53`) and somatic ChrY loss (**LOY**) in immune cells. Both confound inflammatory myeloid L-R axes (`IL1B`, `IL6`, `S100A8/9`) AND cause `Numbat`/`inferCNV` to misclassify clonal/LOY immune cells as malignant. Exclude ChrY from malignancy CNV calls, verify diploid immune baselines against matched germline/blood when available, and flag myeloid inflammatory shifts in aged/post-RT cohorts for CHIP confounding.
4. **Needle-Biopsy Peripheral Blood Contamination & FFPE RNA Degradation:**
   - **Blood contamination:** Screen bulk/spatial/scRNA samples for erythrocyte (`HBB`, `HBA1`, `HBA2`) and platelet (`PPBP`, `PF4`) transcripts; flag samples with hemoglobin fraction `> 5%`, which distorts monocyte/neutrophil deconvolution.
   - **FFPE RNA degradation:** Enforce `DV200 >= 30%` and `RSeQC TIN >= 50`. Because FFPE fragmentation and 3'-polyA bias violate gene-length assumptions in TPM-based `EPIC`/`quanTIseq`, mandate FFPE-matched/probe-aware references or count-based `BayesPrism` with FFPE QC stratification.
5. **Radiation Necrosis, Ambient RNA, EMT Plasticity & Anatomic Niche Mismatch:**
   - Irradiated tumors shed heavy ambient ligands (`SPP1`, `CCL2`, `CXCL8`, `TGFB1`, `FN1`), requiring `CellBender`/`SoupX` (scRNA/snRNA) and `SpotClean` (Visium) before L-R inference.
   - Post-RT/hypoxic EMT (`VIM`, `FN1`, `COL1A1`, `ACTA2`) and immune mimicry (e.g., `TIM3`/`HAVCR2` on breast tumor cells in `PMC12416865`) cause malignant-to-CAF/myeloid spillover; strip shared EMT/stress genes from signatures and verify malignant clusters via allele-aware `Numbat`.
   - Never apply primary-tumor references to lymph node (`PMC13289805`) or CNS (`PMC12994606`) metastases without adding organ-resident compartments (FRCs/HEVs/follicular B cells; microglia/astrocytes/oligodendrocytes).
6. **Targeted Spatial Probe Panels & RT Fractionation Timing Waves:** On Xenium/CosMx/FFPE Visium probe panels, restrict `LIANA+`/`CellChat v2`/`COMMOT` to **panel-complete multi-subunit complexes** and report % of database complexes covered. Always stratify or adjust by `EQD2`, fractionation (SBRT vs. conventional), biopsy-to-RT interval (acute 24–72 h IFN/cGAS-STING vs. subacute 1–3 wk myeloid/Treg vs. late fibrotic `TGFB1`/`SPP1`), HPV/viral status, and concurrent ICI/chemotherapy.

---

## 6. Publication Figure & Methods Reporting Checklist

Designed to satisfy *Nature Medicine*, *Nature Methods*, and *Cancer Cell* peer review and directly close the empirical corpus gaps (21.4% multiple-testing correction, 16.1% code/data availability, 8.9% external validation, 5.4% batch correction).

### Methods Section (Mandatory Disclosures)
- [ ] **Exact tool & database versions:** Deconvolution engine + input scale (`count_probabilistic` raw integer counts vs. `tpm_linear` TPM), CCC stack (`LIANA+`, `CellChat v2`, `CellPhoneDB v5`, `Tensor-cell2cell`, `COMMOT`, `MultiNicheNet`, `DIALOGUE`), and exact L-R database version (`CellChatDB v2.x`, `OmniPath` date, `NicheNet v2`).
- [ ] **mRNA-fraction vs. cell-count-fraction unit & ploidy calibration:** Explicitly state whether deconvolution outputs represent `mrna_fraction` or cell-size-scaled `cell_count_fraction`, and report tumor-ploidy adjustment ($\psi_T$) whenever benchmarking against DNA purity (`FACETS`/`PureCN`).
- [ ] **Leak-free reference QC & spillover metrics:** Reference donor `n`, `CellBender`/`SoupX`, `scDblFinder`/`SOLO`, allele-aware `Numbat` (ChrY excluded; CHIP/LOY & blood-contamination `HBB`/`PPBP` checks), overall & per-lineage specificity-ranked marker overlap %, $\kappa(S)$, max pairwise $r$, and held-out donor pure-lineage + unmodeled-compartment spillover benchmarks.
- [ ] **Low-fit exclusions & intention-to-treat (ITT) sensitivity:** Report exact **per-arm low-fit sample exclusion counts** (`reconstructed r < 0.75` / `CIBERSORTx p >= 0.05` / `DV200 < 30%` / `TIN < 50`), Fisher's exact arm-balance test (`p > 0.05`), `BayesPrism` `theta.cv` / `Cell2location` `q05` cutoffs, and **ITT sensitivity results** retaining all samples.
- [ ] **Compositional, paired-donor & multiplicity rigor:** Multiplicative zero replacement (`cmultRepl` + pseudocount sensitivity), compositional model (`CLR-limma`/Dirichlet/beta/`scCODA` with justified reference for bulk; `propeller` strictly for single-cell/imaging counts), **paired-donor / multi-lesion formula** (`~ timepoint + (1 | patient_id)`), outcome-blind L-R filtering, total quadruples tested (`M`), Phipson–Smyth permutation count (`B`), and BH-FDR threshold.
- [ ] **Spatial resolution & segmentation QC:** Assay bin/spot pitch (e.g., 55 µm/100 µm Visium vs. 2 µm segmented Visium HD via `Bin2Cell`/`Baysor` vs. Xenium/CosMx), transcript-to-cell assignment rate, `SpotClean` lateral-diffusion correction or **nuclear-only vs. expanded-mask sensitivity concordance** + cross-lineage bleed `%`, density-controlled enrichment statistic (Ripley's K/L, $g(r)$), and autocorrelation-preserving spatial null specification.

### Required Figures (Main & Extended Data)
- [ ] **Leak-Free Deconvolution Benchmark & Spillover Matrix (Extended Data):** Held-out donor pseudobulk scatter ($r$, RMSE), pure-lineage + unmodeled-compartment spillover heatmap (`<= 10–15%`), and **non-circular validation** against held-out orthogonal markers excluded from $S$ or ploidy-adjusted DNA/CODEX/IHC anchors.
- [ ] **Purity-Decoupled TME Composition (Main):** Side-by-side declared-unit fractions and non-malignant relative fractions (or CLR effect sizes) with **individual donor/paired-patient trajectories**, donor `n`/arm, and BH-FDR bars.
- [ ] **Consensus L-R Signaling & Downstream Activity (Main):** `LIANA+` / `CellChat v2` / `Tensor-cell2cell` / `COMMOT` dot or chord plot annotated with **donor-level BH-FDR** and paired with **`MultiNicheNet` (`aupr_corrected >= 0.05`) / `decoupleR` concordant receiver-target activity**.
- [ ] **Spatial Niche Proximity, Density-Controlled Enrichment & Bleed Check (Main / Extended Data):** Spatial tissue map, Ripley's cross-K/L or $g(r)$ vs. autocorrelation-preserving null across `n >= 3` independent donors/sections, nuclear-only vs. expanded-mask concordance panel, and external multiplex validation (mirroring `PMC13289805`).
- [ ] **Negative-Control & Quantitative Stability Diagnostics (Extended Data):** Design-respecting donor-permutation null FDR distribution, decoy/segregated contact null comparison, and **quantitative leave-one-donor-out / leave-one-slide-out effect-size intervals** for all headline L-R axes.

### Data, Code & Verifier Artifacts (Mandatory for Top-Journal Submission)
- [ ] Raw & processed counts/TPMs, spatial coordinates, segmentation masks, H&E scale factors, and de-identified donor/patient/batch/RT-timing clinical metadata deposited in GEO/Zenodo/EGA/dbGaP with permanent accessions.
- [ ] Complete, un-truncated, zero-NaN-padded supplementary tables: (a) sample-by-cell-type deconvolution fractions (`output_unit`, goodness-of-fit, `theta.cv`/`q05`, `tumor_purity`), and (b) **all `M` tested** `(sender, receiver, ligand, receptor)` quadruples with modality annotation, `LIANA+` consensus ranks, `MultiNicheNet` `aupr_corrected`, per-group donor means, platform-calibrated spatial distance & density-controlled `spatial_enrich_padj`, raw `p_value`, and `padj` (BH-FDR).
- [ ] Pinned reproducible environment (`renv.lock` / `conda.yml` / container), fixed random seeds, and complete executable analysis scripts (closing the code-availability gap documented in `PMC12416865` and `PMC12994606`).
- [ ] Saved hardened verifier JSON audit report confirming `verdict == "PASS"` across all critical gates plus positive-, negative-, bleed-, and ITT-sensitivity logs.

---

## Red-Team Hardening Notes

Summary of methodological and anti-bypass safeguards added in v2.0.0 following *Nature Medicine* / *Nature Methods* red-team review:
1. **Engine-Specific Scale Hygiene, Unit Calibration & Non-Circular Benchmarks:** Split `deconv_scale_hygiene` into strict `count_probabilistic` integer-count verification (`BayesPrism`, `InstaPrism`, `Cell2location`, `RCTD`) vs. `tpm_linear` (`colSum = 1e6 ± 1%`, linear skewness for `EPIC`, `quanTIseq`, `CIBERSORTx`); mandated explicit `mrna_fraction` vs. `cell_count_fraction` declaration and ploidy-adjusted DNA purity comparison; banned circular validation on markers inside $S$; replaced highest-expression overlap checks with **specificity-ranked top-50 markers**; enforced donor holdout prior to signature building; and added an **unmodeled-compartment spillover stress test**.
2. **Spatial Autocorrelation, Platform-Stratified Contact, Visium HD & Bleed Controls:** Eliminated i.i.d. spot-level `Cell2location` Spearman correlations (mandating Moran spectral randomization / variogram surrogates / block permutations across `n >= 3` independent donors/sections); stratified juxtacrine cutoffs (`<= 100 µm` 1-ring for Visium vs. `<= 15–25 µm` / Voronoi contact for single-cell imaging) paired with **density-controlled spatial enrichment** (Ripley's cross-K/L, $g(r)$, niche-stratified permutation `padj < 0.05`); routed Visium HD 2 µm bins to nuclei-guided segmentation (`Bin2Cell`/`StarDist`/`Baysor`/`ProSeg`); and added `SpotClean` plus **nuclear-only vs. expanded-mask segmentation-bleed controls**.
3. **Repaired Multi-Group Purity, Compositional Models, Paired RT & Clinical Confounders:** Replaced broken nominal-code Spearman purity check with **Kruskal-Wallis $\eta^2 \ge 0.09$ / max pairwise `|Cliff's delta| > 0.30`**; added multiplicative zero replacement (`cmultRepl` + pseudocount sensitivity), justified `scCODA` reference compartments, and restricted `speckle::propeller` strictly to discrete single-cell/imaging counts; mandated paired within-patient models and within-patient restricted permutations for longitudinal/multi-lesion RT; and added **CHIP/LOY**, **needle-biopsy blood contamination (`HBB`/`PPBP`)**, and **FFPE (`DV200`/`TIN`)** guardrails.
4. **Hard Diagnostic Thresholds, Permutation-Resolution/BH-FDR Fix & 2026 Tooling:** Pinned exact cutoffs for `BayesPrism` `theta.cv` (`> 0.50` states, `> 0.10` lineages), `Cell2location` `q05/mean < 0.50`, arm-balanced exclusions (`Fisher p > 0.05`) + ITT sensitivity, `LIANA+` RRA (`< 0.05`), `MultiNicheNet` (`aupr_corrected >= 0.05`), `decoupleR` concordant `padj < 0.05`, and outcome-blind filtering (banning double-dipping); fixed the permutation-resolution BH-FDR trap via donor-level analytical models or Phipson–Smyth `(b+1)/(B+1)` with $B \ge \max(10{,}000, \lceil 20M/\alpha \rceil)$ and zero NaN-padding; and modernized tooling (`scDblFinder`/`Scrublet`/`SOLO`, `LIANA+`, `Tensor-cell2cell`, `CellPhoneDB v5`, `MultiNicheNet`, allele-aware `Numbat`).
5. **Verifier Anti-Bypass Hardening & Complete Top-Journal Reporting:** Closed v1 `verify.py` drift, silent-PASS omissions, and boolean self-attestation exploits by requiring explicit `analysis_mode`, computing all donor/cell/malignant/distance/enrichment/spillover/BH-FDR checks directly from data artifacts, and expanding Section 6 with unit/ploidy disclosure, per-arm exclusion + ITT sensitivity, spatial segmentation/bleed QC, and leave-one-donor-out / leave-one-slide-out effect-size intervals.
