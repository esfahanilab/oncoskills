---
name: scrna-integration-annotation
description: Enforces top-journal methodological rigor for single-cell, single-nucleus, and 10x Flex RNA-seq QC, ambient RNA and per-library doublet removal, signal-preserving batch integration (Harmony/scVI + non-circular scIB), reference-backed annotation, CHIP/LOY-safe malignant CNV separation (Numbat/inferCNV), and patient-level pseudobulk differential expression.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; scRNA Clustering/Integration/Annotation archetype n=8 [14.3%])"
verifier: verify.py
---

# Single-Cell RNA-seq QC, Multi-Sample Integration & Annotation Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Multi-patient tumor `scRNA-seq`, `snRNA-seq`, and `10x Flex` workflows covering ambient RNA & per-library doublet removal, donor-aware adaptive QC, design-aware batch integration (`Harmony`/`scVI` + `scIB`), reference-backed + marker-verified cell annotation, CHIP/LOY-safe malignant vs. non-malignant separation (`Numbat`/`inferCNV`), donor-level compositional modeling (`scCODA`/`miloR`/`crumblr`), and mandatory patient-level pseudobulk DGE (`DESeq2`/`edgeR`/`dream`).

---

## 1. When to Use / When NOT to Use

### Use This Skill When
- Processing multi-patient / multi-sample tumor `scRNA-seq` (10x 3'/5' GEM-X), `snRNA-seq` (frozen tissue/CNS), or `10x Flex` (probe-based FFPE/fixed RNA) datasets across radiation therapy (RT) timepoints, sensitivity phenotypes, or immune checkpoint + RT arms.
- Running ambient decontamination, per-channel doublet removal, donor-aware QC, batch integration, annotation, malignant CNV calling, differential abundance, and condition-level DGE—or auditing an existing `.h5ad` / Seurat v5 `.rds` atlas before publication.

### Do NOT Use This Skill When
- **Bulk tumor RNA-seq cohorts:** Route to `bulk-rnaseq-deg-batch-rigor` (note: once counts are aggregated to **patient-level pseudobulk**, apply all DGE, batch-collinearity, and BH-FDR rules from `bulk-rnaseq-deg-batch-rigor`).
- **Small-N supervised clinical biomarker / ML modeling:** Route to `small-n-biomarker-automl-validation` (requires patient-grouped nested CV with zero cell-level leakage).
- **Time-to-event clinical survival / competing-risks inference (LR, DM, OS):** Route to `survival-competing-risks-radonc`.
- **Spatial transcriptomics as primary modality (Visium, Xenium, CosMx, MERFISH):** Use spatial-aware deconvolution/domain pipelines (`Cell2location`, `Tangram`, `CellCharter`, `Squidpy`), invoking this skill strictly to build the matched scRNA/snRNA reference atlas. **Never claim physical niche colocalization from dissociated scRNA-seq ligand-receptor (`CellChat`/`LIANA+`/`DIALOGUE`) scores alone** without spatial validation accounting for spatial autocorrelation.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Inference Immediately)
1. **Cell-level, multi-biopsy, or multi-lane pseudoreplication in condition DGE:** Running `Seurat::FindMarkers` (Wilcoxon, t-test, `MAST`, `logreg`, `negbinom`, `DESeq2` on cells) or `scanpy.tl.rank_genes_groups` across pooled cells treats $10^3\text{–}10^5$ correlated cells as independent replicates, inflating false positives 10–100×. Likewise, passing multiple spatially autocorrelated tumor cores/regions or technical 10x lanes from the **same patient** as independent replicates into fixed-effects `DESeq2`/`edgeR` invalidates inference. **Mandatory fix:** Aggregate raw counts per `patient_id × cell_type` (`<= 1` row per `(patient_id, condition)` for fixed-effects `DESeq2`/`edgeR`, or `(1|patient_id)` mixed-effects via `variancePartition::dream` / `nebula` for multi-biopsy or paired cohorts).
2. **Post-clustering selective-inference double-dipping:** Reporting cell-level Wilcoxon/t-test p-values (`p < 1e-300`) to validate cluster-defining markers on the exact count matrix used to generate those clusters is statistically invalid. **Mandatory fix:** Use **`countsplit`** (data thinning) or **`clusterpval`** for valid post-clustering p-values, OR restrict within-atlas cluster marker discovery strictly to **descriptive effect-size ranking** (`AUROC >= 0.75`, `log2FC >= 1.0`, `pct_in >= 25%`) with inferential p-values prohibited.
3. **Unpaired `sample_id` over-integration or circular `scIB` leakage:** In unpaired cohorts where each `sample_id` belongs to a single `treatment_arm` (`sample_id` nested in `condition`), projecting out `sample_id` via `Harmony` or `scVI(batch_key="sample_id")` mathematically erases between-condition biological signal. Evaluating `scIB` on post-integration cluster labels—or evaluating `scANVI` on its own training labels—creates circular `Bio Conservation` inflation.
4. **Merged-object doublet calling, ambient-uncorrected necrotic tumors, or blind cross-modality QC:** Doublets occur strictly within one physical capture lane; calling doublets after merging libraries is invalid. Mixing `scRNA` (`pct_mt <= 20–25%`), `snRNA` (`pct_mt <= 5%`), and `10x Flex` (probe-based exonic capture without introns or standard MT probes) under one global cutoff corrupts both QC and downstream DGE.
5. **Underpowered (`< 3` donors/group/cell-type), severely confounded (`Cramer's V >= 0.70` or rank-deficient / `VIF > 10`), or non-integer inputs to count DGE:** Feeding Seurat `integrated` values, `log1p` matrices, Harmony embeddings, or `scVI` denoised expression into NB models, or running inferential condition DGE with `< 3` distinct biological donors in any condition for a given cell type, is prohibited—halt and report descriptive summaries only.
6. **Genetic sex / donor identity mismatch:** Any discordance (`< 100%` match) between diploid immune/stromal pseudobulk genetic sex (`XIST` vs. `RPS4Y1`/`DDX3Y`) and clinical metadata, or paired longitudinal biopsy genotype mismatch (`Souporcell`/`Somalier` `IBS <= 0.85`), is a **HARD STOP** for sample swap until resolved.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that **`scRNA Clustering/Integration/Annotation`** represents **8/56 papers (14.3%)**. Across the full `N = 56` corpus, foundational methodological safeguards remain systematically under-reported:

| Rigor Indicator | All Corpus (`N = 56`) | Specific Failure Mode in Single-Cell Oncology |
|---|---:|---|
| Multiple-testing correction | **21.4%** | Cell-level unadjusted p-values or truncated DEG tables without full-universe BH-FDR |
| Batch correction addressed | **5.4%** | Unintegrated technical batches mistaken for novel TME states, or unbenchmarked integration erasing treatment signal |
| External validation cohort | **8.9%** | Single-center ambient/dissociation artifacts or patient-private clones over-generalized as universal states |
| Cross-validation used | **0.0%** | Unvalidated cell-state classifiers or patient-leaking cell-level splits |
| PH check / competing risks | **5.4%** | Uncalibrated clinical survival claims derived from scRNA signatures |
| Code or data availability | **16.1%** | Missing count matrices, unpinned software environments, or zero executable analysis code |

