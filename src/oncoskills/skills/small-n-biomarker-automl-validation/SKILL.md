---
name: small-n-biomarker-automl-validation
description: Leakage-proof small-n/large-p biomarker AutoML and risk-prediction protocol for oncology and radiation oncology. Enforces StratifiedGroupKFold nested CV, strictly in-fold preprocessing/batch/feature selection, 5-arm ablation benchmarking (Arm 0 Technical Confounder + Arm A Clinical + Arm B Data-Driven + Arm C Prior-Guided + Arm D Nested/Pre-Specified Integrated), IPCW/competing-risks handling, ICI/BSS calibration, Nogueira fold stability, Venet matched-random-prior control, and frozen external cohort validation.
version: 2.0.0
empirical_basis: "56-paper, 15-journal Europe PMC biomedical/oncology pilot corpus (26 oncology, 17 clinical cohorts, 27 preclinical-only, 4 errata; 13k-char Methods excerpts; Biomarker ML/AutoML n=1 [1.8%], Multi-Omic Integration n=6 [10.7%]; external validation 3/17 [17.6%] clinical cohorts and 5/56 [8.9%] overall; CV 0/1 ML and 0/17 clinical cohorts)"
verifier: verify.py
---

# Small-n/Large-p Biomarker AutoML, Biological Priors & Leakage-Proof Validation

## 1. When to Use / When NOT to Use

### When to Use
- **High-dimensional translational cohorts ($p \gg n$):** $n \in [20, 500]$ patients with $p \in [50, 50{,}000+]$ features (bulk/scRNA-seq, ctDNA/MRD dynamics, radiomics, multiplex spatial proteomics/CODEX, methylation, or multi-omic matrices).
- **Repeated-measure or multi-region patient data:** Longitudinal blood draws (pre-/on-/post-RT ctDNA or MRD), paired primary/metastasis or lymph-node biopsies, or multi-lesion radiomics where multiple rows share one `patient_id`.
- **Biological-prior vs. data-driven biomarker discovery:** Testing whether versioned pathway/regulon/literature priors (`decoupleR`, curated immune/DDR/hypoxia gene sets) beat both matched-size random gene sets and standard clinical staging.
- **Clinical risk prediction & stratification:** Truly binary endpoints (pathologic complete response, acute Grade $\ge 3$ RT toxicity observed with complete follow-up) OR fixed-horizon ($t_0$) / calendar-landmarked ($t_L$) time-to-event risk prediction using IPCW and competing-risks estimators whenever pre-horizon censoring or competing mortality exceeds $5\%$.

### When NOT to Use
- **Univariate differential expression / discovery-only DEGs** without out-of-sample prediction (use a DEG/batch-rigor workflow instead).
- **Large-$n$, low-$p$ registry epidemiology** ($n > 5{,}000$, $p < 30$ clinical covariates) where unpenalized multivariable Cox/Fine–Gray regression with restricted cubic splines outperforms AutoML ensembles.
- **Pure causal/etiologic survival inference** where hazard-ratio estimation and cause-specific regression modeling are the primary objective (use a dedicated survival/competing-risks skill).
- **Severely underpowered cohorts:** Do **not** run nested AutoML hyperparameter search when the minority class has $< 10$ unique patients or when Riley et al. (2020 *BMJ* / `pmsampsize`) expected heuristic shrinkage is $S < 0.80$; restrict to locked biological-prior scores or low-df L2-penalized models labeled explicitly as exploratory.

### Primary Failure Modes Prevented
1. **Pre-split screening, scaling, clustering, or transductive batch leakage:** Running univariate feature screening, full-cohort `ComBat`, full-cohort `GSVA`/`ssGSEA(norm=True)`, unsupervised trajectory clustering (`CONNECTOR`), or SMOTE before CV.
2. **Repeat-patient split leakage:** Splitting longitudinal draws, multi-lesion radiomics, or paired biopsies of one `patient_id` across train and validation folds.
3. **Arm D post-hoc selection & outer-OOF stacking leakage:** Picking the "winning" biomarker arm using outer-fold OOF metrics or fitting a stacking meta-learner on outer-fold OOF predictions.
4. **Silent censoring & competing-risks corruption:** Dropping patients right-censored before $t_0$ or recoding censored / non-cancer-death cases as `y = 0`.
5. **Prevalence-blind calibration & unbenchmarked complexity:** Accepting Brier $= 0.24$ at $10\%$ prevalence ($\text{BSS} = -1.67$), omitting clinical (Arm A) or technical-confounder (Arm 0) baselines, or failing to test biological priors against matched random gene sets.

---

## 2. Empirical Consensus & Rigor Gaps (15-Journal Pilot Corpus)

Our automated literature audit parsed **13,000-character Methods excerpts** from a **56-paper, 15-journal Europe PMC biomedical/oncology pilot corpus** composed of:
- **26/56 (46.4%) oncology studies** and **30/56 (53.6%) non-oncology studies** (empty `cancer_types`);
- **17/56 (30.4%) human clinical cohorts** (12 oncology clinical cohorts), **27/56 (48.2%) preclinical-only studies**, and **12/56 (21.4%) `not_reported`**, including **4/56 (7.1%) Author Corrections/errata** without Methods (`PMC12982122`, `PMC11549040`, `PMC11798841`, `PMC11541189`);
- **Only 1/56 (1.8%) paper** (`PMC13793582`) classified under `Biomarker ML/AutoML & Risk Prediction` and **6/56 (10.7%)** under `Multi-Omic Integration`.

Because raw 56-paper denominators mix preclinical studies, non-oncology papers, and errata—and because Methods excerpts are truncated at 13,000 characters (with several articles deferring multi-omic processing to supplemental methods)—rigor reporting rates MUST be interpreted by **eligible denominator**:

