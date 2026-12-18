---
name: bulk-rnaseq-deg-batch-rigor
description: Enforces top-journal methodological rigor for bulk tumor RNA-seq differential gene expression, batch-outcome confounding control, LFC shrinkage (apeglm/ashr), BH-FDR guardrails, and radiation oncology hypoxia/immune pathway enrichment.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; DE & Pathway/GSEA archetype n=8 [14.3%]; Bulk RNA-seq modality n=6)"
verifier: verify.py
---

# Bulk RNA-seq Differential Expression, Batch Confounding & Pathway Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Bulk tumor transcriptomics for radiation sensitivity/resistance, pre- vs. post-RT biopsies, hypoxia/immune pathway enrichment, batch-outcome confounding control, shrinkage LFC estimation, and BH-FDR enforcement.

---

## 1. When to Use / When NOT to Use

### Use This Skill When
- Running bulk tumor RNA-seq differential gene expression (DGE) across radiation sensitivity/resistance phenotypes, treatment arms, paired pre-/post-RT biopsies, or molecular/hypoxia/immune subtypes.
- Performing pathway or transcriptional activity enrichment (`limma::camera`, `fgsea`, `limma::fry`/`ROAST`, `decoupleR`, `GSVA`) for radiobiology axes (DNA damage repair, hypoxia, cGAS-STING/interferon, T-cell exhaustion, EMT).
- Auditing or harmonizing multi-batch, multi-center, FFPE + fresh-frozen, or TCGA + institutional bulk RNA-seq cohorts.