Top tools extracted from the `scRNA Clustering/Integration/Annotation` cluster (`n = 8`) are `FlowJo`, `Seurat`, `CellRanger`, `GraphPad Prism`, `Trim Galore`, and `plotly` (with `RELION` and `cryoSPARC` appearing solely as multi-modal cryo-EM corpus-clustering contaminants, not scRNA tools). This underscores heavy reliance on upstream alignment (`CellRanger`), default `Seurat`, and GUI plotting rather than auditable ambient decontamination, `scIB`-benchmarked integration, and patient-level pseudobulk inference.

### Corpus Exemplars & Documented Methodological Lessons
- **Modern snRNA + Allele-Aware CNV + Spatial Stack with Code-Release Gap — `PMC12994606` (`PMID: 41576930`, *Cancer Cell*, 2026 — *"IGSF11-VISTA is a critical and targetable immune checkpoint axis in diffuse midline glioma"*):** Pairs snRNA-seq (`Seurat`, `scanpy`, `DoubletFinder`, allele-aware `Numbat`) with 10x Visium spatial transcriptomics (`Cell2location`, `Tangram`, `CellCharter`, `Squidpy`, `COMMOT`, `CellChat`, `decoupleR`) and deposits new data on Zenodo, yet generates no original code and omits statistical details in the available excerpt.
- **Clonotype-Gene Confounding Control — `PMC13720956` (`PMID: 42907582`, *Nature Immunology*, 2026 — *"Spatial confinement promotes germinal center diversity and tempers immunodominance"*):** Explicitly removes `Ighv` genes prior to `Seurat` UMAP clustering to prevent clonotype-driven distortion of transcriptional states, and normalizes spatial clonal crossover against physical distance using an overlap enrichment index and germline Levenshtein-distance filtering.
- **Multilevel Hierarchical Modeling of Multicellular Programs — `PMC9547813` (`PMID: 35513526`, *Nature Biotechnology*, 2022 — *"DIALOGUE maps multicellular programs in tissue from single-cell or spatial transcriptomics data"*):** Combines penalized matrix decomposition with permutation-based hyperparameter tuning and multilevel hierarchical modeling (controlling for sex, compartment, and cell subtypes) to uncover cross-cell-type multicellular programs, though the truncated excerpt lacks explicit batch-effect correction and code/data availability statements.
- **Multiplexed 5' scRNA/VDJ with Open Code — `PMC13360575` (`PMID: 42248140`, *Cell*, 2026 — *"Replaying germinal center evolution on a quantified affinity landscape"*):** Combines HTO-multiplexed 10x 5' scRNA-seq/BCR VDJ profiling with duplicate barcoded yeast-display deep mutational scanning (PacBio genotype-barcode linking and Tite-seq modeling) and open GitHub code, though formal statistical testing details are absent from the truncated excerpt.
- **Data Deposit Without Reusable Code — `PMC12416865` (`PMID: 40645187`, *Cancer Cell*, 2025 — *"TIM3 + breast cancer cells license immune evasion during micrometastasis outbreak"*):** Deposits newly generated bulk RNA-seq and CD45+ scRNA-seq datasets in GEO (`GSE260480`–`GSE260482`), but explicitly generates no reusable analysis code and lists only basic gating/plotting software (`FlowJo`, `plotly`, `GraphPad Prism`, `RStudio`) in the available methods excerpt.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Retain **raw unadjusted integer counts** throughout: in Python inside `adata.layers["counts"]`; in **Seurat v5 (`Assay5`)** via `JoinLayers(obj)` + `LayerData(obj, assay = "RNA", layer = "counts")` (never deprecated Seurat v4 `RNA@counts`).

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Alignment & Chemistry Rules | Discarding `raw_feature_bc_matrix`; applying `--include-introns` to 10x Flex | **`CellRanger >= 8/9`** (GEM-X / Flex v2), `STARsolo`, or `alevin-fry`. Set `--include-introns=true` uniformly for 3'/5' scRNA & snRNA; for **10x Flex** (probe-based exonic hybridization), `--include-introns` does **not** apply—record exact probe-set version, audit probe-barcode ambient swaps, and exclude multi-mapping probes. Archive raw + filtered matrices |
| Ambient RNA Removal | Ignoring ambient soup; unrounded float matrices; unchecked `CellBender` runs | **`CellBender v0.3+ remove-background`** (GPU, log **ELBO convergence** and tune `--learning-rate` if non-convergent) or **`SoupX`** (`autoEstCont` + mandatory **`roundToInt=TRUE`**); fallback **`DecontX`** (rounded to integers) only if raw empty droplets are unavailable. Audit `rho` vs. `condition` for differential ambient confounding |
| Doublet & Multiplex QC | Merged-object calling; unmaintained `Scrublet`; Seurat-v4 `DoubletFinder` (`paramSweep_v3`) | Per-10x-channel **`scDblFinder`** (R/Bioconductor, top-benchmarked) or **`scvi-tools` `SOLO`** / **`vaeda`** (Python), calibrated to lane load (~`0.8%` multiplet rate per 1,000 captured cells). Pair with **`Souporcell`/`Vireo`** (genotype) or **`HTODemux`/`GMM-Demux`** (HTO) for multiplexed pools. Acknowledge homotypic doublet blind spots |
| Donor-Aware Adaptive QC | Fixed global `pct_mt < 5%`; dropping neutrophils silently | Per-sample **adaptive MAD filtering** (`median - 3*MAD` to `median + 5*MAD` on `log10(nUMI)`/`log10(nGenes)`; `median + 3*MAD` on `pct_mt`) bounded by assay ceilings: **scRNA** `pct_mt <= 20%` (`<= 25%` only if irradiated/tumor verified), **snRNA** `pct_mt <= 5%`, **10x Flex** omit MT cutoff (minimal probes by design; enforce `nGenes >= 200`, `nUMI >= 500`, probe-specificity QC). **Neutrophil/granulocyte exemption:** when analyzing myeloid/neutrophils (`CSF3R`/`S100A8`/`FCGR3B`), lower floor to `nGenes >= 100`, `nUMI >= 250` without `log10GenesPerUMI > 0.80` exclusion |
| Feature Hygiene & Normalization | Keeping `IGHV`/`TRBV` in immune HVGs; unprincipled `n_pcs` | Mask variable antigen-receptor genes (`TRAV*`, `TRBV*`, `TRGV*`, `TRDV*`, `IGHV*`, `IGKV*`, `IGLV*`, per `PMC13720956`) from HVGs prior to immune clustering while retaining them in raw counts. Batch-aware HVGs (`n = 2,000–3,000`, `seurat_v3` on raw counts). Select PCA dimensionality via **Horn's parallel analysis**, **Marchenko-Pastur**, or **`>= 80%` cumulative variance** (`20–50` PCs). Normalize via `scran`, shifted-log, or `SCTransform v2` (`glmGamPoi`) for embedding only |
| Design-Aware Integration & Non-Circular `scIB` | Integrating nested `sample_id` in unpaired arms; post-integration `scIB` labels; merging patient tumor clones | **Pre-integration fixed labels:** Assign per-sample independent reference labels (`CellTypist`/`SingleR` or held-out CITE-seq ADT; strictly **held out** from `scANVI`) *before* integration. **Paired longitudinal cohorts:** integrate TME across `patient_id`/`batch_id` (preserves within-patient `timepoint`). **Unpaired cohorts:** integrate TME strictly across technical `batch_id`/`chemistry`/`assay_type` (**NEVER** nested `sample_id` or `treatment_arm`). Benchmark unintegrated vs. `Harmony`/`scVI`/`scANVI` via `scib-metrics` (`Batch` gain, `Bio` drop `<= 0.05`, `Isolated Label F1 >= 0.50`). **Never force malignant cells across patients into one integrated manifold** |
| Reference-Backed + Marker-Verified Annotation | Post-clustering Wilcoxon `p < 1e-300` double-dipping; 1-marker ad-hoc naming | Automated transfer (`CellTypist`/`scANVI`/`Azimuth`/`SingleR`, mean prob `>= 0.70`) + canonical marker verification (`>= 2–3` markers/type; descriptive ranking **`pct_in >= 25%`, `log2FC >= 1.0`, `AUROC >= 0.75`** with inferential p-values prohibited unless using **`countsplit`** or **`clusterpval`**) + clustering stability (**adjacent-resolution `ARI >= 0.80`**, **bootstrap Jaccard `>= 0.75`**, **`ROGUE >= 0.85`**) |
| CHIP/LOY-Safe Malignant Separation | Calling malignancy via `EPCAM`/`MKI67` alone, CHIP mutations, or T-cell-only CNV holdout | Allele-aware **`Numbat`** (phased germline SNPs + expression, per `PMC12994606`) or **`inferCNV`/`CopyKAT`/`SCEVAN`**. Exclude **chrY** (mosaic LOY) and aneuploid immune cells from diploid baselines; verify `Numbat` LOH blocks are absent in matched diploid TME (rules out constitutional ROH/germline CNVs); filter `SComatic`/`Vartrix` against matched normal/germline and **ban calling malignancy from CHIP loci (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `JAK2`) inside `PTPRC+` immune cells**. Validate FPR (`< 2.0%`) on **lineage-matched diploid normal parenchymal cells** (or allele-specific BAF + non-immune stromal controls) |
| Patient-Level Pseudobulk DGE | Pooled cell-level `FindMarkers` / `MAST` / `logreg`; multi-core fixed-effects pseudoreplication | Sum raw decontaminated integer counts per `patient_id × cell_type` (`>= 25` cells/profile [floor `20`], `>= 3` donors/group per cell type, `max_donor_share <= 65%`, `<= 1` row per `(patient_id, condition)` for fixed effects). Fit **`DESeq2`** (`glmGamPoi` + `apeglm`/`ashr`), **`edgeR::glmQLFTest`**, **`limma::voomWithQualityWeights`**, or **`variancePartition::dream`** (`~ timepoint + sex + batch + (1|patient_id)` for paired/multi-biopsy); use **`nebula`** (donor random-effect NB-GLMM) or **`miloDE`** (continuous trajectory neighborhood DE) only when discrete pseudobulk is structurally inapplicable. Include `sex` in cross-patient models; BH-FDR across full tested universe |
| Compositional Abundance & Multicellular Programs | Pooled cell-count $\chi^2$/Fisher tests; single-reference `scCODA`; claiming spatial adjacency from scRNA | **`scCODA`** with sensitivity across **`>= 3` invariant reference cell types** (or **`crumblr` CLR + `dream`** mixed-effects) reporting structural zeros + batch covariates; **`miloR`** (`~ batch + patient_id + condition` or `glmmTMB` random effects for multi-biopsy cohorts) with spatial-FDR `< 0.05`/`0.10`. For `DIALOGUE` (`PMC9547813`) / `LIANA+` / `CellChat`, require donor-level validation and **never claim physical colocalization without spatial validation** |

