---
name: crispr-functional-screens
description: Enforces top-journal methodological rigor for pooled CRISPR-Cas9, CRISPRi, and CRISPRa viability and radiosensitization screens—covering sgRNA representation and bottleneck QC, cutting-control vs. non-targeting calibration, copy-number and Cas9+IR amplicon artifact removal (CRISPRcleanR/Chronos), population-doubling (PD) confounding control, modality-specific positive controls (CEGv2/NEGv1, NHEJ DDR, CRISPRa cis-activation), calibrated scoring (MAGeCK-MLE/RRA, BAGEL2, DrugZ, Chronos, SCEPTRE), and multi-cell-line, syngeneic mouse, and in vivo PDX statistical modeling.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; Differential Expression & Pathway/GSEA matched archetype n=8 [14.3%]) + 12 foundational primary CRISPR methodology studies"
verifier: verify.py
---

# CRISPR & Functional Perturbation Screen Scoring, Batch & Replicate Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Pooled CRISPR-Cas9 (`CRISPRko`), `CRISPRi`, and `CRISPRa` viability, synthetic-lethality, and radiosensitization screens (`MAGeCK-MLE`/`RRA`, `BAGEL2`, `DrugZ`, `Chronos`, `limma-voom`/`CB2`), copy-number-induced double-strand break (DSB) and Cas9+IR amplicon false-positive correction (`CRISPRcleanR`, `Chronos`), sgRNA representation and bottleneck QC (Gini index, zero-count fraction, `>= 500x` coverage), non-targeting vs. cutting-control (`AAVS1`/intergenic) calibration, population-doubling (`PD`) confounding control, modality-specific positive controls (`CEGv2`/`NEGv1` per-replicate gene-level ROC-AUC/NNMD, NHEJ DDR radiosensitizers, `CRISPRa` cis-activation), single-cell Perturb-seq (`SCEPTRE`/`CLEANSER`), and multi-cell-line, syngeneic mouse, and in vivo PDX replicate rigor.

---

## 1. When to Use / When NOT to Use

### Decision Matrix Across Research Settings

| Setting | Applicability | Mandatory Protocol Adjustments |
|---|---|---|
| **Basic Science / 2D & 3D Cell Lines** | **Primary target** — genome-wide or focused pooled CRISPRko/CRISPRi/CRISPRa dropout, drug-interaction, or radiosensitization screens | Verify pre-screen Cas9 activity `>= 80%`, STR `>= 80%` match (`<= 6` mo), mycoplasma-negative (`< 4` wk), `MOI <= 0.3`, `>= 500x` coverage (`>= 1,000x` focused/RT; scale seeding by `1 / SF`), `AAVS1`/intergenic cutting controls (`>= 50` genome-wide, `>= 20` focused), relative-CN correction (`Chronos` / `CRISPRcleanR`), `PD`-matched harvest (`<= 15%` diff) or `PD`-normalized scoring, per-replicate gene-level `ROC-AUC >= 0.90`, `>= 3` biological replicates per `(model_id, condition)`, and multi-line hierarchical modeling (`>= 3` lines for generalizable claims). |
| **Pre-Clinical / Syngeneic Mouse & In Vivo PDX** | **Primary target** — in vivo tumor engraftment, radio-immunotherapy (`WT` vs. `NSG`/`Rag1-/-`), and PDX radiosensitization screens | Use focused sub-libraries (`<= 2,000–5,000` sgRNAs) or `UMI-CRISPR` clonal tracking (`N_eff >= 10` clones/sgRNA, max single-clone fraction `< 0.20`); use **Cas9-tolerant (`Rosa26-Cas9`) hosts** or inducible Cas9 controls to prevent SpCas9/GFP xenogeneic T-cell rejection; treat **individual `mouse_id`** (never bilateral tumors or PCR aliquots) as the biological replicate (`n >= 5–8` mice/arm); enforce PDX human DNA purity **`f_human >= 0.20`** and scale gDNA PCR input by `1 / f_human` (`Xengsort`/`Xenome` before matched PDX WES/WGS CN calling); relax per-replicate `ROC-AUC` floor to `>= 0.85` and replicate `r >= 0.60` only with explicit bottleneck diagnostics. |
| **Translational Oncology** | **Use with companion skills** — nominating candidate radiosensitizers, synthetic-lethal dependencies, or functional validation of patient genomic biomarkers | Enforce 1-to-1 mouse-to-human ortholog mapping (`HGNC`/`HCOP`/`MGI`) before clinical projection; require orthogonal Linear-Quadratic clonogenic (`DER10 >= 1.25`, extra-sum-of-squares F-test/LRT `p < 0.05`) and external DepMap/patient cohort cross-check; hand off patient survival or biomarker modeling to `survival-competing-risks-radonc` or `small-n-biomarker-automl-validation`. |
| **Clinical / Patient-Level Analysis** | **Do NOT use directly** — patients do not undergo pooled CRISPR screens | Never treat cell-line screen dependency scores as direct clinical prognostic predictors without patient-level cohort validation; route patient DNA/CNV calling to `somatic-cnv-clonal-evolution` and clinical bulk/scRNA cohorts to `bulk-rnaseq-deg-batch-rigor` or `scrna-integration-annotation`. |

### Do NOT Use This Skill When
- **Arrayed low-throughput siRNA/shRNA or single-gene CRISPR knockout assays (`< 20` genes):** Use mixed-effects clonogenic/viability regression (`lme4`) with multiplicity adjustment rather than pooled-screen negative-binomial or Bayes-factor tools (`MAGeCK`/`BAGEL2`/`DrugZ`).
- **Base-editing / prime-editing saturated variant screens (`CBE`/`ABE`/`PE`):** Nucleotide-level tiling screens require edit-efficiency modeling (`BE-HIVE`/edit-window deconvolution) and variant-level allele-frequency scoring rather than gene-level sgRNA collapse.
- **Unperturbed bulk RNA-seq, spatial transcriptomics, or somatic variant calling:** Route to `bulk-rnaseq-deg-batch-rigor`, `spatial-transcriptomics-niche`, or `somatic-cnv-clonal-evolution`.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Hit Calling Immediately)
1. **Uncorrected copy-number DSB cutting artifact or Cas9+IR amplicon synergy (`CRISPRko`):** Calling depleted genes or radiosensitizers in active Cas9 screens without CN correction—or retaining residual CN correlation `|r| >= 0.05` (`p <= 0.05`) or relative-amplicon (`CN / ploidy >= 2.0` vs. modal ploidy) shift `|delta_LFC| > 0.10` on **either** `lfc` **or** `delta_lfc` (`LFC_RT - LFC_Sham`), failing to mask `CN == 0` homozygous deletions (zero DSBs -> false radioresistance), or running `CRISPRcleanR` alone on a sparse focused sub-library (`<= 2,000` genes) without WES/WGS CN profiles.
2. **Proliferation-rate (`PD`) confounding masquerading as radioresistance:** Comparing sham (`e.g., 12 PD`) against irradiated (`e.g., 5 PD`) arms harvested on the same calendar day without `PD`-matching (`|PD_RT - PD_Sham| / PD_Sham <= 0.15`) or `PD`-normalized growth-rate scoring—verified by a systematic upward shift of `CEGv2` core essentials in `delta_lfc` (`|median(delta_lfc[CEGv2]) - median(delta_lfc[NEGv1])| > 0.25`).
3. **Uncalibrated cutting controls (`CRISPRko`) or failed modality-specific positive controls:** Normalizing active Cas9 screens solely to NTCs instead of cutting controls (`AAVS1`/intergenic; `>= 50` genome-wide, `>= 20` focused; median centered within `+/- 0.10`), failing per-replicate gene-level `CEGv2` vs. `NEGv1` separation (`ROC-AUC < 0.90` in vitro / `< 0.85` in vivo, `NNMD > -2.0`) for `CRISPRko`/`CRISPRi`, failing cis-activation/growth-arrest positive controls for `CRISPRa`, or failing canonical NHEJ DDR radiosensitization positive controls (`PRKDC`/`LIG4`/`XRCC4`/`XRCC5`/`XRCC6`/`ATM`) in RT screens.
4. **Collapsed library representation, radiation overkill, or PDX stromal dilution:** Effective coverage `< 500x` per sgRNA in vitro (`< 200x` in vivo), `T0` Gini `> 0.20` (`zero >= 1.0%`), `sham` Gini `> 0.35` (`zero >= 5.0%`), `treated` Gini `> 0.50` (`zero >= 20%`), radiation surviving fraction `SF < 0.05` (or `cell_coverage_x * SF < cov_floor`), or PDX human DNA fraction `f_human < 0.20` (or `cell_coverage_x * f_human < cov_floor`).
5. **Pseudoreplication, single-sgRNA/discordant-guide hits, or Perturb-seq double-dipping:** Grouping replicates across cell lines or bilateral tumors on the same `mouse_id`, reporting hits driven by a single sgRNA or containing discordant guides or unverified off-target specificity (`GuideScan2 < 0.20` / missing annotation), or filtering cells with `Mixscape` and re-testing trans-DE in `SCEPTRE` on the same transcriptome.
6. **Multiple-testing loopholes or inflated negative-control null:** Pre-filtering `gene_results` prior to BH-FDR, reporting unadjusted separate one-sided `DrugZ`/`MAGeCK` FDRs (`fdr_synth`/`fdr_supp` or `neg.fdr`/`pos.fdr`) without two-sided conversion (`2 * min(p_neg, p_pos)`), or exhibiting statistically significant negative-control pseudo-gene FP inflation (`binomtest p < 0.05` above `5%` or null $\lambda_{\text{GC}} > 1.10$).

---

## 2. Empirical Consensus & Rigor Gaps

### A. Esfahani Lab 15-Journal Computational Oncology Corpus Audit (`N = 56`)
Audit of our **15-journal Europe PMC corpus (`N = 56` papers)** shows that **0/56 papers** were pure pooled CRISPR screens; the closest count-based differential-testing cluster—**Differential Expression & Pathway/GSEA**—comprises **8/56 papers (14.3%)** (top tools: `FlowJo`, `Seurat`, `GraphPad Prism`, `DESeq2`, `Trim Galore`, `plotly`, `RStudio`, `Living Image`). Across all `N = 56` papers, quantitative safeguards directly governing functional-genomics inference remain severely under-reported:

| Rigor Indicator | Full Corpus (`N = 56`) | Direct Risk in Pooled CRISPR & Functional Perturbation Screens |
|---|---:|---|
| Multiple-testing correction | **21.4%** (12/56) | Screening `18,000–20,000` genes at raw `p < 0.05` yields `~900–1,000` false hits |
| Code or data availability | **16.1%** (9/56) | Omitting raw sgRNA count matrices and scoring commands blocks re-analysis |
| External validation cohort | **8.9%** (5/56) | Single-line hits fail to generalize across `TP53`/ploidy/lineage backgrounds |
| Batch correction addressed | **5.4%** (3/56) | Lentiviral batch, sequencing lane, and RT-day shifts masquerade as biology |
| PH check or competing risks | **5.4%** (3/56) | Invalid clinical RT survival claims attached to nominated CRISPR targets |
| Cross-validation used | **0.0%** (0/56) | Overfit multi-gene dependency or radiosensitivity classifiers |

