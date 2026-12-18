---
name: spatial-transcriptomics-niche
description: Enforces top-journal methodological rigor for spatial transcriptomics and multiplex tissue imaging—covering platform-aware deconvolution (Visium/Visium HD) vs. segmentation/spillover QC (Xenium/CosMx/MERSCOPE) and CODEX/mIF preprocessing, replicate-aware SVGs (DESpace, SPARK-X, nnSVG), niche domains (CellCharter, BANKSY), patient-level splitting to block spatial autocorrelation and reference-query leakage, inhomogeneous/autocorrelation-preserving spatial nulls with BY-FDR, and multi-patient replication in radiation oncology.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; Spatial Niche & Neighborhood Analysis archetype n=4 [7.1%]; Multi-Omic Integration archetype n=6 [10.7%])"
verifier: verify.py
---

# Spatial Transcriptomics, Niche Domain Discovery & Neighborhood Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Spot-level spatial transcriptomics (`10x Visium v1/v2`, `Visium CytAssist` FFPE, `Visium HD`), subcellular imaging-based spatial transcriptomics (`10x Xenium`, `NanoString CosMx SMI`, `Vizgen MERSCOPE`), and multiplex spatial proteomics (`CODEX` / PhenoCycler / mIF) for tumor microenvironment (TME) niche discovery, radiation-induced remodeling, spatially variable genes (SVGs), cell-cell interaction mapping, and multi-patient clinical translation.

---

## 1. When to Use / When NOT to Use

### Use This Skill When
- Analyzing **spot-level sequencing ST** (`Visium` 55 µm spots, `CytAssist` FFPE, `Visium HD` cell-segmented or 8/16 µm bins) requiring ambient decontamination (`SpotClean`) and matched sc/snRNA-seq deconvolution (`RCTD`, `cell2location`, `BayesPrism`).
- Analyzing **subcellular imaging ST** (`Xenium`, `CosMx`, `MERSCOPE`) or **multiplex spatial proteomics** (`CODEX`/mIF via `MCMICRO`/`SOPA`/`SCIMAP`) requiring quantitative registration, segmentation/spillover QC, and physical-distance neighborhood inference.
- Discovering **replicate-aware SVGs** (`DESpace`, `SPARK-X`, `nnSVG`), **spatial niche domains** (`CellCharter`, `BANKSY`), **spatially constrained cell-cell communication** (`COMMOT`, `CellChat v2`, `decoupleR`), or **multicellular tissue programs** (`DIALOGUE`).
- Linking spatial niches, continuous tumor-margin/vascular/necrotic gradients, or irradiated TME remodeling to **patient-level clinical cohorts or treatment arms**.