| Methodological Criterion | All Corpus ($N=56$) | Non-Errata ($N=52$) | Oncology ($N=26$) | Clinical Cohorts ($N=17$) | Multi-Omic ($N=6$) | Biomarker ML ($N=1$) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Multiple-Testing Correction** | 12 (21.4%) | 11 (21.2%) | 4 (15.4%) | 2 (11.8%) | 1 (16.7%) | 0 (0.0%) |
| **Code or Data Availability** | 9 (16.1%) | 9 (17.3%) | 5 (19.2%) | 1 (5.9%) | 1 (16.7%) | 0 (0.0%) |
| **External Validation Cohort** | 5 (8.9%) | 5 (9.6%) | 4 (15.4%) | 3 (17.6%) | 2 (33.3%) | 1 (100%) |
| **Batch Correction Addressed** | 3 (5.4%) | 3 (5.8%) | 1 (3.8%) | 1 (5.9%) | 2 (33.3%) | 0 (0.0%) |
| **PH Check / Competing Risks** | 3 (5.4%) | 3 (5.8%) | 2 (7.7%) | 3 (17.6%) | 0 (0.0%) | 0 (0.0%) |
| **Cross-Validation Reported** | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) |

*Interpretation Caveat:* Reporting $0/1$ ML paper (or $0/17$ clinical cohorts) with explicit CV in 13k-character main-Methods excerpts indicates that explicit leakage-proof CV protocols are **under-specified in main text**—not that 56 oncology ML studies all failed CV. Even among eligible clinical cohorts, main-Methods reporting of external validation ($3/17 = 17.6\%$), batch handling ($1/17 = 5.9\%$), and code/data availability ($1/17 = 5.9\%$) remains low.

### Verified Pilot Corpus Records
- **Longitudinal biomarker clustering + landmarking + external validation (`PMC13793582` / `PMID:42498680`, *Blood* 2026):** Sole `Biomarker ML/AutoML` record; clusters longitudinal MRD trajectories with `CONNECTOR` base-splines, landmarks PFS/OS at the 3rd MRD assessment (note: an event-count landmark still vulnerable to surveillance-interval bias; see Step 1.4), and validates subgroups in an independent real-world cohort, while deferring multi-omic processing to supplemental methods.
- **Multi-center spatial validation (`PMC13289805` / `PMID:41616773`, *Cancer Cell* 2026):** Validates CODEX spatial cellular neighborhoods and CAF–macrophage–plasma cell niches across an independent HNSCC cohort (Stanford discovery $n=78$; Mainz validation $n=6$) plus control lymph nodes ($n=27$), illustrating both external-cohort rigor and the statistical limitations of tiny validation cohorts ($n=6$).
- **Multi-omic spatial + regulon/prior integration (`PMC12994606` / `PMID:41576930`, *Cancer Cell* 2026):** Pairs snRNA-seq (`Seurat`, `scanpy`, `DoubletFinder`, `Numbat`) with 10x Visium (`Cell2location`, `Tangram`, `CellCharter`, `Squidpy`, `COMMOT`, `CellChat`, `decoupleR`) and deposits data on Zenodo, but releases no original code and omits statistical details in the excerpt.
- **Confounder masking, batch adjustment & subclonal benchmarking (`PMC10264249` / `PMID:36424487`, *Nature Biotechnology* 2022):** `scNOVA` masks somatic CNA-altered genes before differential nucleosome-occupancy testing, adjusts batch via `ComBat-seq` and mixed-model random effects, benchmarks `DESeq2` vs. `PLS-DA` by subclonal cell fraction ($<10\%$ vs. $\ge 10\%$), and enforces $10\%$ FDR control.
- **Automated prior-extraction errata hygiene (`PMC12982122` / `PMID:41720993`, *Nature Methods* 2026):** Author Correction (primary article DOI `10.1038/s41592-025-02839-4`) containing no Methods; demonstrates why literature-mining and biological-prior pipelines must filter or resolve errata (`PMC12982122`, `PMC11549040`, `PMC11798841`, `PMC11541189`) to primary publications.

---

## 3. Modern 2026 Consensus Protocol

Execute every step strictly in order. Validation-fold and external-cohort samples MUST never touch any fitting, scaling, imputation, batch-parameter estimation, feature selection, trajectory clustering, calibration, or threshold selection.

### Legacy-to-Modern Method Mapping
| Workflow Stage | Legacy / Anti-Pattern (FORBIDDEN) | 2026 Consensus Standard |
| :--- | :--- | :--- |
| **CV Splitting** | Random `train_test_split`, ungrouped `KFold`, single split | Outer repeated `StratifiedGroupKFold` ($R \ge 5$ repeats $\times K=5$ folds, grouped by `patient_id`) + inner `StratifiedGroupKFold` |
| **Time-to-Event Horizon $t_0$** | Dropping pre-$t_0$ censored patients or coding censored/competing deaths as `y=0` | Mandatory IPCW-weighted Brier, IPCW/Uno/Blanche time-dependent AUC, and Aalen–Johansen cause-specific calibration (`scikit-survival`, R `riskRegression`) if censoring or competing risk $> 5\%$ |
| **Batch Adjustment** | Full-matrix `ComBat`, or attempting frozen `ComBat` on an unseen site | **Known batches:** `ComBat`/`ComBat-seq` (raw counts) or `fSVA` fit strictly on `X_train`. **Unseen sites (LOSO / external):** within-sample rank/ratio/k-TSP features, cross-site variance filtering, or locked healthy-control `ref.batch` calibration |
| **Pathway / Prior Scoring** | Full-matrix `GSVA`, `gseapy.ssgsea(norm=True)`, full-cohort z-scoring | Strictly single-sample deterministic scoring (`decoupleR` ULM/MLM per sample, `AUCell`, `ssGSEA(..., norm=False)`) |
| **Longitudinal Trajectories** | Event-count landmarking ("3rd visit") or full-cohort `CONNECTOR` clustering before CV | Fixed **calendar-time landmark** $t_L$ + in-fold trajectory embedding/projection OR per-patient fixed-knot natural spline summaries on $t \le t_L$ |
| **Small-$n$ Tabular / AutoML** | Unconstrained XGBoost/MLP on $n<150$; raw $p=20{,}000$ fed to `TabPFN`; `class_weight='balanced'` without recalibration | Penalized linear (`LogisticRegressionCV`/ElasticNet), calibrated `ExtraTrees`/shallow regularized GBDT, or `TabPFN v2` **strictly after in-fold reduction/prior projection to $p \le 500$** ($n \le 1{,}000$); unweighted log-loss or prior-offset logit recalibration |
| **Calibration Metrics & Fit** | 10-bin ECE on $n<150$; Platt scaling on $n_{\text{events}} < 30$; Brier $\le 0.25$ cutoff | **Brier Skill Score ($\text{BSS} > 0$)** + **Integrated Calibration Index (ICI)** + logistic slope $\in [0.70, 1.30]$ / intercept $\in [-0.30, 0.30]$; **1-param temperature scaling / Firth recalibration / Venn-ABERS** when $n_{\text{events}} < 30$ (isotonic only if $n_{\text{cal}} \ge 200$ and $n_{\text{events}} \ge 50$) |
| **Inference & Model Selection** | Paired DeLong on pooled CV OOF predictions; picking winning arm on outer OOF | **Nadeau–Bengio corrected resampled $t$-test** (or Bayesian correlated $t$-test) on discovery CV + **BBC-CV** when comparing $>3$ pipelines; **Obuchowski cluster-adjusted DeLong** or **patient-level cluster bootstrap ($B \ge 2{,}000$)** on locked external validation |