**Clinical vs. Preclinical Norm Divergence:** Preclinical functional/immunology papers in the corpus (`PMC12416865`, `PMC12994606`, `PMC13498420`) rely heavily on `GraphPad Prism`, `FlowJo`, and `Living Image` with small replicate counts, omitted statistical/batch details, and zero reusable code, whereas computational-genomics exemplars enforce explicit copy-number masking, batch mixed-effects modeling, and `10%` FDR control:
- **`PMC10264249` (`PMID: 36424487`, *Nature Biotechnology*, 2023 [ePub Nov 2022], *"Functional analysis of structural variants in single cells using Strand-seq"*):** `scNOVA` masks somatic copy-number-altered genes before differential nucleosome-occupancy testing, adjusts batch via `ComBat-seq` and mixed-model random effects, benchmarks `DESeq2` vs. PLS-DA by subclonal fraction (`< 10%` vs. `>= 10%`), and enforces `10%` FDR throughout—a direct template for CN neutralization and mixed-effects batch modeling.
- **`PMC12416865` (`PMID: 40645187`, *Cancer Cell*, 2025, *"TIM3 + breast cancer cells license immune evasion during micrometastasis outbreak"*):** Deposits bulk/CD45+ scRNA-seq in GEO (`GSE260480`–`GSE260482`) without reusable analysis code and lists only `FlowJo`/`plotly`/`Prism`/`RStudio` in the methods excerpt.
- **`PMC12994606` (`PMID: 41576930`, *Cancer Cell*, 2026, *"IGSF11-VISTA is a critical and targetable immune checkpoint axis in diffuse midline glioma"*):** Integrates snRNA-seq (`Seurat`/`scanpy`/`DoubletFinder`/`Numbat`) and Visium spatial tools (`Cell2location`/`Tangram`/`CellCharter`/`Squidpy`/`COMMOT`/`CellChat`/`decoupleR`) with Zenodo deposit, yet omits original code and statistical details in the available excerpt.
- **`PMC13720956` (`PMID: 42907582`, *Nature Immunology*, 2026, *"Spatial confinement promotes germinal center diversity and tempers immunodominance"*):** Removes `Ighv` clonotype genes prior to `Seurat` UMAP clustering to prevent technical/clonal state distortion—directly paralleling sgRNA-vector/clonotype masking in Perturb-seq embeddings.
- **`PMC13498420` (`PMID: 41786978`, *Nature Immunology*, 2026, *"Tissue-specific clonal selection and differentiation of CD4 + T cells during infection"*):** Uses `TotalSeq-C` antibody hashing with CLR normalization, `HTODemux` doublet filtering, `> 5%` mitochondrial filtering, `SCTransform`, and Bonferroni-adjusted Wilcoxon DE, while leaving cross-sample batch correction undocumented.