### Do NOT Use This Skill When
- **Dissociated bulk tumor RNA-seq** without spatial coordinates: route to `bulk-rnaseq-deg-batch-rigor`.
- **Dissociated scRNA-seq / snRNA-seq** without spatial tissue registration: complete single-cell QC and pseudobulk workflows first; return here only when integrating with spatial tissue sections.
- **High-dimensional clinical biomarker prediction / AutoML on extracted spatial features:** export leakage-free, patient-level spatial summary features first, then route to `small-n-biomarker-automl-validation`.
- **Time-to-event clinical survival modeling (LR, DM, PFS, OS, competing risks):** route Cox/Fine-Gray and landmarked survival analysis to `survival-competing-risks-radonc`.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Claims Immediately)
1. **Spot/cell-level or same-slide train/test splitting (Spatial Autocorrelation Leakage) & Reference-Query Leakage:** Randomly splitting spots, cells, or adjacent tiles from the same slide/patient across train and test sets causes severe autocorrelation leakage (typical Moran's $I \in [0.40, 0.90]$). **All predictive modeling and CV MUST group strictly by `patient_id` (zero patient and zero slide overlap), AND deconvolution/`scANVI` references inside each CV fold MUST exclude sc/snRNA-seq from test-fold patients.**
2. **Post-selection double-dipping (Circular Niche Marker DE):** Discovering spatial domains (`CellCharter`/`BANKSY`) and testing niche-marker differential expression on the exact same count matrix and slides inflates false positives via selection bias. **Mandate held-out patient/slide validation or count splitting (`countsplit`) before reporting niche-marker p-values.**
3. **Treating 55 µm Visium spots as single cells or using hard `argmax` deconvolution as exact counts:** Each 55 µm spot contains `1–10+` mixed cells. Never call single cell types on raw spots, and never collapse probabilistic deconvolution weights into hard `argmax` counts without propagating deconvolution uncertainty.
4. **Spot/cell-level pseudoreplication in clinical comparisons:** Running `Wilcoxon`, `t-test`, `FindMarkers`, or pooled $\chi^2$ across `50,000` cells/spots from `6` patients treats spatially correlated observations as independent biological replicates. **Clinical inference MUST use the nested biological hierarchy `(1 | patient_id / slide_id / roi_id)` or per-patient pseudobulk.**
5. **Naive CSR / unpruned / under-permuted spatial nulls:** Using homogeneous Ripley's $L(r)-r$ in heterogeneous tumors, naive spot permutations for continuous spatial fields, unpruned Delaunay bridges across tissue tears/lumen, or under-permuted empirical p-values (`M < ceil(20*m/alpha)`) with Gaussian $z$-to-$p$ shortcuts invalidates spatial enrichment inference.
6. **Per-slide $z$-scoring of CODEX/mIF intensities or blanket 2D `counts/area_um2` normalization on targeted ST panels:** Per-slide $z$-scoring destroys biological differences across compositionally unequal slides (immune-desert vs. immune-inflamed); blanket 2D area division inflates small dense lymphocytes `5–10×` over large flat CAFs/macrophages.
7. **Single-patient "conserved" niche claims:** Reporting a spatial domain where `> 80%` of spots/cells derive from a single patient/slide as a conserved TME niche mistakes patient-private aneuploidy or slide batch for generalizable biology.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that **Spatial Niche & Neighborhood Analysis** spans **4/56 papers (7.1%)** and **Multi-Omic Integration** spans **6/56 papers (10.7%)** (with two flagship spatial multi-omic studies shared across both clusters). Across the corpus, reporting of statistical and validation safeguards remains sparse:

| Rigor Indicator | All Corpus (`N = 56`) | Spatial & Multi-Omic Failure Risk |
|---|---:|---|
| Multiple-testing correction reported | **21.4%** (12/56) | Uncorrected SVG, ligand-receptor, and pairwise cell-cell enrichment matrices explode with false positives |
| Code or data availability | **16.1%** (9/56) | Missing spatial coordinates, OME-TIFFs, segmentation polygons, or niche scripts prevent reproduction |
| External validation cohort | **8.9%** (5/56) | Slide- or institution-specific FFPE/imaging artifacts mistaken for conserved TME niches |
| Batch correction addressed | **5.4%** (3/56) | Capture-area, probe-set version, FFPE age, and imaging-run shifts fracture niches by slide rather than biology |
| PH check / competing risks | **5.4%** (3/56) | Unverified survival claims when correlating spatial niches with progression or mortality |
| Cross-validation used | **0.0%** (0/56) | Spatial classifiers/signatures evaluated without patient-grouped CV suffer severe autocorrelation optimism |

Top tools reported across both matched clusters are `Seurat`, `Cell2location`, `Tangram`, `CellCharter`, `Squidpy`, `decoupleR`, `dittoSeq`, and `SCpubR`.

### Corpus Exemplars & Modality-Labeled Methodological Lessons
- **Human Multiplex Spatial Cohort & Control Tissue — `PMC13289805` (`PMID: 41616773`, *Cancer Cell*, 2026; Modality: Human CODEX):** Characterizes spatial cellular neighborhoods and immunosuppressive CAF–macrophage–plasma cell interactions in HNSCC lymph node metastases using a **Stanford discovery cohort (`n = 78`)**, **non-cancer control lymph nodes (`n = 27`)**, and an independent **Mainz validation cohort (`n = 6`)**. Incorporating matched non-cancer control lymph nodes provides a vital biological negative control, though the **Mainz validation cohort (`n = 6`) is severely underpowered** for definitive external validation (directional confirmation only), and the available methods excerpt omits computational neighborhood parameters and multiple-testing details.
- **Human Paired snRNA-seq + Visium Spatial Niche Stack — `PMC12994606` (`PMID: 41576930`, *Cancer Cell*, 2026; Modality: Human snRNA-seq + 10x Visium):** Pairs snRNA-seq (`Seurat`, `scanpy`, `DoubletFinder`, `Numbat` for haplotype-phased CNA inference) with 10x Visium (`Cell2location`, `CellCharter`, `Squidpy`, `COMMOT`, `CellChat`, `decoupleR`) to characterize **MES-patterns vs. AOO-patterns (`IGSF11–VISTA` immune checkpoint axis between AC/OC/OPC-like tumor cells and homeostatic microglia) in diffuse midline glioma**, depositing data on Zenodo—yet releasing no original analysis code and omitting statistical test details in the excerpt.
- **Hierarchical Multicellular Program Modeling — `PMC9547813` (`PMID: 35513526`, *Nature Biotechnology*, 2022; Modality: scRNA-seq / Spatial Transcriptomics Method):** `DIALOGUE` combines penalized matrix decomposition with permutation-based hyperparameter tuning and **multilevel hierarchical modeling** (controlling for sex, tissue compartment, and cell subtypes) to discover cross-cell-type multicellular programs, though the truncated excerpt lacks explicit batch-effect correction and code/data availability statements.
- **Preclinical Spatial/scRNA-seq Benchmark — `PMC13720956` (`PMID: 42907582`, *Nature Immunology*, 2026; Modality: Preclinical Murine Germinal Center Spatial + scRNA-seq):** Explicitly strips variable immunoglobulin (`Ighv`) genes prior to `Seurat` UMAP clustering to prevent clonotype-driven distortion of transcriptional states, and normalizes spatial clonal crossover against physical distance via an overlap enrichment index and germline Levenshtein-distance filtering.
- **Non-Spatial Multi-Omic Cross-Cluster Benchmarks (Transferable Rigor Lessons):**
  - `PMC10264249` (`PMID: 36424487`, *Nature Biotechnology*, **2023** [online Nov 2022]; Modality: Non-spatial Strand-seq *scNOVA*): masks somatic copy-number-altered (SCNA) genes before differential testing, separates visualization batch removal (`ComBat-seq`) from **mixed-model random effects** for inference, and enforces `10%` FDR control.
  - `PMC13793582` (`PMID: 42498680`, *Blood*, 2026; Modality: Non-spatial Longitudinal Myeloma MRD): prevents immortal time bias via landmarked PFS/OS and validates prognostic clusters in an independent real-world cohort—directly applicable when linking post-RT spatial biopsies to survival.

---

## 3. Modern 2026 Consensus Protocol

Select the platform branch in **Steps 1–2**, then execute the unified spatial modeling, null calibration, and multi-patient replication workflow strictly in order.

### Platform-Aware 2026 Consensus Matrix

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| **Visium (55 µm) Decontamination & Deconvolution** | Raw spots as single cells; `Tangram` (2021, weak dense-tumor benchmark fidelity) as primary deconvolver; hard `argmax` counts | **`SpotClean`** ambient removal (audit off-tissue bleed `< 5%`) $\to$ **`RCTD`** (`doublet_mode="full"`), **`cell2location`** (H&E-derived `N_cells_per_location`, `detection_alpha=20` for FFPE), or **`BayesPrism`**; propagate continuous weights/posterior draws |
| **Visium HD (2 µm bins)** | Modeling noisy raw 2 µm bins directly as single cells | **`Space Ranger v4` cell segmentation** (or **`bin2cell`** / `Cellpose-SAM` on H&E) OR deterministic **`8 µm` / `16 µm`** bins with explicit nuclei-count QC |
| **Subcellular ST Segmentation (`Xenium`/`CosMx`/`MERSCOPE`)** | Default fixed-radius (`15 µm`) nuclear expansion; hard `500 µm²` area cap deleting senescent/polyploid RT cells | **`Cellpose-SAM` (Cellpose 4)** or **`InstanSeg`** nuclear+membrane initialization $\to$ **`ProSeg v2`** or **`Baysor`** via **`SOPA`** + spillover audit (`ResolVI` / `OVRLPY`) |
| **CODEX / mIF Proteomics Preprocessing** | Raw fluorescence thresholding; **per-slide $z$-scoring across compositionally unequal slides** | **`MCMICRO` / `SOPA` / `SCIMAP`** + `Cellpose-SAM`/`InstanSeg`/`Mesmer` $\to$ **blank-cycle autofluorescence subtraction** $\to$ **channel spillover compensation** $\to$ **`arcsinh` transform** + control-core harmonization (`CytoNorm`/`RESTORE`) + background/isotype gating |
| **Targeted-Panel Normalization (`< 1,000` genes)** | Blanket 2D `counts / area_um2` (inflates small lymphocytes `5–10×`); uncalibrated `SCTransform` | Panel-aware **`shiftlog` / total-count size-factor scaling** (`scran`/`BANKSY`), or raw counts inside **NB/Poisson GLMs with `log(total_counts)` offset** (3D volume normalization only with verified full $z$-stack segmentation) |
| **Spatially Variable Genes (SVGs)** | Pooling unadjusted slides; Cauchy/Stouffer meta-analysis of unsigned p-values; `SpatialDE2` on `> 10k` cells ($O(N^3)$ bottleneck) | Multi-sample replicate-aware **`DESpace`** OR per-slide **`SPARK-X`** / **`nnSVG`** ($O(N)$ scaling; `SpatialDE2` restricted to `<= 10,000` spots/slide) + concordant directional/niche-enrichment replication across `>= 50%` of slides and `>= 3` patients |
| **Spatial Niche Domains & Circularity Control** | Expression-only clustering; testing niche-marker DE on identical counts/slides (double-dipping) | Multi-slide **`CellCharter`** (`scVI`/`scANVI` + `n_layers=3` + GMM stability `FMI >= 0.80`) or **`BANKSY`** (`lambda=0.8` domains, `lambda=0.2` cell typing + `Harmony`) + **held-out patient/slide validation or `countsplit`** for marker DE |
| **Spatial Point-Process & Field Enrichment Nulls** | Homogeneous Ripley's $L(r)-r$; naive spot permutations on continuous fields; `n_perms=1000` with Gaussian $z$-to-$p$ | **Inhomogeneous cross-$K$/$L$** (`spatstat::Lcross.inhom` conditioned on empirical all-cell intensity) or compartment-stratified random labeling; **Moran Spectral Randomization (MSR) / variogram-matched surrogates** for continuous fields; **Phipson–Smyth empirical $p$** with $M \ge \max(1000, \lceil 20m/\alpha \rceil)$ (or GPD tail) + **BY-FDR** ($m=K(K+1)/2$ undirected; $m=K^2$ directed) |
| **Spatial CCC & Multicellular Programs** | Distance-agnostic `CellPhoneDB` / `CellChat v1` | Distance-constrained **`COMMOT`** (`200 µm` juxtacrine/short-range, `500 µm` morphogen), **`CellChat v2`** (spatial), **`decoupleR`**, and **`DIALOGUE`** hierarchical modeling (`PMC9547813`) |
| **Cross-Patient Validation & Clinical Inference** | Random spot/cell CV; flat `(1 | patient_id)` on multi-ROI cohorts; equating `propeller` to `scCODA` | **`StratifiedGroupKFold(groups=patient_id)`** (test patients excluded from sc/snRNA reference); nested **`(1 | patient_id / slide_id / roi_id)`**; per-patient pseudobulk; **`scCODA`/`tascCODA`** (verified invariant reference) **cross-checked against absolute `cells/mm²`** |

### Deterministic A Priori Platform & Assay-Version QC Cutoffs

Select the exact row matching the assay version **before** inspecting outcomes (never tune cutoffs post hoc):

| Platform / Assay Version | Registration QC | Per-Spot / Per-Cell Minimums | Background / MT / Vignetting Gate | Morphology / Doublet Gate | Spatial Graph Radius |
|---|---|---|---|---|---|
| **Visium v1/v2 (Fresh-Frozen PolyA)** | Fiducial `RMSE <= 10 µm` | `>= 500` UMIs, `>= 250` genes | `MT% <= 20%`; off-tissue UMI bleed `< 5%` of median in-tissue | `in_tissue == 1`; run `SpotClean` | `150 µm` (1-ring) / `250 µm` (2-ring); prune `> 2.5×` pitch |
| **Visium CytAssist v2 (FFPE Probe)** | Fiducial `RMSE <= 10 µm` | `>= 500` UMIs, `>= 250` genes (`>= 300`/`>= 200` only in pathologist-flagged RT fibrosis/necrosis) | `MT% = N/A` (no MT probes); off-tissue bleed `< 5%`; `DV200 >= 30%` | `in_tissue == 1`; match exact probe-set manifest (never mix v1/v2 unadjusted) | `150 µm` / `250 µm`; prune `> 2.5×` pitch |
| **Visium HD (`Space Ranger v4` / `8 µm` / `16 µm`)** | `RMSE <= 10 µm`; nuclear `Dice >= 0.85` | Cell-seg / `8 µm`: `>= 80` UMIs, `>= 50` genes; `16 µm`: `>= 200` UMIs, `>= 100` genes | `MT% = N/A` (FFPE probe) or `<= 20%` (FF); off-tissue bleed `< 5%` | `n_nuclei == 1` (cell-seg) or H&E nuclear count recorded | `30 µm` direct contact; `150 µm` paracrine |
| **Xenium (300–500 gene panel)** | Multi-cycle/H&E `RMSE <= 2 µm`; `Dice >= 0.85` | `>= 30` transcripts, `>= 10` genes | Neg-control probe `< 0.5`/cell, `< 5%` per cell, `<= 2%` per FOV; FOV edge drop `<= 15%`; seam dedup `<= 2 µm` | `area >= 10 µm²`; `n_nuclei == 1` (or verified PGCC); flag doublet only if `area > 3×` cell-type median + spillover `> 5%` | `30 µm` direct contact; `150 µm` paracrine |
| **Xenium Prime 5K / CosMx 1K / CosMx 6K / MERSCOPE** | `RMSE <= 2 µm`; `Dice >= 0.85` | Xenium 5K: `>= 80` tx, `>= 30` genes; CosMx 1K: `>= 50` tx, `>= 15` genes; CosMx 6K: `>= 100` tx, `>= 30` genes | Neg-probe `< 5%`/cell, `<= 2%`/FOV; FOV edge-vs-center drop `<= 15%`; seam dedup `<= 2 µm` | Same nuclear-count + cell-type-stratified `3×` median area + `<= 5%` cross-lineage spillover gate | `30 µm` direct contact; `150 µm` paracrine |
| **CODEX / PhenoCycler / mIF** | Cycle-to-cycle `RMSE <= 2 µm`; `Dice >= 0.85` | Validated positive DAPI + marker SNR `>= 3.0` post-AF subtraction | Blank-cycle AF subtraction + spillover compensation; FOV edge drop `<= 15%`; **no per-slide $z$-scoring** | `area >= 10 µm²`; `n_nuclei == 1` (or verified PGCC); `area <= 3×` cell-type median | `30 µm` direct contact; `100 µm` cellular neighborhood |

### Step-by-Step Execution Order

1. **Quantitative Registration, Tissue Masking & FOV Optical QC:**
   - Lock `microns_per_pixel` and verify quantitative H&E/DAPI registration (`RMSE <= 10 µm` Visium/HD; `RMSE <= 2 µm` and nuclear-mask `Dice >= 0.85` Xenium/CosMx/MERSCOPE/CODEX).
   - Restrict all spatial graphs and area denominators to `in_tissue == 1` inside a concave-hull/alpha-shape tissue mask (excluding folds, bubbles, out-of-focus regions).
   - For tiled imaging platforms (`Xenium`/`CosMx`/`MERSCOPE`/`CODEX`), verify **FOV optical-vignetting QC** (outer `10%` FOV perimeter vs. central `50%` transcript/signal density drop `<= 15%`) and **FOV border-seam deduplication** (zero duplicate detections within `<= 2 µm` across tile seams).

2. **Platform-Specific Preprocessing, Contamination Audits & Deconvolution / Segmentation:**
   - **Visium / Visium HD Branch:**
     - Measure off-tissue UMI bleed (`median_off_tissue_umi / median_in_tissue_umi < 0.05`); run **`SpotClean`** prior to deconvolution.
     - Run **`RCTD`** (`doublet_mode="full"`), **`cell2location`** (`N_cells_per_location` from H&E nuclei, `detection_alpha=20` for FFPE), or **`BayesPrism`** using a histology-matched sc/snRNA-seq reference (**excluding test-fold patients in any CV pipeline**).
     - **Histology-matched deconvolution audit (never hardcode `EPCAM`):** Validate deconvolved proportions against histology-appropriate lineage markers (e.g., carcinoma: `EPCAM`/`KRT8`/`KRT19`; glioma: `SOX2`/`OLIG2`/`GFAP`; sarcoma: `COL1A1`/`VIM`/`MDM2`; melanoma: `MLANA`/`PMEL`/`SOX10`; lymphoma: `MS4A1`/`CD79A`/`CD3E`; plus universal TME markers `PTPRC`, `PECAM1`, `PDGFRB`), requiring median Spearman $\rho \ge 0.50$ across expressed lineages and `RCTD` reject rate `<= 20%`.
     - **Missing-reference residual audit:** Regress spot expression on deconvolved cell-type signatures and inspect spatially coherent residuals—flag if unmodeled lineages (especially **snRNA-seq neutrophil dropout**: `S100A8`/`S100A9`/`CSF3R`/`FCGR3B`, or **hemorrhagic erythrocytes**: `HBB`/`HBA1`/`HBA2` `> 5%` UMIs) explain `> 10%` of residual spatial variance.
   - **Subcellular ST Branch (`Xenium` / `CosMx` / `MERSCOPE`):**
     - Segment with `Cellpose-SAM` / `InstanSeg` + `ProSeg v2` / `Baysor` (`SOPA`), requiring transcript assignment `>= 70%`, negative-probe rate `< 5%`/cell (`<= 2%`/FOV), and cross-lineage spillover `<= 5%` (checking histology-matched tumor vs. `CD3D`/`CD3E` T-cell and `CD68`/`C1QA` myeloid mutual exclusivity; distinguish **myeloid phagocytosis** of tumor mRNA from segmentation bleed by checking nuclear-interior vs. peripheral membrane transcript localization and absence of tumor CNAs).
     - Normalize with panel-aware `shiftlog`/total-count size factors or NB/Poisson `log(total_counts)` offsets—**never blanket 2D `counts/area_um2`**.
   - **CODEX / mIF Branch:**
     - Process via `MCMICRO`/`SOPA`/`SCIMAP`: blank-cycle autofluorescence subtraction $\to$ optical spillover compensation $\to$ `arcsinh` transformation $\to$ control-core/bridge batch harmonization (`CytoNorm`/`RESTORE`) $\to$ background/isotype gating. **Never apply per-slide $z$-scoring.**

3. **Artifact-Gene Masking, Batch Harmonization & Circularity-Free Niche Discovery:**
   - Mask variable IG/TCR genes (`IGHV`/`IGKV`/`IGLV`/`TRAV`/`TRBV`, following `PMC13720956`) prior to transcriptional embedding; score cell-cycle (`MKI67`/`TOP2A`) and FFPE/ischemia stress (`FOS`/`JUN`/`HSPA1A`) signatures to audit artifact-driven clusters.
   - **Somatic CNA guardrail:** Do **not** call Visium CNAs using immune/stromal spots as the sole reference for epithelial tumors without masking lineage-specific loci (`HLA`/Chr6p, `IG`, `TCR`) AND confirming allelic imbalance / phased germline BAF SNPs (`Numbat` as in `PMC12994606`, or phased spatial BAF).
   - **Batch harmonization with dual conservation check:** Harmonize multi-slide cohorts (`scVI`/`scANVI` with `batch_key="slide_id"` + `probe_set_version` + `preservation_type`, or `Harmony`) and require **both** slide-count-normalized batch mixing **`iLISI_norm = (iLISI - 1) / (B - 1) >= 0.30`** ($B \ge 2$ slides) **AND** biological conservation **`cLISI <= 1.20`** (or non-malignant cell-type `ASW >= 0.50` / `NMI >= 0.70`).
   - **Niche discovery (`CellCharter` / `BANKSY`):** Sweep `k = 2..15` (`>= 10` runs/seed; Fowlkes-Mallows stability `>= 0.80`, seed `ARI >= 0.75`). Require multi-patient support: `>= 3` independent patients (or `>= 50%` if `N < 6`) and **`max_single_patient_share <= 0.80`**.
   - **Prevent double-dipping:** Obtain niche-marker DE strictly on **held-out patients/slides** OR via **count splitting (`countsplit`)** before reporting marker p-values.

4. **Replicate-Aware SVG Discovery (No Unsigned Cauchy/Stouffer Shortcuts):**
   - **Primary multi-sample standard:** Run **`DESpace`** across all slides/patients to test spatial domain-driven SVGs while explicitly modeling cross-patient replicate dispersion (BH-FDR `< 0.05`).
   - **Complementary per-slide SVG screening:** Run **`SPARK-X`** or **`nnSVG`** ($O(N)$ scaling; reserve `SpatialDE2` strictly for `<= 10,000` spots/slide due to $O(N^3)$ scaling) separately per slide (`padj < 0.05`), then require **concordant spatial niche enrichment** (signed directional niche-vs-rest effect concordance) across **`>= 50%` of slides AND `>= 3` independent patients**. Never combine unsigned per-slide SVG p-values via Cauchy (global null passes on one outlier slide) or Stouffer (requires signed statistics).

5. **Inhomogeneous Point-Process, Autocorrelation-Preserving & BY-FDR Spatial Enrichment:**
   - Build per-slide physical-distance graphs (`coord_type="generic"`, pruned Delaunay or fixed radius per deterministic table; zero cross-slide edges, zero off-tissue spots).
   - **Discrete cell-type spatial clustering / co-localization:**
     - Use **inhomogeneous cross-$K$/$L$** (`spatstat::Lcross.inhom`, conditioned on empirical all-cell intensity $\hat{\lambda}(x,y)$) OR **compartment-stratified random-labeling permutations** (permuting cell labels strictly within valid tissue mask AND macro-compartments: tumor core / invasive margin / stroma).
     - Compute **Phipson–Smyth empirical p-values** $p = (r + 1)/(M + 1)$ with **$M \ge \max\!\left(1000,\; \lceil 20 \cdot m / \alpha \rceil\right)$** permutations (typically $M \ge 10{,}000$; or $M \ge 10{,}000$ + Knijnenburg GPD tail fit when $r < 10$ exceedances; **ban Gaussian $z$-to-$p$ conversions on sparse cell types**).
     - Apply **Benjamini–Yekutieli (BY) FDR** (`method="fdr_by"`, `q < 0.05`) across **$m = K(K+1)/2$** tests for symmetric undirected graphs or **$m = K^2$** tests for directed graphs ($k$-NN, directed `COMMOT` flux).
   - **Continuous spatial fields (deconvolved Visium proportions, `decoupleR` pathways, `COMMOT` flux):**
     - **Mandate autocorrelation-preserving spatial nulls:** **Moran Spectral Randomization (MSR)** or **variogram-matched surrogates**—never naive independent spot permutations.

6. **Nested Patient-Level Inference, Compositional vs. Absolute Density Cross-Check & Leakage-Free Modeling:**
   - **Within-niche DE across clinical arms:** Aggregate to **per-patient, per-niche pseudobulk** (`>= 20` Visium spots or `>= 50` cells per patient-niche; `>= 3` patients/group; propagate Visium deconvolution weights or use uncertainty-weighted pseudobulk) $\to$ `DESeq2`/`edgeR`/`limma` + BH-FDR.
   - **Niche abundance across clinical arms (Dual Compositional + Absolute Gate):**
     - Test relative niche composition via **`scCODA` / `tascCODA`** (explicitly verifying an **invariant reference niche** with lowest cross-arm dispersion—do not treat `propeller` logit proportions as equivalent to simplex-constrained `scCODA`), **AND** cross-check every claim against **absolute tissue-area-normalized density (`cells/mm²` of valid tissue mask)** using a nested mixed model `~ condition + covariates + (1 | patient_id / slide_id / roi_id)` so post-RT fibrotic expansion cannot create illusory immune depletion.
   - **Neighborhood interaction shifts across clinical arms:** Fit nested linear mixed models `(1 | patient_id / slide_id / roi_id)` on per-ROI/slide enrichment effect sizes + BH-FDR.
   - **Predictive modeling / spatial CV:** Split strictly via `StratifiedGroupKFold(groups=patient_id)`. Fit all scalers, references (`RCTD`/`cell2location`/`scANVI`), SVGs, niche models, and classifiers **strictly inside training patient folds**. For single-slide spatial interpolation benchmarks, enforce spatial block CV with buffer **`>= max(250 µm, 2× empirical variogram range)`** and label results explicitly as *within-slide interpolation*, never cross-patient generalization.

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

### Mandatory Pre-Flight & Control Checklist
- [ ] **Quantitative registration, FOV & ambient audit:** Registration `RMSE <= 10 µm` (Visium/HD) or `<= 2 µm` + `Dice >= 0.85` (subcellular/CODEX); FOV edge-vs-center drop `<= 15%` and seam deduplication `<= 2 µm`; Visium off-tissue UMI bleed `< 5%` + `SpotClean` applied.
- [ ] **Histology-matched deconvolution / segmentation & contamination audit:** Median canonical histology-lineage marker $\rho \ge 0.50$, missing-reference residual variance `<= 10%` (checking neutrophil dropout & `HBB`/`HBA` hemorrhage `<= 5%`), `RCTD` reject rate `<= 20%`; or subcellular neg-probe `< 5%`, assignment `>= 70%`, cross-lineage spillover `<= 5%`.
- [ ] **Batch integration dual check:** Slide-normalized `iLISI_norm >= 0.30` paired with `cLISI <= 1.20` (or non-malignant `ASW >= 0.50` / `NMI >= 0.70`).
- [ ] **Positive control (Known tissue architecture):** Verify canonical spatial landmarks recover expected enrichment (`BY-FDR < 0.05`)—e.g., endothelial (`PECAM1+`) adjacent to pericytes (`ACTA2+`/`RGS5+`), B-cell/Tfh co-localization in TLS, or `CA9+`/`VEGFA+` hypoxic rims bordering necrosis.
- [ ] **Negative control 1 — Calibrated spatial permutation null:** Under compartment-stratified random labeling (discrete) or MSR/variogram surrogates (continuous), verify **genomic inflation factor $\lambda_{\text{GC}} = \text{median}(z^2)/0.454936 \in [0.90, 1.10]$** and **empirical Type-I error rate $\in [0.03, 0.07]$ at $\alpha = 0.05$** (note: a calibrated $\mathcal{N}(0,1)$ null has theoretical $\text{median}(|z|) = 0.6745$, NOT `< 0.5`).
- [ ] **Negative control 2 — Biological negative-control tissue / unirradiated reference:** Confirm tumor/RT-specific niches and interactions are absent or significantly depleted (`FDR < 0.05`) in non-malignant/unirradiated control tissue (e.g., non-cancer control lymph nodes in `PMC13289805`).
- [ ] **Negative control 3 — LOPO & seed stability:** Niche clustering seed `ARI >= 0.75`; leave-one-patient-out (LOPO) sign concordance `>= 80%` on primary clinical niche/interaction associations.
- [ ] **Negative control 4 — Leakage & circularity check:** Zero shared `patient_id` or `slide_id` across CV folds; zero test-fold patients in deconvolution/`scANVI` references; niche-marker DE computed via held-out patients or `countsplit`.

### Executable Enforcement (`verify.py` Reconciliation + Mandatory Fail-Closed Hardening Audit)

**Critical Contract Note (Shipped v1 `verify.py` vs. Hardened Audit):** The shipped v1 `verify.py` exports **`verify_spatial_analysis`** (NOT `verify_spatial_niche_analysis`) and contains known v1 loopholes that an agent **MUST NOT** exploit:
1. v1 Gate 1 silently passes whenever `fold_col` is absent from `spots_df`.
2. v1 Gates 2 and 4 accept self-reported booleans defaulting to `True` (`spot_deconvolution_applied=True`, `spatial_perm_fdr_applied=True`).
3. v1 Gate 2 omits `visium_hd`, `xenium`, `cosmx`, `merscope`, and `codex`.
4. v1 Gate 3 downgrades `multi_patient_replication` to `WARN`.
5. Five `CRITICAL` gates (pseudoreplication/nested hierarchy, tissue-mask/graph pruning, compartment-stratified Phipson–Smyth/BY-FDR calibration, single-patient `> 80%` niche dominance + LOPO stability, and replicate-aware SVG concordance) are unimplemented in v1.

Until `verify.py` v2 lands in code, every executing agent **MUST** run `verify_spatial_analysis` **wrapped inside the fail-closed `run_hardened_spatial_audit` contract below**, which computes all 9 gates programmatically from real data/result objects with **zero default-`True` boolean bypasses** and halts immediately on any `CRITICAL` failure.

| Gate Name | Severity | Hardened Fail-Closed Rule (v1 `verify_spatial_analysis` + Programmatic Audit) | Failure Remediation |
|---|---|---|---|
| `platform_workflow_match` | **CRITICAL** | Platform in `{"visium", "visium_hd", "xenium", "cosmx", "merscope", "codex"}`; Visium requires non-null `deconv_df` (simplex rows summing to `1±0.05`, non-binary/non-argmax) + `off_tissue_bleed < 0.05` + marker $\rho \ge 0.50$; subcellular ST requires `neg_probe_rate < 0.05`, `tx_assign_rate >= 0.70`, `spillover_rate <= 0.05`, `fov_edge_drop <= 0.15`; CODEX requires `af_subtracted`, `spillover_compensated`, and `per_slide_zscored == False` | Run `SpotClean` + `RCTD`/`cell2location`/`BayesPrism`, re-segment with `ProSeg v2`/`Baysor`, or fix CODEX harmonization |
| `patient_level_split_integrity` | **CRITICAL** | If `predictive_cv=True`: fail closed if `fold_col` is missing; assert zero shared `patient_id` and `slide_id` across folds AND zero `test_patients` in `reference_patient_ids`; if `within_slide_spatial_cv=True`, assert `min_train_test_dist_um >= max(250.0, 2.0 * variogram_range_um)` | Use `StratifiedGroupKFold(groups=patient_id)` and drop test patients from deconvolution/`scANVI` references |
| `no_cell_level_clinical_pseudoreplication` | **CRITICAL** | Every row in `clinical_tests_df` must have `inference_unit == "patient"`, `n_patients_per_group >= 3`, `df_effective <= n_patients`, and nested random effects `(1 | patient_id / slide_id / roi_id)` when `n_slides > n_patients` or `n_rois > n_slides`; compositional claims must also report absolute `cells/mm²` check | Aggregate to per-patient pseudobulk or fit nested mixed models + cross-check `scCODA` against `cells/mm²` |
| `tissue_mask_and_graph_pruning` | **CRITICAL** | Fail closed if `in_tissue` or `x_um`/`y_um` missing; assert `off_tissue_in_graph == 0`, `cross_slide_edges == 0`, `max_edge_um <= 100.0` (subcellular/CODEX direct) or `<= 2.5 * median_pitch_um` (Visium), and `area_mm2 > 0` per slide/ROI | Filter to `in_tissue == 1`, construct per-slide graphs in `µm`, prune long Delaunay bridges, normalize by tissue mask area |
| `null_calibration_and_by_fdr` | **CRITICAL** | Fail closed if `perm_results_df` missing; verify Phipson–Smyth empirical `p_emp = (r+1)/(M+1)`, `M >= max(1000, ceil(20*m/0.05))` (or `M >= 10000` + `gpd_tail_fit`), recompute BY-FDR (`fdr_by`) across `m = K*(K+1)/2` (undirected) or `K^2` (directed) with `max(|q - by_expected|) < 1e-4`, verify `compartment_stratified == True`, and verify null calibration `0.90 <= lambda_gc <= 1.10` and `0.03 <= null_type1_05 <= 0.07` | Increase permutations (`M >= 10,000` + GPD tail), switch to BY-FDR, use compartment-stratified / inhomogeneous / MSR nulls |
| `multi_patient_niche_replication` | **CRITICAL** | Across `spots_df[niche_col]`: total cohort `n_patients >= 3`; every conserved niche has `n_patients_present >= 3` (or `>= 50%` if `N < 6`), `max_single_patient_share <= 0.80`, `seed_ari >= 0.75`, `lopo_sign_concordance >= 0.80`, and `de_circularity_prevented` (`countsplit` or `held_out_patients`) | Re-harmonize (`iLISI_norm >= 0.30` & `cLISI <= 1.20`), tune `k`, apply `countsplit`, or label patient-private clusters explicitly |
| `replicate_aware_svg_concordance` | **CRITICAL** | Fail closed if `svg_results_df` missing; require `method in {"DESpace", "SPARK-X", "nnSVG", "SpatialDE2"}` (reject `SpatialDE2` if `max_spots_per_slide > 10000`), reject `unsigned_cauchy`/`unsigned_stouffer`, and require `bh_fdr < 0.05` with directional/niche concordance in `>= 50%` slides & `>= 3` patients | Run `DESpace` or per-slide `SPARK-X`/`nnSVG` with concordant directional niche replication |
| `batch_and_contamination_audit` | **WARNING** | For `B >= 2` slides: verify `iLISI_norm >= 0.30` AND `cLISI <= 1.20` (or `asw >= 0.50`); check IG/TCR masking, CNA BAF confirmation, `HBB/HBA <= 5%`, and missing-reference residual variance `<= 10%` | Re-tune integration strength, mask IG/TCR & HLA/IG CNA loci, audit neutrophil dropout / hemorrhage |
| `external_or_control_validation` | **WARNING** | Record whether an adequately powered independent validation cohort (`n >= 15`/arm) or matched non-malignant/unirradiated control tissue was evaluated | Explicitly disclose discovery-only or underpowered external confirmation status |

**Required Executable Agent Audit Block (Run Before Emitting Any Spatial Claim or Figure):**
```python
import math
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests
from verify import verify_spatial_analysis  # Exact shipped v1 symbol

VALID_PLATFORMS = {"visium", "visium_hd", "xenium", "cosmx", "merscope", "codex"}

def run_hardened_spatial_audit(
    spots_df: pd.DataFrame,
    slide_col: str,
    patient_col: str,
    platform: str,
    niche_col: str,
    graph_edges_df: pd.DataFrame,       # cols: slide_u, slide_v, in_tissue_u, in_tissue_v, dist_um
    perm_results_df: pd.DataFrame,      # cols: pair_id, r_exceed, n_perms, p_emp, q_by
    svg_results_df: pd.DataFrame,       # cols: gene, method, fdr, frac_slides_concordant, n_patients_concordant
    clinical_tests_df: pd.DataFrame,    # cols: test_name, inference_unit, n_patients_min_grp, df_eff, nested_re, abs_density_checked
    audit_metrics: dict,                # Computed programmatically from QC/registration/integration/LOPO objects
    deconv_df: pd.DataFrame | None = None,
    fold_col: str | None = None,
    predictive_cv: bool = False,
    directed_graph: bool = False,
) -> dict:
    failures: list[str] = []
    warnings: list[str] = []
    plat = platform.lower().strip()

    # 1. Fail-closed platform & preprocessing audit (no default-True bypasses)
    if plat not in VALID_PLATFORMS:
        failures.append(f"CRITICAL platform_workflow_match: unsupported platform '{platform}'.")
    deconv_verified = False
    if plat == "visium":
        if deconv_df is None or deconv_df.empty:
            failures.append("CRITICAL platform_workflow_match: Visium requires non-empty deconv_df.")
        else:
            row_sums = deconv_df.sum(axis=1)
            is_hard_argmax = float(np.mean(np.isclose(deconv_df.values, 0.0) | np.isclose(deconv_df.values, 1.0))) > 0.99
            if not np.all((row_sums >= 0.95) & (row_sums <= 1.05)):
                failures.append("CRITICAL platform_workflow_match: deconv_df rows must sum to 1.0 (+/-0.05).")
            if is_hard_argmax:
                failures.append("CRITICAL platform_workflow_match: hard argmax Visium deconvolution detected; propagate continuous weights.")
            deconv_verified = not is_hard_argmax
        if audit_metrics.get("off_tissue_bleed_ratio", 1.0) >= 0.05 and not audit_metrics.get("spotclean_applied", False):
            failures.append("CRITICAL platform_workflow_match: off-tissue UMI bleed >= 5% without SpotClean.")
        if audit_metrics.get("lineage_marker_rho", 0.0) < 0.50:
            failures.append("CRITICAL platform_workflow_match: histology-matched lineage marker rho < 0.50.")
    elif plat in {"xenium", "cosmx", "merscope"}:
        if audit_metrics.get("neg_probe_rate", 1.0) >= 0.05:
            failures.append("CRITICAL platform_workflow_match: negative-probe rate >= 5%.")
        if audit_metrics.get("tx_assign_rate", 0.0) < 0.70:
            failures.append("CRITICAL platform_workflow_match: transcript assignment rate < 70%.")
        if audit_metrics.get("cross_lineage_spillover", 1.0) > 0.05:
            failures.append("CRITICAL platform_workflow_match: cross-lineage spillover > 5%.")
        if audit_metrics.get("fov_edge_drop", 1.0) > 0.15:
            failures.append("CRITICAL platform_workflow_match: FOV edge-vs-center density drop > 15%.")
        if audit_metrics.get("area_2d_normalized", False):
            failures.append("CRITICAL platform_workflow_match: blanket 2D counts/area_um2 normalization banned.")
    elif plat == "codex":
        if audit_metrics.get("per_slide_zscored", True):
            failures.append("CRITICAL platform_workflow_match: per-slide z-scoring banned across unequal slides.")
        if not (audit_metrics.get("af_subtracted", False) and audit_metrics.get("spillover_compensated", False)):
            failures.append("CRITICAL platform_workflow_match: CODEX requires AF subtraction & spillover compensation.")

    # 2. Fail-closed CV & reference-query leakage check
    if predictive_cv:
        if not fold_col or fold_col not in spots_df.columns:
            failures.append("CRITICAL patient_level_split_integrity: predictive_cv=True requires valid fold_col.")
        else:
            if (spots_df.groupby(patient_col)[fold_col].nunique() > 1).any():
                failures.append("CRITICAL patient_level_split_integrity: patient_id split across CV folds.")
            if (spots_df.groupby(slide_col)[fold_col].nunique() > 1).any():
                failures.append("CRITICAL patient_level_split_integrity: slide_id split across CV folds.")
        if audit_metrics.get("test_patient_in_sc_reference", True):
            failures.append("CRITICAL patient_level_split_integrity: test-fold patient leaked into sc/snRNA reference.")

    # 3. Call shipped v1 verify_spatial_analysis with programmatically verified flags
    perm_ok = (perm_results_df is not None) and (not perm_results_df.empty) and ("q_by" in perm_results_df.columns)
    base = verify_spatial_analysis(
        spots_df=spots_df,
        slide_col=slide_col,
        patient_col=patient_col,
        platform=platform,
        spot_deconvolution_applied=deconv_verified if plat == "visium" else True,
        fold_col=fold_col if (fold_col and fold_col in spots_df.columns) else "__none__",
        spatial_perm_fdr_applied=perm_ok,
    )
    failures.extend(g["message"] for g in base["gates"] if g["severity"] == "CRITICAL" and not g["passed"])

    # 4. Tissue mask & pruned physical-distance graph check
    if graph_edges_df is None or graph_edges_df.empty:
        failures.append("CRITICAL tissue_mask_and_graph_pruning: missing graph_edges_df.")
    else:
        if (graph_edges_df["slide_u"] != graph_edges_df["slide_v"]).any():
            failures.append("CRITICAL tissue_mask_and_graph_pruning: cross-slide spatial edges detected.")
        if not (graph_edges_df["in_tissue_u"].all() and graph_edges_df["in_tissue_v"].all()):
            failures.append("CRITICAL tissue_mask_and_graph_pruning: off-tissue spots included in spatial graph.")
        max_allow = 2.5 * audit_metrics.get("median_pitch_um", 100.0) if plat == "visium" else 100.0
        if float(graph_edges_df["dist_um"].max()) > max_allow:
            failures.append(f"CRITICAL tissue_mask_and_graph_pruning: edge {graph_edges_df['dist_um'].max():.1f}um > {max_allow:.1f}um.")

    # 5. Empirical Phipson-Smyth permutations, BY-FDR & calibrated null check
    if not perm_ok:
        failures.append("CRITICAL null_calibration_and_by_fdr: missing perm_results_df or q_by.")
    else:
        m = len(perm_results_df)
        req_M = max(1000, math.ceil(20 * m / 0.05))
        min_M = int(perm_results_df["n_perms"].min())
        if min_M < req_M and not (min_M >= 10000 and audit_metrics.get("gpd_tail_fit", False)):
            failures.append(f"CRITICAL null_calibration_and_by_fdr: n_perms={min_M} < required {req_M} (or 10000+GPD).")
        p_expected = (perm_results_df["r_exceed"].values + 1.0) / (perm_results_df["n_perms"].values + 1.0)
        if np.max(np.abs(perm_results_df["p_emp"].values - p_expected)) > 1e-5 and not audit_metrics.get("gpd_tail_fit", False):
            failures.append("CRITICAL null_calibration_and_by_fdr: p_emp does not match Phipson-Smyth (r+1)/(M+1).")
        _, q_expected, _, _ = multipletests(perm_results_df["p_emp"].values, method="fdr_by")
        if float(np.max(np.abs(perm_results_df["q_by"].values - q_expected))) > 1e-4:
            failures.append("CRITICAL null_calibration_and_by_fdr: q_by does not match exact Benjamini-Yekutieli FDR.")
        if not audit_metrics.get("compartment_stratified_perm", False):
            failures.append("CRITICAL null_calibration_and_by_fdr: compartment-stratified permutation check missing.")
        lam = audit_metrics.get("null_lambda_gc", -1.0)
        t1 = audit_metrics.get("null_type1_at_05", -1.0)
        if not (0.90 <= lam <= 1.10 and 0.03 <= t1 <= 0.07):
            failures.append(f"CRITICAL null_calibration_and_by_fdr: miscalibrated null (lambda_GC={lam:.2f}, type1={t1:.3f}).")

    # 6. Multi-patient niche replication, dominance <= 80% & circularity control
    n_pat = int(spots_df[patient_col].nunique())
    if n_pat < 3:
        failures.append(f"CRITICAL multi_patient_niche_replication: cohort has {n_pat} < 3 independent patients.")
    for niche, sub in spots_df.groupby(niche_col):
        pat_counts = sub[patient_col].value_counts(normalize=True)
        if len(pat_counts) < min(3, math.ceil(0.5 * n_pat)) or float(pat_counts.iloc[0]) > 0.80:
            failures.append(f"CRITICAL multi_patient_niche_replication: niche '{niche}' dominated by single patient ({pat_counts.iloc[0]:.0%}).")
    if audit_metrics.get("seed_ari", 0.0) < 0.75 or audit_metrics.get("lopo_sign_concordance", 0.0) < 0.80:
        failures.append("CRITICAL multi_patient_niche_replication: failed seed ARI >= 0.75 or LOPO concordance >= 0.80.")
    if not audit_metrics.get("niche_de_circularity_guarded", False):
        failures.append("CRITICAL multi_patient_niche_replication: niche marker DE requires held-out slides or countsplit.")

    # 7. Patient-level clinical inference & nested hierarchy
    if clinical_tests_df is not None and not clinical_tests_df.empty:
        bad_unit = clinical_tests_df["inference_unit"] != "patient"
        bad_n = clinical_tests_df["n_patients_min_grp"] < 3
        bad_df = clinical_tests_df["df_eff"] > n_pat
        if (bad_unit | bad_n | bad_df).any():
            failures.append("CRITICAL no_cell_level_clinical_pseudoreplication: cell/spot-level clinical test detected.")
        if spots_df[slide_col].nunique() > n_pat and not clinical_tests_df["nested_re"].all():
            failures.append("CRITICAL no_cell_level_clinical_pseudoreplication: multi-slide cohort requires nested (1|patient/slide/roi).")
        if not clinical_tests_df["abs_density_checked"].all():
            failures.append("CRITICAL no_cell_level_clinical_pseudoreplication: relative proportion test missing absolute cells/mm2 check.")

    # 8. Replicate-aware SVG check
    if svg_results_df is None or svg_results_df.empty:
        failures.append("CRITICAL replicate_aware_svg_concordance: missing svg_results_df.")
    else:
        bad_meth = ~svg_results_df["method"].isin({"DESpace", "SPARK-X", "nnSVG", "SpatialDE2"})
        if bad_meth.any():
            failures.append("CRITICAL replicate_aware_svg_concordance: unsupported/unsigned meta-analysis SVG method.")
        if (svg_results_df["method"] == "SpatialDE2").any() and audit_metrics.get("max_spots_per_slide", 0) > 10000:
            failures.append("CRITICAL replicate_aware_svg_concordance: SpatialDE2 exceeds 10k-spot O(N^3) scalability limit.")
        sig_svg = svg_results_df[svg_results_df["fdr"] < 0.05]
        if not sig_svg.empty and ((sig_svg["frac_slides_concordant"] < 0.50) | (sig_svg["n_patients_concordant"] < 3)).any():
            failures.append("CRITICAL replicate_aware_svg_concordance: reported SVGs lack >=50% slide & >=3 patient concordance.")

    # 9. Batch conservation & contamination warnings
    if spots_df[slide_col].nunique() >= 2:
        if audit_metrics.get("ilisi_norm", 0.0) < 0.30 or audit_metrics.get("clisi", 9.9) > 1.20:
            warnings.append("WARN batch_and_contamination_audit: failed iLISI_norm >= 0.30 paired with cLISI <= 1.20.")
    if audit_metrics.get("missing_ref_residual_var", 0.0) > 0.10:
        warnings.append("WARN batch_and_contamination_audit: unmodeled spatial residual > 10% (check neutrophil/HBB dropout).")

    return {"verdict": "FAIL" if failures else "PASS", "critical_failures": failures, "warnings": warnings}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Hypocellular Irradiated Fibrosis, Necrotic Beds & Radiation-Induced Giant Cells (PGCCs):**
   - Post-RT biopsies (neoadjuvant chemoradiation in rectal, esophageal, sarcoma, or recurrent HNSCC/glioma) exhibit paucicellular fibrosis/necrosis (`200–400` UMIs/spot) AND large radiation-induced **senescent / polyploid giant cancer cells (PGCCs)** exceeding `500 µm²`.
   - **Rule:** Never blindly delete low-UMI post-RT tissue spots (classify into a pathologist-verified `hypocellular_fibrosis`/`necrotic_bed` mask; retain for area/distance geometry and exclude only from high-variance intracellular DEG). Never apply a hard `500 µm²` upper cell-area cutoff; use the **nuclear-count + cell-type-stratified `3×` median area gate** so radiation-induced senescent/PGCC cells are preserved.

2. **FFPE Archival Degradation, Probe-Set Version Confounding & Targeted-Panel Pathway Bias:**
   - Clinical RT cohorts span multi-year archival FFPE blocks (`DV200 >= 30%` for Visium CytAssist v2) and frequently mix **Visium v1 vs. v2** probe sets across batches—which introduces severe probe-hybridization bias if unmodeled.
   - **Rule:** Record exact probe-set version, block age (years), and `DV200` as explicit model covariates (or restrict multi-slide harmonization strictly to intersecting probes with `probe_set_version` batch blocking). On targeted panels (`Xenium`/`CosMx`), restrict pathway enrichment to gene sets with `>= 50%` coverage and `>= 10` measured genes using the **exact targeted panel** (never the whole genome) as background.

3. **Continuous Radiobiology Spatial Gradients (Hypoxic Rims, Invasive Margins, DMG/HNSCC Niches):**
   - Hypoxic radioresistant rims (`CA9+`/`VEGFA+`/`SLC2A1+` at `100–200 µm` from `PECAM1+` vessels), glioma **MES-patterns vs. AOO-patterns** (`IGSF11–VISTA` interaction between AC/OC/OPC-like tumor cells and homeostatic microglia in diffuse midline glioma; `PMC12994606`), and immunosuppressive CAF–macrophage barriers (`PMC13289805`) vary continuously across space.
   - **Rule:** Model continuous signed distance transforms (`distance_to_tumor_boundary_um`, `distance_to_vessel_um`, `distance_to_necrosis_um`) with **`mgcv::gam`/`bam` including a 2D spatial residual smooth (`s(x, y, bs="gp")` / Matérn random field per slide) AND patient-level functional random smooths (`s(dist, patient_id, bs="fs")`)**, reporting **simultaneous 95% confidence bands** (never pointwise CIs treating adjacent spots as independent).

4. **Draining Lymph Nodes, Nodal Metastasis & Elective Nodal Irradiation (ENI):**
   - Metastatic lymph nodes undergo profound CAF–myeloid remodeling compared to non-cancer control lymph nodes (`PMC13289805`).
   - **Rule:** Stratify lymph-node spatial analyses by anatomical compartment (subcapsular sinus, B-cell follicle/germinal center, T-cell paracortex, metastatic deposit) and benchmark against uninvolved/control lymph nodes so baseline lymphoid architecture is not conflated with RT or tumor-induced immune exclusion.

5. **Post-RT Fibrosis Expansion vs. True Immune Depletion (Compositional Closure Artifact):**
   - Radiation-induced myofibroblast/ECM expansion increases stromal area and shrinks the *relative proportion* of immune niches even when absolute CD8+ T-cell infiltration (`cells/mm²`) is unchanged or increased.
   - **Rule:** Every relative compositional shift (`scCODA`/`tascCODA`) between pre-RT and post-RT biopsies MUST be paired with **absolute tissue-area-normalized density (`cells/mm²` valid tissue and `cells/mm²` viable tumor/stroma)**.

6. **Paired Pre-/Post-RT Longitudinal Biopsies, Immortal Time Bias & Somatic CNA Confounding:**
   - Model paired longitudinal biopsies with nested `(1 | patient_id / slide_id / roi_id)` + `tumor_purity` covariates. When linking post-RT spatial niches to PFS/OS, enforce **landmark survival analysis** at the post-RT biopsy timestamp (cf. `PMC13793582`) and route time-to-event modeling to `survival-competing-risks-radonc`. Confirm malignant spatial domains against phased-SNP CNAs (`Numbat` as in `PMC12994606`, masking `HLA`/`IG`/`TCR` loci) and report domain-vs-CNA clone ARI.

---

## 6. Publication Figure & Methods Reporting Checklist

Every spatial oncology manuscript or agent deliverable must report the following items explicitly:

- [ ] **Cohort, Blinding & Balance Table:** Exact number of **independent patients**, **slides/TMA cores/ROIs per patient**, **pathologist-blinded TMA/ROI selection criteria** (blinding to arm/outcome), **cross-arm ROI-area (`mm²`) and tumor-purity balance tables**, FFPE `DV200`/block age, RT dose/fractionation & biopsy-to-RT timing, and external validation / control cohort power disclosure (`PMC13289805`).
- [ ] **Exact Platform, Probe-Set Manifest & Registration QC:** Exact assay version & **probe-set version/gene manifest** (verifying no unadjusted Visium v1 vs. v2 mixing), `microns_per_pixel`, registration `RMSE` (`<= 10 µm` Visium; `<= 2 µm` + `Dice >= 0.85` subcellular/CODEX), FOV vignetting drop (`<= 15%`), seam deduplication (`<= 2 µm`), and deterministic a priori QC cutoffs.
- [ ] **Deconvolution, Segmentation or CODEX Audit Metrics:**
  - *Visium/HD:* `SpotClean` + off-tissue UMI bleed (`< 5%`), reference sc/snRNA-seq source & neutrophil-dropout/hemorrhage audit, deconvolution tool (`RCTD`/`cell2location`/`BayesPrism`), reject rate (`<= 20%`), histology-matched canonical marker $\rho \ge 0.50$, and missing-reference residual variance (`<= 10%`).
  - *Subcellular ST:* Segmentation stack (`Cellpose-SAM`/`InstanSeg` + `ProSeg v2`/`Baysor`/`SOPA`), transcript assignment (`>= 70%`), negative-probe rate (`< 5%`/cell, `<= 2%`/FOV), and cross-lineage spillover (`<= 5%`) + phagocytosis check.
  - *CODEX/mIF:* `MCMICRO`/`SOPA`/`SCIMAP` workflow, blank-cycle AF subtraction, spillover matrix, `arcsinh` cofactor, control-core batch harmonization (explicit confirmation of **zero per-slide $z$-scoring**).
- [ ] **Spatial Nulls, Multi-Sample SVGs & Circularity Disclosure:** Exact graph radius/pruning cutoff (`µm`), inhomogeneous cross-$K$/$L$ or compartment-stratified Phipson–Smyth permutations ($M \ge \max(1000, \lceil 20m/\alpha \rceil)$ or $10{,}000$ + GPD), BY-FDR across $K(K+1)/2$ or $K^2$ pairs, MSR/variogram surrogates for continuous fields, null $\lambda_{\text{GC}} \in [0.90, 1.10]$ & Type-I error $\in [0.03, 0.07]$, replicate-aware SVG method (`DESpace`/`SPARK-X`/`nnSVG`), `iLISI_norm >= 0.30` + `cLISI <= 1.20`, and `countsplit` / held-out validation for niche-marker DE.
- [ ] **Multi-Patient Inference & Publication Visuals:** Nested `(1 | patient_id / slide_id / roi_id)` or per-patient pseudobulk confirmation, dual `scCODA` + absolute `cells/mm²` reporting, single-patient niche share `<= 80%`, LOPO concordance `>= 80%`, and patient-grouped CV (zero reference-query leakage). Every tissue map must include a **physical scale bar (`µm`/`mm`)**, `patient_id`/slide ID, H&E/DAPI reference, colorblind-safe fixed-scale palettes, and companion **patient-level summary plots (1 point = 1 patient)**.
- [ ] **Open Archival Artifacts:** Deposit `SpatialData` / `AnnData` `.h5ad` / `Seurat` `.rds` (raw counts, `µm` coordinates, tissue masks, deconvolved weight matrices), **raw/processed OME-TIFF images and segmentation polygons** (GeoJSON/Parquet), exact probe manifest, pinned software versions, and the `run_hardened_spatial_audit` JSON pass report to GEO/Zenodo (`PMC12994606`).

---

## Red-Team Hardening Notes

- **Statistical Nulls, Multiple Testing & Spatial GAMs:** Replaced unsigned Cauchy/Stouffer SVG meta-analysis with replicate-aware `DESpace` and concordant niche-enrichment replication (`SPARK-X`/`nnSVG`); replaced homogeneous Ripley's $L(r)-r$ with inhomogeneous `spatstat::Lcross.inhom` and mandated Moran Spectral Randomization / variogram-matched surrogates for continuous spatial fields; resolved the `n_perms=1000` vs. FDR contradiction via Phipson–Smyth empirical $p$-values with $M \ge \max(1000, \lceil 20m/\alpha \rceil)$ (or $10{,}000$+GPD tail) and Benjamini–Yekutieli FDR across symmetric ($K(K+1)/2$) vs. directed ($K^2$) matrices; fixed Negative Control 1 from impossible `median(|z|) < 0.5` to calibrated $\lambda_{\text{GC}} \in [0.90, 1.10]$ and Type-I error $\in [0.03, 0.07]$; upgraded distance GAMs to include 2D Matérn spatial residual smooths, `s(dist, patient_id, bs="fs")`, and simultaneous 95% confidence bands.
- **Leakage, Compositional, Normalization & Contamination Loopholes:** Added hard bans on niche-DE double-dipping (mandating `countsplit` or held-out slides), CV reference-query leakage, hard `argmax` Visium deconvolution, blanket 2D `counts/area_um2` normalization, and CODEX per-slide $z$-scoring; enforced full nested `(1 | patient_id / slide_id / roi_id)` hierarchy, separated `scCODA`/`tascCODA` (with invariant reference + absolute `cells/mm²` cross-check) from `propeller`; added a complete `MCMICRO`/`SOPA`/`SCIMAP` CODEX/mIF branch, mandatory `SpotClean` (`< 5%` off-tissue bleed), HLA/IG-masked BAF-confirmed CNA guardrails, and erythrocyte/phagocytosis/snRNA-seq neutrophil-dropout/cell-cycle/FFPE stress audits.
- **Quantitative Thresholds, Biologically Safe Cutoffs & Reporting:** Replaced vague ranges and visual-only checks with a deterministic assay-version-indexed table (`RMSE <= 10 µm` / `<= 2 µm`, `Dice >= 0.85`, FOV edge drop `<= 15%`, seam dedup `<= 2 µm`), replaced hardcoded `EPCAM` with histology-matched lineage markers + residual variance audit, replaced destructive `500 µm²` upper area caps with nuclear-count + cell-type-stratified `3×` median gates (preserving RT-induced PGCCs), upgraded batch QC to `iLISI_norm >= 0.30` paired with `cLISI <= 1.20`, and added pathologist-blinded ROI selection, cross-arm balance tables, probe-set manifests, and OME-TIFF/polygon archival.
- **Verifier Contract & Citation/Tooling Accuracy:** Reconciled `SKILL.md` directly to shipped v1 `verify.py` (`verify_spatial_analysis`), explicitly closing every v1 default-`True`/missing-column/missing-gate bypass via an executable fail-closed `run_hardened_spatial_audit` wrapper covering all 9 gates; removed non-spatial epigenetics erratum `PMC12982122` (with publisher-typo DOI), corrected `PMC12994606` to DMG MES- vs. AOO-patterns (`IGSF11–VISTA`), corrected `PMC10264249` year to 2023 and labeled cross-cluster/preclinical benchmarks plus underpowered `PMC13289805` Mainz (`n=6`) validation, demoted `Tangram`, capped `SpatialDE2` at `<= 10,000` spots/slide, and modernized segmentation/HD tooling (`Cellpose-SAM`, `InstanSeg`, `Space Ranger v4`, `ProSeg v2`, `SOPA`).