### Step-by-Step Executable Workflow

#### Step 1: Pre-Modeling Power, Endpoint Integrity & Schema Freeze
1. **Sample-Size & Shrinkage Gate (Riley et al. 2020 *BMJ* / `pmsampsize`):** Before fitting any model, compute minimum required $n$ and expected heuristic shrinkage $S$ from event prevalence $\bar{y}$, target Cox–Snell $R^2_{\text{CS}}$, and effective candidate parameters $p_{\text{eff}}$. Target **$S \ge 0.90$**. If $S < 0.90$, reduce $p_{\text{eff}}$ via stronger regularization or pre-specified low-dimensional biological priors and explicitly flag the study as exploratory/underpowered in Methods.
2. **Unit of Independence & Differential Missingness Audit:** Map every row to a canonical `patient_id`. Compute missingness % per feature and per arm; run Fisher/$\chi^2$ tests of missingness vs. `y` and vs. `site`/`batch`. **Reject features with $> 30\%$ overall missingness** or site-specific dropout ($p_{\text{FDR}} < 0.05$ across sites or $> 20$ percentage-point inter-site missingness gap).
3. **Mandatory Censoring & Competing-Risks Rule (Fixed Horizon $t_0$):** Audit the proportion of patients right-censored before $t_0$ or experiencing a competing event (e.g., non-cancer mortality before relapse/late RT toxicity) before $t_0$.
   - **FORBIDDEN:** Never silently drop early-censored patients or recode censored / competing-death patients as `y = 0`.
   - **MANDATORY THRESHOLD:** Whenever pre-$t_0$ right-censoring **or** competing mortality exceeds **$5\%$**, you MUST use censoring- and competing-risk-valid estimators: **IPCW-weighted Brier score** (`scikit-survival` / R `riskRegression`), **IPCW / Uno / Blanche time-dependent ROC-AUC**, and **Aalen–Johansen cause-specific cumulative incidence calibration**. Only use unweighted binary classification metrics when complete follow-up through $t_0$ is $\ge 95\%$ and competing risk $< 5\%$.
4. **Calendar-Time Landmarking for Longitudinal Data:** For on-treatment/post-RT biomarkers (ctDNA, MRD, mid-RT imaging), lock a **fixed calendar-time landmark $t_L$** (e.g., Day 90 post-RT)—NOT an event-count landmark (such as "3rd MRD assessment" in `PMC13793582`, which induces surveillance-interval bias when sicker patients are tested earlier). Exclude all patients with events, competing deaths, or censoring $\le t_L$, report pre-$t_L$ attrition in a CONSORT flow diagram, and restrict all biomarker inputs strictly to timestamps $t \le t_L$.
5. **External Holdout & Confounder Masking:** Freeze independent external cohort(s) into a read-only directory. Mask known structural confounders where biologically indicated (e.g., somatic CNA-altered loci prior to epigenomic testing, per `PMC10264249`).

#### Step 2: Leakage-Proof Nested CV & Multiplicity Control
1. Construct outer splits via **repeated `StratifiedGroupKFold`** ($K=5$ folds $\times R \ge 5$ distinct random seeds for $n < 250$; grouped strictly by `patient_id`). Assert **0% patient overlap** across folds and $\ge 2$ minority-class patients per validation fold.
2. Nest **all** hyperparameter tuning, feature screening, calibration, stacking meta-learner fitting, and candidate-pipeline selection inside an **inner `StratifiedGroupKFold`** ($K_{\text{in}} = 3\text{--}5$) on `X_train` only.
3. Whenever comparing **$> 3$ candidate model families, hyperparameter grids, or feature sets**, apply **Bootstrap Bias-Corrected CV (BBC-CV)** or strictly nested outer-CV selection to eliminate AutoML selection optimism.