### B. Primary CRISPR Methodology Evidence Base (Justifying Every Gate)
Because the 5 corpus papers above are non-CRISPR differential-testing studies, every quantitative threshold and tool choice in this skill is anchored in canonical primary CRISPR methodology literature:
- **Gene-Independent Copy-Number Cutting & p53 DSB Artifacts:** Aguirre et al. (*Cancer Discov*, 2016; `PMID: 27260156` / `PMC4972686`), Meyers et al. (*Nat Genet*, 2017; `PMID: 29083409` / `PMC5709193`, `CERES`), and Haapaniemi et al. (*Nat Med*, 2018; `PMID: 29892067`) proved that SpCas9 DSBs in amplified loci induce locus-specific cell death independent of gene function and activate p53-mediated G1 arrest—mandating cutting controls (`AAVS1`/intergenic) and CN correction.
- **Copy-Number & Cell-Kinetics Correction:** **`CRISPRcleanR`** (Iorio et al., *BMC Genomics*, 2018; `PMID: 30103702` / `PMC6088408`) for unsupervised genomic-window correction in genome-wide screens without WES/WGS; **`Chronos`** (Dempster et al., *Genome Biol*, 2021; `PMID: 34930405` / `PMC8686573`) for explicit cell-growth kinetics, `PD`-aware multi-timepoint modeling, and CN correction across cell-line panels (superseding `CERES`).
- **Essentiality Benchmarks & Classifiers:** Hart et al. (*Cell*, 2015; `PMID: 26627737`), Hart et al. (*G3*, 2017; `PMID: 28655737` / `PMC5555476`, `CEGv2`/`NEGv1`/`TKOv3`), and **`BAGEL2`** (Kim & Hart, *Genome Med*, 2021; `PMID: 33407829` / `PMC7789424`).
- **Pooled Count, Interaction & Single-Cell Scoring:** **`MAGeCK-RRA`** (Li et al., *Genome Biol*, 2014; `PMID: 25476604` / `PMC4290824`), **`MAGeCK-VISPR`/`MLE`** (Li et al., *Genome Biol*, 2015; `PMID: 26673418` / `PMC4699372`), **`DrugZ`** (Colic et al., *Genome Med*, 2019; `PMID: 31439014` / `PMC6706933`), and **`SCEPTRE`** (Barry et al., *Genome Biol*, 2024; `PMID: 38760839` / `PMC11100084`) for calibrated low-MOI Perturb-seq conditional resampling.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Never substitute legacy heuristics when a quantitatively calibrated 2026 standard exists.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Read Trimming & sgRNA Counting | **`Trim Galore`** (RNA-seq 3'-quality trimmer truncates 20-nt spacers on staggered sgRNA amplicons); custom regex; ignoring unmapped reads | Anchored **`cutadapt`**, **`PoolQ`**, or **`MAGeCK count`** (`--trim-5 AUTO`; `PMID: 25476604`); collapse technical PCR splits by `bio_rep_id` before normalization; mapped `>= 60%`, mean `>= 300` reads/sgRNA, filter `T0 < 30` raw reads in `>= 50%` of baseline reps |
| Negative Control Calibration | NTCs alone for active Cas9 (`PMID: 29892067`); global median-centering on small focused libraries | **`CRISPRko`:** Mandatory cutting controls (`AAVS1`/`ROSA26`/intergenic; `>= 50` if `N_sgrna > 10,000`, `>= 20` focused) centered within `+/- 0.10` + NTCs to quantify DSB shift; **`CRISPRi`/`CRISPRa`:** NTCs (`>= 50`/`>= 20`) centered within `+/- 0.10` |
| Copy-Number Artifact Removal | Trust-me boolean; assuming `CN == 2` in WGD lines; ignoring `CN == 0` or `delta_lfc` Cas9+IR amplicon synergy; `CRISPRcleanR` on sparse focused libraries | Genome-wide without WES: **`CRISPRcleanR`** (`PMID: 30103702`) + chromosomal lag-1/sliding-window spatial gate; matched WES/WGS, multi-line, or focused sub-libraries (`<= 2,000` genes): **`Chronos`** (`PMID: 34930405`) or relative-CN (`CN / ploidy`) regression; enforce `|r_CN| < 0.05` & `|delta_amp| <= 0.10` on **both** `lfc` and `delta_lfc`, and quarantine `CN == 0` hits |
| Proliferation (`PD`) Control | Calendar-day harvest (`12 PD` sham vs. `5 PD` RT) with zero `PD` check | Record `pd_cumulative` per sample; enforce `|PD_RT - PD_Sham| / PD_Sham <= 0.15` OR `PD`-normalized scoring (`LFC / PD` / multi-timepoint **`Chronos`**); enforce `|median(delta_lfc[CEGv2]) - median(delta_lfc[NEGv1])| <= 0.25` |
| Positive-Control Benchmarking | Pooled sgRNA-level `ROC-AUC`; raw prevalence-dependent `PR-AUC`; applying `CEGv2` dropout to `CRISPRa` | Pre-screen Cas9 activity `>= 80%`; **`CRISPRko`/`CRISPRi`:** per-replicate **gene-level** (pre-`BAGEL2`) `CEGv2`/`NEGv1` (`PMID: 28655737`) `ROC-AUC >= 0.90` (`0.85` in vivo), prevalence-normalized `PR-AUC >= 0.80` (`0.70` in vivo), robust `NNMD <= -2.0`; **`CRISPRa`:** validated cis-activation (`>= 2x`) / growth-arrest controls (`CDKN1A`/`TP53`); **RT screens:** canonical NHEJ (`PRKDC`/`LIG4`/`XRCC4-6`/`ATM`) depletion gate |
| Essentiality / Dropout Scoring | Raw LFC cutoffs; `GraphPad Prism` `t`-tests; legacy `RSA`/`RIGER` | **`BAGEL2`** (`PMID: 33407829`; 10-fold CV `BF > 5` or calibrated `FDR < 0.05`) + **`MAGeCK-RRA`** (`--norm-method control --remove-zero both`) or **`Chronos`** (`>= 3` lines / multi-timepoint) |
| Radiosensitization / Drug Interaction Scoring | Hardcoded `DrugZ half_window_size = 500` on small libraries; separate one-sided `neg.fdr`/`pos.fdr` (2x FDR loophole) | **`DrugZ`** (`PMID: 31439014`) with dynamic **`half_window_size = min(500, max(50, int(0.05 * N_sgrna)))`** paired with **`MAGeCK-MLE`** (`PMID: 26673418`; `T0`, `Sham`, `RT`, `Batch`/`Replicate`) or **`limma-voom`/`JACKS`/`CB2`** (preferred for `<= 2,000`-sgRNA focused or multi-batch designs); enforce two-sided `p = min(1, 2*min(p_neg, p_pos))` before BH-FDR |
| Multi-Line, In Vivo & Batch Modeling | Visual-only PCA; pooling cell lines or bilateral mouse tumors; pre-overwriting counts with `ComBat` | Quantitative batch test (**PERMANOVA/`adonis2` or PC1–PC3 ANOVA `R^2 >= 0.10, p < 0.05`** -> mandatory design covariates); hierarchical mixed-effects (`(1 | model_id)`, `(1 | mouse_id)`, `(1 | batch_id)`); REML meta-analysis (`I^2 > 50%` or Cochran's `Q p < 0.10` prohibits universal claims); `ComBat-seq` for visualization only (`PMC10264249`) |
| Single-Cell Perturb-seq / CROP-seq | **`Mixscape -> SCEPTRE`** on the same transcriptome (post-selection double-dipping); unblocked `Seurat FindMarkers` | **`HTODemux`** (`PMC13498420`) + mixture-model sgRNA assignment (**`SCEPTRE::assign_grnas`** / **`CLEANSER`**) -> `>= 30–50` cells/sgRNA (`>= 100`/gene) -> mask vector/clonotype genes for UMAP (`PMC13720956`) -> mandatory **cis-target knockdown/activation check (`FDR < 0.05`)** -> **`SCEPTRE`** (`PMID: 38760839`) with batch covariates & negative-control QQ calibration (`Mixscape` restricted to visualization or held-out cis signatures) |

### Step-by-Step Execution Order

1. **Pre-Screen Qualification, Library Design & Radiation Coverage Scaling:**
   - **Cell-line & Cas9 QC:** Verify STR authentication **`>= 80%` match within `6` months**, mycoplasma-negative status **`< 4` weeks** prior to transduction, and functional Cas9/dCas9 activity **`>= 80%`** via reporter (`GFP`/`BFP` editing) or surface-marker (`CD81`/`CD47`) flow cytometry (for `CRISPRa`, confirm `>= 2-fold` cis-activation on a positive-control locus).
   - **Library & MOI:** Transduce at **`MOI <= 0.30`** (Poisson single-integration fraction `>= 85%`; antibiotic survival `<= 26%`). Include `>= 4` independent sgRNAs/gene (`>= 6` for focused RT sub-libraries) plus `>= 50` cutting controls (`AAVS1`/`ROSA26`/intergenic) and `>= 50` NTCs for genome-wide libraries (`N_sgrna > 10,000`), or `>= 20` each for focused libraries (`<= 10,000` sgRNAs).
   - **Coverage & Surviving-Fraction (`SF`) Scaling:** Maintain **`>= 500x` cells/sgRNA** (`>= 1,000x` focused/RT) at transduction, passaging, and harvest. Titrate RT dose beforehand to **`SF in [0.20, 0.50]`** (`LD50`–`LD80`) and seed **`N_seed >= (500 * N_sgrna) / SF`** cells per replicate prior to RT so `>= 500x` *clonogenically surviving* cells remain post-RT. Scale gDNA PCR input by cell ploidy (`6.6 pg * ploidy / 2` per cell) and, for PDX tumors, by `1 / f_human`.

2. **Trimming, Counting, Technical-Split Collapse & Bottleneck Audit:**
   - Trim spacers with anchored **`cutadapt`**, **`PoolQ`**, or **`MAGeCK count --trim-5 AUTO`** (**never `Trim Galore`**). Allow `0` mismatch for 20-nt guides (or `1` mismatch only if library minimum pairwise Hamming distance is `>= 3`).
   - **Collapse technical replicates first:** Sum raw counts across sequencing lanes or technical PCR aliquots sharing the same `(model_id, condition, stage, bio_rep_id)` (and `mouse_id` in vivo) before normalization or correlation.
   - Verify mapped fraction `>= 60%` (warn `60–70%`), mean depth `>= 300` reads/sgRNA (`>= 500` target), and stage-specific bottleneck bounds:
     - `plasmid`: `Gini <= 0.10`, `zero_frac < 0.005` (`0.5%`).
     - `t0`: `Gini <= 0.20`, `zero_frac < 0.01` (`1.0%`).
     - `sham`: `Gini <= 0.35`, `zero_frac < 0.05` (`5.0%`).
     - `treated` (RT/drug): `Gini <= 0.45` (`0.45–0.50` warn; **HARD STOP `> 0.50`**), `zero_frac < 0.15` (`0.15–0.20` warn; **HARD STOP `>= 0.20`**), and mandatory `rt_surviving_frac` (`< 0.20` warn; **HARD STOP `< 0.05`** or `cell_coverage_x * SF < cov_floor`).
   - Remove baseline-starved sgRNAs with raw count **`< 30` reads in `>= 50%` of baseline (`t0`/`plasmid`) biological replicates** prior to LFC calculation.

3. **Control-Median Normalization, Relative-CN Correction & `PD` Confounding Control:**
   - **Control-median normalization:** Normalize biological-replicate counts using median ratios across **cutting controls (`CRISPRko`)** or **NTCs (`CRISPRi`/`CRISPRa`)** (scaled to `1e6` CPM equivalent), and compute per-replicate LFCs against the **matched `(model_id, batch_id)` baseline `t0`** (`LFC = log2((norm_end + 1) / (norm_t0 + 1))`) so cross-line/cross-batch `t0` noise is never coupled. Verify the control-class median LFC is centered within `+/- 0.10`.
   - **Copy-Number & Cas9+IR Amplicon Correction (`CRISPRko` Mandatory):**
     - **Genome-wide without WES/WGS:** Run **`CRISPRcleanR`** (`PMID: 30103702`, `min.targeted.genes = 3`) AND verify chromosomal spatial autocorrelation across adjacent non-essential genes (lag-1 Spearman `<= 0.10` or `p > 0.05`; zero `>= 5`-gene non-essential windows with median `LFC < -0.50`).
     - **Focused sub-libraries (`<= 2,000` genes), multi-line panels, or matched WES/WGS:** **Prohibit `CRISPRcleanR`-only correction** (too sparse to segment focal amplicons). Use **`Chronos`** (`PMID: 34930405`) or relative-CN covariate regression using matched WES/WGS/CCLE CN profiles (decontaminated via `Xengsort`/`Xenome` in PDX), or switch to DSB-free `CRISPRi`.
     - **Dual-endpoint relative-CN & deletion gate:** On **both** `lfc` (sham/viability) AND `delta_lfc` (`LFC_RT - LFC_Sham`), verify across non-essentials: Spearman `|r(log2(CN / ploidy), score)| < 0.05` (or `p > 0.05`) AND amplified (`CN / ploidy >= 2.0`) vs. modal-ploidy (`0.8 <= CN / ploidy <= 1.2`) median shift `|delta_amp| <= 0.10`. Mask/quarantine **`CN == 0` homozygous deletions** from resistance/positive-selection hits.
   - **Population-Doubling (`PD`) Confounding Control (RT/Drug Screens):**
     - Record `pd_cumulative` for every `sham` and `treated` biological replicate. Enforce either `PD`-matched harvesting (`|PD_treated - PD_sham| / PD_sham <= 0.15`) OR `PD`-normalized growth-rate scoring (`LFC / PD` or multi-timepoint `Chronos`).
     - Enforce the **proliferation-confounding negative-control gate**: `|median(delta_lfc[CEGv2]) - median(delta_lfc[NEGv1])| <= 0.25`.

4. **Modality-Specific Positive Controls, Replicate Concordance & Quantitative Batch Test:**
   - **Per-replicate gene-level positive controls (computed BEFORE supervised `BAGEL2` fitting):**
     - **`CRISPRko` & `CRISPRi`:** Collapse normalized sgRNA LFCs to gene-level median LFC per untreated/sham biological replicate and evaluate `CEGv2` (`684` genes) vs. `NEGv1` (`927` genes; `PMID: 28655737`): require **`ROC-AUC >= 0.90`** (`>= 0.85` in vivo/primary), **prevalence-normalized `PR-AUC = (PR_AUC - prev) / (1 - prev) >= 0.80`** (`>= 0.70` in vivo), and **robust `NNMD <= -2.0`** (ideal `<= -3.0`) in **every** untreated/sham replicate.
     - **`CRISPRa`:** Require `>= 2-fold` FACS/qPCR cis-activation on positive controls and positive-control growth-arrest/activation `ROC-AUC >= 0.85` (or median growth-arrest LFC `<= -0.75` vs. NTCs).
     - **RT interaction screens (DDR/NHEJ positive control):** When canonical NHEJ genes (`PRKDC`, `LIG4`, `XRCC4`, `XRCC5`, `XRCC6`, `ATM`, `NHEJ1`) are in the library, verify significant RT-vs-Sham sensitization (median NHEJ `delta_lfc <= -0.50`, or `DrugZ normZ <= -2.0`, or NHEJ GSEA `NES <= -1.5, FDR < 0.05`); in `TP53`-WT lines, audit `TP53`/`CDKN1A` positive selection separately.
   - **Biological replicate concordance:** Group strictly by `(model_id, condition)` (enforcing `n >= 3` biological replicates in vitro; `n >= 5` distinct `mouse_id` in vivo/PDX). Require pairwise replicate Pearson `r >= 0.75` (`>= 0.85` gene-level in vitro; `>= 0.60` in vivo) on normalized, `T0 >= 30`-filtered LFCs.
   - **Quantitative batch assessment:** Run PERMANOVA (`adonis2` on Euclidean distance of normalized gene LFCs) or ANOVA on PC1–PC3 against `batch_id`: **`batch R^2 >= 0.10` with `p < 0.05`** mandates explicit `batch_id` covariates in `MAGeCK-MLE`/`limma-voom`/mixed-effects models.

5. **Gene-Level Scoring, Two-Sided Multiplicity Control & Guide/Bidirectional-Promoter Audits:**
   - **Essentiality:** Run **`BAGEL2`** (`PMID: 33407829`; `BF > 5` or calibrated `FDR < 0.05`) + **`MAGeCK-RRA`** (`PMID: 25476604`) or **`Chronos`** (`PMID: 34930405`).
   - **Radiosensitization / Chemogenetic Interaction (`RT` vs. `Sham`):** Run **`DrugZ`** (`PMID: 31439014`) with dynamic **`half_window_size = min(500, max(50, int(0.05 * N_sgrna)))`** paired with **`MAGeCK-MLE`** (`PMID: 26673418`; explicit `T0`, `Sham`, `RT`, `Batch` design matrix). For small focused sub-libraries (`<= 2,000` sgRNAs) or complex multi-batch/multi-arm designs, prefer **`MAGeCK-MLE`**, **`limma-voom`**, **`JACKS`**, or **`CB2`**.
   - **Two-sided FDR & full-library discipline:** Never pre-filter `gene_results` before BH-FDR. Whenever a scorer outputs separate one-sided depletion/enrichment p-values (`p_neg`, `p_pos` from `DrugZ` or `MAGeCK-RRA`), compute **`p_two_sided = min(1.0, 2.0 * min(p_neg, p_pos))`** across the full tested library before applying BH-FDR (`FDR < 0.05` confirmatory, `< 0.10` discovery).
   - **Multi-guide concordance, discordant-guide ceiling & off-target gate:** Set `min_guide_abs_lfc = 0.75` (essentiality) or `0.50` (interaction). For every claimed hit:
     1. Require `>= 2` concordant sgRNAs (`>= 3` if `>= 6` guides/gene) with signed effect `>= min_guide_abs_lfc` AND `GuideScan2 specificity >= 0.20` (and `off_target_1mm < 2`; **missing specificity fails hard**).
     2. **Discordant-guide ceiling:** Reject if `>= 1` guide opposes the hit direction by `>= min_guide_abs_lfc` in `<= 4`-guide genes (or `> 25%` of guides in `> 4`-guide genes).
     3. **Leave-strongest-out retention:** Dropping the single strongest guide must leave the second-best guide `>= min_guide_abs_lfc` AND the remaining guides' signed mean `>= min_guide_abs_lfc` (or `>= 0.50 * full_mean` when `n >= 3`).
   - **`CRISPRi` bidirectional-promoter audit:** Flag and quarantine any `CRISPRi` hit whose TSS lies within **`<= 1,000 bp`** of a neighboring essential gene's TSS until resolved by exon-targeted `CRISPRko` or cDNA rescue.
   - **Negative-control pseudo-gene null calibration:** Partition negative-control sgRNAs into `M >= 20` disjoint `k`-sgRNA pseudo-genes and test null calibration via one-sided exact binomial test (`binomtest(k_fp, M, 0.05, alternative="greater").pvalue >= 0.05`) AND genomic inflation factor **`lambda_GC <= 1.10`**.

6. **Multi-Line Meta-Analysis, Perturb-seq Hygiene & Orthogonal RadOnc Validation:**
   - **Multi-cell-line REML meta-analysis (`>= 3` lines):** Combine per-line gene effects via REML random-effects meta-analysis or hierarchical mixed-effects models (`LFC ~ treatment + (1 + treatment | model_id) + (1 | batch_id)`). If **`I^2 > 50%` OR Cochran's `Q p < 0.10`**, **prohibit universal/pan-cancer claims** and report `TP53`/genotype/lineage-stratified estimates.
   - **Perturb-seq / CROP-seq (No `Mixscape -> SCEPTRE` Double-Dipping):** Demultiplex hashtags (`HTODemux`, `PMC13498420`), assign sgRNAs via mixture modeling (`SCEPTRE::assign_grnas` or `CLEANSER`) to remove ambient sgRNA reads, require **`>= 30–50` cells/sgRNA (`>= 100` cells/gene)**, mask vector/clonotype/cell-cycle genes for UMAP (`PMC13720956`), verify **cis-target knockdown/activation (`FDR < 0.05`)**, and run **`SCEPTRE`** (`PMID: 38760839`) on unfiltered assigned cells with batch covariates and negative-control pair QQ calibration. Restrict `Mixscape` strictly to visualization or held-out cis-target signatures.
   - **Orthogonal RadOnc Validation:** Validate top hits with `>= 2` independent sgRNAs + `AAVS1` control (`>= 70%` ICE/TIDE indel or Western/qPCR knockdown):
     - **Clonogenic survival (`0, 2, 4, 6, 8 Gy`, `n >= 3` bio reps):** Fit Linear-Quadratic curves ($S(D) = \exp(-\alpha D - \beta D^2)$), test curve separation by **extra-sum-of-squares F-test / LRT (`p < 0.05`)**, and require **`DER10 >= 1.25`** with bootstrap/delta-method `95% CI` strictly `> 1.0`.
     - **DNA-damage foci (`gamma-H2AX`/`53BP1` at `1h`/`24h`):** Score **`>= 50–100` nuclei per biological replicate** and analyze via **mixed-effects negative-binomial regression (`glmmTMB`/`lme4`) with `(1 | bio_rep_id)`**—never pool individual nuclei as independent `n`.

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

Every CRISPR screen analysis **must pass all quantitative gates** in `verify.py::verify_crispr_screen` before gene hit tables, volcano plots, or pathway enrichments are generated. Zero honor-system defaults are permitted.

### Quantitative Gate Summary

| Gate ID | Metric | Pass Threshold | Hard-Stop Failure Condition |
|---|---|---|---|
| `G1_coverage` | Effective coverage, PDX `f_human`, mapped depth | `>= 500x` in vitro (`>= 200x` in vivo), mapped `>= 60%`, mean `>= 300` reads/sgRNA; PDX `f_human >= 0.20` & `cov * f_human >= cov_floor` | Below coverage/depth floor, `f_human < 0.20`, or post-RT `cov * SF < cov_floor` |
| `G2_bottleneck` | Gini, zero-count fraction & RT `SF` | Plasmid `<= 0.10`/`< 0.5%`; T0 `<= 0.20`/`< 1%`; Sham `<= 0.35`/`< 5%`; Treated `<= 0.45`/`< 15%` & `SF in [0.20, 0.50]` | Exceeds hard Gini/zero ceiling (`Treated > 0.50` / `>= 20%`), missing `SF`, or `SF < 0.05` |
| `G3_controls` | Cutting controls (`CRISPRko`) / NTC centering | `>= 50` (`N_sgrna > 10k`) or `>= 20` focused; control median LFC in `[-0.10, +0.10]` | Insufficient controls, uncentered control median, or NTC-only norm for `CRISPRko` |
| `G4_cn_pd` | Dual-endpoint relative-CN, `CN==0`, spatial check & `PD` bias | Non-ess `|r_CN| < 0.05` (or `p > 0.05`) & `|delta_amp| <= 0.10` on `lfc` & `delta_lfc`; `0` `CN==0` resistance hits; `|PD_diff| <= 15%` or `PD`-norm & `|CEG - NEG delta_lfc| <= 0.25` | Residual CN/amplicon bias, `CRISPRcleanR`-only on `<= 2,000` genes, `CN==0` hit, or `PD`/essentiality shift `> 0.25` |
| `G5_pos_ctrl` | Modality-specific per-rep gene-level & RT DDR controls | Cas9 activity `>= 80%`; KO/i per-rep `ROC-AUC >= 0.90` (`0.85` in vivo), `norm_PR >= 0.80` (`0.70`), `NNMD <= -2.0`; `CRISPRa` cis `>= 2x`/AUC `>= 0.85`; RT NHEJ `delta_lfc <= -0.50` / `normZ <= -2.0` | Any sham replicate fails separation, `CRISPRa` fails activation controls, or RT screen fails NHEJ DDR positive control |
| `G6_replicates` | Normalized `T0 >= 30` bio-rep count & Pearson `r` | Technical splits collapsed; `>= 3` reps per `(model_id, condition)` in vitro (`>= 5` distinct `mouse_id` in vivo); `r >= 0.75` (`>= 0.60` in vivo) | Missing baseline, bilateral-mouse or cross-line pseudoreplication, or `r` below floor |
| `G7_guide_conc` | Multi-guide, discordant ceiling, specificity & `CRISPRi` TSS | `>= 2` (`>= 3` if `>= 6`/gene) concordant guides (`>= 0.75` ess / `>= 0.50` int), `0` discordant (`<= 4` guides), `jk_mean` pass, `GuideScan2 >= 0.20`; `CRISPRi` TSS `> 1 kb` from essential | Single-guide outlier, discordant guide, missing/low specificity, or `CRISPRi` bidirectional-promoter bleed |
| `G8_null_fdr` | Full-library two-sided FDR & binomial/`lambda_GC` null | Full library tested; two-sided `2*min(p_neg,p_pos)` BH-FDR exact (`< 1e-4`); hits `< fdr_cutoff`; pseudo-gene `binom_p >= 0.05` & `lambda_GC <= 1.10` | Pre-filtered BH-FDR, unadjusted one-sided FDR loophole, hit `>= fdr_cutoff`, or inflated null |
| `G9_blocking` | Quantitative batch test, unit blocking & meta heterogeneity | PERMANOVA/PC `batch R^2 >= 0.10 (p < 0.05)` -> `batch_adjusted=True`; multi-line/mouse blocked; `I^2 > 50%` or `Q p < 0.10` -> stratified claims | Unadjusted significant batch shift, unblocked multi-line/mouse data, or universal claim under high `I^2` |

### Executable `verify.py` Audit Contract

```python
import numpy as np
import pandas as pd
from scipy.stats import binomtest, chi2, norm, pearsonr, spearmanr
from sklearn.metrics import average_precision_score, roc_auc_score
from statsmodels.stats.multitest import multipletests


def _gini(counts: np.ndarray) -> float:
    x = np.sort(np.asarray(counts, dtype=float))
    if x.size == 0 or np.sum(x) <= 0:
        return 1.0
    n = x.size
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * x)) / (n * np.sum(x)) - (n + 1.0) / n)


def _control_median_norm(df: pd.DataFrame, ctrl_mask: np.ndarray) -> pd.DataFrame:
    arr = df.to_numpy(dtype=float)
    use = arr[ctrl_mask] if np.sum(ctrl_mask) >= 10 else arr
    ref = np.median(use, axis=1)
    pos = ref > 0
    if np.sum(pos) >= 10:
        ratios = use[pos] / ref[pos, None]
        sf = np.median(ratios, axis=0)
        sf = np.where(sf > 0, sf, 1.0)
        norm = arr / sf[None, :]
    else:
        col_sum = np.maximum(arr.sum(axis=0), 1.0)
        norm = arr / col_sum[None, :] * 1e6
    return pd.DataFrame(norm, index=df.index, columns=df.columns)


def verify_crispr_screen(
    counts_df: pd.DataFrame,          # index=sgrna_id, cols=sample_ids (raw counts)
    sample_meta: pd.DataFrame,        # sample_id, stage (plasmid/t0/sham/treated), condition,
                                      # model_id, bio_rep_id, batch_id, mapped_read_frac,
                                      # cell_coverage_x, ploidy (opt), pd_cumulative (opt),
                                      # rt_surviving_frac (opt), f_human (pdx), mouse_id (in_vivo/pdx),
                                      # cas9_activity_pct (opt)
    sgrna_df: pd.DataFrame,           # sgrna_id, gene, control_type (gene/cutting/ntc/essential/
                                      # nonessential/pos_crispra), lfc, delta_lfc (opt),
                                      # cn_total (opt), log2_cn (opt), rel_cn (opt), chrom (opt),
                                      # pos (opt), guidescan_specificity (opt), off_target_1mm (opt),
                                      # tss_dist_to_essential_bp (opt)
    gene_results: pd.DataFrame,       # gene, score, p_value, fdr, is_hit, n_sgrnas,
                                      # p_neg (opt), p_pos (opt), norm_z (opt)
    *,
    modality: str = "CRISPRko",       # "CRISPRko", "CRISPRi", "CRISPRa"
    screen_type: str = "interaction", # "essentiality", "interaction"
    context: str = "in_vitro",        # "in_vitro", "in_vivo", "pdx"
    is_rt_screen: bool = False,
    normalized_to_cutting_controls: bool = False,
    cn_method: str = "none",          # "none", "CRISPRcleanR", "Chronos", "cn_covariate"
    pd_normalized_scoring: bool = False,
    fdr_method: str = "bh",           # "bh", "empirical_bayes", "permutation"
    fdr_cutoff: float = 0.05,
    batch_permanova_r2: float | None = None,
    batch_permanova_p: float | None = None,
    batch_adjusted: bool = False,
    unit_blocked_model: bool = False,
    meta_i2_pct: float | None = None,
    meta_q_pval: float | None = None,
    universal_claim_made: bool = False,
    crispra_cis_fold_change: float | None = None,
    pseudo_gene_pvals: np.ndarray | None = None,
    min_guides_per_hit: int = 2,
) -> dict:
    failures: list[str] = []
    warnings: list[str] = []

    if modality not in {"CRISPRko", "CRISPRi", "CRISPRa"}:
        failures.append(f"CRITICAL modality: invalid '{modality}'.")
    if screen_type not in {"essentiality", "interaction"}:
        failures.append(f"CRITICAL screen_type: invalid '{screen_type}'.")
    if context not in {"in_vitro", "in_vivo", "pdx"}:
        failures.append(f"CRITICAL context: invalid '{context}'.")

    # Pre-screen Cas9/dCas9 activity verification
    if "cas9_activity_pct" not in sample_meta.columns or sample_meta["cas9_activity_pct"].dropna().empty:
        failures.append("CRITICAL G5_cas9_activity: missing pre-screen cas9_activity_pct (>=80% required).")
    elif float(sample_meta["cas9_activity_pct"].dropna().min()) < 80.0:
        failures.append(f"CRITICAL G5_cas9_activity: min Cas9 activity {sample_meta['cas9_activity_pct'].min():.1f}% < 80%.")

    # 1. Coverage, PDX purity, mapped fraction, Gini, zero-count & RT SF gates
    cov_floor = 500.0 if context == "in_vitro" else 200.0
    for _, row in sample_meta.iterrows():
        sid = row["sample_id"]
        stage = str(row["stage"]).lower()
        if sid not in counts_df.columns:
            failures.append(f"CRITICAL schema [{sid}]: missing from counts_df.")
            continue
        vec = counts_df[sid].to_numpy(dtype=float)
        gini = _gini(vec)
        zero_frac = float(np.mean(vec <= 0))
        mean_reads = float(np.mean(vec))

        if float(row.get("mapped_read_frac", 0.0)) < 0.60:
            failures.append(f"CRITICAL G1_mapped [{sid}]: mapped_read_frac < 0.60.")
        elif float(row.get("mapped_read_frac", 1.0)) < 0.70:
            warnings.append(f"WARN G1_mapped [{sid}]: mapped_read_frac in [0.60, 0.70).")

        cov = float(row.get("cell_coverage_x", 0.0))
        if cov < cov_floor:
            failures.append(f"CRITICAL G1_coverage [{sid}]: cell_coverage_x ({cov:.1f}x) < {cov_floor}x.")
        if mean_reads < 300.0:
            failures.append(f"CRITICAL G1_seq_depth [{sid}]: mean reads/sgRNA ({mean_reads:.1f}) < 300.")

        if context == "pdx" and stage in {"sham", "treated"}:
            if "f_human" not in row or pd.isna(row["f_human"]):
                failures.append(f"CRITICAL G1_pdx_fhuman [{sid}]: PDX sample missing f_human purity.")
            else:
                fh = float(row["f_human"])
                if fh < 0.20:
                    failures.append(f"CRITICAL G1_pdx_purity [{sid}]: f_human={fh:.2f} < 0.20 (murine DNA saturation).")
                if cov * fh < cov_floor:
                    failures.append(f"CRITICAL G1_pdx_eff_cov [{sid}]: human template coverage {cov*fh:.1f}x < {cov_floor}x.")

        if stage == "plasmid" and (gini > 0.10 or zero_frac >= 0.005):
            failures.append(f"CRITICAL G2_plasmid [{sid}]: Gini={gini:.3f} (>0.10) or zero={zero_frac:.4f} (>=0.5%).")
        elif stage == "t0" and (gini > 0.20 or zero_frac >= 0.01):
            failures.append(f"CRITICAL G2_t0 [{sid}]: Gini={gini:.3f} (>0.20) or zero={zero_frac:.4f} (>=1.0%).")
        elif stage == "sham" and (gini > 0.35 or zero_frac >= 0.05):
            failures.append(f"CRITICAL G2_sham [{sid}]: Gini={gini:.3f} (>0.35) or zero={zero_frac:.4f} (>=5.0%).")
        elif stage == "treated":
            if gini > 0.50 or zero_frac >= 0.20:
                failures.append(f"CRITICAL G2_treated [{sid}]: bottleneck Gini={gini:.3f} (>0.50) or zero={zero_frac:.4f} (>=20%).")
            elif gini > 0.45 or zero_frac >= 0.15:
                warnings.append(f"WARN G2_treated [{sid}]: elevated Gini={gini:.3f} or zero={zero_frac:.4f}.")
            if screen_type == "interaction":
                if "rt_surviving_frac" not in row or pd.isna(row["rt_surviving_frac"]):
                    failures.append(f"CRITICAL G2_sf_missing [{sid}]: interaction screen requires rt_surviving_frac.")
                else:
                    sf = float(row["rt_surviving_frac"])
                    if sf < 0.05:
                        failures.append(f"CRITICAL G2_rt_overkill [{sid}]: SF={sf:.3f} < 0.05 causes stochastic bottleneck.")
                    elif sf < 0.20:
                        warnings.append(f"WARN G2_rt_sf [{sid}]: SF={sf:.3f} in [0.05, 0.20); verify clonal representation.")
                    if cov * sf < cov_floor:
                        failures.append(f"CRITICAL G1_rt_scaled_cov [{sid}]: post-RT surviving coverage {cov*sf:.1f}x < {cov_floor}x.")

    # 2. Cutting-control vs. NTC calibration (scaled to library size)
    n_total_sgrna = len(counts_df)
    n_lib_genes = int(sgrna_df[~sgrna_df["control_type"].isin(["cutting", "ntc"])]["gene"].nunique())
    min_ctrl = 50 if n_total_sgrna > 10000 else 20
    cut_df = sgrna_df[sgrna_df["control_type"] == "cutting"].dropna(subset=["lfc"])
    ntc_df = sgrna_df[sgrna_df["control_type"] == "ntc"].dropna(subset=["lfc"])
    if modality == "CRISPRko":
        if len(cut_df) < min_ctrl:
            failures.append(f"CRITICAL G3_cutting_ctrl: CRISPRko requires >={min_ctrl} cutting controls (found {len(cut_df)}).")
        elif abs(float(cut_df["lfc"].median())) > 0.10:
            failures.append(f"CRITICAL G3_cut_center: cutting-control median LFC={cut_df['lfc'].median():.3f} outside +/-0.10.")
        if not normalized_to_cutting_controls:
            failures.append("CRITICAL G3_cut_norm: CRISPRko must normalize against cutting controls.")
        if len(cut_df) >= 20 and len(ntc_df) >= 20:
            delta_cut = float(cut_df["lfc"].median() - ntc_df["lfc"].median())
            if abs(delta_cut) > 0.15:
                warnings.append(f"WARN G3_dsb_shift: cutting vs NTC shift={delta_cut:.3f} (Cas9 DSB toxicity present).")
    else:
        if len(ntc_df) < min_ctrl:
            failures.append(f"CRITICAL G3_ntc_ctrl: {modality} requires >={min_ctrl} NTCs (found {len(ntc_df)}).")
        elif abs(float(ntc_df["lfc"].median())) > 0.10:
            failures.append(f"CRITICAL G3_ntc_center: NTC median LFC={ntc_df['lfc'].median():.3f} outside +/-0.10.")

    # 3. Copy-number artifact neutralization on BOTH lfc and delta_lfc + CN==0 quarantine + spatial fallback
    if modality == "CRISPRko":
        if cn_method == "none":
            failures.append("CRITICAL G4_cn_method: CRISPRko requires cn_method in {'CRISPRcleanR','Chronos','cn_covariate'}.")
        if cn_method == "CRISPRcleanR" and n_lib_genes <= 2000:
            failures.append("CRITICAL G4_sparse_ccr: CRISPRcleanR-only is prohibited on focused libraries (<=2,000 genes); use WES/WGS CN + Chronos/covariate or CRISPRi.")
        noness = sgrna_df[sgrna_df["control_type"] == "nonessential"].copy()
        cols_to_audit = ["lfc"] + (["delta_lfc"] if screen_type == "interaction" and "delta_lfc" in sgrna_df.columns else [])
        has_cn = ("rel_cn" in noness.columns and noness["rel_cn"].notna().sum() >= 30) or (
            "log2_cn" in noness.columns and noness["log2_cn"].notna().sum() >= 30
        )
        if has_cn:
            if "rel_cn" not in noness.columns and "cn_total" in noness.columns:
                ploidy_val = float(sample_meta["ploidy"].dropna().median()) if "ploidy" in sample_meta.columns and sample_meta["ploidy"].notna().any() else 2.0
                noness["rel_cn"] = noness["cn_total"] / max(ploidy_val, 1.0)
            cn_metric = "log2_cn" if "log2_cn" in noness.columns and noness["log2_cn"].notna().sum() >= 30 else "rel_cn"
            for col in cols_to_audit:
                sub = noness.dropna(subset=[col, cn_metric])
                if len(sub) >= 30:
                    rho, p_cn = spearmanr(sub[cn_metric], sub[col])
                    if abs(float(rho)) >= 0.05 and float(p_cn) <= 0.05:
                        failures.append(f"CRITICAL G4_cn_residual [{col}]: non-essential CN correlation rho={rho:.3f}, p={p_cn:.3g}.")
                if "rel_cn" in noness.columns:
                    amp = noness[noness["rel_cn"] >= 2.0][col].dropna()
                    mod = noness[(noness["rel_cn"] >= 0.8) & (noness["rel_cn"] <= 1.2)][col].dropna()
                    if len(amp) >= 10 and len(mod) >= 10 and abs(float(amp.median() - mod.median())) > 0.10:
                        failures.append(f"CRITICAL G4_cn_amplicon [{col}]: relative-amplified (CN/ploidy>=2) shift={amp.median()-mod.median():.3f} (|>0.10|).")
        elif {"chrom", "pos"}.issubset(noness.columns) and noness[["chrom", "pos"]].notna().all(axis=1).sum() >= 50:
            # Chromosomal-coordinate spatial autocorrelation fallback
            for col in cols_to_audit:
                ordered = noness.dropna(subset=["chrom", "pos", col]).groupby(["chrom", "gene"], as_index=False).agg(
                    pos=("pos", "median"), val=(col, "median")
                ).sort_values(["chrom", "pos"])
                x_prev, x_next = [], []
                for _, cgrp in ordered.groupby("chrom"):
                    vals_c = cgrp["val"].to_numpy()
                    if len(vals_c) >= 5:
                        x_prev.extend(vals_c[:-1])
                        x_next.extend(vals_c[1:])
                        roll = pd.Series(vals_c).rolling(5).median().dropna()
                        if (roll < -0.50).any():
                            failures.append(f"CRITICAL G4_spatial_window [{col}]: >=5-gene contiguous non-essential depletion window (<-0.50).")
                            break
                if len(x_prev) >= 30:
                    r_lag, p_lag = spearmanr(x_prev, x_next)
                    if float(r_lag) > 0.10 and float(p_lag) <= 0.05:
                        failures.append(f"CRITICAL G4_spatial_autocorr [{col}]: lag-1 chromosomal autocorrelation r={r_lag:.3f}, p={p_lag:.3g}.")
        else:
            failures.append("CRITICAL G4_cn_missing: CRISPRko requires either CN annotations (log2_cn/rel_cn) or chrom/pos coordinates for empirical CN verification.")

        # Homozygous deletion (CN==0) quarantine for positive-selection/resistance hits
        if "cn_total" in sgrna_df.columns:
            homdel_genes = set(sgrna_df[sgrna_df["cn_total"] == 0]["gene"].unique())
            pos_hits = gene_results[(gene_results["is_hit"].astype(bool)) & (gene_results["score"] > 0)]["gene"]
            bad_hd = sorted(set(pos_hits) & homdel_genes)
            if bad_hd:
                failures.append(f"CRITICAL G4_homdel_resistance: {len(bad_hd)} positive-selection/resistance hit(s) at CN==0 ({bad_hd[:5]}).")

    # 4. Population-doubling (PD) confounding gate for interaction screens
    if screen_type == "interaction":
        if "pd_cumulative" not in sample_meta.columns or sample_meta[sample_meta["stage"].str.lower().isin(["sham", "treated"])]["pd_cumulative"].isna().any():
            failures.append("CRITICAL G4_pd_missing: interaction screens require pd_cumulative for all sham/treated samples.")
        else:
            for mid, mgrp in sample_meta.groupby("model_id"):
                pd_sham = mgrp[mgrp["stage"].str.lower() == "sham"]["pd_cumulative"].mean()
                pd_trt = mgrp[mgrp["stage"].str.lower() == "treated"]["pd_cumulative"].mean()
                if pd.notna(pd_sham) and pd.notna(pd_trt) and pd_sham > 0:
                    rel_diff = abs(float(pd_trt - pd_sham)) / float(pd_sham)
                    if rel_diff > 0.15 and not pd_normalized_scoring:
                        failures.append(f"CRITICAL G4_pd_mismatch [{mid}]: |PD_trt-PD_sham|/PD_sham={rel_diff:.2f} (>0.15) without pd_normalized_scoring=True.")
        if "delta_lfc" in sgrna_df.columns:
            ceg_d = sgrna_df[sgrna_df["control_type"] == "essential"]["delta_lfc"].dropna()
            neg_d = sgrna_df[sgrna_df["control_type"] == "nonessential"]["delta_lfc"].dropna()
            if len(ceg_d) >= 20 and len(neg_d) >= 20:
                pd_shift = abs(float(ceg_d.median() - neg_d.median()))
                if pd_shift > 0.25:
                    failures.append(f"CRITICAL G4_pd_essential_shift: |median(delta_lfc[CEGv2])-median(delta_lfc[NEGv1])|={pd_shift:.3f} (>0.25; proliferation confounding).")

    # 5. Collapse technical splits, normalize counts, filter T0>=30 -> G5 (per-rep gene-level) & G6 (replicates)
    meta = sample_meta.copy()
    meta["stage_l"] = meta["stage"].str.lower()
    if context in {"in_vivo", "pdx"}:
        if "mouse_id" not in meta.columns or meta[meta["stage_l"].isin(["sham", "treated"])]["mouse_id"].isna().any():
            failures.append("CRITICAL G6_mouse_id: in_vivo/pdx screens require mouse_id for every sham/treated sample.")
        meta["rep_key"] = meta["mouse_id"].astype(str)
    else:
        meta["rep_key"] = meta["bio_rep_id"].astype(str)

    # Collapse technical PCR/lane splits by summing raw counts within biological replicate
    bio_cols: dict[str, np.ndarray] = {}
    bio_rows: list[dict] = []
    for (mid, stage_l, cond, rkey, bid), grp in meta.groupby(["model_id", "stage_l", "condition", "rep_key", "batch_id"], dropna=False):
        sids = [s for s in grp["sample_id"] if s in counts_df.columns]
        if not sids:
            continue
        col_name = f"{mid}__{stage_l}__{cond}__{rkey}__{bid}"
        bio_cols[col_name] = counts_df[sids].to_numpy(dtype=float).sum(axis=1)
        bio_rows.append({"col": col_name, "model_id": mid, "stage_l": stage_l, "condition": cond, "rep_key": rkey, "batch_id": bid})
    bio_counts = pd.DataFrame(bio_cols, index=counts_df.index)
    bio_meta = pd.DataFrame(bio_rows)

    base_meta = bio_meta[bio_meta["stage_l"] == "t0"]
    if base_meta.empty:
        base_meta = bio_meta[bio_meta["stage_l"] == "plasmid"]
    if base_meta.empty:
        failures.append("CRITICAL G6_no_baseline: missing baseline ('t0' or 'plasmid') samples in sample_meta.")
    else:
        ctrl_type = "cutting" if modality == "CRISPRko" else "ntc"
        ctrl_ids = set(sgrna_df[sgrna_df["control_type"] == ctrl_type]["sgrna_id"])
        ctrl_mask = bio_counts.index.isin(ctrl_ids)
        # Filter T0 < 30 raw reads in >=50% of baseline reps BEFORE LFC
        base_raw = bio_counts[base_meta["col"].tolist()]
        keep_mask = (base_raw >= 30.0).mean(axis=1) > 0.50
        norm_counts = _control_median_norm(bio_counts.loc[keep_mask], ctrl_mask[keep_mask])

        # Compute matched-baseline per-replicate LFCs
        rep_lfcs: dict[str, pd.Series] = {}
        for _, brow in bio_meta[bio_meta["stage_l"].isin(["sham", "treated"])].iterrows():
            b_match = base_meta[(base_meta["model_id"] == brow["model_id"]) & (base_meta["batch_id"] == brow["batch_id"])]
            if b_match.empty:
                b_match = base_meta[base_meta["model_id"] == brow["model_id"]]
            if b_match.empty:
                b_match = base_meta
            b_ref = norm_counts[b_match["col"].tolist()].mean(axis=1)
            rep_lfcs[brow["col"]] = np.log2((norm_counts[brow["col"]] + 1.0) / (b_ref + 1.0))

        # G5: Per-replicate GENE-LEVEL positive-control benchmarking (pre-BAGEL2, branched by modality)
        sg_map = sgrna_df.set_index("sgrna_id")[["gene", "control_type"]]
        sham_rows = bio_meta[bio_meta["stage_l"] == "sham"]
        if modality in {"CRISPRko", "CRISPRi"}:
            auc_floor = 0.90 if context == "in_vitro" else 0.85
            npr_floor = 0.80 if context == "in_vitro" else 0.70
            for _, srow in sham_rows.iterrows():
                tmp = sg_map.join(rep_lfcs[srow["col"]].rename("rep_lfc"), how="inner").dropna(subset=["rep_lfc"])
                g_med = tmp.groupby(["gene", "control_type"], as_index=False)["rep_lfc"].median()
                ess_g = g_med[g_med["control_type"] == "essential"]["rep_lfc"]
                non_g = g_med[g_med["control_type"] == "nonessential"]["rep_lfc"]
                if len(ess_g) < 20 or len(non_g) < 20:
                    failures.append(f"CRITICAL G5_ref_sets [{srow['col']}]: require >=20 essential and >=20 non-essential genes.")
                    continue
                y_true = np.concatenate([np.ones(len(ess_g)), np.zeros(len(non_g))])
                y_score = -np.concatenate([ess_g.to_numpy(), non_g.to_numpy()])
                auc = float(roc_auc_score(y_true, y_score))
                pr = float(average_precision_score(y_true, y_score))
                prev = float(len(ess_g) / (len(ess_g) + len(non_g)))
                norm_pr = float((pr - prev) / max(1.0 - prev, 1e-6))
                mad_non = float(np.median(np.abs(non_g - np.median(non_g)))) * 1.4826
                nnmd = float((np.median(ess_g) - np.median(non_g)) / max(mad_non, float(non_g.std(ddof=1)), 1e-6))
                if auc < auc_floor:
                    failures.append(f"CRITICAL G5_roc_auc [{srow['col']}]: gene-level ROC-AUC={auc:.3f} < {auc_floor}.")
                if norm_pr < npr_floor:
                    failures.append(f"CRITICAL G5_norm_pr [{srow['col']}]: prevalence-norm PR-AUC={norm_pr:.3f} < {npr_floor}.")
                if nnmd > -2.0:
                    failures.append(f"CRITICAL G5_nnmd [{srow['col']}]: robust NNMD={nnmd:.2f} > -2.0.")
        else:  # CRISPRa positive controls
            if crispra_cis_fold_change is None or crispra_cis_fold_change < 2.0:
                failures.append("CRITICAL G5_crispra_cis: CRISPRa requires FACS/qPCR cis-activation >= 2.0-fold.")
            pos_a = sgrna_df[sgrna_df["control_type"] == "pos_crispra"].groupby("gene")["lfc"].median().dropna()
            ntc_a = sgrna_df[sgrna_df["control_type"] == "ntc"]["lfc"].dropna()
            if len(pos_a) < 3 or (float(pos_a.median() - ntc_a.median()) > -0.75 and len(ntc_a) >= 20):
                failures.append("CRITICAL G5_crispra_ctrl: CRISPRa growth-arrest positive controls (e.g., CDKN1A/TP53) failed separation.")

        # RT-specific DDR/NHEJ radiosensitization positive-control gate
        if is_rt_screen and screen_type == "interaction":
            nhej_set = {"PRKDC", "LIG4", "XRCC4", "XRCC5", "XRCC6", "ATM", "NHEJ1"}
            nhej_res = gene_results[gene_results["gene"].isin(nhej_set)]
            if len(nhej_res) >= 3:
                if "norm_z" in nhej_res.columns and nhej_res["norm_z"].notna().any():
                    if float(nhej_res["norm_z"].median()) > -2.0:
                        failures.append(f"CRITICAL G5_rt_nhej: canonical NHEJ median normZ={nhej_res['norm_z'].median():.2f} (> -2.0; RT sensitization control failed).")
                elif "delta_lfc" in sgrna_df.columns:
                    nhej_d = sgrna_df[sgrna_df["gene"].isin(nhej_set)].groupby("gene")["delta_lfc"].median().dropna()
                    if len(nhej_d) >= 3 and float(nhej_d.median()) > -0.50:
                        failures.append(f"CRITICAL G5_rt_nhej: canonical NHEJ median delta_lfc={nhej_d.median():.2f} (> -0.50).")

        # G6: Replicate count & pairwise correlation strictly within (model_id, condition)
        r_floor = 0.75 if context == "in_vitro" else 0.60
        min_reps = 3 if context == "in_vitro" else 5
        for (mid, cond), grp in bio_meta[bio_meta["stage_l"].isin(["sham", "treated"])].groupby(["model_id", "condition"]):
            n_bio = grp["rep_key"].nunique()
            if n_bio < min_reps:
                failures.append(f"CRITICAL G6_rep_count [{mid}/{cond}]: {n_bio} independent bio replicates < {min_reps}.")
            cols = grp["col"].tolist()
            for i in range(len(cols)):
                for j in range(i + 1, len(cols)):
                    r_val = float(pearsonr(rep_lfcs[cols[i]], rep_lfcs[cols[j]])[0])
                    if r_val < r_floor:
                        failures.append(f"CRITICAL G6_rep_corr [{mid}/{cond}]: {cols[i]} vs {cols[j]} r={r_val:.3f} < {r_floor}.")

    # 6. Quantitative batch test, blocking & meta-analysis heterogeneity
    if batch_permanova_r2 is not None and batch_permanova_p is not None:
        if batch_permanova_r2 >= 0.10 and batch_permanova_p < 0.05 and not batch_adjusted:
            failures.append(f"CRITICAL G9_batch_sig: PERMANOVA batch R^2={batch_permanova_r2:.2f} (p={batch_permanova_p:.3g}) requires batch_adjusted=True.")
    elif sample_meta["batch_id"].nunique() > 1 and not batch_adjusted:
        failures.append("CRITICAL G9_batch: multiple batches detected without batch_adjusted=True.")
    if sample_meta["model_id"].nunique() > 1 and not unit_blocked_model:
        failures.append("CRITICAL G9_blocking: multiple cell lines/models require unit_blocked_model=True.")
    if universal_claim_made and ((meta_i2_pct is not None and meta_i2_pct > 50.0) or (meta_q_pval is not None and meta_q_pval < 0.10)):
        failures.append(f"CRITICAL G9_heterogeneity: I^2={meta_i2_pct}% / Q p={meta_q_pval} prohibits universal claims; report genotype-stratified results.")

    # 7. Multi-sgRNA concordance, discordant-guide ceiling, off-target specificity & CRISPRi TSS audit
    min_guide_lfc = 0.75 if screen_type == "essentiality" else 0.50
    lfc_col = "delta_lfc" if (screen_type == "interaction" and "delta_lfc" in sgrna_df.columns and sgrna_df["delta_lfc"].notna().any()) else "lfc"
    hits = gene_results[gene_results["is_hit"].astype(bool)]
    for _, h in hits.iterrows():
        g = h["gene"]
        if float(h["fdr"]) >= fdr_cutoff:
            failures.append(f"CRITICAL G8_hit_fdr [{g}]: claimed hit has fdr={h['fdr']:.4g} >= {fdr_cutoff}.")
        g_guides = sgrna_df[sgrna_df["gene"] == g].dropna(subset=[lfc_col])
        req_k = max(min_guides_per_hit, 3 if int(h.get("n_sgrnas", len(g_guides))) >= 6 else 2)
        vals = g_guides[lfc_col].to_numpy(dtype=float)
        if len(vals) < req_k:
            failures.append(f"CRITICAL G7_guide_n [{g}]: only {len(vals)} guides (< {req_k}).")
            continue
        sign = float(np.sign(np.mean(vals)))
        if sign == 0.0:
            failures.append(f"CRITICAL G7_zero_effect [{g}]: zero net guide direction.")
            continue
        signed = np.sort(vals * sign)[::-1]  # descending in hit direction
        n_conc = int(np.sum(signed >= min_guide_lfc))
        n_disc = int(np.sum(signed <= -min_guide_lfc))
        if n_conc < req_k:
            failures.append(f"CRITICAL G7_concordance [{g}]: {n_conc} concordant guides (|LFC|>={min_guide_lfc}) < {req_k}.")
        if (len(signed) <= 4 and n_disc >= 1) or (len(signed) > 4 and n_disc / len(signed) > 0.25):
            failures.append(f"CRITICAL G7_discordant [{g}]: {n_disc}/{len(signed)} strongly opposing guide(s) exceed ceiling.")
        jk_mean = float(np.mean(signed[1:]))
        if signed[1] < min_guide_lfc or jk_mean < min(min_guide_lfc, 0.50 * float(np.mean(signed))):
            failures.append(f"CRITICAL G7_jackknife [{g}]: single-guide driver (2nd={signed[1]:.2f}, jk_mean={jk_mean:.2f}).")
        # Non-null specificity gating (no fillna(0) bypass)
        if "guidescan_specificity" not in g_guides.columns or g_guides["guidescan_specificity"].isna().any():
            failures.append(f"CRITICAL G7_missing_spec [{g}]: hit guides require non-null guidescan_specificity (>=0.20).")
        else:
            spec_ok = (g_guides["guidescan_specificity"].to_numpy(dtype=float) >= 0.20)
            if "off_target_1mm" in g_guides.columns and g_guides["off_target_1mm"].notna().all():
                spec_ok = spec_ok & (g_guides["off_target_1mm"].to_numpy(dtype=float) < 2)
            n_clean = int(np.sum(((vals * sign) >= min_guide_lfc) & spec_ok))
            if n_clean < req_k:
                failures.append(f"CRITICAL G7_offtarget [{g}]: only {n_clean} specific (GuideScan2>=0.20) concordant guides (< {req_k}).")
        if modality == "CRISPRi":
            if "tss_dist_to_essential_bp" not in g_guides.columns:
                failures.append(f"CRITICAL G7_crispri_tss [{g}]: CRISPRi hits require tss_dist_to_essential_bp bidirectional-promoter check.")
            elif (g_guides["tss_dist_to_essential_bp"].dropna() <= 1000).any():
                failures.append(f"CRITICAL G7_crispri_bidir [{g}]: CRISPRi hit TSS within <=1 kb of neighboring essential gene.")

    # 8. Full-library two-sided FDR verification & binomial / lambda_GC negative-control null check
    if len(gene_results) < int(0.95 * n_lib_genes):
        failures.append(f"CRITICAL G8_prefilter: gene_results ({len(gene_results)}) < 95% of tested library ({n_lib_genes}); do not pre-filter before FDR.")
    if {"p_neg", "p_pos"}.issubset(gene_results.columns):
        p_two = np.minimum(1.0, 2.0 * np.minimum(gene_results["p_neg"].to_numpy(dtype=float), gene_results["p_pos"].to_numpy(dtype=float)))
        if float(np.nanmax(np.abs(gene_results["p_value"].to_numpy(dtype=float) - p_two))) > 1e-4:
            failures.append("CRITICAL G8_two_sided: p_value must equal two-sided 2*min(p_neg, p_pos) to prevent 2x FDR inflation.")
    if fdr_method == "bh":
        valid = gene_results[["p_value", "fdr"]].dropna()
        bh_exp = multipletests(valid["p_value"].to_numpy(dtype=float), method="fdr_bh")[1]
        if len(valid) > 0 and float(np.max(np.abs(valid["fdr"].to_numpy(dtype=float) - bh_exp))) >= 1e-4:
            failures.append("CRITICAL G8_bh_fdr: reported FDR diverges from exact BH-FDR (>=1e-4).")
    else:
        valid = gene_results[["p_value", "fdr"]].dropna().sort_values("p_value")
        if len(valid) > 1 and (np.diff(valid["fdr"].to_numpy(dtype=float)) < -1e-4).any():
            failures.append(f"CRITICAL G8_nonbh_mono: {fdr_method} FDR is not monotonic with p_value.")

    # Direct pseudo-gene null calibration (from scorer p-values or directly from sgrna_df negative controls)
    if pseudo_gene_pvals is None:
        ctrl_pool_type = "cutting" if modality == "CRISPRko" else "ntc"
        ctrl_vals = sgrna_df[sgrna_df["control_type"] == ctrl_pool_type][lfc_col].dropna().to_numpy(dtype=float)
        noness_ref = sgrna_df[sgrna_df["control_type"] == "nonessential"][lfc_col].dropna().to_numpy(dtype=float)
        k_per_gene = max(2, int(round(float(gene_results["n_sgrnas"].median())))) if "n_sgrnas" in gene_results.columns else 4
        if len(ctrl_vals) >= 20 * k_per_gene and len(noness_ref) >= 20:
            rng = np.random.default_rng(42)
            perm = rng.permutation(ctrl_vals)
            m_pseudo = len(perm) // k_per_gene
            groups = perm[: m_pseudo * k_per_gene].reshape(m_pseudo, k_per_gene)
            mu0 = float(np.median(noness_ref))
            sd0 = max(float(np.median(np.abs(noness_ref - mu0)) * 1.4826), 1e-6)
            z_pseudo = (groups.mean(axis=1) - mu0) / (sd0 / np.sqrt(k_per_gene))
            pseudo_gene_pvals = 2.0 * norm.sf(np.abs(z_pseudo))
    if pseudo_gene_pvals is None or len(pseudo_gene_pvals) < 20:
        failures.append("CRITICAL G8_null_missing: require >=20 negative-control pseudo-gene p-values (or >=20*k control guides in sgrna_df).")
    else:
        pv = np.clip(np.asarray(pseudo_gene_pvals, dtype=float), 1e-300, 1.0)
        k_fp = int(np.sum(pv < 0.05))
        binom_p = float(binomtest(k_fp, len(pv), 0.05, alternative="greater").pvalue)
        lambda_gc = float(np.median(chi2.isf(pv, df=1)) / 0.4549364)
        if binom_p < 0.05:
            failures.append(f"CRITICAL G8_null_binom: negative-control pseudo-gene FP ({k_fp}/{len(pv)}) significantly exceeds 5% (binom p={binom_p:.3g}).")
        if lambda_gc > 1.10:
            failures.append(f"CRITICAL G8_lambda_gc: negative-control pseudo-gene genomic inflation lambda_GC={lambda_gc:.2f} > 1.10.")

    assert not failures, "CRISPR SCREEN RIGOR AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings}
```

---

## 5. Radiation Oncology & Multi-Species (Human / Mouse / PDX / Cell Line) Edge Cases

### Radiation Oncology-Specific Pitfalls
1. **Radiation Surviving-Fraction Bottleneck (`SF < 20%`):** Overly lethal radiation (`SF < 0.05`) wipes out `> 95%` of the pool, spiking Gini `> 0.50` and fabricating random survivor clones as radioresistance hits.
   - **Required rule:** Titrate RT beforehand via clonogenic assay to **`SF in [0.20, 0.50]`** (e.g., `2 Gy x 3–5` clinically relevant fractions or `4–6 Gy` single dose) AND scale pre-RT seeded cell counts by **`1 / SF`** so post-RT surviving coverage stays `>= 500x`.
2. **Cas9 DSB + Ionizing Radiation Amplicon Synergy & `TP53` Confounding:** Active SpCas9 DSBs synergize super-additively with IR-induced DSBs inside focal tumor amplicons and trigger p53-mediated arrest (`PMID: 27260156`, `PMID: 29892067`), causing false depletion in amplicons and massive positive selection of `TP53`/`CDKN1A`/`CHEK2`/`TP53BP1` sgRNAs.
   - **Required rule:** Center `CRISPRko` screens on cutting controls (`AAVS1`/intergenic), audit relative-CN residual bias on **both** `lfc` AND `delta_lfc`, stratify multi-line meta-analyses by `TP53` functional status, and validate amplicon-resident RT hits using DSB-free `CRISPRi`.
3. **Post-RT Mitotic Catastrophe & Asynchronous Doubling-Time (`PD`) Shift:** Irradiated cells arrest in G2/M and die over `3–6` divisions. Harvesting sham (`12 PD`) and RT (`5 PD`) on the same calendar day causes `CEGv2` core essentials to appear less depleted in RT (`delta_lfc > 0`), generating **false radioresistance hits**.
   - **Required rule:** Log `pd_cumulative` per replicate, harvest at matched `PD` (`|PD_RT - PD_Sham| / PD_Sham <= 0.15`, `>= 5–7` post-RT recovery `PD`) or apply `PD`-normalized scoring (`LFC / PD` / `Chronos`), and pass the proliferation-confounding gate `|median(delta_lfc[CEGv2]) - median(delta_lfc[NEGv1])| <= 0.25`.
4. **Short-Term Viability vs. Clonogenic Survival Discordance & Hypoxia:** A 72h ATP readout misses delayed mitotic catastrophe and reproductive death that govern radiotherapy cure.
   - **Required rule:** Validate every radiosensitization hit by **clonogenic survival (`0–8 Gy`, LQ fit extra-sum-of-squares F-test/LRT `p < 0.05`, `DER10 >= 1.25` with `95% CI > 1.0`)** plus mixed-effects negative-binomial `gamma-H2AX`/`53BP1` foci analysis (`>= 50–100` nuclei/rep, `(1 | bio_rep_id)`), testing `1% O2` hypoxia vs. `21% O2` when targeting DDR/metabolic axes.

### Multi-Species & Model-System Edge Cases
5. **Human Aneuploid / WGD Cell Lines & 3D Organoids:** Triploid/tetraploid lines (`HeLa`, `U2OS`, `H1299`) have modal ploidy `3–4`, so comparing absolute `CN >= 4` vs. `CN == 2` misclassifies relative losses as diploid.
   - **Required rule:** Normalize copy number by cell-line **ploidy (`CN / ploidy`)**, quarantine `CN == 0` homozygous deletions from resistance hits, scale gDNA PCR input by `ploidy / 2`, verify STR (`>= 80%`, `<= 6` mo) and mycoplasma (`< 4` wk), and dissociate 3D organoids cleanly at every passage to prevent hypoxic-core bottlenecks (`Gini <= 0.35`).
6. **Syngeneic Mouse Models (`C57BL/6`, `BALB/c` — `Brie`/`mTKO` Libraries):** Immunocompetent in vivo RT screens face three distinct confounders: (i) engraftment + RT clonal bottlenecks, (ii) **xenogeneic CD8+ T-cell rejection of SpCas9, GFP/BFP, and antibiotic-resistance markers**, and (iii) **fixed-day vs. fixed-volume harvest bias** plus early-euthanized censored mice.
   - **Required rule:** Use **Cas9-tolerant (`Rosa26-Cas9`) hosts** or inducible/transient Cas9 controls when comparing `WT` vs. `NSG`/`Rag1-/-` arms (`n >= 5–8` distinct `mouse_id`/arm; cf. immune-evasion contexts in `PMC12416865` and `PMC13498420`). Use focused sub-libraries (`<= 2,000–5,000` sgRNAs) or **`UMI-CRISPR`** clonal barcodes enforcing **`N_eff >= 10` clones/sgRNA** and **max single-clone read fraction `< 0.20`** (scoring clone-size distributions rather than raw read sums). Pre-specify fixed-day vs. fixed-volume endpoints and report every censored/early-euthanized mouse.
7. **In Vivo PDX Models (Human Tumor in Mouse Host):** Murine stromal DNA (`10–60%` of bulk gDNA) dilutes human templates and compresses WES/WGS `log2_cn` ratios.
   - **Required rule:** Design sgRNAs with zero `<= 1`-mismatch alignment to `mm39` and verify library PCR primers yield zero amplicon on pure mouse gDNA negative controls. Measure exact **`f_human`** via species-specific qPCR/ddPCR per tumor, enforce **`f_human >= 0.20`**, and scale bulk PCR gDNA input by **`1 / f_human`** so effective human template coverage stays `>= cov_floor`. Decontaminate matched PDX WES/WGS reads with **`Xengsort`** or **`Xenome`** prior to CN calling, and treat **`mouse_id`** (never bilateral flank tumors on the same mouse) as the biological replicate unit (`(1 | mouse_id)`).
8. **Cross-Species Ortholog Mapping & Clinical Translation:** Restrict mouse (`mm39`) -> human (`GRCh38`) translation to verified **1-to-1 orthologs** (`HGNC`/`HCOP`/`MGI`), document unmapped paralogs explicitly, and validate nominated clinical biomarkers on independent patient cohorts (closing the `8.9%` corpus external-validation gap).

---

## 6. Publication Figure & Methods Reporting Checklist

Before submitting any manuscript, figure, or supplementary table, verify every item below:

- [ ] **Complete Screen & Scoring Disclosure (Main Methods):** Report STR (`>= 80%`, `<= 6` mo), mycoplasma (`< 4` wk), pre-screen Cas9 activity (`>= 80%`), library version, `MOI`, transduced/passaged/harvested coverage (`>= 500x`), RT dose/fractionation and `SF`, cumulative `PD` per arm, gDNA PCR mass (with ploidy or `1 / f_human` scaling), trimmer/counter (`cutadapt`/`PoolQ`/`MAGeCK count`), normalization controls, CN-correction tool (`Chronos`/`CRISPRcleanR` + `Xengsort`/`Xenome` in PDX), `DrugZ` `half_window_size` / `MAGeCK-MLE` design matrix, two-sided FDR conversion, and `SCEPTRE`/`CLEANSER` parameters (closing omissions noted in `PMC12994606` and `PMC12416865`).
- [ ] **Mandatory Per-Sample QC Table:** Report `sample_id`, `model_id`, `mouse_id` (in vivo/PDX), `bio_rep_id`, `batch_id`, `stage`/`condition`, `cas9_activity_pct`, `pd_cumulative`, `rt_surviving_frac`, `f_human` (PDX), mapped read `%`, mean reads/sgRNA, `cell_coverage_x`, `Gini`, `zero_count_frac`, per-replicate gene-level `ROC-AUC`, prevalence-normalized `PR-AUC`, robust `NNMD`, and pairwise replicate Pearson `r`.
- [ ] **Control, Relative-CN & Proliferation Diagnostic Figures:** Show (a) per-replicate gene-level `CEGv2`/`NEGv1` ROC/NNMD curves (or `CRISPRa` cis-activation + RT NHEJ DDR positive-control plots); (b) cutting-control vs. NTC LFC distributions; (c) before-vs.-after relative-CN (`CN / ploidy`) scatter/boxplots for **both** `lfc` and `delta_lfc` confirming `|r| < 0.05` & `|delta_amp| <= 0.10`; and (d) `CEGv2` vs. `NEGv1` `delta_lfc` density confirming `|shift| <= 0.25`.
- [ ] **Batch, Null-Calibration & Guide-Concordance Diagnostics:** Show PCA + PERMANOVA `batch R^2`/`p`, negative-control pseudo-gene QQ plot with exact binomial `p` and `lambda_GC <= 1.10`, volcano/rank plots with two-sided `FDR`, and guide-level heatmaps confirming `>= 2` specific (`GuideScan2 >= 0.20`), non-discordant sgRNAs per hit (plus `<= 1 kb` bidirectional-promoter audit for `CRISPRi`).
- [ ] **Multi-Line Heterogeneity, In Vivo Cloning & RadOnc Validation:** Report REML forest plots (`95% CI`, `I^2`, Cochran's `Q`, genotype stratification when `I^2 > 50%`), in vivo `UMI-CRISPR` `N_eff`/max-clone distributions and censored mouse counts, arrayed editing efficiency (`>= 70%`), LQ clonogenic curves (`extra-sum-of-squares F-test/LRT p < 0.05`, `DER10 >= 1.25` with `95% CI`), and mixed-effects negative-binomial `gamma-H2AX`/`53BP1` foci models (`>= 50–100` nuclei/rep).
- [ ] **Data, Count-Matrix & Containerized Code Deposit:** Deposit raw FASTQs (`SRA`/`ENA`), raw & normalized sgRNA count matrices, library/specificity annotations, design matrices, and containerized scoring + `verify.py` scripts to `GEO`/`Zenodo`/`GitHub` with a persistent DOI (closing the **16.1%** corpus code/data gap).

---

## 7. Red-Team Hardening Notes

- **Audit & Statistical Bug Fixes (`verify.py` `G6`/`G7`/`G8`):** Replaced unnormalized raw-count LFC correlation with technical-split collapse, control-median normalization, `T0 >= 30` filtering, and matched-baseline `(model_id, batch_id)` LFCs; enforced `(model_id, condition)` replicate grouping and mandatory `mouse_id` tracking in vivo/PDX (failing hard if baseline is missing). Replaced the invalid `pseudo_gene_fp < 0.05` rule with exact one-sided binomial testing (`binomtest p >= 0.05`) + `lambda_GC <= 1.10` on `>= 20` pseudo-genes; added full-library (`>= 95%`) BH-FDR check, two-sided `2 * min(p_neg, p_pos)` conversion check, hit `fdr < fdr_cutoff` check, and non-BH monotonicity check. Reconciled `min_guide_lfc` (`0.75` essentiality / `0.50` interaction), removed `.fillna(0)` specificity bypass (`GuideScan2 >= 0.20` non-null), and replaced the flawed median jackknife with second-best-guide + leave-strongest-out signed mean retention plus a discordant-guide ceiling.
- **Copy-Number, Cas9+IR Amplicon & `PD` Confounding (`G4`):** Added dual-endpoint (`lfc` + `delta_lfc`) relative-CN (`CN / ploidy`) auditing, `CN == 0` homozygous-deletion resistance quarantine, chromosomal-coordinate sliding-window/lag-1 spatial autocorrelation fallback when CN is absent, prohibition of `CRISPRcleanR`-only correction on focused libraries (`<= 2,000` genes), and mandatory `pd_cumulative` matching (`<= 15%`) / `PD`-normalized scoring plus the `|CEGv2 - NEGv1 delta_lfc| <= 0.25` proliferation-confounding gate.
- **Modality Controls, Perturb-seq & Model-System Realism (`G1`/`G3`/`G5`/`G9`):** Moved `G5` to per-replicate gene-level (pre-`BAGEL2`) `ROC-AUC`, prevalence-normalized `PR-AUC`, and robust `NNMD`, branched `CRISPRa` to cis-activation/growth-arrest controls, added pre-screen Cas9 activity (`>= 80%`), RT NHEJ DDR positive controls, and `CRISPRi` `<= 1 kb` bidirectional-promoter audit; eliminated `Mixscape -> SCEPTRE` double-dipping in favor of `SCEPTRE::assign_grnas`/`CLEANSER` + cis-target controls. Enforced PDX `f_human >= 0.20`, `cov * f_human >= cov_floor`, and `Xengsort`/`Xenome` CN decontamination; added `Rosa26-Cas9` host immunogenicity, harvest-bias/censoring, and `UMI-CRISPR` (`N_eff >= 10`, max clone `< 0.20`) gates; removed `Trim Galore`, dynamically scaled `DrugZ half_window_size`, unified `rt_surviving_frac` and cutting-control floors, quantified batch PERMANOVA (`R^2 >= 0.10, p < 0.05`) and meta-analysis heterogeneity (`I^2 > 50%`), specified LQ F-test/LRT and mixed-effects NB foci statistics, and anchored every gate in 12 verified primary CRISPR methodology citations alongside the 5 corpus papers (correcting `PMC10264249` to 2023 [ePub Nov 2022]).