### Step-by-Step Execution Order
1. **Ingest, Identity/Sex Verification & Per-Channel Ambient Decontamination:**
   - Align every capture lane 1:1 to `sample_id`, `patient_id`, `lesion_id`/`region_id`, `batch_id`, `assay_type` (`scRNA`, `snRNA`, `10x_flex`), `chemistry_version`, `sex`, `treatment_arm`, and `timepoint`.
   - Verify paired longitudinal genotype concordance (`Souporcell`/`Somalier`: same-patient `IBS > 0.85`, cross-patient `< 0.30`). Verify **`100%` genetic-vs-clinical sex concordance** on diploid immune/stromal pseudobulk (`XIST` vs. `RPS4Y1`/`DDX3Y`; **HARD STOP** on mismatch).
   - Run `CellBender v0.3+` (log `elbo_converged=True`, tune `--learning-rate` if unstable) or `SoupX` (`roundToInt=TRUE`) per physical channel; record `rho` in `adata.uns["ambient_qc"]` and test `rho` vs. `condition` (Mann-Whitney `p < 0.05` or max `rho > 0.20` triggers Step 8 raw-vs-decontaminated sensitivity).
2. **Per-Channel Doublet Removal & Demultiplexing:**
   - Demultiplex pooled libraries first (`Souporcell`/`Vireo` or `HTODemux`). Run `scDblFinder` (R) or `SOLO`/`vaeda` (Python) per physical channel calibrated to lane load (~`0.8%`/1,000 cells); store per-cell `doublet_score` and per-library summary in `adata.uns["doublet_qc"]`.
   - Verify histology- and species-aware mutually exclusive lineage double-positives (at **`>= 2` UMIs**) are `< 1.0%` across both tumor-vs-immune (`PTPRC` vs. `EPCAM`/`SOX2`/`MLANA`/`COL1A1`) and intra-immune (`CD3D` vs. `CD68`, `CD3D` vs. `MS4A1`) pairs.
3. **Donor-Aware Adaptive QC & Selective-Attrition Audit:**
   - Apply per-sample MAD thresholds bounded by modality rules (`scRNA`, `snRNA`, `10x_flex`) and neutrophil exemptions (`nGenes >= 100`, `nUMI >= 250` when neutrophils are analyzed).
   - Run a **quantitative compartment attrition audit** per sample: flag any marker-defined lineage with **`> 50%` cell loss** OR **Fisher's exact `OR > 3.0`, `BH-FDR < 0.05`** in discarded vs. retained cells.
   - Score dissociation stress (`FOS`, `JUN`, `HSPA1A`, `HSP90AA1`, `DUSP1`); flag cells with **`z > 2.0`** and test stress-fraction confounding across conditions (`p < 0.05` mandates sensitivity exclusion/adjustment).
4. **Pre-Integration Fixed Reference Labels & Feature Hygiene:**
   - Compute **pre-integration per-sample independent cell-type labels** (`CellTypist`/`SingleR` or orthogonal CITE-seq ADT) stored in `adata.obs["pre_int_label"]` to serve as the leak-free `scIB` bio-conservation ground truth (strictly held out from `scANVI` if `scANVI` is evaluated).
   - Mask clonotype genes (`TRAV*`/`TRBV*`/`IGHV*`/`IGKV*`/`IGLV*`, per `PMC13720956`) from HVGs; select `2,000–3,000` batch-aware HVGs and choose PCA rank via Horn's parallel analysis / Marchenko-Pastur / `>= 80%` variance (`20–50` PCs).
5. **CHIP/LOY-Safe Malignant vs. Non-Malignant Separation:**
   - Run allele-aware `Numbat` (preferred, per `PMC12994606`) or `inferCNV`/`CopyKAT`/`SCEVAN` per patient using verified diploid TME references **excluding chrY and outlier aneuploid/mCA immune cells**.
   - Verify `Numbat` LOH blocks are absent in matched diploid TME (ruling out constitutional ROH/germline CNVs). If using `SComatic`/`Vartrix`, require matched-normal/germline filtering and **ban malignancy calls from CHIP loci (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `JAK2`) in `PTPRC+` cells**.
   - Validate false-positive malignant rate **`< 2.0%`** using **lineage-matched diploid normal parenchymal cells** (e.g., normal epithelium/oligodendrocytes/astrocytes), or when absent in pure tumor cores, via allele-specific BAF shifts in `Numbat` + non-immune stromal (endothelial/CAF) holdout controls.