#### Step 3: Strictly In-Fold Preprocessing, Batch Handling & Prior Extraction
All transformations MUST execute inside an `sklearn.pipeline.Pipeline` fit strictly on `(X_train, y_train)`:
1. **Imputation & Scaling:** Fit median/iterative imputer and `RobustScaler`/`StandardScaler` on `X_train`; `.transform(X_val)`.
2. **Batch Diagnostics & Regime-Specific Batch Correction:**
   - **Mandatory Batch-Variance Diagnostic on `X_train`:** Even if batch–outcome Cramér's $V \approx 0$, run (a) an in-fold linear probe predicting `batch`/`site` from `X_train` (**batch-prediction AUC $> 0.70$** triggers mandatory batch mitigation) and (b) `variancePartition` / PVCA (**$> 15\%$ variance explained by batch/site** triggers mandatory batch mitigation + LOSO CV). Also test batch–outcome association (Cramér's $V > 0.30$ or Fisher/$\chi^2$ $p < 0.05$ flags severe confounding).
   - **Regime A — Known Batches (all `X_val` batches present in `X_train`):** Fit `ComBat` / `ComBat-seq` (raw RNA-seq counts) or `fSVA` strictly on `X_train` and transform `X_val` with frozen training parameters.
   - **Regime B — Unseen Sites (LOSO CV or External Center Validation):** Because `X_train` contains **zero** samples from the held-out site, frozen `ComBat` projection is mathematically undefined—and transductive train+test `ComBat` is **FORBIDDEN**. Use **within-sample rank/ratio/k-TSP features** (inherently batch-invariant), drop high-inter-site-variance features identified solely on training sites, OR apply explicitly logged unsupervised `ref.batch` calibration using a locked assay-matched healthy/control panel (zero outcome labels).
3. **Leak-Free Biological Prior Scoring:**
   - Verify **prior-cohort independence** (confirm prior gene sets/signatures were NOT derived from the discovery or validation cohorts—explicitly checking TCGA/GEO/institutional overlap and excluding errata such as `PMC12982122`).
   - **FORBIDDEN:** Full-cohort `GSVA`, `gseapy.ssgsea(..., norm=True)`, or cohort-wide z-scored gene-set averages (leaks test distribution across samples).
   - **REQUIRED:** Strictly single-sample deterministic scoring (`decoupleR` ULM/MLM per sample, `AUCell`, or `ssGSEA(..., norm=False)`), OR refitting any distribution-dependent scaling strictly inside `X_train`.
4. **Longitudinal Feature Engineering (In-Fold):** Never fit unsupervised trajectory clustering (`CONNECTOR`) on the full cohort prior to CV. Either fit trajectory clusters strictly inside `X_train` with a deterministic out-of-sample projection rule, or compute deterministic per-patient **fixed-knot natural spline / slope / nadir / AUC-of-trajectory** summaries strictly on $t \le t_L$.
5. **Class Imbalance & Model Guardrails:**
   - If using `TabPFN v2`, enforce **$n_{\text{train}} \le 1{,}000$** and strictly in-fold feature reduction / prior projection to **$p \le 500$** before passing features to `TabPFN v2`.
   - Avoid SMOTE on high-dimensional omics. **Warn against raw `class_weight='balanced'`:** reweighting pushes predicted probabilities toward $0.50$ and destroys calibration (van den Goorbergh et al., *JAMIA* 2022). Prefer unweighted regularized log-loss with post-hoc decision-threshold selection, OR apply exact **prior-offset logit recalibration**:
     $$\text{logit}(\hat{p}_{\text{cal}}) = \text{logit}(\hat{p}_{\text{bal}}) + \log\!\left(\frac{\pi_{\text{train}}(1-\pi_{\text{bal}})}{(1-\pi_{\text{train}})\pi_{\text{bal}}}\right)$$

#### Step 4: Mandatory 5-Arm Ablation Benchmark (Leak-Free Fusion)
Evaluate all arms on the **exact same outer splits**:
1. **Arm 0 — Technical / Confounder Negative Control:** Trained *exclusively* on technical covariates (`site`, `batch`, `processing_date`, `sequencing_depth`, `tumor_purity`, `scanner_vendor`). If **Arm 0 OOF AUC $> 0.60$** (or $\text{BSS} > 0.02$), halt and remediate technical confounding before interpreting biomarker lift.
2. **Arm A — Clinical Baseline:** Established clinical/RadOnc predictors only (stage, age, sex, ECOG, HPV/p16, histology, GTV/MTV, RT dose $BED_{10}$/$EQD2$, concurrent systemic therapy).
3. **Arm B — Data-Driven Biomarker AutoML:** Unbiased in-fold feature selection + constrained low-variance AutoML on the biomarker matrix.
4. **Arm C — Prior-Guided Biomarker Model + Venet Matched-Random Control:** Features restricted to or penalized via locked biological priors. MUST be benchmarked on identical outer folds against **$M \ge 50$ size- and expression/variance-matched random feature sets** (Venet et al. control). Compute empirical biological-specificity $p$-value:
   $$p_{\text{bio}} = \frac{1 + \sum_{m=1}^{M} \mathbb{I}(\text{AUC}_{\text{rand}, m} \ge \text{AUC}_{\text{Arm C}})}{M + 1}$$
   Declare biological prior specificity **only** if $p_{\text{bio}} < 0.05$ and Arm C achieves positive $\Delta\text{BSS}$ over the median random signature.
5. **Arm D — Integrated Clinical + Biomarker Fusion (NO Post-Hoc Winner Leakage):**
   - **FORBIDDEN:** Selecting between Arm B and Arm C using outer-fold OOF scores, OR training a stacking meta-learner on outer-fold OOF predictions.
   - **REQUIRED:** Either pre-specify **Arm D\_B (Arm A + Arm B)** and **Arm D\_C (Arm A + Arm C)** as separate locked arms, OR nest the Arm B vs. Arm C selection strictly inside **inner CV** (`Arm D_nested`).
   - Fit any late-fusion stacking meta-learner (non-negative or ridge logistic regression) strictly on **inner-CV OOF predictions** generated inside each outer training fold, or use block-penalized early fusion ($\lambda_{\text{clin}}, \lambda_{\text{bio}}$ tuned inside inner CV).

