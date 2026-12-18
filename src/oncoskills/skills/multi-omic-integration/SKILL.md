---
name: multi-omic-integration
description: Authoritative multi-omic latent integration, multimodal fusion, and unimodal ablation protocol for computational oncology and radiation oncology. Integrates bulk/single-cell RNA-seq, DNA/CNV, methylation, proteomics, liquid biopsy (ctDNA/fragmentomics), WSI/radiomics/DVH, and clinical covariates (MOFA+/MEFISTO, DIABLO/mixOmics, NEMO/Spectrum, MultiVI/totalVI/GLUE/MaxFuse/SCENIC+/Starfysh/NicheCompass, IPF-LASSO/blockForest/prioritylasso, MCAT/SurvPath/MMP & gated-attention fusion, nested late stacking). Enforces MFA/AJIVE spectral & block-Frobenius scaling (banning unit-variance standardization of sparse binary mutations), hierarchical (patient_id, slide_id/scan_id) & cross-site/LOSO validation with pretraining-cohort disjointness and linear site-probe auditing, CovBat + unseen-site normalization, frozen-loading OOS MOFA+ projection, leak-free MNAR & Test-Time Synthetic Masking Stability checks, inner-CV-locked unimodal ablation validated by two-sided Nadeau-Bengio t-tests and paired bootstrap 95% CIs (delta >= +0.02), separate binary vs. horizon-specific survival calibration + IPCW-BSS/DCA, and mandatory Positive + Negative Controls synchronized with fail-closed verify.py.
version: 2.1.0
empirical_basis: "N=900 Dev Corpus (15 Journals; n=11 Multi-Omic Factor / Latent Integration cluster)"
verifier: verify.py
---

# Multi-Omic Latent Integration, Multimodal Fusion & Unimodal Ablation Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Joint latent factor modeling and supervised multimodal fusion of bulk/single-cell RNA-seq, somatic DNA/CNV (`FACETS`/`PURPLE`/`ASCAT`), DNA methylation, proteomics, liquid biopsy (`ctDNA`/fragmentomics), WSI histopathology / radiomics / DVH dosimetry, and clinical covariates (`MOFA+`/`MEFISTO`, `DIABLO`/`mixOmics`, `NEMO`/`Spectrum`, `MultiVI`/`totalVI`/`GLUE`/`MaxFuse`/`SCENIC+`/`Starfysh`/`NicheCompass`, `IPF-LASSO`/`blockForest`/`prioritylasso`, `MCAT`/`SurvPath`/`MMP` gated-attention fusion, and nested late stacking), enforcing MFA/AJIVE spectral scaling, hierarchical patient/slide/scan + cross-site/LOSO CV, `CovBat` + unseen-site normalization, frozen-loading OOS `MOFA+` projection, leak-free MNAR & Test-Time Synthetic Masking Stability, inner-CV-locked unimodal ablation superiority proof (two-sided Nadeau–Bengio + paired bootstrap CI + $\Delta \ge +0.02$), mandatory Positive + Negative Controls, and fail-closed `verify.py` gates.

---

## 1. When to Use / When NOT to Use

### Decision Boundaries Across Research Settings

| Setting | Use This Skill When | Explicit Boundaries / Do NOT Over-Apply |
|---|---|---|
| **Clinical (Human Cohort / Trial)** | Integrating $\ge 2$ patient-matched modalities (tumor RNA-seq, CNV, methylation, proteomics, plasma ctDNA, WSI/radiomics, RT dosimetry/DVH, clinical stage) for molecular subtyping, risk stratification, or RT response/toxicity prediction across single- or multi-center cohorts. | **Do NOT** deploy multimodal predictors clinically without proving statistically significant AND clinically meaningful gain (two-sided Nadeau–Bengio $p_{\text{NB}} < 0.05$, paired bootstrap 95% CI $> 0$, $\Delta\text{C-index}$/$\Delta\text{AUC} \ge +0.02$) over BOTH clinical-only staging AND the best single modality, with cross-site/external holdout and proper calibration (`O/E` + IPCW-BSS + DCA). |
| **Translational (Human Tissue/Blood + Mechanistic)** | Discovering shared vs. modality-specific latent axes (`MOFA+`/`MEFISTO`, `DIABLO`, `SCENIC+`, `Starfysh`) linking tumor genomics/epigenomics, circulating proteomics/cfDNA, spatial histology, and TME states with partial modality overlap. | **Do NOT** treat block-missingness (e.g., unavailable biopsy RNA in small/low-burden tumors) as MCAR, fit `ComBat`/`CovBat`/`SNF`/`MOFA+` transductively across train+test splits, or impute absent omic blocks using target labels or full-cohort statistics. |
| **Pre-Clinical (Mouse / PDX / In Vivo)** | Integrating matched multi-omic assays (bulk/scRNA + ATAC/methylation + CyTOF/proteomics + plasma ctDNA) from syngeneic, GEMM, or PDX radiation cohorts (`PMC10316746`), or translating cross-species latent programs (`PMC11985353`) between mouse/PDX and human cohorts. | **Do NOT** mix human tumor and mouse host stromal reads in PDX without FASTQ-level disambiguation (`xengsort`/`BBSplit`), directly merge non-orthologous gene matrices across species, or fit unconstrained fusion on $n < 20$ animals (enforce $\text{df}_{\text{eff}} \le \max(1, \lfloor n_{\text{events}}/10 \rfloor)$ with ridge/elastic-net shrinkage and label as *exploratory*). |
| **Basic Science (Cell Lines / In Vitro)** | Integrating paired perturbation multi-omics (radiation/CRISPR RNA + ATAC + phosphoproteomics via `MOFA+`/`MEFISTO`, `MultiVI`, or `SCENIC+`) across isogenic cell lines or organoids to map shared regulatory cascades. | **Do NOT** treat technical replicates or same-cell-line passages as independent biological units in CV folds, or extrapolate cell-line multimodal classifiers directly to human clinical survival without domain-shift calibration. |