6. **Design-Aware TME Integration & Non-Circular `scIB` Benchmarking:**
   - **Non-malignant TME cells:** Select integration key strictly by experimental design—**paired longitudinal:** `batch_id`/`patient_id` (preserving within-patient `timepoint`); **unpaired cohorts:** technical `batch_id`/`chemistry`/`assay_type` ONLY (**never** `sample_id` nested in `condition` or `treatment_arm`).
   - Benchmark unintegrated vs. `Harmony`/`scVI`/`scANVI` using fixed `pre_int_label` in `scib-metrics`. Require `batch_score` gain (`delta > 0`), `bio_score` drop `<= 0.05`, **`isolated_label_f1 >= 0.50`**, and retention of positive-control condition variance.
   - **Malignant cells:** Do **not** integrate across patients; extract shared radiation-response modules via **per-patient cNMF/NMF metaprograms**.
7. **Two-Tier Reference-Backed, Stability-Verified Annotation:**
   - Refine annotations via reference transfer (`mean_prob >= 0.70`) + canonical marker dotplot (`>= 2–3` markers/type). Rank cluster markers by descriptive effect sizes (**`pct_in >= 25%`, `log2FC >= 1.0`, `AUROC >= 0.75`**) without post-clustering Wilcoxon p-values (or use `countsplit`/`clusterpval` if p-values are required).
   - Verify cluster stability across Leiden resolutions: **adjacent-resolution `ARI >= 0.80`**, **bootstrap Jaccard `>= 0.75`**, and **`ROGUE >= 0.85`**. Quarantine ambiguous clusters as `Uncertain`/`Residual_Doublet`.
8. **Patient-Level Pseudobulk DGE, Sensitivity Checks & Compositional Modeling:**
   - Aggregate raw decontaminated integer counts per `patient_id × cell_type` (preserving `lesion_id` for multi-biopsy mixed-effects). Per cell type: require `>= 25` cells/profile (floor `20`), `>= 3` distinct biological donors/condition, and `max_donor_share <= 65%` per `cell_type × condition`.
   - Enforce design-matrix full rank, `VIF <= 10`, and `Cramer's V < 0.70` (`WARN` at `0.50–0.70`; `CRITICAL` at `>= 0.70`). Fit `DESeq2`/`edgeR::glmQLFTest`/`voomWithQualityWeights` (fixed effects when `<= 1` row per `(patient_id, condition)`) or `variancePartition::dream` (`~ condition + sex + batch + (1|patient_id)`) for paired/multi-biopsy cohorts. Apply `apeglm`/`ashr` LFC shrinkage and BH-FDR across the full tested gene universe (explicitly logging `DESeq2` independent-filtering `NA` counts).
   - **Mandatory sensitivity triggers:** (a) If `rho` differs across conditions (`p < 0.05`) or max `rho > 0.20`, run raw-vs-decontaminated pseudobulk check (**Spearman $r \ge 0.90$**, `>= 90%` sign concordance, zero enrichment of dominant tissue ambient markers in immune DEGs); (b) if median `n_cells` ratio across conditions `> 3×` or Mann-Whitney `p < 0.05`, run cell-downsampled pseudobulk check (**Spearman $r \ge 0.85$** + `log(n_cells)` diagnostic).
   - Run donor-level compositional analysis (`scCODA` across `>= 3` invariant references, `crumblr + dream`, or `miloR` with `patient_id`/`glmmTMB` random effects + spatial-FDR), then execute Section 4 audit gates.

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

### Mandatory Pre-Flight & Control Checklist
- [ ] **Identity & genetic sex control:** `100%` genetic-vs-clinical sex match on diploid immune/stromal pseudobulk (`XIST` vs. `RPS4Y1`/`DDX3Y`); paired biopsies verified via `Souporcell`/`Somalier` (`IBS > 0.85` same-patient, `< 0.30` cross-patient).
- [ ] **Ambient RNA & differential-subtraction control:** `CellBender` `elbo_converged=True` or `SoupX` `roundToInt=TRUE`; ectopic ambient markers drop `>= 50%`; Mann-Whitney test of `rho` vs. `condition` logged (`p < 0.05` or `rho > 0.20` passes raw-vs-decontaminated pseudobulk Spearman $r \ge 0.90$ and zero ambient-marker enrichment in immune DEGs).
- [ ] **Doublet & selective-attrition control:** Per-library doublet rate tracks lane load (`~0.8%`/1,000 cells; flag `< 0.5%` or `> 15%`); histology- & species-matched exclusive lineage pairs (`>= 2` UMIs) `< 1.0%`; zero lineages with `> 50%` QC loss or Fisher `OR > 3.0, FDR < 0.05`.
- [ ] **Positive control (Signal retention & lineage specificity):** Canonical markers satisfy `pct_in >= 25%`, `log2FC >= 1.0`, `AUROC >= 0.75`; known biological contrasts (e.g., post-RT `CDKN1A`/`ISG15` or donor sex) remain detectable after integration and in pseudobulk.
- [ ] **Negative control 1 — Non-circular `scIB` over-integration check:** Evaluated strictly on **pre-integration per-sample labels** (`pre_int_label`, held out from `scANVI`). **Pass criteria:** `batch_score_int > batch_score_unint`, `bio_score_int >= bio_score_unint - 0.05`, and **`isolated_label_f1 >= 0.50`**.
- [ ] **Negative control 2 — Lineage-matched diploid CNV specificity check:** False-positive malignant call rate **`< 2.0%`** on **diploid normal parenchymal cells** (or allele-specific `Numbat` BAF + non-immune stromal holdout when normal parenchyma is absent), with chrY excluded and CHIP loci banned inside `PTPRC+` cells.
- [ ] **Negative control 3 — Donor-level pseudobulk label permutation (`>= 50` permutations within batch strata):** Permute condition at the **`patient_id` level**. **Pass criteria:** median permuted BH-FDR `< 0.05` DEGs `== 0`, $\lambda_{\text{GC}} \in [0.90, 1.15]$, and permuted raw `p < 0.05` rate $\in [0.03, 0.07]$.

### Executable Enforcement (`verify.py` + Mandatory Anti-Bypass Hardening Gates)
Every AI agent executing this skill **MUST** run `verify.py` (`verify_scrna_analysis`) **AND** the hardened audit below—closing v1 drift in `verify.py` (where `min_donors < 3` only triggers `WARN`, only `pct_mito` is checked, and self-attested booleans pass)—halting immediately if any `CRITICAL` gate fails.