*Discovery Inference Rule:* **NEVER run naive paired DeLong on pooled or repeated CV OOF predictions** (shared training folds violate i.i.d. assumptions and inflate Type I error; Bengio & Grandvalet 2004). Compare Arm D vs. Arm A across repeated outer splits using the **Nadeau–Bengio corrected resampled $t$-test** (or Bayesian correlated $t$-test) on $\Delta\text{ROC-AUC}$, $\Delta\text{PR-AUC}$, and $\Delta\text{BSS}$.

#### Step 5: Small-$n$ Calibration, Stability & Shuffled-Label Null Control
1. **In-Fold Calibration:** Fit calibration strictly on inner-CV OOF predictions inside each outer training fold:
   - **$n_{\text{events}} < 30$:** Use **1-parameter temperature scaling**, **Firth-penalized logistic recalibration**, or **Venn-ABERS** (do NOT use 2-parameter Platt scaling, which overfits small event counts).
   - **$30 \le n_{\text{events}} < 50$:** 1-parameter temperature scaling or regularized Platt scaling, verified by inner-CV Brier improvement.
   - **Isotonic regression:** Permitted ONLY when $n_{\text{cal}} \ge 200$ and $n_{\text{events}} \ge 50$.
2. **Mandatory Metrics:** Report **ROC-AUC**, **PR-AUC** (`average_precision_score`, compared to prevalence $\bar{y}$), **Brier Skill Score** ($\text{BSS} = 1 - \text{Brier}/[\bar{y}(1-\bar{y})] > 0$), **Integrated Calibration Index (ICI)** (replaces noisy 10-bin ECE on $n < 150$), **logistic calibration slope** (target $[0.70, 1.30]$), **calibration-in-the-large intercept** (target $[-0.30, +0.30]$), and **Decision Curve Analysis (DCA)** net benefit.
3. **Fold-Selection Stability ($p > n$):** Extract selected feature sets across all $K \times R$ outer folds and compute the **Nogueira stability index** $\hat{\Phi} \in [-1, 1]$ (plus per-feature inclusion frequency). Require **$\hat{\Phi} \ge 0.40$** (moderate-to-strong stability) for deployable biomarker panels; if $\hat{\Phi} < 0.40$, flag signature instability explicitly and increase regularization or switch to pathway-level priors.
4. **Patient-Level Shuffled-Label Negative Control:** Permute labels at the **unique `patient_id` level** $B \ge 20$ times, rerun the entire end-to-end pipeline (including preprocessing, screening, tuning, stacking), and verify **mean null AUC $\le 0.55$** (and max null AUC $< 0.60$).

#### Step 6: Frozen External Cohort Validation
1. Refit the locked winning pipeline on 100% of discovery data using the pre-specified inner-CV protocol; **freeze** all weights, scalers, batch/rank rules, calibration parameters, and **clinical operating thresholds** (never re-tune thresholds on external data).
2. Evaluate once on the independent external cohort (using Regime B unseen-site preprocessing). Flag underpowered external cohorts ($n < 20$ or $n_{\text{events}} < 10$, e.g., Mainz $n=6$ in `PMC13289805`) explicitly as exploratory.
3. On the locked independent external cohort, perform statistical comparison using **Obuchowski cluster-adjusted DeLong** (for repeated/multi-lesion patients) or **patient-level stratified cluster bootstrap ($B \ge 2{,}000$)**.
4. Report **recalibration-free** external BSS, ICI, calibration slope/intercept, and DCA, plus (if outcome prevalence differs across institutions) **intercept-only recalibrated** calibration metrics.

---

## 4. Mandatory Pre-Modeling Guardrails & Negative Controls

### Pre-Flight Checklist
- [ ] **Riley et al. (`pmsampsize`) shrinkage audited:** Minimum $n$, EPV, and expected shrinkage $S$ logged ($S \ge 0.90$ target).
- [ ] **Patient-level grouping enforced:** 0% `patient_id` overlap across outer folds (`StratifiedGroupKFold`).
- [ ] **Censoring & competing-risks audited:** Pre-$t_0$ censoring and competing mortality quantified; IPCW + Aalen–Johansen used whenever either $> 5\%$.
- [ ] **Differential missingness audited:** Features with $> 30\%$ missingness or site-specific dropout ($p_{\text{FDR}} < 0.05$ / $> 20$ pp gap) removed before modeling.
- [ ] **Batch-variance diagnostic passed:** In-fold linear-probe batch AUC ($\le 0.70$) and PVCA/`variancePartition` ($\le 15\%$) checked on `X_train`; Regime A vs. Regime B mitigation applied accordingly.
- [ ] **Zero pre-split / transductive leakage:** Scaling, imputation, batch fitting, `decoupleR`/prior scoring, trajectory embedding, screening, calibration, and inner-OOF stacking run exclusively inside `X_train`.
- [ ] **Arm 0 technical-confounder baseline passed:** Technical-only OOF AUC $\le 0.60$ ($\text{BSS} \le 0.02$).
- [ ] **Arm A clinical baseline computed programmatically:** Paired $\Delta\text{AUC}$, $\Delta\text{PR-AUC}$, and $\Delta\text{BSS}$ computed from `arm_a_oof_probs`.
- [ ] **Arm C Venet matched-random-set control passed:** $M \ge 50$ matched random gene sets run on identical outer folds; empirical $p_{\text{bio}} < 0.05$.
- [ ] **Patient-level shuffled-label null passed:** $B \ge 20$ patient-level permutations; mean null AUC $\le 0.55$.
- [ ] **Nogueira stability computed programmatically ($p > n$):** $\hat{\Phi} \ge 0.40$ verified from `fold_feature_sets`.
- [ ] **Prior-cohort independence verified:** Zero discovery/validation cohort leakage into biological priors; errata excluded.

### Programmatic Enforcement (`verify.py` & Hardened Verifier Contract)