### Do NOT Use This Skill When
- **Single-cell / single-nucleus cell-level testing:** Never apply bulk NB models or Wilcoxon tests treating individual cells as independent replicates. Aggregate counts to **pseudobulk per biological replicate** first, then apply this protocol.
- **Supervised biomarker modeling / radiomic-transcriptomic ML prediction:** Route to `small-n-biomarker-automl-validation` (requires nested cross-validation and leakage-free pipelines).
- **Time-to-event clinical outcome modeling (LR, DM, OS, competing mortality):** Route to `survival-competing-risks-radonc`. **Do not** construct binary `rt_response` groups by naively dichotomizing right-censored or competing-risk survival data (see Section 5.1).
- **Microarray intensity data:** Do not use negative binomial count models (`DESeq2`/`edgeR`); use `limma` empirical Bayes directly on log2-normalized intensities.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Inferential DGE Immediately)
1. **Complete batch-outcome confounding (rank-deficient design):** All radiation-resistant samples come from Batch A and all sensitive samples from Batch B (`matrix_rank(X_design) < n_cols` or Cramér's $V \ge 0.95$). **No statistical method—and no `batch_adjusted=True` flag—can separate batch from biology.** Halt inferential DGE, report unidentifiability, and require balanced re-sequencing or an external cohort.
2. **Unlogged counts or TPMs in linear/Gaussian models:** Passing unlogged counts, unlogged TPM/FPKM (`max > 35`), or integer-count matrices into linear models, t-tests, or Gaussian `ComBat` violates mean-variance structure and invalidates inference.
3. **Pre-adjusted ComBat matrices fed into downstream DGE:** Applying `ComBat` or `ComBat-seq` before fitting unadjusted DGE—especially when batch correlates with outcome—shrinks residual variance, distorts degrees of freedom, and severely inflates false positives.
4. **Naive dichotomization of censored/competing-risk survival endpoints:** Grouping early-censored patients or competing non-cancer/distant-metastasis deaths into `"locally controlled"` / `"radiosensitive"` invalidates the biological contrast (Section 5.1).
5. **Unmodeled patient pseudoreplication:** Treating multiple biopsies from the same patient (e.g., paired pre-/post-RT or multi-region samples) as independent replicates without paired fixed effects or random-effect blocking (`duplicateCorrelation`).

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that **Differential Expression & Pathway/GSEA** represents **8/56 papers (14.3%)** and **Bulk RNA-seq** spans **6/56 papers (10.7%)**. Because the full `N = 56` corpus is heterogeneous (including cryo-EM, clinical trials, and Author Corrections), we report both overall corpus rates and disaggregated rates within the DE/GSEA archetype (`n = 8`) and Bulk RNA-seq modality (`n = 6`):

| Rigor Indicator | All Corpus (`N = 56`) | DE & Pathway/GSEA (`n = 8`) | Bulk RNA-seq Modality (`n = 6`) | Risk in Bulk Tumor Transcriptomics |
|---|---:|---:|---:|---|
| Multiple-testing correction | **21.4%** (12/56) | **37.5%** (3/8) | **16.7%** (1/6) | Unadjusted `p < 0.05`/`0.01` yields hundreds of false DEGs |
| Batch correction addressed | **5.4%** (3/56) | **12.5%** (1/8) | **16.7%** (1/6) | Sequencing run, FFPE, or center shifts masquerading as RT resistance |
| Code or data availability | **16.1%** (9/56) | **25.0%** (2/8) | **16.7%** (1/6) | Non-reproducible pipelines; missing count matrices or scripts |
| External validation cohort | **8.9%** (5/56) | **12.5%** (1/8) | **33.3%** (2/6) | Cohort-specific batch or clinical artifacts mistaken for biology |
| PH check / competing risks | **5.4%** (3/56) | **0.0%** (0/8) | **0.0%** (0/6) | Invalid clinical prognostic claims from DEG signatures |
| Cross-validation used | **0.0%** (0/56) | **0.0%** (0/8) | **0.0%** (0/6) | Overfit gene signatures with inflated apparent separation |

Top software tools reported in the DE & Pathway/GSEA cluster are `FlowJo`, `Seurat`, `GraphPad Prism`, `DESeq2`, `Trim Galore`, `plotly`, `RStudio`, and `Living Image`—underscoring heavy reliance on GUI/plotting tools over auditable statistical pipelines.

### Corpus Exemplars & Documented Failure Modes (Modality-Labeled)
- **Bulk RNA-seq Rigor Exemplar — PMC7618359 (`PMID: 39747433`, *Nature Immunology*, 2025; Modality: Bulk RNA-seq):** Runs `STAR` + `Rsubread` + `DESeq2` Wald testing with BH-FDR throughout, proactively excludes sex-chromosome (X/Y) and immunoglobulin genes prior to DGE to prevent sex-imbalance confounding, and prunes redundant GO terms via `clusterProfiler::simplify` (cutoff `0.7`)—though batch correction and code/data release remain unreported.
- **Bulk Multi-Cohort Failure Mode — PMC11333289 (`PMID: 38867059`, *Nature Aging*, 2024; Modality: DNA Methylation + Bulk RNA-seq):** Integrates murine and public cohorts using `minfi` quantile normalization and preranked GSEA, but relies on unadjusted `P < 0.01` cutoffs, explicitly omits multiple-testing correction in GO enrichment (`GREAT`), and leaves cross-cohort batch effects unaddressed.
- **Bulk + scRNA-seq Reproducibility Gap — PMC12416865 (`PMID: 40645187`, *Cancer Cell*, 2025; Modality: Bulk RNA-seq + scRNA-seq):** Deposits newly generated bulk RNA-seq and CD45+ scRNA-seq datasets in GEO (`GSE260480`–`GSE260482`), but generates no reusable analysis code and lists only basic gating/plotting tools (`FlowJo`, `plotly`, `GraphPad Prism`, `RStudio`) in the available methods excerpt.
- **Cross-Modality Inference Benchmark — PMC10264249 (`PMID: 36424487`, *Nature Biotechnology*, 2022; Modality: Strand-seq `WES/WGS/Targeted DNA`, not bulk RNA-seq):** In *scNOVA*, authors mask somatic copy-number-altered (SCNA) genes before differential nucleosome-occupancy testing, benchmark `DESeq2` vs. PLS-DA by subclonal fraction (`<10%` vs. `>=10%`), and enforce 10% FDR throughout. Crucially—consistent with Hard-Stop #3—they restrict `ComBat-seq` to unsupervised batch removal/dimensionality reduction while modeling library batch as a **random effect inside a linear mixed model** for statistical inference.
- **Cross-Modality Artifact & Reporting Lessons:** `PMC13720956` (`PMID: 42907582`, *Nature Immunology*, 2026; spatial/scRNA-seq) explicitly removes clonotype-confounding *Ighv* genes prior to embedding; `PMC12994606` (`PMID: 41576930`, *Cancer Cell*, 2026; snRNA-seq + Visium) adopts modern `decoupleR` pathway inference with Zenodo deposit yet omits original code and test details; `PMC13498420` (`PMID: 41786978`, *Nature Immunology*, 2026; scRNA-seq) enforces strict QC and Bonferroni DE testing yet omits cross-sample batch adjustment.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Never substitute legacy heuristics when a modern maintained standard applies.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Quantification & Length Coupling | `TopHat` / `Cufflinks` / `HTSeq` FPKM; passing raw TPMs to DGE | `Salmon` (selective alignment + `--gcBias --seqBias`) + `tximport`: use `countsFromAbundance="no"` via `DESeqDataSetFromTximport` for `DESeq2`, OR `countsFromAbundance="lengthScaledTPM"` (or `edgeR::scaleOffset` with `txi$length`) for `edgeR`/`limma::voom`; alternatively `STAR` 2-pass + `featureCounts`; aggregate QC in `MultiQC` |
| Gene Filtering | Arbitrary CPM cutoffs using outcome labels; leaving constant genes | Outcome-blind filtering via `edgeR::filterByExpr(counts, design)` or `>=10` counts in `>= min_group_n` samples; zero constant genes (`std < 1e-8`) |
| Normalization & Scale | `log2(TPM+1)` in linear models (lacks cross-sample TMM composition normalization & mean-variance weights); `rlog` for `n > 30` | Internal NB size factors (`DESeq2`/`edgeR` TMM) for count DGE; **`limma::voomWithQualityWeights`** (or `limma::voom` / `limma-trend`) on **TMM-normalized counts** for linear modeling; restrict **`vst`** strictly to PCA, clustering, and visualization (`rlog` deprecated for `n > 30`) |
| Batch Adjustment for DGE | Pre-running `ComBat` / `ComBat-seq` then unadjusted DGE | **Design-matrix covariate adjustment** (`~ batch + covariates + outcome`); `sva::svaseq` (only if `n >= 20–30`, `n.sv <= floor(n/10)`) or `RUVSeq`; `ComBat-seq` / `removeBatchEffect` **strictly** for visualization or leak-free cross-cohort scoring |
| DGE Testing Engine | Student's t-test / Mann-Whitney on TPMs; using `PyDESeq2` for FFPE weights or mixed effects | `DESeq2` (Wald/LRT), `edgeR::glmQLFTest`, or `limma::voomWithQualityWeights` (mandatory for FFPE/low-TIN or heterogeneous clinical cohorts; add `duplicateCorrelation` for paired/repeated measures). **`PyDESeq2` boundary:** permitted **only** for standard single-contrast NB Wald + `apeglm`-style shrinkage; **prohibited** for quality weights, `duplicateCorrelation`, or complex `ashr`/`treat` contrasts |
| Effect-Size & Composite-Null Testing | Unshrunken MLE `log2FoldChange`; post-hoc `padj < 0.05 & |LFC| > 1` double filtering without composite null | **Shrinkage LFC**: `apeglm` (single contrast) or `ashr` (complex contrasts/interactions) via `DESeq2::lfcShrink`. When enforcing a biological LFC floor, use composite-null testing (`DESeq2::results(lfcThreshold=...)` or `limma::treat`) |
| Multiple Testing | Raw `p < 0.05` / `0.01`; post-hoc truncated DEG tables | **Benjamini-Hochberg FDR** (`padj < 0.05`, or pre-specified `0.10` exploratory) across all tested genes; hierarchical/global FDR (`stageR` or `limma::decideTests(method="global")`) across multi-contrast panels |
| Pathway & Signature Analysis | Uncorroborated `fgsea` alone (ignores inter-gene correlation); thresholded ORA (`DAVID`); unadjusted t-tests on `GSVA` | Deterministic Ensembl-to-HGNC deduplication -> **`limma::camera`** (inter-gene correlation-adjusted) or **`limma::fry`/`ROAST`** (or phenotype-permutation GSEA when `n >= 15/group`) to corroborate multilevel `fgsea` (ranked by moderated `stat`, not raw LFC) + **`decoupleR`** (PROGENy/CollecTRI); group comparisons on `GSVA`/`ssGSEA` scores via **`limma` + BH-FDR** |

### Step-by-Step Execution Order
1. **Ingest, Identity Verification & Clinical Alignment:** Verify 1:1 sample ID mapping across expression and metadata (`batch`, `sequencing_run`, `preservation_type`, `patient_id`, `outcome`).
   - For **paired/longitudinal biopsies**, run SNP-based genotype concordance (`Somalier` or `NGSCheckMate`: require `IBS > 0.85` same-patient and `IBS < 0.30` cross-patient). Never rely solely on `XIST`/`RPS4Y1`, which misses 100% of same-sex swaps and is confounded by somatic ChrY loss (`LOY`) in male tumors.
2. **Quantitative Outcome-Blind QC & Filtering:** Apply explicit numeric sample cutoffs before modeling:
   - **Library depth:** Exclude `< 10M` uniquely mapped reads (target `>= 20M`).
   - **Alignment & contamination:** Flag/exclude mapping rate `< 50–60%`, rRNA fraction `> 10%`, or mitochondrial RNA fraction `> 20%`.
   - **FFPE RNA integrity (`RSeQC TIN`):** Exclude samples with median `TIN < 50`; for `TIN 50–65`, mandate `limma::voomWithQualityWeights`.
   - **Gene filtering:** Remove zero-variance genes (`std < 1e-8`), `>= 5%` missingness (log-matrix inputs), and low-count genes via outcome-blind `filterByExpr` before any hypothesis test.
3. **Diagnostic PCA & Batch-Outcome Confounding Audit:** Compute `vst`-scaled PCA across **all top PCs explaining $\ge 5\%$ variance** (not solely PC1–PC3).
   - **Test batch-outcome association:** Use Pearson $\chi^2$ for categorical outcomes when all expected cell counts $\ge 5$; **Fisher's / Freeman-Halton exact test** when any expected cell count `< 5`; and **Kruskal-Wallis / one-way ANOVA** for continuous outcomes. Compute Cramér's $V$ and exact design-matrix rank `matrix_rank(X_design)`.
   - **Decision rules:**
     - Rank-deficient (`matrix_rank(X_design) < n_cols` or Cramér's $V \ge 0.95$): **HARD STOP**.
     - Significant batch structure (`max_r2 > 0.15` on any PC explaining $\ge 5\%$ variance, **regardless of `batch_p`**): **Mandatory design-matrix adjustment** (`~ batch + outcome`).
     - Partially confounded (`batch_p < 0.05` and `max_r2 > 0.15`): Run mandatory **within-batch sensitivity analysis** across batches with `n >= 3/group`—require **`>= 80%` sign concordance**, **Spearman $\rho \ge 0.60$** on top DEGs, and fit a `~ batch * outcome` interaction heterogeneity check.
4. **Fit Statistical Model & Latent Confounder Guardrails:**
   - Raw counts (`n < 50/group`, uniform quality): `DESeq2` (`DESeqDataSetFromTximport`, `design = ~ batch + covariates + outcome`) or `edgeR::glmQLFit` + `glmQLFTest`.
   - FFPE / variable-TIN / large clinical cohorts (`n >= 50/group`) or repeated measures: `limma::voomWithQualityWeights` on TMM-normalized counts (+ `duplicateCorrelation(block = patient_id)`).
   - **Latent unmeasured confounders (`svaseq`):** Use **only when `n >= 20–30`**; cap surrogate variables at **`n.sv <= floor(n / 10)`** (via `leek`/`be`); append SVs to the design matrix rather than regressing them out; and **re-estimate SVs strictly inside every negative-control permutation** so protecting `outcome` never leaks into null runs.
5. **Effect-Size Shrinkage, Composite-Null LFC & BH-FDR:**
   - Shrink `log2FoldChange` via `apeglm` (single contrast) or `ashr` (complex contrasts/interactions).
   - **Never** apply uncalibrated post-hoc double filtering (`padj < 0.05 & |LFC| > 1`) without warning of FDR distortion; when enforcing an LFC floor, use `DESeq2::results(lfcThreshold = ...)` or `limma::treat(fit, lfc = ...)`.
   - Compute BH-FDR across **all tested genes** (`len(deg_df) == n_genes_tested`); record exact counts of `padj = NA` genes from independent filtering vs. Cook's outlier removal. For multi-contrast studies, disclose total contrasts tested and apply `stageR` or global FDR control.
6. **Correlation-Aware Pathway & Signature Enrichment:**
   - Resolve Ensembl-to-HGNC duplicate symbols **deterministically** prior to ranking (e.g., retain the Ensembl ID with highest `baseMean` per HGNC symbol; document exact count collapsed).
   - Rank all tested genes by moderated signed test statistic (Wald `stat` or `limma` moderated *t*, never raw LFC).
   - Because gene-permuting `fgsea` assumes gene independence and inflates false positives on co-expressed hypoxia/immune/EMT modules, **corroborate every `fgsea` discovery (`minSize=15`, `maxSize=500`, versioned MSigDB)** with **`limma::camera`** (inter-gene correlation-adjusted) or **`limma::fry`/`ROAST`** (or phenotype-permutation GSEA when `n >= 15/group`).
   - Complement with `decoupleR` (PROGENy pathway / CollecTRI regulon activity); compare sample-level `GSVA`/`ssGSEA` scores across groups strictly via **`limma` + BH-FDR**.
7. **Run Hardened Verification, Positive Controls & Negative Controls:** Execute Section 4 audit gates before emitting any figure or claim.

---

## 4. Mandatory Pre-Modeling Guardrails, Positive & Negative Controls

### Mandatory Pre-Flight & Control Checklist
- [ ] **Genotype & replicate integrity:** Paired/longitudinal biopsies verified via `Somalier`/`NGSCheckMate` (`IBS > 0.85` same-patient, `< 0.30` cross-patient); zero unmodeled duplicate `patient_id`s.
- [ ] **Positive control (Contrast sign-inversion check):** Programmatically verify directionality of canonical biological markers to guarantee reference levels were not inverted—e.g., `CDKN1A`/`MDM2` upregulated post-RT, `CDKN2A` upregulated in HPV+ vs. HPV- HNSCC, or `CA9`/`VEGFA`/`SLC2A1` concordantly upregulated in hypoxic vs. normoxic contrasts.
- [ ] **Negative control 1 — Within-batch label permutation (`>= 50` permutations):** Permute `outcome` within batch strata (re-estimating `svaseq` SVs *inside* each permutation if SVs are used). **Pass criteria:** median permuted `FDR < 0.05` discoveries `== 0` (or empirical FDP `< 0.05`), genomic inflation factor $\lambda_{\text{GC}} \in [0.90, 1.15]$, and permuted raw `p < 0.05` rate $\in [0.03, 0.07]$.
- [ ] **Negative control 2 — Non-hypoxia / non-RT housekeeping panel:** **NEVER use `GAPDH` (direct HIF-1$\alpha$ target strongly induced by hypoxia) or `ACTB` (perturbed by RT/EMT/cytoskeletal remodeling).** Evaluate Eisenberg & Levanon stably expressed reference genes (`TBP`, `HPRT1`, `PPIA`, `RPLP0`, `EEF1A1`), `RUVg` empirical negative controls, or ERCC spike-ins; **pass criteria:** `|median(stat)| < 0.5` and reference-panel set enrichment **BH-FDR `> 0.10`**.
- [ ] **Negative control 3 — P-value calibration & dispersion/outlier check:** Verify raw p-value histogram is flat near `1.0`, inspect dispersion-mean trend (`plotDispEsts`/`plotSA`), and verify top DEGs survive Cook's distance / leave-one-sample-out influence checks.

### Executable Enforcement (`verify.py` + Mandatory Anti-Bypass Hardening Gates)
Every AI agent executing this skill **MUST** run `verify.py` (`verify_deg_analysis`) **AND** the non-overrideable hardening assertions below (closing v1 bypass loopholes in `verify.py` until v2 lands in code), halting immediately if any `CRITICAL` gate fails.

| Gate Name | Severity | Hardened Rule Enforced (v1 `verify.py` + Mandatory Anti-Bypass Contract) | Failure Remediation |
|---|---|---|---|
| `scale_hygiene` | **CRITICAL** | v1 fails if `max > 100.0`. **Hardened rule:** Fail if `max > 35.0`, OR if `>= 90%` of entries are exact integers with `max > 15` and `min >= 0` (unlogged counts/subsets), OR if `min < 0` on count/`log2(x+1)` matrices (allow negative values only for declared `voom` log2-CPM / `vst` matrices within `[-10, 35]`) | Keep raw integer counts strictly inside `DESeq2`/`edgeR`; pass TMM `voom` log2-CPM or `vst` to linear models/audit |
| `design_rank_confounding` | **CRITICAL (Un-overrideable)** | Compute design-matrix rank `matrix_rank(X_design) < n_cols` and Cramér's $V \ge 0.95$. **Cannot be overridden by `batch_adjusted=True`** | **HARD STOP:** Unidentifiable batch-outcome separation; abort DGE |
| `batch_confounding` | **CRITICAL** | If `batch_col is None`, fail unless `single_batch_verified=True`. Across **all PCs explaining $\ge 5\%$ variance**, compute max batch ANOVA $R^2$ (`max_r2`) and appropriate association test (exact test if any expected cell `< 5`; Kruskal-Wallis/ANOVA if continuous outcome). Fail if `max_r2 > 0.15` while `batch_adjusted=False` (**even if `batch_p >= 0.05`**). Also flag **`max_r2 < 1e-4`** across multi-level batches as suspected **pre-ComBat matrix leakage** | Add `batch_col` to design matrix (`~ batch + outcome`); never feed pre-ComBat matrices to DGE; run within-batch sensitivity check if `batch_p < 0.05` |
| `pseudoreplication` | **CRITICAL** | Require `patient_id_col`; fail if duplicated patients exist unless `paired_or_mixed_model=True` | Fit `~ patient_id + timepoint` or `limma::duplicateCorrelation(block = patient_id)` |
| `multiple_testing_fdr` | **CRITICAL** | Require both `p_value` and `fdr`/`padj` columns; verify `len(deg_df) == expr_df.shape[1]` (no post-hoc truncation); recompute exact BH-FDR via `multipletests(valid_p, method="fdr_bh")` (preserving `DESeq2` `NA` rows) and assert `max(|fdr - bh_expected|) < 1e-4` | Recompute BH-FDR across the complete tested gene set; never pass truncated tables or `fdr = p_value` |
| `feature_hygiene` | **WARN** | Flags any zero-variance genes (`std < 1e-8`) or overall missingness `>= 5%` | Filter constant/missing features outcome-blind prior to testing |

**Required Executable Agent Audit Block (Run Before Finalizing Any DGE Output):**
```python
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from statsmodels.stats.multitest import multipletests
from verify import verify_deg_analysis

def run_hardened_deg_audit(
    expr_df, meta_df, deg_df, outcome_col, patient_id_col,
    batch_col=None, batch_adjusted=False, single_batch_verified=False,
    paired_or_mixed_model=False, input_scale="voom_logcpm",
):
    # 1. Base verify.py audit
    base = verify_deg_analysis(
        expr_df=expr_df, meta_df=meta_df, deg_df=deg_df,
        outcome_col=outcome_col, batch_col=batch_col, batch_adjusted=batch_adjusted,
    )
    failures = [g["message"] for g in base["gates"] if g["severity"] == "CRITICAL" and not g["passed"]]

    common = [s for s in meta_df.index if s in expr_df.index]
    X = expr_df.loc[common]
    M = meta_df.loc[common]
    vals = X.values[~np.isnan(X.values)]

    # 2. Tightened scale hygiene (max > 35, integer counts, unexpected negatives)
    if float(np.max(vals)) > 35.0:
        failures.append(f"CRITICAL scale_hygiene: max={np.max(vals):.2f} > 35 (unlogged TPM/counts).")
    frac_int = float(np.mean(np.isclose(vals, np.round(vals), atol=1e-6)))
    if frac_int >= 0.90 and float(np.max(vals)) > 15.0 and float(np.min(vals)) >= 0:
        failures.append(f"CRITICAL scale_hygiene: {frac_int:.0%} integer values suggest unlogged counts.")
    if input_scale not in {"voom_logcpm", "vst"} and float(np.min(vals)) < -1e-6:
        failures.append(f"CRITICAL scale_hygiene: negative values (min={np.min(vals):.2f}) in {input_scale}.")

    # 3. Pseudoreplication gate
    if patient_id_col not in M.columns:
        failures.append(f"CRITICAL pseudoreplication: missing patient_id_col '{patient_id_col}'.")
    elif M[patient_id_col].duplicated().any() and not paired_or_mixed_model:
        failures.append("CRITICAL pseudoreplication: duplicated patients without paired/mixed model.")

    # 4. Un-overrideable rank deficiency, batch_col=None guard, >=5% PCs, & pre-ComBat check
    if batch_col is None:
        if not single_batch_verified:
            failures.append("CRITICAL batch_confounding: batch_col=None requires single_batch_verified=True.")
    elif batch_col in M.columns and M[batch_col].nunique() > 1:
        y_ser = M[outcome_col]
        b_ser = M[batch_col].astype(str)
        X_des = pd.get_dummies(
            pd.DataFrame({"batch": b_ser, "outcome": y_ser.astype(str) if y_ser.nunique() <= 10 else y_ser.astype(float)}),
            drop_first=True, dtype=float,
        )
        X_des.insert(0, "intercept", 1.0)
        if np.linalg.matrix_rank(X_des.values) < X_des.shape[1]:
            failures.append("CRITICAL design_rank_confounding: rank-deficient design (complete confounding).")
        if y_ser.nunique() <= 10:
            ct = pd.crosstab(b_ser, y_ser)
            chi2, p_chi, _, expected = stats.chi2_contingency(ct)
            min_dim = min(ct.shape) - 1
            cramers_v = np.sqrt(chi2 / (len(M) * max(min_dim, 1)))
            if cramers_v >= 0.95:
                failures.append(f"CRITICAL design_rank_confounding: Cramér's V={cramers_v:.3f} >= 0.95.")
            if (expected < 5).any():
                if ct.shape == (2, 2):
                    _, batch_p = stats.fisher_exact(ct)
                else:
                    # Monte Carlo exact permutation p-value for r x c tables with expected < 5
                    rng = np.random.default_rng(0)
                    yv = y_ser.values
                    ge = sum(
                        stats.chi2_contingency(pd.crosstab(b_ser, rng.permutation(yv)))[0] >= chi2 - 1e-12
                        for _ in range(1000)
                    )
                    batch_p = (ge + 1) / 1001.0
            else:
                batch_p = p_chi
        else:
            groups = [y_ser[b_ser == b].dropna().values for b in b_ser.unique()]
            _, batch_p = stats.kruskal(*groups)

        X_std = StandardScaler().fit_transform(X.fillna(X.median()).values)
        pca = PCA(n_components=min(20, len(common) - 1, X.shape[1])).fit(X_std)
        pcs = pca.transform(X_std)
        top_idx = [i for i, v in enumerate(pca.explained_variance_ratio_) if v >= 0.05] or [0]
        r2s = []
        for k in top_idx:
            grps = [pcs[b_ser.values == b, k] for b in b_ser.unique()]
            ss_b = sum(len(g) * (g.mean() - pcs[:, k].mean()) ** 2 for g in grps)
            ss_t = float(np.sum((pcs[:, k] - pcs[:, k].mean()) ** 2)) + 1e-12
            r2s.append(ss_b / ss_t)
        max_r2 = float(max(r2s))
        if max_r2 > 0.15 and not batch_adjusted:
            failures.append(f"CRITICAL batch_confounding: unadjusted batch PC R²={max_r2:.2%} (>15%, p={batch_p:.4g}).")
        if max_r2 < 1e-4:
            failures.append(f"CRITICAL pre_combat_leakage: near-zero batch PC R²={max_r2:.2e} across multi-level batches.")

    # 5. Exact BH-FDR recomputation & full-table completeness
    fdr_col = "fdr" if "fdr" in deg_df.columns else ("padj" if "padj" in deg_df.columns else None)
    if fdr_col is None or "p_value" not in deg_df.columns:
        failures.append("CRITICAL multiple_testing_fdr: both 'p_value' and 'fdr'/'padj' are required.")
    else:
        if len(deg_df) != X.shape[1]:
            failures.append(f"CRITICAL multiple_testing_fdr: DEG rows ({len(deg_df)}) != tested genes ({X.shape[1]}).")
        valid = deg_df[[fdr_col, "p_value"]].dropna()
        if len(valid) == 0:
            failures.append("CRITICAL multiple_testing_fdr: zero non-NA rows with p_value & FDR.")
        else:
            bh_exp = multipletests(valid["p_value"].values, method="fdr_bh")[1]
            max_diff = float(np.max(np.abs(valid[fdr_col].values - bh_exp)))
            if max_diff >= 1e-4:
                failures.append(f"CRITICAL multiple_testing_fdr: max |FDR - BH| = {max_diff:.4g} >= 1e-4.")

    assert not failures, "HARDENED RIGOR AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "base_audit": base}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Prohibiting Naive Survival Dichotomization & Competing-Risks Bias:** Never create a binary `"radiosensitive"` vs. `"radioresistant"` DGE label by naively splitting right-censored overall survival, progression-free survival, or local-control times—doing so misclassifies early-censored patients or patients who died of competing distant metastasis / non-cancer mortality as `"locally controlled"`, and induces immortal-time/survivor bias if grouping on-treatment biopsies by future outcomes.
   - **Required design:** Either define a **fixed-landmark binary endpoint** (e.g., 24-month local control) **excluding patients censored before the landmark** and explicitly accounting for competing deaths (separate stratum or sensitivity exclusion, never labeled "controlled"), OR model continuous/time-to-event risk scores (routing formal survival/Fine-Gray inference to `survival-competing-risks-radonc`).
2. **Baseline Confounder vs. Post-Treatment Purity Collider Bias:**
   - **Baseline predictive contrasts** (pre-RT biopsies predicting response): `tumor_purity` is a pre-treatment confounder. Estimate purity via **matched WES/WGS (`FACETS`, `ABSOLUTE`, `PureCN`)** or **scRNA-informed deconvolution (`BayesPrism`/`InstaPrism`, `EPIC`, `quanTIseq`)**—downgrade microarray-era `ESTIMATE` (unitless score, miscalibrated in CNS, hematologic, and FFPE tumors) to fallback-only. Fit `~ batch + tumor_purity + outcome` and **flag any headline DEG whose shrunken LFC attenuates `> 50%`, flips sign, or loses `FDR < 0.10`** after purity adjustment.
   - **Paired pre- vs. post-RT contrasts:** Radiation cell-kill directly reduces `tumor_purity`, making post-RT purity a **post-treatment mediator / collider**. **Do not** blindly adjust for purity as a linear covariate in pre- vs. post-RT DGE; instead report the **unadjusted paired model (`~ patient_id + timepoint`) alongside deconvolved tumor-cell-intrinsic expression (`BayesPrism`/`InstaPrism`)**.
3. **FFPE vs. Fresh-Frozen Archival Cohorts:** Include `preservation_type` in the design formula, exclude median `RSeQC TIN < 50`, mandate `limma::voomWithQualityWeights` for `TIN 50–65`, and verify `TIN` does not drive top PCs.
4. **Paired / Longitudinal Biopsies & Global Transcriptional Shift Assumption:** Use `~ patient_id + timepoint` or `limma::duplicateCorrelation(block = patient_id)` for interaction designs (`~ response * timepoint`). Explicitly state the **relative-abundance assumption** of TMM/median-of-ratios normalization (assumes most genes remain unchanged); flag MYC-driven hypertranscription or acute post-RT global transcriptional shutdown/amplification, where **ERCC external spike-ins** are required for absolute expression inference.
5. **Somatic Copy-Number Alteration (SCNA) Cis-Confounding:** Focal amplifications/deletions (*EGFR*, *MYC*, *CDKN2A*, *PTEN* in GBM/HNSCC) create cis-expression spikes that can hijack pathway enrichment. Where matched DNA/WES exists, adjust for gene-level copy number or flag/mask SCNA-driven loci (mirroring PMC10264249).
6. **HPV/Viral Status, Hypoxia Biology, and Treatment Timing:**
   - **HPV-driven tumors (HNSCC/cervical):** Stratify by or explicitly adjust for HPV status (p16 / viral transcript reads), which strongly confounds radiosensitivity and immune infiltration.
   - **Hypoxia assessment:** Do not rely on `HIF1A` mRNA alone (primarily regulated post-translationally via VHL/prolyl hydroxylation); evaluate multi-gene hypoxia signatures (Hallmark Hypoxia, Buffa, Winter, Eustace) via `limma::camera` + `GSVA` (`limma` + BH-FDR) with purity sensitivity checks.
   - **Dose, systemic therapy, and biopsy timing:** Record and adjust for biologically effective dose (`EQD2`), concurrent systemic therapy (cisplatin, temozolomide, ICI), and biopsy-to-RT interval (acute post-RT DNA-damage/interferon waves vs. late fibrotic/exhaustion remodeling).

---

## 6. Publication Figure & Methods Reporting Checklist

Designed to satisfy *Nature Medicine* and *Cancer Cell* computational peer review and close the empirical Bulk RNA-seq rigor gaps (16.7% MTC, 16.7% batch, 16.7% code/data availability).

### Methods Section (Mandatory Disclosures)
- [ ] Reference genome build & annotation release (e.g., `GRCh38`, GENCODE v44) plus exact versions of alignment, `tximport` coupling (`countsFromAbundance` / offset mode), and statistical packages (`Salmon`, `DESeq2`/`edgeR`/`limma`, `apeglm`/`ashr`, `camera`/`fgsea`/`decoupleR`).
- [ ] Sample QC exclusions with explicit numeric cutoffs (`< 10M` uniquely mapped reads, mapping `< 50–60%`, rRNA `> 10%`, mtRNA `> 20%`, median `TIN < 50`, `Somalier`/`NGSCheckMate` IBS mismatches) and final `n` per group, patient, and batch.
- [ ] Outcome-blind gene pre-filtering rule, total genes tested (`M`), and **exact count of `padj = NA` genes** from independent filtering vs. Cook's distance outlier flagging.
- [ ] Exact statistical design formula, LFC shrinkage estimator (`apeglm`/`ashr`), composite-null threshold if used (`lfcThreshold`/`treat`), total contrasts tested, and BH-FDR / cross-contrast multiplicity method (`stageR`).
- [ ] Explicit statement of the relative-abundance normalization assumption (and whether ERCC spike-ins were included for global-shift regimes).
- [ ] Batch-outcome audit results (exact test / $\chi^2$ / Kruskal-Wallis p-value, Cramér's $V$, top-PC batch $R^2$ across PCs $\ge 5\%$ variance), within-batch concordance (`>= 80%` sign, Spearman $\rho \ge 0.60$), landmark/competing-risks endpoint definition, and purity/deconvolution sensitivity results.
- [ ] Exact gene-set database version (`MSigDB v202x.x`), deterministic Ensembl-to-HGNC deduplication rule, ranking metric, and `limma::camera`/`fry` corroboration of `fgsea` pathways.

### Required Figures (Main & Extended Data)
- [ ] **Batch Audit PCA (Extended Data):** Pre- and post-batch-adjustment PCA across top PCs explaining $\ge 5\%$ variance, colored by *both* technical batch and clinical outcome, annotating % variance explained and batch $R^2$.
- [ ] **Statistical Diagnostics (Extended Data):** Raw p-value histogram, **dispersion-mean trend (`plotDispEsts`/`plotSA`)**, MA plot with shrunken LFC, and **Cook's distance / leave-one-sample-out influence check** for top headline DEGs.
- [ ] **Volcano Plot (Main):** X-axis = **shrunken `log2FoldChange`** (`apeglm`/`ashr`); Y-axis = `-log10(BH-FDR)` (or explicitly labeled raw p-value with dashed BH-FDR threshold); annotate sample `n`, patient `n`, and significant gene count at `FDR < 0.05`.
- [ ] **Pathway Enrichment Plot (Main):** `limma::camera` / `fgsea` / `decoupleR` plot reporting NES/direction, correlation-adjusted BH-FDR, gene-set size, and leading-edge highlights for hypoxia/DDR/immune axes.
- [ ] **Purity / Compartment Sensitivity Check (Extended Data):** Baseline unadjusted vs. purity-adjusted shrunken LFC scatter (flagging `> 50%` attenuation, sign flips, or loss of `FDR < 0.10`), or paired pre-/post-RT `BayesPrism` tumor-intrinsic comparison.

### Data, Code & Verifier Artifacts (Mandatory for Top-Journal Submission)
- [ ] Raw FASTQs/counts and de-identified clinical + technical batch metadata deposited in GEO/dbGaP/EGA/Zenodo with permanent accession IDs.
- [ ] Complete DEG supplementary table covering **all tested genes** with: `gene_symbol`, `ensembl_id`, `baseMean`, **per-group mean normalized expression**, **`n_nonzero` samples**, raw LFC, shrunken LFC, **`lfcSE` (or 95% CI)**, moderated `stat`, `p_value`, and `padj`.
- [ ] Pinned reproducible environment (`renv.lock` / `conda.yml` / container), fixed random seeds, and complete executable scripts (eliminating the code-omission gap noted in PMC12416865 and PMC12994606).
- [ ] Saved `verify.py` + hardened audit JSON report confirming `verdict == "PASS"` across all critical gates plus positive- and negative-control logs.

---

## Red-Team Hardening Notes

Summary of methodological and anti-bypass safeguards added in v2.0.0 following *Nature Medicine* / *Nature Methods* red-team review:
1. **Anti-Bypass Verifier Contract:** Closed all `verify.py` honor-system loopholes via an un-overrideable rank-deficiency / Cramér's $V \ge 0.95$ gate, mandatory `single_batch_verified=True` when `batch_col=None`, evaluation of all PCs explaining $\ge 5\%$ variance (failing `max_r2 > 0.15` even when `batch_p >= 0.05`), exact/Kruskal-Wallis batch-outcome tests, exact BH-FDR recomputation (`|FDR - BH| < 1e-4`) with full-table length check (`len(deg_df) == n_genes`), mandatory `patient_id_col` pseudoreplication gate, pre-ComBat zero-batch-variance detection (`max_r2 < 1e-4`), and tightened scale hygiene (`max > 35`, integer-count & negative-value checks).
2. **Statistical & Tooling Consistency:** Removed `log2(TPM+1)` from linear modeling (mandating `limma::voomWithQualityWeights` on TMM-normalized counts; restricting `vst` to visualization; deprecating `rlog` for `n > 30`), specified exact `tximport` length-offset coupling and `PyDESeq2` scope limits, added `limma::camera`/`fry` corroboration + deterministic Ensembl-to-HGNC deduplication for pathway enrichment, and downgraded `ESTIMATE` to fallback behind `FACETS`/`ABSOLUTE`/`PureCN` and `BayesPrism`/`InstaPrism`/`EPIC`/`quanTIseq`.
3. **Clinical Causal & Leakage Safeguards:** Prohibited naive binary dichotomization of right-censored/competing-risk survival endpoints (mandating fixed-landmark exclusion of pre-landmark censored cases or survival modeling), distinguished baseline purity confounding from post-RT purity collider bias (`BayesPrism` compartment deconvolution for paired pre-/post-RT), upgraded sample-swap detection to SNP concordance (`Somalier`/`NGSCheckMate`), and constrained `svaseq` (`n >= 20–30`, `n.sv <= floor(n/10)`, re-estimated inside every permutation).
4. **Domain-Valid Controls & Quantitative Thresholds:** Removed hypoxia/RT-regulated `GAPDH` and `ACTB` as negative controls (replacing with Eisenberg & Levanon `TBP`/`HPRT1`/`PPIA`/`RPLP0`/`EEF1A1`, `RUVg`, or ERCC spike-ins with `|median(stat)| < 0.5`, BH-FDR `> 0.10`); added concrete numeric cutoffs for sample QC, `>= 50` within-batch permutations ($\lambda_{\text{GC}} \in [0.90, 1.15]$, null `p < 0.05` rate $\in [0.03, 0.07]$), within-batch concordance (`>= 80%` sign, $\rho \ge 0.60$), and purity attenuation (`> 50%`).
5. **Top-Journal Diagnostics & Empirical Precision:** Added contrast sign-inversion positive controls, composite-null LFC testing (`lfcThreshold`/`limma::treat`) and `stageR` multi-contrast FDR, dispersion/Cook's diagnostics, `padj = NA` counts, relative-abundance/spike-in disclosure, expanded DEG table fields (`lfcSE`, per-group means, `n_nonzero`), disaggregated corpus denominators (`N=56` vs. `n=8` DEG vs. `n=6` Bulk RNA-seq), resolved the `PMC10264249` modality/ComBat-seq distinction, and added true Bulk RNA-seq exemplars (`PMC7618359` and `PMC11333289`).