| Gate Name | Severity | Hardened Rule Enforced (v1 `verify.py` + Anti-Bypass Contract) | Failure Remediation |
|---|---|---|---|
| `ambient_doublet_provenance` | **CRITICAL** | Requires non-null `adata.uns["ambient_qc"]` (`tool`, per-sample `rho`, `elbo_converged` for CellBender, `rounded_int=True`), non-null `adata.uns["doublet_qc"]` + `obs["doublet_score"]` (no self-attested booleans), and histology-/species-aware mutually exclusive pairs at **`>= 2` UMIs** `< 1.0%` (tumor-vs-immune + `CD3D` vs. `CD68`/`MS4A1`) | Run `CellBender`/`SoupX(roundToInt=TRUE)` and `scDblFinder`/`SOLO` per channel; log provenance dicts; remove doublet clusters |
| `donor_aware_qc_and_counts` | **CRITICAL** | Raw non-negative integers verified **stratified across all samples** in `layers["counts"]`; accepts `pct_mito` or `pct_counts_mt` (`<= 25%` scRNA, `<= 5%` snRNA; `10x_flex` requires `probe_set_version`); `100%` genetic-vs-clinical sex match; dissociation stress & lineage attrition logged | Preserve integer counts per sample; enforce assay-specific QC; halt and investigate any sex/sample swap |
| `integration_scib_noncircular` | **CRITICAL** | Mandatory non-null `scib_df` when `n_batches > 1`: requires `pre_integration_labels=True`, `batch_score_int > batch_score_unint`, `bio_score_int >= bio_score_unint - 0.05`, **`isolated_label_f1 >= 0.50`**, and non-nested batch key in unpaired cohorts | Benchmark against pre-integration labels; remove nested `sample_id`/`treatment` from batch keys in unpaired cohorts |
| `malignant_cnv_chip_safe` | **CRITICAL** | For tumor cohorts, requires non-null `adata.uns["cnv_qc"]`: `normal_fpr < 0.02` on lineage-matched diploid parenchymal (or allele-verified stromal) controls, `chrY_excluded=True`, `chip_loci_excluded=True`, and `germline_roh_checked=True` | Re-run `Numbat`/`inferCNV` excluding chrY & CHIP loci, auditing constitutional ROH and parenchymal FPR |
| `pseudobulk_anti_pseudorep` | **CRITICAL (Un-overrideable)** | Mandatory non-null `pb_meta_df` & `pb_deg_df` when `run_condition_deg=True`; bans `wilcoxon`/`t-test`/`mast`/`logreg`/`negbinom`/`deseq2_cells`/`findmarkers`/`rank_genes_groups`; **per cell type**: `>= 3` distinct `patient_id`s/condition (escalated from v1 `WARN`), `min_cells >= 20`, `max_donor_share <= 65%` per `cell_type × condition`, `<= 1` row per `(patient_id, condition)` unless `mixed_effects_patient_random=True`; design full rank, `VIF <= 10`, **`Cramer's V < 0.70`** (`WARN` `0.50–0.70`); **per cell type** `len(deg_sub) == n_tested_genes[ct]` and exact BH-FDR (`max(|fdr - bh_exp|) < 1e-4`) | Aggregate to `patient_id × cell_type`; use `dream` for multi-biopsy/paired cohorts; never truncate DEG tables; halt if `< 3` donors/group or `Cramer's V >= 0.70` |
| `imbalance_and_composition` | **WARN / CRITICAL** | Flags `median(n_cells)` ratio `> 3×` across conditions (requires downsampled sensitivity) or `rho` vs. `condition` `p < 0.05` (requires raw-vs-decontaminated sensitivity); bans pooled cell-count $\chi^2$ for abundance claims | Run cell-downsampled / raw-vs-decontaminated sensitivity checks; use `scCODA` (`>= 3` refs), `crumblr+dream`, or `miloR` |