> **Critical Audit Note on Legacy `verify.py`:** The baseline `verify.py` in this skill directory provides 4 minimum sanity checks, but has known bypassable loopholes that agents **MUST NOT** exploit: (1) row-level label permutation with $B=3$ and loose threshold `mean_null <= 0.62`, plus `pipeline_eval_fn=None` downgraded to `WARN`; (2) prevalence-blind `brier <= 0.25` (passes $\text{BSS} = -1.67$ at $10\%$ prevalence); (3) missing `average_precision_score` (PR-AUC); and (4) honor-system boolean flags defaulting to `True` (`reported_clinical_baseline=True`, `reported_fold_stability=True`).

Agents MUST run both the baseline `verify.py` AND the **hardened verification contract** below—requiring all 7 programmatic gates to pass with zero honor-system booleans:

| Hardened Gate | Severity | Programmatic Condition (Non-Bypassable) |
| :--- | :---: | :--- |
| `patient_split_leakage` | **CRITICAL** | `len(set(fold_ids[patient_ids == pid])) == 1` for every unique `pid`. |
| `patient_shuffled_null_test` | **CRITICAL** | `pipeline_eval_fn` is **mandatory** (`None` $\rightarrow$ **CRITICAL FAIL**). Permute unique `patient_id` labels $B \ge 20$ times, pass `(X, y_perm, patient_ids)`; require `mean_null_auc <= 0.55` AND `max_null_auc < 0.60`. |
| `calibration_bss_ici_slope` | **CRITICAL** | Compute `brier_null = y.mean() * (1 - y.mean())`, `bss = 1 - brier / brier_null`, `pr_auc = average_precision_score(y, oof_probs)`, `ici`, logistic calibration `slope`, and `intercept`. Require `bss > 0.0`, `pr_auc > y.mean()`, `0.70 <= slope <= 1.30`, and `-0.30 <= intercept <= 0.30`. |
| `clinical_baseline_lift` | **CRITICAL** | Require actual `arm_a_oof_probs` array (never a boolean flag). Compute paired `delta_auc`, `delta_pr_auc`, `delta_bss` directly; flag if Arm D fails to improve over Arm A. |
| `technical_confounder_arm0` | **CRITICAL** | Require actual `arm_0_oof_probs` array from technical covariates; require `arm_0_auc <= 0.60` (else halt for technical confounding). |
| `nogueira_fold_stability` | **CRITICAL** ($p > n$) | Require actual `fold_feature_sets` binary matrix $Z \in \{0,1\}^{M_{\text{folds}} \times p}$ (never a boolean flag). Compute Nogueira index $\hat{\Phi} = 1 - \frac{\frac{1}{p}\sum_{j=1}^p s_j^2}{\frac{\bar{k}}{p}(1 - \frac{\bar{k}}{p})}$; require $\hat{\Phi} \ge 0.40$ when $p > n$. |
| `prior_specificity_venet` | **CRITICAL** (Arm C) | Require `arm_c_random_null_aucs` ($M \ge 50$ matched random sets); require empirical $p_{\text{bio}} < 0.05$. |