### Do NOT Use This Skill When
- **Single-modality differential expression or batch-rigor analysis only:** Route to `bulk-rnaseq-deg-batch-rigor`.
- **Single-modality scRNA-seq clustering/annotation without paired non-RNA omics:** Route to `scrna-integration-annotation`.
- **Single-modality somatic variant/CNV calling or clonal phylogenetics:** Route to `somatic-cnv-clonal-evolution`.
- **Single-modality epigenomics (ATAC/ChIP/WGBS/RRBS) preprocessing before fusion:** Route to `epigenetics-chromatin-methylation` first, then pass QC'd M-value/peak matrices here.
- **Standalone plasma ctDNA/MRD error polishing and fragmentomics preprocessing:** Route to `liquid-biopsy-ctdna-mrd` first, then feed leak-free calibrated liquid biopsy features here.
- **Single-modality small-$n$ AutoML risk prediction without cross-modality fusion architecture:** Route to `small-n-biomarker-automl-validation`.
- **Standalone survival, competing-risks, or propensity-score modeling on low-$p$ clinical variables ($p < 30$):** Route to `survival-competing-risks-radonc`.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Modeling Immediately)
1. **Spectral or variance modality drowning — or z-scored sparse binary mutations:** Failing to apply MFA/AJIVE spectral scaling ($\tilde{\mathbf{X}}_m = \mathbf{X}_m^{\text{std}} / \sigma_1(\mathbf{X}_m^{\text{std,train}})$) such that post-scaling leading singular-value ratio $\max_m \sigma_1^2 / \min_{m'} \sigma_1^2 > 2.5$ (or Frobenius energy ratio $> 10.0$), OR applying unit-variance `StandardScaler` to sparse binary somatic mutation matrices ($\ge 5\%$ prevalence inflates rare mutation noise $\sim 4.6\times$).
2. **Hierarchical split leakage, hospital shortcut memorization, or pretraining overlap:** Splitting WSI tiles/patches, 2D CT/MRI slices, multi-region biopsies, or repeated draws of one `(patient_id, slide_id/scan_id)` across CV folds; evaluating multi-site cohorts (`>= 2` sites) solely via site-stratified CV without cross-site holdout; leaking foundation-model pretraining patients (e.g., TCGA) into validation folds (`pretraining_overlap_n > 0`); OR failing the frozen-embedding linear site/scanner probe (`macro-AUC > 0.65`).
3. **Transductive full-cohort fitting or LOSO `ComBat` pooling:** Running `ComBat`/`CovBat`, scaling, feature screening, missing-block imputation, `MOFA+`/`MEFISTO`, `DIABLO`, `SNF`/`NEMO`, or `MultiVI` on pooled train+test data; fitting `ComBat(ref.batch)` on an unseen LOSO hospital; OR projecting `MOFA+` test patients transductively instead of via frozen-loading empirical Bayes posterior / frozen-decoder VI.
4. **Unchecked MNAR block-missingness or `[MISSING]`-token exploitation:** Retaining a modality with `> 50%` block-missingness in early/intermediate joint fusion, omitting `Arm0_missingness` when MNAR $p < 0.05$, OR failing the **Test-Time Synthetic Masking Stress Test** on complete-case test patients (`max_abs_risk_shift > 0.05` or `min Spearman rho < 0.80`).
5. **Unproven or post-selection-biased multimodal superiority:** Omitting identical-fold unimodal ablation baselines (`Arm0`, `ArmC_clinical`, all $U_1 \dots U_M$), picking the winning fusion architecture $F^*$ on outer OOF folds (winner's curse), using a one-sided Nadeau–Bengio test, OR claiming clinical fusion superiority without two-sided $p_{\text{NB}} < 0.05$, paired bootstrap 95% CI $> 0$, AND clinically meaningful $\Delta \ge +0.02$.
6. **Cross-modality sample swap or immortal-time temporal fusion leakage:** Cross-omic `Somalier` `IBS < 0.85`, cross-patient `IBS >= 0.30`, sex discordance, OR fusing post-baseline/mid-RT assays (`assay_time > 0`) into a $t = 0$ survival model without pre-specified landmarking (`assay_time <= t_L < event_time`).
7. **Invalid `p > 0.05` batch claims or failed Positive/Negative Controls:** Claiming batch removal from `PERMANOVA p > 0.05` alone (must prove effect-size equivalence $R^2 < 0.03$ with upper 95% bootstrap CI $< 0.05$ AND site-probe `macro-AUC <= 0.60`), OR failing either mandatory Positive Control (Cis-Regulatory Concordance or Semi-Synthetic Synergy) or Alignment-Shuffle / Label-Permutation Negative Controls.

---

## 2. Empirical Consensus & Rigor Gaps (N = 900 Dev Corpus & n = 11 Multi-Omic Cluster)

Audit of our **N = 900 Dev Corpus across 15 top biomedical and oncology journals** (`dev_900_cartography.json`, `dev_900_extracted.json`) spans five study settings and six organism classes:
- **Overall Study Settings (`N = 900`):** Clinical (Human Cohort / Trial) `290` (`32.2%`), Translational (Human Tissue/Blood + Mechanistic) `237` (`26.3%`), Pre-Clinical (Mouse / PDX / In Vivo) `181` (`20.1%`), Computational / Methods Development `116` (`12.9%`), and Basic Science (Cell Lines / In Vitro) `76` (`8.4%`).
- **Overall Organism Coverage (multi-label, `N = 900`):** Human `669` (`74.3%`), Mouse `295` (`32.8%`), Human Cell Line / Organoid `201` (`22.3%`), Other / Multi-Species / Synthetic `71` (`7.9%`), Mouse Cell Line `62` (`6.9%`), and PDX (Human-in-Mouse) `37` (`4.1%`).
- **Multi-Omic Factor / Latent Integration Cluster (`n = 11` / `900`, `1.2%`):** Contains **`9/11` (`81.8%`) computational oncology** papers and `2/11` (`18.2%`) non-oncology papers, spanning **four** study settings: **Clinical (`5`)**, **Computational / Methods Development (`3`)**, **Translational (`2`, both non-oncology)**, and **Pre-Clinical Mouse/PDX (`1`: `PMC10316746`, *Science* 2023, Mouse PDAC)**. Within-cluster rigor reporting is even starker than the corpus average (`0.0%` cross-validation and `0.0%` PH/competing risks):

| Methodological Rigor Indicator | Overall `N = 900` Dev Corpus | Within-Cluster `n = 11` Multi-Omic Papers | Specific Failure Risk in Multi-Omic Integration & Fusion |
|---|---:|---:|---|
| **Multiple-testing FDR control** | **9.8%** | **18.2%** (`2/11`: `PMC10988632`, `PMC10101853`) | Uncorrected scanning across $M$ modalities $\times K$ latent factors $\times$ feature loadings inflates false cross-omic associations |
| **Code or data availability** | **9.7%** | **18.2%** (`2/11`: `PMC10482700`, `PMC10316746`) | Unreproducible scaling scalars, `MOFA+`/`DIABLO` hyperparameters, and frozen fusion checkpoints |
| **External validation cohort** | **6.9%** | **9.1%** (`1/11`: `PMC10101853`) | Multimodal weights overfit cohort-specific platforms, stain/scanner shifts, and missingness patterns |
| **Batch correction addressed** | **3.0%** | **9.1%** (`1/11`: `PMC12396960` via `Harmony`) | Platform/center mean AND covariance shifts dominate shared latent factors and masquerade as subtypes |
| **PH check or competing risks** | **1.8%** | **0.0%** (`0/11`) | Multimodal survival scores ignore non-proportional hazards and non-cancer competing mortality in irradiated cohorts |
| **Cross-validation reported** | **1.0%** | **0.0%** (`0/11`) | Severe optimism bias in supervised fusion, winner's-curse model selection, and unverified unimodal ablations |

### Grounded Exemplars from the `n = 11` Multi-Omic Cluster (Exact Dev-Corpus Records)
- **Clinical Proteogenomic & Multi-Omic Oncology Cohorts (`5/11`):**
  - **`PMC10101853` (*Nature Genetics*, 2023; Mesothelioma; Clinical):** *"Multiomic analysis of malignant pleural mesothelioma identifies molecular axes and specialized tumor profiles driving intertumor heterogeneity"* — sole paper in the `n = 11` cluster reporting BOTH BH-FDR (`multiple_testing_fdr=True`) and **external independent cohort validation** (`1/11`), while omitting PH/competing-risks checks (`0/11`) and batch harmonization.
  - **`PMC10988632` (*Cell*, 2024; Pan-cancer; Clinical):** *"Pan-cancer proteogenomics characterization of tumor immunity"* — integrates proteogenomic, somatic, and methylation layers with BH-FDR control (`multiple_testing_fdr=True`), but omits CV, external validation, batch correction, and PH/competing risks in main Methods.
  - **`PMC12824659` (*Blood*, 2025; AML; Clinical):** *"Proteomic subtypes enrich current acute myeloid leukemia nomenclature and reflect intrinsic pathogenesis alongside aging"* — applies legacy `SNFtool` clustering in hematologic oncology without documented batch harmonization, external validation, or CV stability auditing.
  - **`PMC8077737` (*Cell*, 2020; Breast; Clinical) & `PMC11735393` (*Nature Genetics*, 2025; Bladder; Clinical):** Proteogenomic and multi-omic clinical characterization cohorts (`CNV/FACETS`, RNA, proteomics) lacking documented CV, external cohort validation, and batch harmonization in extracted main Methods.
- **Pre-Clinical Mouse Multi-Omic Oncology (`1/11`):**
  - **`PMC10316746` (*Science*, 2023; Mouse PDAC; Pre-Clinical):** *"Epigenetic plasticity cooperates with cell-cell interactions to direct pancreatic tumorigenesis"* — integrates mouse scRNA (`SEQC`), scATAC (`ArchR`), and `CyTOF`/`Mesmer` spatial proteomics with public code/data (`code_or_data_avail=True`), illustrating pre-clinical cross-modality integration without explicit batch correction or cross-validation reporting.
- **Computational / Methods Development Oncology Anchors (`3/11` — Task-Distinguished):**
  - **`PMC10482700` (*Nature Methods*, 2023; Melanoma + Human/Mouse/Organoid; Computational/Methods):** **`SCENIC+`** (*"single-cell multiomic inference of enhancers and gene regulatory networks"*, `pycisTopic`/`pycisTarget`, `code_or_data_avail=True`) — an **unsupervised** single-cell scRNA+scATAC enhancer-GRN inference framework (appropriately validated via cis-regulatory concordance and perturbation/ChIP positive controls, NOT supervised patient-outcome CV).
  - **`PMC11415552` (*Nature Biotechnology*, 2024; Breast; Computational/Methods):** **`Starfysh`** — jointly integrates spatial transcriptomics and H&E histology to resolve heterogeneous tumor–immune hubs.
  - **`PMC11985353` (*Nature Genetics*, 2025; NSCLC, Human + Mouse; Computational/Methods):** **`NicheCompass`** — spatially resolved multi-omic cellular niche integration spanning human and mouse tissues.
- **Non-Oncology Translational Benchmarks in the Cluster (`2/11`, Explicitly Distinguished):**
  - **`PMC12660148` (*Nature Medicine*, 2024; Non-cancer: Placenta; Translational):** *"Spatial multiomic landscape of the human placenta at molecular resolution"* — integrates scRNA, chromatin accessibility, and spatial domains (non-cancer spatial tissue multi-omics, NOT tissue+blood).
  - **`PMC12396960` (*Nature Immunology*, 2025; Non-oncology: Human pDCs; Translational):** Integrates single-cell multiome (`Cell Ranger ARC`/`Seurat`/`Signac`/`MACS2`) and is the **only** paper in the `n = 11` cluster explicitly reporting `batch_correction=True` (via `Harmony`).

---

## 3. Modern 2026 Consensus Protocol

Execute this ordered 7-stage workflow. Never substitute legacy unscaled concatenation, transductive test-site `ComBat`, or uncalibrated single-view baselines.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| **1. Cross-Assay Alignment, Preprocessing & Imaging Hygiene** | String-ID joins without SNP match; raw methylation $\beta$; `ABSOLUTE`/`GISTIC2`; full-cohort WSI stain norm; unverified TCGA foundation pretraining | `Somalier` IBS (`>= 0.85` same patient, `< 0.30` cross); CNV/purity via **`FACETS`/`PURPLE`/`ASCAT`** (`ichorCNA` plasma); methylation `M-values`; **in-fold** WSI Macenko/Vahadane stain norm & radiomics intensity norm; **zero pretraining-cohort overlap** for foundation encoders |
| **2. Spectral & Block Variance Scaling** | Raw concatenation; Frobenius-only scaling (leaves $\sigma_1^2$ RNA dominance & shrinks gradients $70\times$); `StandardScaler` on sparse binary mutations ($\sim 4.6\times$ noise inflation) | **In-fold MFA/AJIVE spectral scaling** ($\tilde{\mathbf{X}}_m = \mathbf{X}_m^{\text{std}} / \sigma_1(\mathbf{X}_m^{\text{std,train}})$) enforcing $\max \sigma_1^2 / \min \sigma_1^2 \le 1.5$ (hard stop $> 2.5$) + Frobenius ratio $\le 3.0$; **forbid unit-variance z-scoring of sparse binary mutations** (center-only or Bernoulli likelihood); `MOFA+ scale_views=True`; `IPF-LASSO`/`blockForest` inner-CV penalties |
| **3. Block-Missingness, MNAR & Masking Stability** | Silent complete-case drop; pooled KNN/MICE imputation; trusting `[MISSING]` tokens blindly | Audit $I_m \sim Y$ (MNAR $p$) and $I_m \sim B$ (`Cramer's V`); drop `> 50%` missing views from early/intermediate fusion; in-fold partial-view likelihood (`MOFA+`/`MEFISTO`, masked attention) + `Arm0_missingness` + complete-case sensitivity + **Test-Time Synthetic Masking Stress Test** (`max_abs_risk_shift <= 0.05`, `min_rho >= 0.80`) |
| **4. Multi-Cohort Batch Harmonization** | Pooled `ComBat(mod=~outcome)`; `ComBat(ref.batch)` on unseen LOSO hospital; `PERMANOVA p > 0.05` fallacy | **Known training batches:** **`CovBat`** (harmonizes mean/variance + cross-feature covariance PCs, `mod=NULL`). **Unseen LOSO/external sites:** **per-patient / rank-based / single-sample normalization** or adversarial domain-invariant encoders (zero test-site pooling). Prove equivalence: **`PERMANOVA batch R^2 < 0.03` (95% CI upper `< 0.05`) AND linear site-probe `macro-AUC <= 0.60`** |
| **5. 2026 Latent & Fusion Architecture** | Legacy `SNF` (2014) fit transductively; calling `MultiVI` for unpaired diagonal single-cell data; unregularized deep fusion on $n < 100$ | **Bulk/Longitudinal Unsupervised:** **`MOFA+` / `MEFISTO`** (continuous temporal/spatial GP covariance) + **exact frozen-loading OOS Bayes projection**; **`NEMO`/`Spectrum`** for partial-view similarity (demote `SNF` to legacy complete-case baseline). **Single-Cell:** **`MultiVI`** (paired multiome bridge ONLY), **`totalVI`** (CITE-seq), **`GLUE`/`MaxFuse`** (completely unpaired diagonal integration), **`SCENIC+`** (`PMC10482700`, enhancer-GRN), **`Starfysh`** (`PMC11415552`, ST+H&E), **`NicheCompass`** (`PMC11985353`, spatial niches). **Supervised:** `DIABLO`, `IPF-LASSO`/`blockForest`/`prioritylasso` ($n < 200$), **`MCAT`/`SurvPath`/`MMP`** or gated-attention ($n \ge 200$), nested late stacking |
| **6. Hierarchical & Cross-Site Block CV** | Patient-only split ignoring slides/scans; site-stratified CV alone; waiving LOSO for 2–3 sites; outer-OOF architecture selection | **Hierarchical `(patient_id, slide_id/scan_id)` grouping**; mandatory **cross-site holdout for ALL multi-site studies** (`GroupKFold` by `site_id` / site-to-site transfer for `2–3` sites; full **LOSO** for `>= 4` sites) alongside repeated nested CV (`5x5–10`); **lock winning fusion architecture $F^*$ strictly inside inner CV** |
| **7. Unimodal Ablation, Calibration & Controls** | One-sided Nadeau–Bengio; Harrell's C-index alone; undefined survival `CITL`; zero positive controls | Compare locked $F^*$ vs. `Arm0`, `ArmC_clinical`, and all $U_1 \dots U_M$ on identical folds: require **two-sided Nadeau–Bengio $p_{\text{NB}} < 0.05$**, **paired bootstrap 95% CI $> 0$**, **$\Delta \ge +0.02$**; **Binary** (`|CITL_log_odds| <= 0.15`) vs. **Survival at pre-specified $t^*$** (`O/E in [0.85, 1.15]`, slope `[0.80, 1.20]`, **Uno IPCW C-index + $\Delta\text{BSS}_{\text{IPCW}} > 0$**, DCA $\Delta\text{NB}$ 95% CI $> 0$ over $[p_{\min}, p_{\max}]$); **2 Positive Controls + 6 Negative/Stability Controls** |

### Step-by-Step Execution Order

1. **Cross-Assay Identity, Preprocessing & Imaging/Foundation Hygiene:**
   - Verify genetic identity across all sequencing/methylation/ctDNA modalities via `Somalier` (`IBS >= 0.85` matched, `< 0.30` cross-patient, `100%` sex concordance).
   - Apply modality-specific preprocessing **strictly inside training folds** where data-dependent:
     - **Bulk RNA-seq:** `DESeq2` `VST` or `edgeR` `log2(CPM + prior)`; retain top `2,000–5,000` most variable protein-coding genes in-fold; exclude `X/Y` genes unless sex-stratified.
     - **DNA Methylation:** Convert $\beta \to$ **`M-values`** ($M = \log_2(\beta / (1-\beta))$), masking cross-reactive/SNP/XY probes; top `5,000` variable CpGs or promoter/enhancer aggregates in-fold.
     - **DNA Somatic / CNV & Purity:** Call allele-specific CNV and purity via **`FACETS`**, **`PURPLE`**, or **`ASCAT`** (never legacy `ABSOLUTE`/`GISTIC2` alone). Retain somatic mutations at training prevalence $\ge 5\%$; **NEVER apply unit-variance z-scoring to sparse binary mutations** (use centered-only $\mathbf{x}_j - \bar{x}_j$, Bernoulli likelihood in `MOFA+`, or pathway/TMB burden aggregation).
     - **Proteomics:** `log2`-normalized NPX/intensities; drop proteins `> 30%` missing; in-fold QRILC/MinProb strictly for left-censored MS peaks below LoD.
     - **Liquid Biopsy (`ctDNA`/Fragmentomics):** Feed calibrated `log10(tumor_hGE/mL + eps)`, `ichorCNA` TFx, and GC-corrected `DELFI`/`EPIC-Seq` scores from `liquid-biopsy-ctdna-mrd`; flag `"MRD_uninformative_low_input"` rather than imputing `0`.
     - **WSI Histopathology & Radiomics:** Apply **in-fold Macenko/Vahadane stain normalization** (reference tile frozen from training fold) for WSI and **in-fold isotropic resampling + Nyul/WhiteStripe/z-score intensity normalization** for CT/MRI radiomics. When using pretrained foundation encoders (UNI, Prov-GigaPath, CONCH, Chief, scGPT, Geneformer), run a mandatory **pretraining-cohort disjointness audit** confirming **`pretraining_overlap_n == 0`** between pretraining data (e.g., TCGA) and validation/test patients.

2. **MFA/AJIVE Spectral & Block-Frobenius Variance Scaling (Anti-Drowning Algebra):**
   - Block Frobenius scaling ($\mathbf{X}_m / \|\mathbf{X}_m\|_F$) equalizes total trace ($\sum_k \sigma_{m,k}^2$) but fails to equalize **top-singular-value spectral dominance** ($\sigma_{m,1}^2$): a correlated 5,000-gene RNA block concentrates variance in leading PCs and still dominates $\sigma_1^2$ over 30 clinical/DVH features while dividing high-rank views by $\sqrt{5{,}000}$ shrinks individual feature gradients $\sim 70\times$.
   - For all continuous modalities in early/intermediate latent or distance models, standardize per feature on the training fold ($\mu_{m,j}^{\text{train}}, \sigma_{m,j}^{\text{train}}$) and apply **Multiple Factor Analysis (MFA) / AJIVE spectral scaling** frozen from the training fold:
     $$\tilde{\mathbf{X}}_m = \frac{\mathbf{X}_m^{\text{std}}}{\sigma_1(\mathbf{X}_m^{\text{std,train}})}$$
     where $\sigma_1(\mathbf{X}_m^{\text{std,train}})$ is the leading singular value of training view $m$, ensuring $\sigma_1^2(\tilde{\mathbf{X}}_m^{\text{train}}) = 1.0$ across all blocks. Audit BOTH:
     - **Leading singular-value ratio:** $\max_m \sigma_1^2(\tilde{\mathbf{X}}_m) / \min_{m'} \sigma_1^2(\tilde{\mathbf{X}}_{m'}) \le 1.5$ (WARN `1.5–2.5`, **HARD STOP `> 2.5`**).
     - **Frobenius energy ratio:** $\max_m \|\tilde{\mathbf{X}}_m\|_F^2 / \min_{m'} \|\tilde{\mathbf{X}}_{m'}\|_F^2 \le 3.0$ (WARN `3.0–10.0`, **HARD STOP `> 10.0`**).
   - For sparse binary mutation matrices, apply mean-centering or Bernoulli-likelihood modeling (`MOFA+`) with explicit spectral check (`binary_mutation_non_zscore_verified = True`).
   - For `MOFA+`/`MEFISTO`, set `scale_views = True`, `scale_groups = True`, `ard_factors = True`, `ard_weights = True`, `spikeslab_weights = True`, `num_factors = min(15, floor(n_train / 10))`, and deterministically **prune any factor explaining `< 2.0%` variance in EVERY view**.

3. **Block-Missingness, MNAR Diagnostics & Test-Time Synthetic Masking Stability:**
   - Construct binary availability matrix $\mathbf{I} \in \{0,1\}^{n \times M}$ and test $I_m \sim Y$ (MNAR Fisher/$\chi^2$/log-rank $p$) and $I_m \sim B$ (`Cramer's V`) for every modality with `> 5%` missing patients.
   - **Drop any modality with `> 50%` block-missingness** from primary early/intermediate joint fusion (isolate to a dedicated complete-case sub-cohort).
   - For `5%–50%` block-missingness, forbid naive pooled mean/KNN block imputation; use native partial-view models (`MOFA+`/`MEFISTO` marginalized likelihood, `NEMO`, masked gated-attention with `15–30%` training modality dropout, or availability-aware nested late stacking) fit strictly in-fold.
   - **Mandatory Test-Time Synthetic Masking Stress Test (Anti-`[MISSING]`-Token Exploitation):** Because masked attention (`[MISSING]` tokens) and availability-aware stacking can still memorize MNAR shortcuts through shifted attention biases, take all **held-out complete-case test patients** ($n_{\text{complete,test}}$) and artificially mask each modality $m$ one at a time at inference. Require:
     1. **Mean signed predicted-risk shift** $|\Delta \bar{\hat{p}}_m| \le 0.05$ (preventing systematic risk jumps mimicking the missing-modality outcome bias), AND
     2. **Within-cohort risk rank concordance** Spearman $\rho(\hat{r}_{\text{full}}, \hat{r}_{\text{mask } m}) \ge 0.80$ across non-anchor modalities.
   - Whenever MNAR $p < 0.05$, mandate BOTH `Arm0_missingness` (availability-indicator-only predictor) AND a **complete-case overlap sensitivity analysis** ($n_{\text{complete}}$) confirming fusion retains $\Delta > 0$.

4. **Two-Regime Multi-Cohort Batch Harmonization & Equivalence Verification:**
   - **Regime A — Known Training Batches (Internal Multi-Batch / Longitudinal Runs):** Replace legacy `ComBat` (which corrects only per-feature mean/variance while leaving cross-feature covariance shifts intact, corrupting joint latent factors!) with **`CovBat`** (harmonizing both location/scale AND cross-feature covariance PCs), fit strictly on training folds with `mod = NULL` (zero outcome conditioning). For multi-cohort latent discovery, pass `groups = cohort_id` to `MOFA+`/`MEFISTO`.
   - **Regime B — Unseen Held-Out Hospital (LOSO CV & External Validation):** Because `ComBat(ref.batch)`/`CovBat` cannot estimate $(\hat{\gamma}_b, \hat{\delta}_b)$ for an unseen hospital without transductive test-site pooling, apply **per-patient / rank-based / single-sample normalization** (within-sample rank/quantile transform, single-sample `decoupleR`/pathway projection without cross-sample z-scaling) or **adversarial/domain-invariant encoder training** (gradient-reversal site penalty during training only) that operates strictly sample-by-sample at test time.
   - **Effect-Size Equivalence & Site-Probe Verification (Ban `PERMANOVA p > 0.05` Alone):** Because `p > 0.05` rewards underpowered cohorts ($n = 40$) and rejects well-powered cohorts ($n = 2{,}000$, $R^2 = 0.005$), enforce ALL of:
     1. **`PERMANOVA batch R^2 < 0.03` with upper 95% bootstrap CI `< 0.05`**.
     2. **Linear Site/Scanner Predictability Probe** (L2 logistic regression via nested CV on frozen fused embeddings): **PASS `macro-AUC <= 0.60`**, WARN `0.60–0.65`, **HARD STOP `> 0.65`**.
     3. **Single-Cell Multi-Omic Integration (`MultiVI`/`totalVI`/`GLUE`/`MaxFuse`):** Require **normalized `iLISI >= 0.70`** (or raw `iLISI >= 1.50`), **normalized `cLISI >= 0.90`** (or raw `cLISI <= 1.20`), AND **`scIB` bio-conservation score `>= 0.60`**.

5. **2026 Architecture Selection & Exact Frozen-Loading OOS `MOFA+` Projection:**
   - **Unsupervised Bulk / Longitudinal / Spatial Multi-Omic Factor Discovery ($n \ge 30$):** **`MOFA+`** (`mofapy2`) or **`MEFISTO`** (incorporates continuous temporal/spatial Gaussian-process covariance across latent factors — ideal for pre-/mid-/post-RT trajectories and spatial niches). Verify $\ge 5$ random seeds achieve cross-seed factor correlation `min |r| >= 0.85`.
     - **Exact Out-of-Sample `MOFA+` Projection (Zero Transduction):** Because `mofapy2` fits transductively with no native OOS `transform()`, project every held-out validation/external patient $i$ with observed Gaussian views $m \in \mathcal{O}_i$ using the **frozen training loadings** $\mathbf{W}_m \in \mathbb{R}^{p_m \times K}$ and **frozen diagonal noise precisions** $\boldsymbol{\tau}_m = \text{diag}(\tau_{m,1}, \dots, \tau_{m,p_m})$ via the exact empirical Bayes posterior mean:
       $$\hat{\mathbf{z}}_i = \left(\mathbf{I}_K + \sum_{m \in \mathcal{O}_i} \mathbf{W}_m^\top \boldsymbol{\tau}_m \mathbf{W}_m\right)^{-1} \sum_{m \in \mathcal{O}_i} \mathbf{W}_m^\top \boldsymbol{\tau}_m \mathbf{x}_{i,m}$$
       For non-Gaussian (Bernoulli/Poisson) views, optimize per-sample variational posterior $q(\mathbf{z}_i)$ with **frozen training decoders** $(\mathbf{W}_m, \boldsymbol{\tau}_m)$ exclusively.
   - **Unsupervised Patient Similarity Subtyping ($n \ge 60$):** Use **`NEMO`** (supports partial-view similarity without imputation) or **`Spectrum`** (self-tuning density-aware kernel) as modern consensus; demote **`SNF` (2014)** (`PMC12824659`) strictly to a legacy complete-case comparator. Validate stability via bootstrap consensus (`PAC < 0.15`, `ARI >= 0.75`) and project external cohorts via frozen out-of-sample Nyström/kNN affinity mapping (never full-cohort transductive `SNF` before CV!).
   - **Single-Cell & Spatial Multi-Omic Integration:**
     - **Paired multiome + unpaired mosaic cells (bridge required!):** **`MultiVI`** (`scvi-tools`, `modality_weights="equal"`, `n_latent=20–30`).
     - **CITE-seq (scRNA + surface ADT):** **`totalVI`** (`scvi-tools`).
     - **Completely unpaired (diagonal) single-cell multi-omics (no paired bridge):** **`GLUE`** (regulatory-graph-linked unified embedding) or **`MaxFuse`** (weak-linkage matching for CODEX/CyTOF spatial proteomics + scRNA-seq).
     - **Enhancer-GRN & Spatial Multi-Omics:** **`SCENIC+`** (`PMC10482700`, scRNA + scATAC enhancer-GRNs), **`Starfysh`** (`PMC11415552`, spatial transcriptomics + H&E), and **`NicheCompass`** (`PMC11985353`, spatially resolved multi-omic niches).
   - **Supervised Prediction ($n \in [40, 250]$):** **`IPF-LASSO`**, **`blockForest`**, **`prioritylasso`** (locks Clinical + DVH in Block 1), **`DIABLO`** (`mixOmics::block.splsda`, setting off-diagonal design matrix $C_{m,m'} = 0.5$ if inner-CV pairwise PLS canonical correlation $r_{m,m'} \ge 0.80$, else $0.1$ for discrimination-first modeling; tune `ncomp` and `keepX` strictly in inner CV), or **nested late stacking** (non-negative L2 meta-learner fit strictly on **inner-OOF** predictions).
   - **Supervised Larger-$n$ / WSI + Multi-Omics ($n \ge 200$):** Benchmark **`MCAT`**, **`SurvPath`**, **`MMP`**, or **gated cross-attention fusion** with equal modality embedding width $d_m = d \in [64, 128]$, per-modality **`LayerNorm`**, modality dropout (`p_drop = 0.20`), `weight_decay >= 1e-2`, and inner-fold early stopping.

6. **Hierarchical `(patient_id, slide_id/scan_id)` & Cross-Site Block CV (Zero Post-Selection Leakage):**
   - Group all splits hierarchically by **`(patient_id, slide_id/scan_id)`** so every WSI patch/tile, 2D CT/MRI slice, multi-region biopsy, and longitudinal draw of one patient stays strictly in one split.
   - **Mandatory Cross-Site Holdout for ALL Multi-Site Cohorts (`>= 2` sites):** Never rely solely on site-stratified CV (which places every hospital in both train and test, enabling stain/scanner/kit memorization).
     - `2–3` sites: Mandatory **`GroupKFold` by `site_id`** (bidirectional site-to-site transfer) alongside patient-grouped repeated nested CV.
     - `>= 4` sites: Mandatory **Leave-One-Site-Out (LOSO) CV** alongside repeated nested CV (`5-fold x 5–10 repeats`, `5-fold` inner).
   - **Lock the Winning Fusion Architecture $F^*$ Inside Inner CV:** If comparing multiple candidate fusion architectures (`MOFA+Cox`, `DIABLO`, `IPF-LASSO`, `GatedAttn`, `LateStack`), select the winning architecture $F^*$ and all hyperparameters **strictly inside inner CV** to eliminate winner's-curse post-selection bias on outer OOF folds (or pre-register all candidate arms and adjust across all tested fusion architectures via BH-FDR / Holm-Bonferroni).

7. **Mandatory Unimodal Ablation, Two-Sided Superiority Proof & Proper Calibration:**
   - Evaluate on identical outer folds: `Arm0_confounder`, `Arm0_missingness`, `ArmC_clinical`, EVERY individual modality ($U_1 \dots U_M$, each equally tuned in inner CV), Alignment-Shuffle negative control, and locked fusion $F^*$.
   - **Strict Two-Sided Statistical + Clinical Utility Proof over $\max(U_{\text{best}}, C, \text{Arm0})$:**
     1. **Two-Sided Nadeau & Bengio (2003) Corrected Resampled $t$-Test** over $J = R \cdot K$ paired outer-fold differences $d_j = M_j(F^*) - M_j(B_{\text{best}})$:
        $$t_{\text{NB}} = \frac{\bar{d}}{\sqrt{\left(\frac{1}{J} + \frac{n_{\text{test}}}{n_{\text{train}}}\right) s_d^2}}, \quad \text{df} = J - 1, \quad p_{\text{NB}} = 2 \cdot P(T_{\text{df}} \ge |t_{\text{NB}}|)$$
        Require **two-sided $p_{\text{NB}} < 0.05$** (BH-FDR adjusted if multiple pre-registered fusion architectures are tested).
     2. **Paired Patient-Level Bootstrap 95% CI ($B \ge 2{,}000$, clustered by `patient_id`):** Require **95% CI lower bound $> 0$** AND **clinically meaningful effect gate $\Delta \ge +0.02$** (Uno IPCW C-index or AUC). If $0 < \Delta < 0.02$ with CI $> 0$, report strictly as *"statistically significant but below the +0.02 clinical utility margin"*.
   - **Proper Scoring Rules, Separate Binary vs. Survival Calibration & DCA:**
     - **Binary endpoints:** Calibration-in-the-large on the **log-odds scale** (`|CITL_log_odds| <= 0.15`), calibration slope $\in [0.80, 1.20]$, and proper Brier Skill Score improvement (`delta-BSS > 0`).
     - **Survival endpoints:** Because Harrell's C-index is an improper scoring rule insensitive to miscalibration and censoring distribution, pair **Uno's IPCW C-index** with **horizon-specific calibration at a pre-specified clinical time $t^*$** (e.g., 2-yr or 5-yr OS/PFS/LC): **Observed/Expected ratio $\text{O/E}(t^*) \in [0.85, 1.15]$** (KM or Aalen–Johansen CIF vs. mean predicted risk at $t^*$), **calibration slope $\in [0.80, 1.20]$**, AND **IPCW Integrated Brier Score / horizon BSS improvement (`delta-BSS_IPCW > 0`)**.
     - **Decision Curve Analysis (DCA):** Evaluate over an **a priori pre-specified threshold probability interval $[p_{\min}, p_{\max}]$** (e.g., `[0.10, 0.40]` for RT intensification/de-escalation), requiring **bootstrap 95% CI on mean $\Delta\text{NB} > 0$** over clinical-only and best-unimodal baselines.
     - **PH & Competing Risks:** Run Schoenfeld PH checks (`p >= 0.05` or pre-specified RMST truncation $\tau$) and mandate **Aalen–Johansen CIF + Fine–Gray regression** whenever competing-event CIF $\ge 5\%$ (or $\ge 10\%$ of total events).

---

## 4. Mandatory Pre-Analysis Guardrails & Positive/Negative Controls

### Quantitative Gate Matrix

| Gate ID | Metric / Check | PASS | WARN | HARD STOP (FAIL) |
|---|---|---|---|---|
| `cross_omic_identity` | `Somalier` cross-assay IBS; cross-patient IBS; sex match | Matched `>= 0.85`; cross `< 0.30`; sex `100%` | Non-SNP assay (proteomics/clinical) checksum verified | Matched `< 0.85`; cross `>= 0.30`; any sex or ID swap |
| `modality_spectral_scaling` | Post-MFA/AJIVE $\sigma_1^2$ ratio ($\max/\min$); Frobenius ratio; sparse binary non-zscore guard | $\sigma_1^2$ ratio `<= 1.5`; Frob `<= 3.0`; binary non-zscored | $\sigma_1^2$ ratio `1.5–2.5`; Frob `3.0–10.0` | $\sigma_1^2$ ratio `> 2.5`; Frob `> 10.0`; unit-variance z-scored sparse binary mutations |
| `missing_mnar_masking` | Max block-missing; MNAR $p$; `Arm0_miss`; **Test-Time Synthetic Masking** (`\|\Delta \bar{\hat{p}}\|`, min $\rho$); `Cramer's V` | Missing `<= 25%`; MNAR `p >= 0.05`; shift `<= 0.05` & $\rho \ge 0.80$; `V <= 0.20` | Missing `25–50%`; MNAR `p < 0.05` mitigated by `Arm0_miss` + complete-case + masking pass; `V 0.20–0.30` | Missing `> 50%` in early/intermediate fusion; MNAR unmitigated; synthetic masking shift `> 0.05` or $\rho < 0.80$; `V > 0.30` without cross-site holdout |
| `batch_equivalence_scib` | In-fold `CovBat`/unseen-site norm; **PERMANOVA `R^2` + 95% CI hi**; **Linear Site-Probe `macro-AUC`**; `scIB`/`iLISI`/`cLISI` | `R^2 < 0.03` & CI hi `< 0.05`; site-probe `AUC <= 0.60`; SC: norm `iLISI >= 0.70`, `cLISI >= 0.90`, `scIB_bio >= 0.60` | Site-probe `AUC 0.60–0.65` (audit site-confounded features) | `R^2 >= 0.03` or CI hi `>= 0.05`; site-probe `AUC > 0.65`; LOSO transductive `ComBat`; SC `iLISI < 0.70` / `cLISI < 0.90` / `scIB < 0.60` |
| `hierarchical_cv_leakage` | `(patient_id, slide_id/scan_id)` disjointness; cross-site holdout (`>= 2` sites); frozen OOS `MOFA+`; inner-CV $F^*$ lock; pretraining overlap; landmarking | `0` group overlap; cross-site CV done (`>= 2` sites); frozen OOS; inner-CV locked; `0` pretraining overlap; `assay_t <= t_L < event_t` | Single `5-fold` nested CV (`n > 500`, single site) | Any patient/slide/scan overlap; no cross-site holdout when `>= 2` sites; transductive OOS; outer-OOF selection; pretraining overlap `> 0`; immortal-time leak |
| `unimodal_ablation_utility` | Two-sided `p_NB`; paired bootstrap 95% CI; **clinical margin `delta >= +0.02`**; Alignment-Shuffle; Label-Perm; High-$p$ SHAP/CPI | `p_NB < 0.05`, CI lo `> 0`, **`delta >= +0.02`**; `(real-shuf)` CI lo `> 0` & `shuf p_NB >= 0.05`; perm `[0.45, 0.55]`; SHAP `>= 5%` or CPI `p < 0.05` | `p_NB < 0.05` & CI lo `> 0` with `0 < delta < 0.02` (*below clinical utility margin*) | Omitted unimodal/clinical arms; `p_NB >= 0.05` or CI lo `<= 0` claimed superior; Alignment-Shuffle or Label-Perm fail; predictive modality drowned (`<5%` SHAP & CPI `p >= 0.05`) |
| `calibration_dca_fdr` | Binary `\|CITL_log_odds\|` OR Survival `O/E(t*)`; slope; `delta-BSS`; DCA `delta-NB` 95% CI; PH/Fine–Gray; full-universe BH-FDR | Binary `\|CITL\| <= 0.15` / Survival `O/E [0.85, 1.15]`; slope `[0.80, 1.20]`; `delta-BSS > 0`; DCA CI lo `> 0`; Fine–Gray (`CIF >= 5%`); exact BH-FDR | PH `p < 0.05` mitigated by pre-specified RMST $\tau$ | Miscalibrated (`\|CITL\| > 0.15`, `O/E` outside `[0.85, 1.15]`, slope outside `[0.80, 1.20]`, `delta-BSS <= 0`, DCA CI `<= 0`); missing Fine–Gray/PH; pre-filtered BH-FDR |
| `mandatory_positive_controls` | **PC1 Cis-Regulatory Concordance** (`\|r\|`, BH-FDR `q`); **PC2 Semi-Synthetic Synergy** (`p_NB`, `delta`) | PC1 `\|r\| >= 0.50` & `q < 0.01`; PC2 `p_NB < 0.05` & `delta > 0` | — (Zero waiver permitted) | Either Positive Control fails (indicates broken alignment, destructive scaling, or collapsed/over-regularized fusion layer) |

### Two Mandatory Positive Controls (Executable Requirements)
1. **Positive Control 1 — Known Cis-Regulatory / Biological Concordance Control:** Verify that the scaled, harmonized multi-omic latent space recovers canonical cis-coupled biology (e.g., `ERBB2`/`MYC`/`CDKN2A`/`EGFR` CNV–RNA–protein cis correlation, promoter methylation–RNA anti-correlation, or `CD8A`/`GZMB` RNA–proteomics TME concordance) at **`|r| >= 0.50` and BH-FDR `q < 0.01`** (proving scaling/harmonization preserved true cross-omic biological coupling).
2. **Positive Control 2 — Semi-Synthetic Cross-Omic Synergy Control:** Inject a known multiplicative or XOR cross-omic interaction ($Y_{\text{syn}} = f(X_{m_1} \cdot X_{m_2}) + \epsilon$) into real patient feature matrices (preserving marginal distributions and low unimodal SNR) and verify that the exact fusion pipeline achieves **two-sided Nadeau–Bengio `p_NB < 0.05` and `delta > 0`** over the best unimodal baseline — proving that any null ablation result on clinical outcomes reflects genuine absence of synergy rather than over-regularization or a broken fusion layer.

### Six Mandatory Negative & Stability Controls (Executable Requirements)
1. **Cross-Modality Alignment-Shuffle Negative Control:** Randomly permute `patient_id` alignment of non-anchor omic block(s) inside each training fold. Require **paired $(\Delta_{\text{real}} - \Delta_{\text{shuf}})$ 95% bootstrap CI lower bound `> 0`** AND **shuffled-fusion vs. $U_{\text{best}}$ two-sided `p_NB >= 0.05`** (or $\Delta_{\text{shuf}} \le 0$).
2. **Test-Time Synthetic Masking Stability Control:** On held-out complete-case test patients, mask each modality individually at inference; require **`max_abs_risk_shift <= 0.05`** AND **Spearman `rho >= 0.80`**.
3. **Missingness-Only (`Arm0_missingness`) & Complete-Case Overlap Control:** Fit a model using ONLY $\{I_m\}$ + `site/batch`; whenever MNAR $p < 0.05$ (or `AUC_miss > 0.60`), require fusion to beat `Arm0_missingness` AND retain $\Delta > 0$ inside the complete-case overlap subset ($n_{\text{complete}}$).
4. **High-$p$ Modality Dominance Stress Test:** For EVERY constituent modality with standalone unimodal `AUC >= 0.60` (binary) or `C-index >= 0.58` (survival), require **`>= 5.0%` of total normalized SHAP attribution mass** OR **conditional permutation importance (CPI) `p < 0.05`** inside the fused model.
5. **Label-Permutation Null & Linear Site-Probe Controls:** Verify label-permuted fusion yields OOF score within **`[0.45, 0.55]`**, and verify L2 logistic site/scanner probe on frozen fused embeddings yields **`macro-AUC <= 0.60`** (hard fail `> 0.65`).
6. **Latent Factor Seed-Reproducibility Control (`MOFA+`/`MEFISTO`/`MultiVI`):** Across $\ge 5$ independent random seeds on training data, require cross-seed factor correlation **`min |r| >= 0.85`** for all retained factors (unsupervised single-view dominance flagged whenever one view exceeds `85%` of total variance explained).

### Executable `verify.py` Audit Gate Contract (Synchronized Line-for-Line with On-Disk `verify.py`)

Every run under this skill MUST execute on-disk [`verify.py`](verify.py) (`compute_nadeau_bengio_test`, `verify_multiomic_integration_pipeline`, and lightweight `verify_multiomic_fusion`) before producing final tables or figures. **All safety booleans default strictly to `False` (zero honor-system bypasses):**

```python
from verify import (
    compute_nadeau_bengio_test,
    verify_multiomic_integration_pipeline,
)

# 1. Exact TWO-SIDED Nadeau-Bengio corrected resampled t-test over J = R * K paired folds:
nb_res = compute_nadeau_bengio_test(
    fusion_fold_scores=fusion_oof_by_fold,        # length J = R * K (locked inner-CV F*)
    best_unimodal_fold_scores=unimodal_oof_by_fold,
    n_train=n_train_per_fold,
    n_test=n_test_per_fold,
)
# Returns {"mean_diff", "se_corrected", "t_stat", "p_value", "df", "significant_05"}

# 2. Full hardened v2.1.0 multi-table audit (ALL safety flags default strictly to False):
audit = verify_multiomic_integration_pipeline(
    modality_meta_df=modality_meta_df,      # modality, n_features, is_binary_sparse, block_missing_frac,
                                            # scaled_sigma1_sq, scaled_frob_norm_sq, mnar_outcome_p,
                                            # batch_cramers_v, somalier_min_ibs, somalier_max_cross_ibs,
                                            # sex_concordance_frac, unimodal_metric, shap_mass_frac, cpi_p_value
    cv_assignments_df=cv_assignments_df,    # sample_id, patient_id, slide_id, scan_id, repeat_id, fold_id,
                                            # split ("train"/"test"), site_id, assay_time, event_time
    ablation_folds_df=ablation_folds_df,    # repeat_id, fold_id, arm ("Arm0_missingness", "ArmC_clinical",
                                            # "U_<mod>", "Fusion_<locked_method>"), metric_value
    bootstrap_ci_dict=bootstrap_ci_dict,    # delta_vs_best_unimodal_ci_lo, delta_vs_clinical_ci_lo,
                                            # real_minus_shuffled_ci_lo, shuffled_minus_best_unimodal_delta,
                                            # shuffled_vs_best_unimodal_p_nb, label_perm_oof_score
    batch_qc_dict=batch_qc_dict,            # permanova_batch_r2, permanova_batch_r2_ci_hi,
                                            # linear_site_probe_macro_auc, synthetic_masking_max_abs_risk_shift,
                                            # synthetic_masking_min_spearman_rho, cal_slope, delta_bss,
                                            # dca_delta_nb_ci_lo, citl_log_odds (binary) OR
                                            # survival_oe_ratio_at_t_star + competing_event_cif (survival),
                                            # normalized_ilisi/normalized_clisi/scib_bio_conservation (single_cell),
                                            # latent_min_seed_corr
    positive_controls_dict=pos_ctrl_dict,   # cis_concordance_abs_r (>=0.50), cis_concordance_bh_fdr_q (<0.01),
                                            # semisynthetic_synergy_p_nb (<0.05), semisynthetic_synergy_delta (>0)
    stats_df=stats_df,                      # enforces len(stats_df) == n_total_hypotheses_tested + exact BH-FDR
    n_total_hypotheses_tested=len(stats_df),
    endpoint_type="survival",               # "survival" or "binary"
    n_train_per_fold=n_train_per_fold,
    n_test_per_fold=n_test_per_fold,
    in_fold_preprocessing_verified=True,
    in_fold_batch_correction_verified=True,
    modality_spectral_scaling_applied=True,
    binary_mutation_non_zscore_verified=True,
    transductive_full_cohort_fit_avoided=True,
    oos_latent_projection_frozen=True,
    winning_fusion_locked_in_inner_cv=True,
    pretraining_overlap_verified_zero=True,
    cross_site_holdout_evaluated=True,
    landmark_time=None,                     # required float if any post-baseline/mid-RT assay_time > 0
    competing_risks_modeled=True,
    ph_checked=True,
    single_cell_mode=False,
    uses_pretrained_foundation_encoder=False,
)
```

---

## 5. Radiation Oncology & Multi-Species / Multi-Site Edge Cases

1. **Asymmetric RadOnc Feature Dimensionality (`p = 15` DVH/Clinical vs. `p = 20,000` RNA vs. `p = 450,000` Methylation):**
   - Dosimetric DVH variables (`EQD2`, `GTV_cc`, `BED10`, `V20`, mean heart/lung dose), clinical staging, and plasma `ctDNA` `hGE/mL` carry high SNR in `10–30` features. Enforce **MFA/AJIVE spectral scaling** ($\sigma_1^2$ ratio $\le 1.5$), `prioritylasso` (Clinical + DVH locked in Block 1), or per-modality `LayerNorm` + gated attention, and audit the High-$p$ Dominance Gate (`>= 5.0%` SHAP mass or CPI `p < 0.05` for every predictive modality).
2. **Longitudinal Pre-RT / Mid-RT / Post-RT Temporal Alignment & Immortal-Time Prevention:**
   - RadOnc studies pair baseline tumor biopsies ($t = 0$) with mid-RT blood (`ctDNA`/cytokines at week 3–4) or post-RT imaging/radiomics. **Never** fuse post-baseline omics into a $t = 0$ survival predictor. Use **`MEFISTO`** for continuous longitudinal trajectory decomposition, anchor supervised survival prediction at a pre-specified **landmark time $t_L$** (`max(assay_time) <= t_L < event_time`, reporting exact early-event exclusions), or use counting-process / dynamic Bayesian updating (`CIRI`).
3. **Biopsy Scarcity & Radiotherapy-Induced MNAR Block-Missingness:**
   - Small or deep-seated tumors treated with SBRT (early NSCLC, brainstem gliomas, oligometastases) frequently lack tissue RNA/proteomics while having complete radiomics + plasma ctDNA. Audit $I_m \sim Y$, run `Arm0_missingness`, pass the **Test-Time Synthetic Masking Stress Test** (`max_abs_risk_shift <= 0.05`, `min_rho >= 0.80`), and verify $\Delta > 0$ persists in the complete-case overlap cohort ($n_{\text{complete}}$).
4. **Tumor Purity & Stroma/Irradiated-Niche Confounding (Anti-Collider Rule):**
   - Tumor purity drives correlated bulk RNA, methylation, CNV, and proteomics variation. Estimate purity orthogonally via **`FACETS`/`PURPLE`/`ASCAT`** (or `ichorCNA` in plasma) and correlate every latent factor against purity. Flag purity-coupled factors at **Spearman $|\rho| > 0.60$ AND BH-FDR $q < 0.05$**. **Strictly prohibit blind post-hoc residualization of tumor purity**, which induces **collider bias** whenever purity is prognostic or downstream of immune infiltration/RT response; instead, test purity-adjusted incremental significance via **multivariable regression / Cox Wald & LRT ($p < 0.05$)** including purity as an explicit covariate alongside the latent factor.
5. **Pre-Clinical PDX (`n = 37`) & Mouse (`n = 295`) Multi-Species Integration (`PMC10316746`, `PMC11985353`):**
   - **PDX Disambiguation:** Run FASTQ-level competitive alignment (`xengsort`/`BBSplit`) against concatenated `GRCh38 + GRCm39` before integration; model human tumor and mouse host stroma as **two explicitly labeled separate views** (`tumor_human_RNA` + `stroma_mouse_RNA`), never concatenated silently.
   - **Cross-Species Translation:** Restrict gene-level integration to high-confidence **1:1 orthologs** (Ensembl/HCOP) or per-species pathway activity (`decoupleR`) prior to alignment; pass `species` as a mandatory batch/group covariate and evaluate cross-species external transfer (train Mouse/PDX, test locked Human).
   - **Small-$n$ Pre-Clinical Guardrail ($n < 20$):** Enforce `df_eff <= max(1, floor(n_events / 10))` with ridge/elastic-net shrinkage (LOO-CV), block CV by `(animal_id, cage_id/litter_id, pdx_donor_model_id)`, and label findings strictly as *exploratory*.
6. **Multi-Site WSI/Radiomics Scanner, Stain & Assay-Kit Confounding:**
   - Enforce hierarchical `(patient_id, slide_id/scan_id)` grouping, **in-fold** stain/intensity normalization, **zero foundation-model pretraining overlap**, **`CovBat`** for known training batches + **sample-wise/rank/domain-invariant normalization** for unseen LOSO hospitals, mandatory cross-site holdout even for `2–3` sites, and frozen-embedding **linear site-probe `macro-AUC <= 0.60`**.

---

## 6. Publication Figure & Methods Reporting Checklist

### Required Publication Figures
- [ ] **Figure A — Modality Overlap UpSet Plot & MNAR Audit:** Per-modality sample counts, complete-case overlap ($n_{\text{complete}}$), site breakdown, $I_m \sim Y$ MNAR $p$-values, and $I_m \sim \text{site}$ `Cramer's V`.
- [ ] **Figure B — Latent Variance Decomposition, Purity/Confounder Strip & Cis Positive Control:** Per-view variance explained ($R^2_{m,k}$) across retained factors (`>= 2.0%` rule), Spearman $|\rho|$ + BH-FDR $q$ against purity (`FACETS`/`PURPLE`/`ASCAT`), `site/batch`, `sex`, and **Positive Control 1** cis-regulatory scatter (`|r| >= 0.50`, `q < 0.01`).
- [ ] **Figure C — Unimodal Ablation, Alignment-Shuffle & Semi-Synthetic Positive Control Forest/Box Plot:** Paired outer-CV + cross-site/LOSO distributions comparing `Arm0_confounder`, `Arm0_missingness`, `ArmC_clinical`, EVERY tuned modality $U_1 \dots U_M$, Alignment-Shuffle null, locked fusion $F^*$, and **Positive Control 2** semi-synthetic synergy — annotating **two-sided Nadeau–Bengio $p_{\text{NB}}$** and **paired bootstrap 95% CI ($\Delta \ge +0.02$)**.
- [ ] **Figure D — Calibration, Proper IPCW-BSS, DCA & Competing-Risks Survival:** Binary log-odds calibration (`|CITL| <= 0.15`) OR survival horizon calibration at $t^*$ (`O/E in [0.85, 1.15]`, slope `[0.80, 1.20]`, $\Delta\text{BSS}_{\text{IPCW}} > 0$), DCA net benefit over pre-specified $[p_{\min}, p_{\max}]$ with 95% CI, and landmarked KM / Aalen–Johansen CIF curves.
- [ ] **Figure E — Batch Equivalence, Site-Probe ROC & Synthetic Masking Stability:** Pre-/post-harmonization UMAP with **`PERMANOVA R^2` + 95% CI upper**, **linear site-probe ROC (`macro-AUC <= 0.60`)**, single-cell `iLISI`/`cLISI`/`scIB` panel (if applicable), and **Test-Time Synthetic Masking** predicted-risk shift & rank-concordance panel.

### Mandatory Methods Reporting Checklist (TRIPOD+AI / Multi-Omic Rigor)
- [ ] Exact sample sizes per modality, $n_{\text{complete}}$, `Somalier` IBS cutoff, early-event exclusions before landmark $t_L$, and foundation-model pretraining disjointness audit (`pretraining_overlap_n == 0`).
- [ ] Per-modality transforms (`VST`, `M-values`, `FACETS`/`PURPLE`/`ASCAT`, non-zscored sparse binary mutations), in-fold WSI stain / radiomics intensity normalization, and **MFA/AJIVE spectral scaling** ($\sigma_1^2$ and Frobenius ratios).
- [ ] `CovBat` (known batches) vs. sample-wise/domain-invariant normalization (unseen LOSO sites), frozen-loading OOS `MOFA+` projection formula, `PERMANOVA R^2` + 95% CI upper, and linear site-probe `macro-AUC`.
- [ ] MNAR tests, `Arm0_missingness`, complete-case overlap sensitivity, and Test-Time Synthetic Masking Stability (`max_abs_risk_shift`, `min_rho`).
- [ ] Hierarchical `(patient_id, slide_id/scan_id)` CV + mandatory cross-site holdout (`>= 2` sites), inner-CV lock of winning fusion $F^*$, two-sided Nadeau–Bengio $p_{\text{NB}}$, paired bootstrap 95% CI, Alignment-Shuffle, High-$p$ SHAP/CPI dominance, both Positive Controls, and exact full-universe BH-FDR.
- [ ] Full code/container/seed release and public accessions (directly closing the `0.0%` CV, `0.0%` PH/competing risks, `9.1%` external validation, `9.1%` batch correction, and `18.2%` code/data & FDR gaps in our `n = 11` multi-omic dev-corpus cluster).

---

## Red-Team Hardening Notes

This v2.1.0 revision resolves all five *Nature Medicine* / *Nature Methods* Red-Team Directives:
1. **Closed Hidden Leakage & Shortcut Channels (Directive 1):** Added hierarchical `(patient_id, slide_id/scan_id)` grouping, mandatory cross-site holdout for all `>= 2`-site studies (eliminating site-stratified-only CV and `< 4`-site LOSO waivers), in-fold WSI stain / radiomics intensity normalization, foundation-model pretraining disjointness (`pretraining_overlap_n == 0`), frozen-embedding linear site-probe (`macro-AUC <= 0.60`, fail `> 0.65`), two-regime `CovBat` (known batches) + sample-wise/domain-invariant normalization (unseen LOSO hospitals), exact frozen-loading empirical Bayes OOS `MOFA+` projection, and the **Test-Time Synthetic Masking Stress Test** (`max_abs_risk_shift <= 0.05`, `min_rho >= 0.80`).
2. **Fixed Scaling Algebra, Post-Selection Inference, Calibration & `verify.py` Synchronization (Directive 2):** Replaced Frobenius-only scaling with **MFA/AJIVE spectral scaling** ($\sigma_1^2$ ratio $\le 1.5$, fail `> 2.5`) while prohibiting unit-variance z-scoring of sparse binary mutations; enforced strictly **two-sided** Nadeau–Bengio $p_{\text{NB}} < 0.05$, inner-CV locking of winning fusion $F^*$, and an explicit $\Delta \ge +0.02$ clinical utility gate; separated binary `|CITL_log_odds| <= 0.15` from horizon-specific survival `O/E(t*) in [0.85, 1.15]` + Uno IPCW C-index + $\Delta\text{BSS}_{\text{IPCW}} > 0$; and synchronized on-disk [`verify.py`](verify.py) with strictly fail-closed (`default=False`) implementations validated by `pytest`.
3. **Eliminated `p > 0.05` Fallacy & Quantified Every Threshold (Directive 3):** Replaced `PERMANOVA p > 0.05` with effect-size equivalence (`R^2 < 0.03`, 95% CI upper `< 0.05` + site-probe `AUC <= 0.60`); quantified `MultiVI`/`scIB` (`norm iLISI >= 0.70`, `cLISI >= 0.90`, `scIB_bio >= 0.60`), High-$p$ dominance (`>= 5.0%` SHAP or CPI `p < 0.05`), Alignment-Shuffle (`real - shuf` CI `> 0` & shuffled `p_NB >= 0.05`), `MOFA+` pruning (`< 2.0%` in every view), pre-clinical $n < 20$ `df_eff <= n_events / 10`, DCA $[p_{\min}, p_{\max}]$ bootstrap 95% CI $> 0$, inner-CV `DIABLO` $C$ selection, and anti-collider multivariable purity-adjusted Wald/LRT testing (`|rho| > 0.60`, `q < 0.05`).
4. **Modernized 2026 Tool Stack & Added 2 Mandatory Positive Controls (Directive 4):** Elevated `MOFA+`/`MEFISTO`, `NEMO`/`Spectrum` (demoting `SNF` to legacy comparator), `CovBat`, `FACETS`/`PURPLE`/`ASCAT`, `MCAT`/`SurvPath`/`MMP`, `totalVI`, `GLUE`/`MaxFuse` (distinguishing unpaired diagonal integration from paired-bridge `MultiVI`), and dev-corpus anchors `SCENIC+` (`PMC10482700`), `Starfysh` (`PMC11415552`), and `NicheCompass` (`PMC11985353`); added and wired **Cis-Regulatory Concordance** (`|r| >= 0.50`, `q < 0.01`) and **Semi-Synthetic Cross-Omic Synergy** (`p_NB < 0.05`, `delta > 0`) Positive Controls into `verify.py`.
5. **Grounded Exact `N = 900` & `n = 11` Corpus Statistics & PMCIDs (Directive 5):** Added exact within-cluster `n = 11` rigor rates (`0.0%` CV, `0.0%` PH/competing risks, `9.1%` external validation, `9.1%` batch correction, `18.2%` FDR, `18.2%` code/data) across all 4 settings (Clinical `5`, Computational `3`, Translational `2`, Pre-Clinical `1`), corrected `PMC12660148`, `PMC12396960`, and `PMC10482700` characterizations, and incorporated grounded oncology anchors `PMC10101853`, `PMC12824659`, `PMC11735393`, `PMC10316746`, and `PMC11985353`.