**Required Executable Agent Audit Block (Run Before Finalizing Any scRNA Output):**
```python
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor
from verify import verify_scrna_analysis

def run_scrna_rigor_audit(
    adata,
    scib_df=None,
    pb_meta_df=None,
    pb_deg_df=None,
    n_tested_genes_by_ct=None,
    patient_col="patient_id",
    sample_col="sample_id",
    batch_col="batch_id",
    celltype_col="cell_type",
    condition_col="condition",
    assay_type="scRNA",           # "scRNA", "snRNA", or "10x_flex"
    species="human",              # "human" or "mouse"
    histology="carcinoma",        # "carcinoma", "glioma", "melanoma", "sarcoma", "heme"
    is_tumor_cohort=True,
    is_paired_longitudinal=False,
    mixed_effects_patient_random=False,
    run_condition_deg=True,
    deg_method="pseudobulk_deseq2",
    min_cells_per_pb=20,
    min_donors_per_group=3,
):
    failures, warnings = [], []
    obs = adata.obs.copy()

    # Normalize mito column name to bridge verify.py v1 (`pct_mito`) and scanpy (`pct_counts_mt`)
    mt_col = "pct_mito" if "pct_mito" in obs.columns else ("pct_counts_mt" if "pct_counts_mt" in obs.columns else None)
    if mt_col and "pct_mito" not in obs.columns:
        obs["pct_mito"] = obs[mt_col]

    # 1. Non-null provenance checks (eliminates boolean self-attestation loopholes)
    amb_qc = adata.uns.get("ambient_qc")
    if not isinstance(amb_qc, dict) or "rho_by_sample" not in amb_qc or not amb_qc.get("rounded_int", False):
        failures.append("CRITICAL ambient_doublet_provenance: missing adata.uns['ambient_qc'] (rho_by_sample, rounded_int=True).")
    elif str(amb_qc.get("tool", "")).lower().startswith("cellbender") and not amb_qc.get("elbo_converged", False):
        failures.append("CRITICAL ambient_doublet_provenance: CellBender ELBO convergence not verified.")

    dbl_qc = adata.uns.get("doublet_qc")
    dbl_ok = isinstance(dbl_qc, dict) and dbl_qc.get("per_library", False) and ("doublet_score" in obs.columns)
    if not dbl_ok:
        failures.append("CRITICAL ambient_doublet_provenance: missing per-library adata.uns['doublet_qc'] or obs['doublet_score'].")

    cnv_qc = adata.uns.get("cnv_qc")
    cnv_ok = (not is_tumor_cohort) or (
        isinstance(cnv_qc, dict)
        and cnv_qc.get("chrY_excluded", False)
        and cnv_qc.get("chip_loci_excluded", False)
        and cnv_qc.get("germline_roh_checked", False)
        and float(cnv_qc.get("normal_fpr", 1.0)) < 0.02
    )
    if not cnv_ok:
        failures.append("CRITICAL malignant_cnv_chip_safe: invalid/missing adata.uns['cnv_qc'] (need chrY/CHIP/ROH guards & normal_fpr < 2%).")

    # Base verify.py v1 audit (using provenance-derived flags, never hardcoded True)
    mt_cap = 5.0 if assay_type.lower() == "snrna" else (100.0 if assay_type.lower() == "10x_flex" else 25.0)
    base = verify_scrna_analysis(
        obs_df=obs, donor_col=patient_col, condition_col=condition_col,
        deg_unit=deg_method if run_condition_deg else "pseudobulk",
        doublet_removed=dbl_ok, max_mito_pct_allowed=mt_cap, malignant_cnv_verified=cnv_ok,
    )
    failures.extend(g["message"] for g in base["gates"] if g["severity"] == "CRITICAL" and not g["passed"])

    # 2. Stratified integer raw-count audit across ALL samples + assay-specific QC
    if "counts" not in adata.layers:
        failures.append("CRITICAL donor_aware_qc_and_counts: missing raw integer counts in adata.layers['counts'].")
    else:
        raw = adata.layers["counts"]
        rng = np.random.default_rng(0)
        for sid, idx in obs.groupby(sample_col).indices.items():
            pick = rng.choice(idx, size=min(200, len(idx)), replace=False)
            sub = raw[pick]
            vals = sub.data if hasattr(sub, "data") else np.asarray(sub).ravel()
            if len(vals) > 0 and (float(np.min(vals)) < 0 or float(np.mean(np.isclose(vals, np.round(vals)))) < 0.999):
                failures.append(f"CRITICAL donor_aware_qc_and_counts: non-integer/negative raw counts in sample '{sid}'.")
                break
    if assay_type.lower() == "10x_flex":
        if "probe_set_version" not in adata.uns:
            failures.append("CRITICAL donor_aware_qc_and_counts: 10x Flex requires adata.uns['probe_set_version'].")
    elif mt_col is None:
        failures.append(f"CRITICAL donor_aware_qc_and_counts: missing pct_mito/pct_counts_mt for {assay_type}.")

    # 3. Histology- & species-aware mutually exclusive lineage doublets (>= 2 UMIs)
    fmt = (lambda g: g.upper()) if species.lower() == "human" else (lambda g: g.capitalize())
    hist_markers = {"carcinoma": ["EPCAM"], "glioma": ["SOX2", "OLIG2"], "melanoma": ["MLANA", "PMEL"], "sarcoma": ["COL1A1", "PDGFRA"], "heme": []}
    pairs = [("PTPRC", m) for m in hist_markers.get(histology.lower(), [])] + [("CD3D", "CD68"), ("CD3D", "MS4A1")]
    if "counts" in adata.layers:
        raw = adata.layers["counts"]
        for g1, g2 in pairs:
            k1, k2 = fmt(g1), fmt(g2)
            if k1 in adata.var_names and k2 in adata.var_names:
                v1 = np.asarray(raw[:, adata.var_names.get_loc(k1)].todense()).ravel() if hasattr(raw, "todense") else raw[:, adata.var_names.get_loc(k1)]
                v2 = np.asarray(raw[:, adata.var_names.get_loc(k2)].todense()).ravel() if hasattr(raw, "todense") else raw[:, adata.var_names.get_loc(k2)]
                coexpr = float(np.mean((v1 >= 2) & (v2 >= 2)))
                if coexpr >= 0.01:
                    failures.append(f"CRITICAL ambient_doublet_provenance: {k1}+{k2}+ (>=2 UMIs)={coexpr:.2%} (>= 1.0%).")

    # 4. Non-circular scIB benchmark (mandatory when n_batches > 1)
    if batch_col in obs and obs[batch_col].nunique() > 1:
        req_cols = {"method", "batch_score", "bio_score", "isolated_label_f1", "total_score"}
        if scib_df is None or not req_cols.issubset(scib_df.columns):
            failures.append("CRITICAL integration_scib_noncircular: non-null scib_df with isolated_label_f1 required.")
        else:
            if not bool(adata.uns.get("scib_pre_integration_labels", False)):
                failures.append("CRITICAL integration_scib_noncircular: scIB must use pre-integration per-sample labels (anti-leakage).")
            unint = scib_df.loc[scib_df["method"] == "unintegrated"].iloc[0]
            best = scib_df.loc[scib_df["method"] != "unintegrated"].sort_values("total_score", ascending=False).iloc[0]
            if best["batch_score"] <= unint["batch_score"]:
                failures.append("CRITICAL integration_scib_noncircular: integration failed to improve batch_score.")
            if best["bio_score"] < unint["bio_score"] - 0.05:
                failures.append(f"CRITICAL integration_scib_noncircular: bio_score drop={unint['bio_score']-best['bio_score']:.3f} (> 0.05).")
            if float(best["isolated_label_f1"]) < 0.50:
                failures.append(f"CRITICAL integration_scib_noncircular: isolated_label_f1={best['isolated_label_f1']:.3f} (< 0.50).")
        if not is_paired_longitudinal and adata.uns.get("integration_batch_key") == sample_col:
            failures.append("CRITICAL integration_scib_noncircular: integrating nested sample_id in unpaired cohort erases condition signal.")

    # 5. Mandatory per-cell-type patient-level pseudobulk DGE & anti-collinearity gates
    if run_condition_deg:
        banned = {"wilcoxon", "t-test", "findmarkers", "rank_genes_groups", "cell_level", "mast", "logreg", "negbinom", "deseq2_cells"}
        if any(b in deg_method.lower() for b in banned):
            failures.append(f"CRITICAL pseudobulk_anti_pseudorep: banned cell-level method '{deg_method}'.")
        if pb_meta_df is None or pb_deg_df is None or not isinstance(n_tested_genes_by_ct, dict):
            failures.append("CRITICAL pseudobulk_anti_pseudorep: pb_meta_df, pb_deg_df, and n_tested_genes_by_ct cannot be None.")
        else:
            fdr_col = "padj" if "padj" in pb_deg_df.columns else ("fdr" if "fdr" in pb_deg_df.columns else None)
            if fdr_col is None or "p_value" not in pb_deg_df.columns or celltype_col not in pb_deg_df.columns:
                failures.append("CRITICAL pseudobulk_anti_pseudorep: pb_deg_df requires cell_type, p_value, and padj/fdr.")
            for ct, m_ct in pb_meta_df.groupby(celltype_col):
                if "n_cells" not in m_ct.columns or int(m_ct["n_cells"].min()) < min_cells_per_pb:
                    failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: profile with < {min_cells_per_pb} cells.")
                d_per_cond = m_ct.groupby(condition_col)[patient_col].nunique()
                if len(d_per_cond) < 2 or int(d_per_cond.min()) < min_donors_per_group:
                    failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: min donors/group={d_per_cond.min() if len(d_per_cond) else 0} < {min_donors_per_group}.")
                if not mixed_effects_patient_random and m_ct.duplicated(subset=[patient_col, condition_col]).any():
                    failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: multiple biopsies/lanes per (patient, condition) without mixed-effects.")
                # Per-cell-type single-donor dominance (<= 65%) & n_cells balance (> 3x)
                for cond, g in m_ct.groupby(condition_col):
                    if float(g.groupby(patient_col)["n_cells"].sum().max() / max(g["n_cells"].sum(), 1)) > 0.65:
                        warnings.append(f"WARN donor_dominance [{ct}/{cond}]: single donor > 65% of cells.")
                med_cells = m_ct.groupby(condition_col)["n_cells"].median()
                if len(med_cells) >= 2 and float(med_cells.max() / max(med_cells.min(), 1)) > 3.0:
                    warnings.append(f"WARN cell_count_imbalance [{ct}]: median n_cells ratio > 3x; run downsampled sensitivity.")
                # Full-rank, VIF <= 10, and tightened Cramer's V (< 0.70 CRITICAL, 0.50-0.70 WARN)
                if batch_col in m_ct.columns and m_ct[batch_col].nunique() > 1:
                    X_des = pd.get_dummies(m_ct[[batch_col, condition_col]].astype(str), drop_first=True, dtype=float)
                    X_des.insert(0, "intercept", 1.0)
                    if np.linalg.matrix_rank(X_des.values) < X_des.shape[1]:
                        failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: rank-deficient design matrix.")
                    elif X_des.shape[1] > 2:
                        max_vif = max(variance_inflation_factor(X_des.values, i) for i in range(1, X_des.shape[1]))
                        if max_vif > 10.0:
                            failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: severe collinearity VIF={max_vif:.1f} (> 10).")
                    ctab = pd.crosstab(m_ct[batch_col].astype(str), m_ct[condition_col].astype(str))
                    chi2 = stats.chi2_contingency(ctab)[0]
                    v = float(np.sqrt(chi2 / (len(m_ct) * max(min(ctab.shape) - 1, 1))))
                    if v >= 0.70:
                        failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: batch-condition Cramer's V={v:.3f} (>= 0.70).")
                    elif v >= 0.50:
                        warnings.append(f"WARN batch_collinearity [{ct}]: Cramer's V={v:.3f} (0.50-0.70); run within-batch sensitivity.")
                # Per-cell-type full-table completeness + exact BH-FDR recomputation
                d_ct = pb_deg_df[pb_deg_df[celltype_col] == ct]
                if ct not in n_tested_genes_by_ct or len(d_ct) != int(n_tested_genes_by_ct[ct]):
                    failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: DEG rows ({len(d_ct)}) != tested genes ({n_tested_genes_by_ct.get(ct)}).")
                if fdr_col and "p_value" in d_ct.columns:
                    valid = d_ct[["p_value", fdr_col]].dropna()
                    if len(valid) > 0:
                        bh_exp = multipletests(valid["p_value"].values, method="fdr_bh")[1]
                        if float(np.max(np.abs(valid[fdr_col].values - bh_exp))) >= 1e-4:
                            failures.append(f"CRITICAL pseudobulk_anti_pseudorep [{ct}]: FDR deviates from exact BH-FDR (>= 1e-4).")

    assert not failures, "SCRNA RIGOR AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings, "base_audit": base}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Radiation-Induced Necrosis, Differential Ambient Subtraction & Dissociation Stress:** Post-RT biopsies (especially SBRT/SRS) exhibit elevated lysis (`rho` `0.15–0.35` post-RT vs. `~0.05` pre-RT), which can cause `SoupX`/`CellBender` to differentially subtract ubiquitous/interferon transcripts and induce artificial DEGs. **Protocol:** Log `CellBender` ELBO convergence or `SoupX(roundToInt=TRUE)`; test `rho` vs. `condition` (if `p < 0.05` or max `rho > 0.20`, require raw-vs-decontaminated pseudobulk Spearman $r \ge 0.90$ and zero tissue-ambient marker enrichment in immune DEGs); score dissociation stress (`FOS`/`JUN`/`HSPA1A`/`HSP90AA1`/`DUSP1`, flag `z > 2.0`, test condition confounding `p < 0.05`).
2. **Assay Heterogeneity — Fresh scRNA vs. Frozen snRNA vs. 10x Flex (FFPE):** Brain/DMG cohorts (`PMC12994606`) use snRNA-seq; archival RT cohorts increasingly use **10x Flex**. **Protocol:** Never apply `--include-introns=true` or standard `pct_mt` cutoffs to 10x Flex (probe-based exonic capture with minimal MT probes; log probe-set version, probe-barcode ambient swaps, and multi-mapping probes). Enforce `pct_mt <= 5%` for snRNA-seq; exempt low-RNA granulocytes/neutrophils (`nGenes >= 100`, `nUMI >= 250`) when myeloid/neutrophils are studied; adjust for `assay_type` in `scVI` and pseudobulk models whenever assays are combined.
3. **CHIP, Therapy-Related `PPM1D`/`TP53`, Mosaic LOY & Constitutional ROH Traps:** Older and post-RT/chemo oncology patients frequently carry clonal hematopoiesis (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `JAK2`) and mosaic chromosomal alterations—especially **Loss of Y (LOY)** in infiltrating male T/myeloid cells—plus constitutional germline CNVs and long **runs of homozygosity (ROH)**. **Protocol:** Filter `SComatic`/`Vartrix` somatic calls against matched normal/germline DNA; **never** classify `PTPRC+` immune cells as malignant based on CHIP loci; exclude chrY and outlier aneuploid immune cells from diploid CNV baselines; verify `Numbat` LOH blocks are absent in diploid TME to exclude constitutional ROH.
4. **Inter-Patient Malignant Heterogeneity vs. Shared TME Integration:** Non-malignant TME cells share cross-patient states and should be design-appropriately integrated (paired: `patient_id`/`batch_id`; unpaired: technical `batch_id`/`chemistry` only). **Malignant cells carry private somatic CNVs**—never force malignant cells across patients into one Harmony/scVI blob; instead extract shared RT-response programs via **per-patient cNMF/NMF metaprograms**.
5. **Diploid / CN-Quiet Tumors & Proliferating Normal Cells:** Pediatric CNS tumors (e.g., some DMG), MSI-H tumors, and hematologic malignancies can be near-diploid, whereas normal cycling cells (`MKI67+`) can trigger false expression-based CNVs. **Protocol:** Use allele-aware `Numbat` (`PMC12994606`) + germline-filtered somatic mutations (`Vartrix`/`SComatic`); validate CNV FPR (`< 2.0%`) on **lineage-matched diploid normal parenchymal cells** (not solely T cells subtracted from themselves).
6. **Paired Pre-/Post-RT Longitudinal Biopsies, Cell-Count Imbalance & Compositional Closure:** Radiation tumor-kill causes 5–30× `n_cells` shifts and inflates apparent immune *percentages* via compositional closure. **Protocol:** Verify paired genotype identity (`IBS > 0.85`); model paired or multi-biopsy pseudobulk via `variancePartition::dream` (`~ timepoint + sex + batch + (1|patient_id)`); run cell-downsampled sensitivity whenever median `n_cells` ratio `> 3×` or `p < 0.05` (Spearman $r \ge 0.85$); test abundance via **`scCODA` across `>= 3` invariant references** (or `crumblr + dream` / `miloR` + `glmmTMB` random effects) plus within-`CD45+` re-normalization.
7. **Clonotype, Sex, Dose, & Biopsy-Timing Confounders:** Mask `IGHV*`/`IGKV*`/`IGLV*`/`TRAV*`/`TRBV*` from HVGs prior to immune clustering (`PMC13720956`); enforce `100%` diploid sex-metadata match and include `sex` in cross-patient DGE; record `EQD2`, fractionation (conventional vs. SBRT/SRS), biopsy-to-RT interval (acute `< 72 h` DDR/cGAS-STING vs. subacute `1–4 wk` priming vs. late fibrosis), and concurrent systemic agents.

---

## 6. Publication Figure & Methods Reporting Checklist

Designed to satisfy *Nature Medicine*, *Cancer Cell*, and *Nature Biotechnology* peer review and close the empirical corpus gaps (21.4% MTC, 5.4% batch correction, 16.1% code/data availability).

### Methods Section (Mandatory Disclosures)
- [ ] Reference genome build & annotation release (e.g., `GRCh38`, GENCODE v44), `CellRanger >= 8/9` / `STARsolo` version, `--include-introns` setting (or **10x Flex probe-set version** & multi-mapping probe rule), and pinned package versions (`CellBender`/`SoupX`, `scDblFinder`/`SOLO`/`vaeda`, `scVI`/`Harmony`, `scib-metrics`, `Numbat`/`inferCNV`, `DESeq2`/`edgeR`/`dream`/`nebula`, `scCODA`/`crumblr`/`miloR`).
- [ ] Per-sample ambient `rho`, `CellBender` ELBO convergence or `SoupX(roundToInt=TRUE)`, `rho`-vs-`condition` audit, per-library doublet rates, histology-/species-aware exclusive-marker rates (`>= 2` UMIs), donor-aware MAD QC + neutrophil exemption rules, lineage attrition audit, and dissociation-stress (`z > 2.0`) test.
- [ ] HVG rule, excluded clonotype genes (`PMC13720956`), PCA rank criterion (Horn/Marchenko-Pastur/`>= 80%`), integration batch key justification (paired vs. unpaired), and **non-circular `scIB` scores** (using fixed pre-integration labels, including `isolated_label_f1`).
- [ ] Annotation reference provenance, `countsplit`/`clusterpval` or descriptive marker thresholds (`pct_in >= 25%`, `log2FC >= 1.0`, `AUROC >= 0.75`), stability metrics (`ARI >= 0.80`, Jaccard `>= 0.75`, `ROGUE >= 0.85`), CNV caller, chrY/CHIP/ROH exclusions, and lineage-matched diploid normal FPR (`< 2.0%`).
- [ ] Pseudobulk rules (`min_cells`, `min_donors >= 3/group/cell_type`, `max_donor_share <= 65%`), exact design formula (`sex`, `batch`, `(1|patient_id)`), rank/`VIF`/`Cramer's V`, LFC shrinkage, exact `padj = NA` counts, donor-permutation $\lambda_{\text{GC}}$, downsampled/ambient sensitivity results, and multi-reference `scCODA`/`crumblr`/`miloR` compositional model.