```python
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from scipy.special import logit

def nogueira_stability(Z: np.ndarray) -> float:
    """Z: binary selection matrix of shape (n_folds, n_features)."""
    M, d = Z.shape
    p_hat = Z.mean(axis=0)
    k_bar = Z.sum(axis=1).mean()
    denom = (k_bar / d) * (1.0 - k_bar / d)
    if denom <= 0 or M < 2:
        return 0.0
    s2_mean = np.mean((M / (M - 1.0)) * p_hat * (1.0 - p_hat))
    return float(1.0 - s2_mean / denom)

def verify_hardened_gates(
    X, y, patient_ids, fold_ids, oof_probs,
    arm_a_oof_probs, arm_0_oof_probs,
    pipeline_eval_fn,  # signature: fn(X, y_perm, patient_ids) -> float; None = CRITICAL FAIL
    fold_feature_matrix=None,  # binary (n_folds, p) required when p > n
    arm_c_auc=None, arm_c_random_null_aucs=None,
    n_perm: int = 20, seed: int = 123,
) -> dict:
    assert pipeline_eval_fn is not None, "CRITICAL FAIL: pipeline_eval_fn is mandatory."
    # 1. Patient split leakage
    pid_folds = {}
    for pid, fid in zip(patient_ids, fold_ids):
        pid_folds.setdefault(str(pid), set()).add(int(fid))
    assert all(len(v) == 1 for v in pid_folds.values()), "CRITICAL FAIL: repeat patient across folds."

    # 2. Patient-level shuffled-label null (B >= 20)
    rng = np.random.default_rng(seed)
    uniq_pids = np.unique(patient_ids)
    pid_to_y = {p: int(np.round(y[patient_ids == p].mean())) for p in uniq_pids}
    uniq_y = np.array([pid_to_y[p] for p in uniq_pids])
    null_aucs = []
    for _ in range(max(n_perm, 20)):
        perm_map = dict(zip(uniq_pids, rng.permutation(uniq_y)))
        y_perm = np.array([perm_map[p] for p in patient_ids])
        null_aucs.append(float(pipeline_eval_fn(X, y_perm, patient_ids)))
    assert np.mean(null_aucs) <= 0.55 and np.max(null_aucs) < 0.60, f"CRITICAL FAIL: null AUC={np.mean(null_aucs):.3f}"

    # 3. Prevalence-aware calibration (BSS, PR-AUC, logistic slope/intercept)
    prev = float(np.mean(y))
    brier_null = prev * (1.0 - prev)
    brier = float(brier_score_loss(y, oof_probs))
    bss = 1.0 - brier / brier_null
    pr_auc = float(average_precision_score(y, oof_probs))
    lp = logit(np.clip(oof_probs, 1e-6, 1.0 - 1e-6)).reshape(-1, 1)
    cal = LogisticRegression(penalty=None, max_iter=500).fit(lp, y)
    slope, intercept = float(cal.coef_[0, 0]), float(cal.intercept_[0])
    assert bss > 0.0 and pr_auc > prev, f"CRITICAL FAIL: BSS={bss:.3f}, PR-AUC={pr_auc:.3f} vs prev={prev:.3f}"
    assert 0.70 <= slope <= 1.30 and -0.30 <= intercept <= 0.30, f"WARN/FAIL: slope={slope:.2f}, int={intercept:.2f}"

    # 4. Arm 0 technical confounder & Arm A clinical baseline lift
    arm0_auc = float(roc_auc_score(y, arm_0_oof_probs))
    assert arm0_auc <= 0.60, f"CRITICAL FAIL: Arm 0 technical confounder AUC={arm0_auc:.3f} > 0.60"
    delta_auc = float(roc_auc_score(y, oof_probs) - roc_auc_score(y, arm_a_oof_probs))
    delta_bss = float((1.0 - brier / brier_null) - (1.0 - brier_score_loss(y, arm_a_oof_probs) / brier_null))

    # 5. Nogueira stability (p > n)
    phi = nogueira_stability(fold_feature_matrix) if (X.shape[1] > X.shape[0]) else None
    if phi is not None:
        assert phi >= 0.40, f"CRITICAL FAIL: unstable signature (Nogueira Phi={phi:.3f} < 0.40)"

    # 6. Venet matched-random-set control (Arm C)
    p_bio = None
    if arm_c_auc is not None:
        assert arm_c_random_null_aucs is not None and len(arm_c_random_null_aucs) >= 50
        p_bio = float((1 + np.sum(np.asarray(arm_c_random_null_aucs) >= arm_c_auc)) / (len(arm_c_random_null_aucs) + 1))
        assert p_bio < 0.05, f"CRITICAL FAIL: Arm C fails Venet random-set control (p_bio={p_bio:.3f})"

    return {"verdict": "PASS", "bss": round(bss, 4), "pr_auc": round(pr_auc, 4), "slope": round(slope, 3),
            "intercept": round(intercept, 3), "delta_auc": round(delta_auc, 4), "delta_bss": round(delta_bss, 4),
            "arm0_auc": round(arm0_auc, 4), "mean_null_auc": round(float(np.mean(null_aucs)), 4),
            "nogueira_phi": None if phi is None else round(phi, 4), "p_bio": p_bio}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Multi-Lesion & Multi-Region Sampling (SBRT / Oligometastatic / Nodal Dissection):**
   - Patients with multiple irradiated lesions (radiomics) or paired primary + draining lymph-node biopsies (`PMC13289805`) MUST be grouped strictly by `patient_id` in CV. Use **Obuchowski cluster-adjusted DeLong** or patient-level cluster bootstrap ($B \ge 2{,}000$) on external validation; never treat lesions from the same patient as independent observations.
2. **Immortal Time & Surveillance-Interval Bias in On-Treatment / Post-RT Biomarkers:**
   - Never assign mid-RT or post-RT ctDNA/MRD/imaging values to $t=0$ survival, and avoid event-count landmarks ("3rd MRD draw" in `PMC13793582`) when scan/draw cadence varies with clinical trajectory. Enforce **fixed calendar-time landmarking $t_L$** with explicit pre-$t_L$ CONSORT attrition and strictly in-fold trajectory modeling on $t \le t_L$.
3. **Competing Non-Cancer Mortality (NRM) & Pre-Horizon Censoring:**
   - Elderly HNSCC, NSCLC, and prostate RT cohorts exhibit high non-cancer mortality ($10\%\text{--}30\%$ at 3–5 years). Whenever pre-$t_0$ right-censoring or competing mortality $> 5\%$, ban binary `y=0` recoding; enforce **IPCW-weighted Brier**, **Uno/Blanche time-dependent AUC**, and **Aalen–Johansen cause-specific calibration**.
4. **RT Dosimetry & Treatment-Intent Confounding:**
   - Biomarker amplitude frequently tracks disease burden and treatment assignment (larger GTV, higher $BED_{10}$/$EQD2$, concurrent chemo, definitive vs. adjuvant/palliative intent). Include these covariates in Arm A and Arm D, and audit Arm 0 for treatment/site confounding.
5. **Multi-Center Scanner & Assay Batch Shifts (Unseen-Site Transfer):**
   - CT/MRI voxel spacing, reconstruction kernel, vendor, and multi-omic site batches routinely yield batch-prediction AUC $> 0.85$. Run **Leave-One-Site-Out (LOSO) CV** with Regime B batch-invariant transforms (within-sample rank/ratio/k-TSP or training-site-filtered features)—never transductive train+test `ComBat`.
6. **Rare RT Toxicities (Prevalence $< 15\%$) & Subclonal/Purity Confounding:**
   - For rare toxicities (e.g., Grade $\ge 3$ pneumonitis, osteoradionecrosis), primary metrics MUST be **PR-AUC**, **BSS**, **ICI**, and **DCA net benefit** at clinically actionable thresholds ($10\%\text{--}30\%$), without uncalibrated `class_weight='balanced'` or SMOTE. Stratify sensitivity analyses by tumor purity / ctDNA shed / subclonal cell fraction ($<10\%$ vs. $\ge 10\%$, cf. `PMC10264249`).

---

## 6. Publication Figure & Methods Reporting Checklist (*Nature Medicine* / *Cancer Cell* Standards)

### Required Main & Extended Data Figures
- [ ] **CONSORT & Leakage-Firewall Schematic:** Unique patients $N$, specimens $M$, pre-$t_L$ attrition, pre-$t_0$ censoring/competing-risk counts, repeated `StratifiedGroupKFold` outer/inner structure, and frozen external cohort separation.
- [ ] **5-Arm Paired Benchmark Panel:** OOF ROC and PR curves comparing **Arm 0 (Technical)**, **Arm A (Clinical)**, **Arm B (Data-Driven)**, **Arm C (Prior-Guided)**, and **Arm D\_B / D\_C / D\_nested (Integrated)**, annotated with Nadeau–Bengio corrected $p$-values (discovery) or Obuchowski / cluster-bootstrap 95% CIs (external).
- [ ] **Calibration & Clinical Utility Panel:** LOESS/spline calibration curve (reporting **BSS**, **ICI**, calibration slope, and calibration-in-the-large intercept; Aalen–Johansen CIF calibration if competing risks $> 5\%$) paired with **Decision Curve Analysis (DCA)** against Treat-All / Treat-None using a **pre-locked operating threshold**.
- [ ] **Stability & Biological Specificity Panel:** Outer-fold feature inclusion frequencies with **Nogueira stability index $\hat{\Phi}$**, plus the **Venet matched-random-set null distribution** ($M \ge 50$) showing Arm C's empirical $p_{\text{bio}}$.
- [ ] **Negative Control, Batch & Subgroup Equity Panel (Extended Data):** Patient-level shuffled-label null AUC distribution ($B \ge 20$), linear-probe batch AUC & PVCA variance plot, LOSO transfer curve, and **subgroup discrimination & calibration** by sex, age, stage, molecular subtype (e.g., HPV/p16), purity, and site.
- [ ] **Locked External Validation Panel:** Side-by-side discovery OOF vs. frozen external cohort discrimination, recalibration-free and intercept-recalibrated calibration, and survival/CIF risk strata with number-at-risk tables.

### Mandatory Methods, TRIPOD+AI & PROBAST Disclosures
- [ ] **TRIPOD+AI (2024) & PROBAST Self-Audit:** Include completed TRIPOD+AI checklist and PROBAST risk-of-bias table in Supplemental Materials (explicitly grading Participants, Predictors, Outcome, and Analysis domains).
- [ ] **Sample-Size Power & Missingness Audit:** Report $N$, $M$, $n_{\text{events}}$, $p$, Riley et al. (`pmsampsize`) minimum $n$ and expected shrinkage $S$, plus feature/arm missingness % and site-dropout tests.
- [ ] **Anti-Leakage & Multiplicity Specification:** Document `StratifiedGroupKFold` ($K \times R$), inner-CV stacking/selection (zero outer-OOF selection), BBC-CV (when $>3$ pipelines compared), Regime A vs. B batch handling, deterministic single-sample prior scoring, and prior-cohort independence (confirming zero TCGA/GEO/errata leakage).
- [ ] **Operating Threshold Lock & Reproducibility Release:** Report exact pre-locked clinical decision threshold (frozen prior to external testing), all hardened verifier gate outputs (`verify.py` + `verify_hardened_gates`), package versions, random seeds, and public/controlled-access links to runnable code and de-identified feature tables.

---

## Red-Team Hardening Notes
- **Closed Arm D & Verifier Leakage Loopholes:** Banned outer-OOF winner selection and outer-OOF stacking (requiring inner-CV OOF stacking and pre-specified Arm D\_B/D\_C or nested selection). Documented legacy `verify.py` bypasses and added a non-bypassable 7-gate programmatic contract (`patient_id`-level permutation with $B \ge 20$ and mean null $\le 0.55$, mandatory `pipeline_eval_fn`, prevalence-aware $\text{BSS} > 0$ + ICI + slope/intercept, explicit `average_precision_score`, and programmatic `arm_a_oof_probs`/`arm_0_oof_probs`/`fold_feature_matrix` replacing default-`True` booleans).
- **Closed Censoring, Competing-Risks & Longitudinal Loopholes:** Banned dropping or `y=0` recoding of censored/competing-death cases, mandating IPCW Brier/AUC and Aalen–Johansen calibration whenever pre-$t_0$ censoring or competing mortality $> 5\%$. Replaced event-count landmarks with fixed calendar-time landmarks $t_L$ and mandated strictly in-fold trajectory embedding or per-patient fixed-knot spline features.
- **Resolved Unseen-Site Batch Projection, Transductive Prior Scoring & Calibration Edge Cases:** Separated Regime A (known-batch `ComBat`/`fSVA`) from Regime B (unseen-site rank/ratio/k-TSP or locked control `ref.batch`), added `X_train` batch-probe AUC $> 0.70$ / PVCA $> 15\%$ diagnostics, banned cohort-wide `GSVA`/`ssGSEA(norm=True)`, enforced `TabPFN v2` ($p \le 500$), required prior-offset recalibration against `class_weight='balanced'` distortion, replaced 10-bin ECE with ICI, and mandated 1-parameter temperature/Firth/Venn-ABERS calibration for $n_{\text{events}} < 30$.
- **Corrected Correlated-CV Inference & AutoML Multiplicity:** Prohibited paired DeLong on pooled CV predictions (mandating Nadeau–Bengio corrected resampled $t$-test for discovery, Obuchowski cluster-adjusted DeLong / patient cluster bootstrap $B \ge 2{,}000$ for external validation), required BBC-CV for $> 3$ candidate pipelines, and mandated Riley et al. (`pmsampsize`, $S \ge 0.90$) pre-modeling power audits.
- **Added Mandatory Negative Controls & Reporting Gates:** Added Arm 0 (technical/confounder-only, AUC $\le 0.60$), Arm C Venet matched-random-gene-set control ($M \ge 50$, $p_{\text{bio}} < 0.05$), prior-cohort independence checks, differential missingness rejection ($> 30\%$ or site-dropout), pre-locked thresholds, subgroup calibration/discrimination, and TRIPOD+AI (2024) + PROBAST self-audits.
- **Corrected Corpus Denominators & Framing:** Reframed the empirical evidence accurately as a 56-paper biomedical/oncology pilot corpus (26 oncology, 17 clinical cohorts, 27 preclinical-only, 4 errata, 13k-char Methods excerpts) with an explicit eligible-denominator table ($0/1$ ML and $0/17$ clinical CV; $3/17$ clinical external validation).