### Required Figures (Main & Extended Data)
- [ ] **QC, Ambient & Attrition Diagnostics (Extended Data):** Per-sample `nUMI`, `nGenes`, `pct_mt` (where applicable), `rho` vs. `condition`, per-library doublet rates, dissociation stress (`z > 2.0`), and lineage-level QC attrition plot.
- [ ] **Integration & Non-Circular `scIB` Benchmark (Extended Data):** Pre- vs. post-integration UMAPs colored by `patient_id`, `batch_id`, `condition`, and `pre_int_label`, paired with a `scIB` summary chart (`Batch`, `Bio`, `Isolated Label F1`, `Total`).
- [ ] **Annotation & CHIP/LOY-Safe Malignant Verification (Main + Extended Data):** Canonical marker dotplot (`>= 2–3` markers/type) + `Numbat`/`inferCNV` genome-wide CNV/BAF heatmap contrasting lineage-matched diploid normals against malignant clones (annotating parenchymal FPR and chrY exclusion).
- [ ] **Patient-Level Pseudobulk DGE & Donor-Level Composition (Main):** Pseudobulk volcano/MA plot (X = shrunken LFC, Y = `-log10(BH-FDR)`, annotating `n_donors` and median `n_cells/donor`), paired patient trajectory plots, raw-vs-decontaminated / downsampled sensitivity scatters, and `scCODA`/`crumblr`/`miloR` abundance plots with **individual donor points** (never stacked bar charts alone).

### Data, Code & Verifier Artifacts (Mandatory for Top-Journal Submission)
- [ ] Raw FASTQs + raw/filtered count matrices + annotated `.h5ad` / Seurat v5 `.rds` (raw integer counts in `layers["counts"]` / `LayerData(..., layer="counts")`) deposited in GEO/CELLxGENE/Zenodo/dbGaP.
- [ ] **Donor-level clinical & technical metadata table** (`patient_id`, `sex`, `age`, `treatment_arm`/`timepoint`, `lesion_id`, ischemia/dissociation time, pre-capture viability %, 10x chemistry / Flex probe-set version, `batch_id`, `rho`, doublet rate).
- [ ] **Per-donor × cell-type cell-count matrix** (supplementary CSV/TSV enabling independent reproduction of pseudobulk and compositional models).
- [ ] Complete pseudobulk DEG tables per cell type covering **all tested genes** (`gene_symbol`, `cell_type`, `n_donors_ctrl`, `n_donors_trt`, `median_cells_per_donor`, `baseMean`, raw LFC, shrunken LFC, `lfcSE`, `stat`, `p_value`, `padj`) + pinned environment (`conda.yml`/`renv.lock`/Docker), fixed seeds, and saved `verify.py` + `run_scrna_rigor_audit` JSON PASS report.

---

## Red-Team Hardening Notes

Summary of v2.0.0 methodological and anti-bypass upgrades following *Nature Medicine* / *Nature Methods* red-team review:
1. **Non-Circular `scIB`, Paired-vs-Unpaired Integration & Selective-Inference Guardrails:** Mandated fixed pre-integration per-sample labels (held out from `scANVI`) for `scIB` and enforced `isolated_label_f1 >= 0.50` inside `run_scrna_rigor_audit`; prohibited integrating nested `sample_id` in unpaired cohorts (separating paired longitudinal vs. unpaired technical-batch designs); and banned post-clustering Wilcoxon double-dipping p-values unless using `countsplit`/`clusterpval` (otherwise restricting to descriptive `AUROC >= 0.75`, `log2FC >= 1.0`, `pct_in >= 25%`).
2. **Hierarchical Anti-Pseudoreplication & Anti-Bypass Verifier Unification:** Closed all `verify.py` v1 drift and bypass loopholes by requiring non-null provenance dicts (`ambient_qc`, `doublet_qc`, `cnv_qc`), banning `None`-skipping of `scib_df`/`pb_meta_df`/`pb_deg_df`, bridging `pct_mito`/`pct_counts_mt`, expanding banned cell-level methods (`mast`, `logreg`, `negbinom`, `deseq2_cells`), checking integer counts stratified across all samples, enforcing per-cell-type `>= 3` donors/condition (`CRITICAL`), `<= 1` row per `(patient_id, condition)` for fixed effects, full-rank + `VIF <= 10` + tightened `Cramer's V < 0.70` (`WARN` `0.50–0.70`), per-cell-type full-table length vs. `n_tested_genes`, and explicit prohibition on spatial colocalization claims from dissociated scRNA-seq L-R scores.
3. **CHIP/LOY/ROH-Safe Malignant Inference & Histology/Species-Aware Doublets:** Added matched-normal/germline filtering for `SComatic`/`Vartrix`, banned calling malignancy from CHIP loci (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `JAK2`) in `PTPRC+` immune cells, excluded chrY (mosaic LOY) and mCA immune outliers from diploid baselines, required constitutional ROH checks in `Numbat`, upgraded CNV specificity validation to lineage-matched diploid normal parenchymal cells (or allele-specific BAF/stromal controls), and parameterized histology- and species-aware exclusive lineage pairs (`PTPRC` vs. `EPCAM`/`SOX2`/`MLANA`/`COL1A1`, plus `CD3D` vs. `CD68`/`MS4A1`) at `>= 2` UMIs.
4. **Ambient-Subtraction, Cell-Count Imbalance & Compositional Fragility Controls:** Mandated `CellBender` ELBO convergence logging, `SoupX(roundToInt=TRUE)`, and `rho`-vs-`condition` sensitivity checks (Spearman $r \ge 0.90$); restored per-cell-type single-donor dominance auditing (`<= 65%`) and `> 3×` median `n_cells` downsampled sensitivity checks (Spearman $r \ge 0.85$); and hardened compositional inference (`scCODA` across `>= 3` invariant references, `crumblr + dream`, `miloR` + `glmmTMB` random effects with spatial-FDR).
5. **Quantified Cutoffs, 2026 Assay/Tooling Modernization & Reporting Completeness:** Replaced every qualitative heuristic with hard cutoffs (lineage QC attrition `> 50%` or `OR > 3, FDR < 0.05`; neutrophil low-RNA exemption; Horn/Marchenko-Pastur/`>= 80%` PCA; `ARI >= 0.80`/Jaccard `>= 0.75`/`ROGUE >= 0.85`; dissociation stress `z > 2.0`; `100%` diploid genetic sex concordance + `sex` DGE covariate); updated to Seurat v5 `JoinLayers()`/`LayerData()`, `CellRanger >= 8/9`, distinct **10x Flex** probe-based QC rules, `scDblFinder`/`SOLO`/`vaeda`, and `nebula`/`glmGamPoi`/`miloDE`; clarified `RELION`/`cryoSPARC` as corpus-clustering contaminants; and added mandatory donor metadata and per-donor × cell-type cell-count tables.
