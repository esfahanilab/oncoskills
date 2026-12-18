---
name: liquid-biopsy-ctdna-mrd
description: Enforces top-journal methodological rigor for ultra-low-VAF plasma cfDNA/ctDNA profiling (UMI/duplex/CODEC/ppmSeq consensus deduplication, iDES/PhasED-Seq/MRD-EDGE/MAESTRO error suppression, matched WBC CHIP & TiN buffy-coat carryover filtering), bilirubin-corrected hemolysis & HMW-gDNA QC, non-linear GC- and control-only batch-calibrated fragmentomics & promoter expression inference (DELFI, EPIC-Seq, Griffin, ichorCNA), exact Poisson-Binomial/probit LoD95/LoB reporting, and immortal-time-free landmarked/Mantel-Byar/Bayesian CIRI dynamic MRD survival modeling across clinical, translational, and preclinical RadOnc studies.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; Liquid Biopsy/ctDNA/Fragmentomics n=1 [1.8%], Survival & Competing-Risks Modeling n=6 [10.7%])"
verifier: verify.py
---

# Liquid Biopsy, cfDNA Fragmentomics, ctDNA MRD & Dynamic Risk Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Ultra-low-VAF plasma cfDNA/ctDNA profiling (`fgbio` UMI duplex consensus, `iDES` background error polishing, `CAPP-Seq`, `PhasED-Seq`, `MRD-EDGE`, `MAESTRO`, `CODEC`, `ppmSeq`, and matched-WBC CHIP + Tumor-in-Normal [TiN] carryover triage — critical in elderly and irradiated patients), pre-analytical tube/bilirubin-corrected hemolysis/HMW-gDNA QC, non-linear GC- and control-only batch-calibrated fragmentomics & promoter expression inference (`DELFI`, `EPIC-Seq`, `Griffin`, `ichorCNA`), exact Poisson-Binomial power & empirical probit `LoD95`/`LoB` calibration, and immortal-time-free landmarked/Mantel-Byar/Bayesian dynamic MRD survival modeling (`CIRI`, `CONNECTOR`, Fine-Gray competing risks) across pre-RT, mid-RT EMR, and post-RT MRD.

---

## 1. When to Use / When NOT to Use

### Decision Boundaries Across Research Settings

| Setting | Use This Skill When | Explicit Boundaries / Do NOT Over-Apply |
|---|---|---|
| **Clinical (Prospective Trials & Care Pathways)** | Analyzing baseline, mid-RT early molecular response (EMR), post-RT minimal residual disease (MRD), or longitudinal surveillance ctDNA (`VAF < 1%` down to `10^-6–10^-7`) for risk stratification, adaptive RT escalation/de-escalation, or dynamic `CIRI` risk modeling. | **Do NOT** use raw tumor-agnostic VAF cutoffs without CLIA/CAP-grade empirical probit `LoD95`, matched-WBC CHIP + TiN triage, and landmarked, Mantel-Byar, or Bayesian dynamic survival models. |
| **Translational (Biobanked Cohorts & Biomarker Discovery)** | Running tumor-informed (`CAPP-Seq`, `PhasED-Seq`, `MAESTRO`, `MRD-EDGE`, WGS MRD) or tumor-agnostic UMI/duplex (`fgbio`, `CODEC`, `ppmSeq`) panels, sWGS copy-number (`ichorCNA`), fragmentomics (`DELFI`, `Griffin`), or promoter expression inference (`EPIC-Seq`) on banked plasma/CSF cohorts. | **Do NOT** pool plasma across mismatched tubes (K2-EDTA vs. Streck BCT), delayed EDTA spins (`> 4–6 h`), or disparate kits into fragmentomics/EPIC-Seq classifiers without control-only reference-batch normalization and age/comorbidity-matched benign-disease specificity controls. |
| **Pre-Clinical / Mouse (Syngeneic, GEMM, PDX)** | Profiling low-volume (`100–500 uL`) murine or PDX plasma for treatment-response ctDNA kinetics, FASTQ-level species-disambiguated PDX human-vs-mouse tumor fraction (`xengsort`/`BBSplit`), or murine radiation-response cfDNA dynamics. | **Do NOT** assume human `10^-4` `LoD95` or `303 hGE/ng` (`GRCm39` is `~350 hGE/ng`) from `< 5 ng` mouse cfDNA, apply human `gnomAD` to inbred mice, or score PDX plasma directly against human healthy-donor `DELFI`/`EPIC-Seq` baselines without cross-species nuclease calibration. |
| **Basic Science / Cell-Line Models** | Designing analytical spike-in titration series (MNase-digested or sheared cell-line reference DNA spiked into healthy donor plasma) for probit `LoD95`, linearity, and duplex error-rate benchmarking, OR quantifying mechanistic radiation-induced DNA release in conditioned media. | **Do NOT** train clinical `DELFI`/`EPIC-Seq`/`Griffin` fragmentomics classifiers on cell-line supernatant DNA (which lacks in vivo `DNASE1L3` cleavage and hepatic clearance) or claim clinical MRD sensitivity from buffer-only dilutions. |

### Do NOT Use This Skill When
- **Bulk solid-tumor somatic calling (`VAF >= 5%`), ASCN, purity/ploidy, or tissue phylogenetics:** Route to `somatic-cnv-clonal-evolution`.
- **Standalone clinical survival, competing-risks, or propensity-score modeling without liquid biopsy inputs:** Route to `survival-competing-risks-radonc`.
- **Bulk tumor RNA-seq differential expression or pathway analysis:** Route to `bulk-rnaseq-deg-batch-rigor`.
- **High-dimensional ML/AutoML biomarker selection without cfDNA-specific preprocessing:** Route to `small-n-biomarker-automl-validation` (use this skill first to generate leak-free, GC/batch-calibrated cfDNA features).
- **Constitutional germline predisposition testing (`BRCA1/2`, `ATM`, `TP53` Li-Fraumeni):** Use germline haplotype calling (`GATK HaplotypeCaller` / `DeepVariant`) with ACMG/AMP curation.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Analysis Immediately)
1. **Pre-analytical gDNA contamination, hemolysis, or identity failure:** Plasma–WBC–tumor `Somalier` `IBS < 0.85`, cross-patient `IBS >= 0.30`, genetic-vs-clinical sex discordance, cross-sample contamination **`> 0.5%`**, HMW (`> 700–1,000 bp`) leukocyte gDNA fraction **`> 20%`** (never penalize physiological `~320–360 bp` dinucleosomes!), bilirubin/lipemia-corrected oxyhemoglobin **`OD > 0.30`** (`> 500 mg/L` free Hb), K2-EDTA spin delay **`> 6 h`**, OR using SPRI `0.6x/1.8x` HMW rescue on delayed-spin EDTA samples for fragmentomics.
2. **Ultra-low-VAF calling (`< 1%`) without UMI/duplex consensus and background polishing — or clipping before fragmentomics:** Calling `< 1%` VAF without `fgbio` UMI duplex / `CODEC` / `ppmSeq` consensus and matched healthy PoN polishing (`n >= 24`), OR running `DELFI`/`EPIC-Seq`/`Griffin`/`4-mer` end-motifs on `fgbio ClipBam`-trimmed BAMs (destroying native 5' `4-mer` motifs and truncating fragments by `6–10 bp`).
3. **Absent/underpowered matched-WBC CHIP filtering or unmodeled TiN buffy-coat carryover:** Calling plasma ctDNA/MRD without matched-depth WBC sequencing (`>= min(1,000x, 0.5x plasma)` and `>= 80%` binomial CHIP detection power), leaking `WBC_alt >= 2` or `WBC_alt == 1 & WBC_VAF >= 0.0005` calls without plasma enrichment (`>= 3x`, `p < 0.001`), OR ignoring global TiN plasma carryover in high-burden (`ctDNA > 5–10%`) poorly washed buffy coats.
4. **Non-linear GC artifacts, label-leaking `ComBat`, depth-biased `EPIC-Seq` entropy, or confounded batches:** Proceeding when post-LOESS GC fails **non-linear gates** (GAM/LOESS residual `R^2 >= 0.01`, max GC-decile deviation `>= 2%`, or `|Spearman rho| >= 0.05`), running `ComBat(mod = ~outcome)` or pooled train+test normalization instead of **control-only reference-batch normalization**, omitting `EPIC-Seq` per-TSS depth downsampling/Miller-Madow correction, or ignoring batch/tube-vs-outcome confounding (`Chi-squared/Fisher p < 0.05`).
5. **Unpowered "MRD-negative" claims or broken independence power math:** Reporting negative MRD on `< 1,500` human `hGE` (`< 5 ng`) or exact Poisson-Binomial / Monte Carlo sample-level detection power **`P_det < 0.80`** (must be `"MRD_uninformative_low_input"`), treating `ichorCNA TFx = 0` (`~3%` floor) as MRD-negative, OR inflating `P_det` by treating phased `< 150 bp` SNVs as independent or using `P(>= 1 locus)` for a `>= 2`-locus assay.
6. **Immortal-time bias, lookahead exposure leakage, or ignored competing risks:** Stratifying baseline `t = 0` KM/Cox by post-baseline EMR/MRD, retaining `event_time <= landmark_time` or `draw_time > landmark_time`, allowing overlapping or `draw_time > t_start` counting-process intervals, or omitting Fine-Gray/Aalen-Johansen when competing-event CIF `>= 5%` (`>= 10%` of events).
7. **Patient-level CV leakage or pre-filtered BH-FDR p-hacking:** Splitting repeated draws from one patient across CV folds, omitting `cv_fold` during dynamic-model validation, or computing BH-FDR on pre-filtered (`p < 0.05`) subsets instead of all `n_total_hypotheses_tested`.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that **Liquid Biopsy / ctDNA / Fragmentomics** comprises just **1/56 papers (1.8%)** with **0 standardized open-source tools** reported (`top_tools: []`), while the coupled **Survival & Competing-Risks Modeling** archetype comprises **6/56 papers (10.7%)** (`top_tools`: `SAS`, `SPADE`, `Sunburst`, `STAR`, `clusterProfiler`, `DESeq2`, `Cytobank`, `viSNE`). Across all `N = 56` papers, core quantitative guardrails remain severely under-reported:

| Rigor Indicator | All Corpus (`N = 56`) | Specific Failure Risk in Liquid Biopsy, ctDNA MRD & Dynamic Risk |
|---|---:|---|
| Multiple-testing correction | **21.4%** (12/56) | Uncorrected scanning across `~504` DELFI bins, TSS promoters, or serial MRD timepoints inflates false discoveries |
| Code or data availability | **16.1%** (9/56) | Bespoke/commercial ctDNA pipelines and multiomic MRD parameters omitted or deferred to Supplementary text |
| External validation cohort | **8.9%** (5/56) | Tube-, chemistry-, or center-specific fragmentomic/MRD cutoffs fail upon external deployment |
| Batch correction addressed | **5.4%** (3/56) | Pre-analytical tube/spin/sequencer shifts masquerade as cancer fragmentomics or EPIC-Seq signals |
| PH check or competing risks | **5.4%** (3/56) | Immortal-time bias, violated PH hazards, and unmodeled non-cancer mortality corrupt MRD hazard ratios |
| Cross-validation used | **0.0%** (0/56) | Severe optimism bias in fragmentomics (`DELFI`/`EPIC-Seq`) and dynamic `CIRI` risk classifiers |

### Corpus Exemplars & Documented Methodological Lessons
- **Longitudinal ctDNA-VAF Tracking in Early-Phase Trials — `PMC10401070` (`PMID: 37269291`, *Cancer Discovery*, 2023, *"Patient-Centric Approaches for Phase I Combination Trials Come on Stage"*):** Highlights sequential monotherapy-to-combination Bayesian dose-escalation paired with longitudinal Guardant360 ctDNA-VAF tracking, but as a commentary on a small (`n = 8`) cohort it lacks formal error models, probit `LoD95`, CN-adjusted `MM/mL`/`hGE/mL` kinetics, and code/data availability.
- **Longitudinal MRD Trajectory Clustering & Landmark Validation (Domain-Transfer Caveat) — `PMC13793582` (`PMID: 42498680`, DOI `10.1182/blood.2026033878`, *Blood*, 2026, *"MRD dynamics predicts progression and reveals a vulnerable state for immunotherapy interception in multiple myeloma"*):** Clusters longitudinal MRD via base-spline functional clustering (`CONNECTOR`), eliminates immortal-time bias by **landmarking PFS and OS at the 3rd MRD assessment**, and validates subgroups in an **independent real-world cohort** (deferring multiomic details to supplemental methods). **Critical plasma transfer caveat:** `PMC13793582` measures **bone-marrow next-generation flow (NGF) MRD in multiple myeloma**, not plasma cfDNA; adapting `CONNECTOR` to solid-tumor plasma ctDNA requires explicit **left-censoring at per-sample `LoD95`** and quarantine of `"MRD_uninformative_low_input"` draws rather than imputing `0`.
- **Landmark Cox, Competing Risks & RMST Sensitivity — `PMC13374710` (`PMID: 42456135`, DOI `10.1056/NEJMoa2600157`, *NEJM*, 2026, *"Continuous or Fixed-Duration Maintenance Therapy in Multiple Myeloma"*):** Exemplifies phase-3 trial rigor with Lachin-Foulkes non-compliance sample-size inflation, **2-year landmark Cox models**, competing-risks cumulative incidence, **RMST sensitivity analyses**, and explicit flagging of unadjusted secondary CIs, while highlighting persistent omissions in formal PH diagnostics and multiplicity adjustment.
- **Mantel-Byar Time-Dependent Modeling & Competing Risks — Knapper et al. (`PMID: 42345353`, DOI `10.1182/blood.2025032681`, *Blood*, 2026, *"Combining quizartinib with intensive chemotherapy for older patients with newly diagnosed AML: results of the UK NCRI AML18 trial"*):** Combines **Gray's test and Fine-Gray regression** (relapse vs. nonrelapse mortality) with the **time-dependent Mantel-Byar method** to eliminate immortal-time bias for post-remission intervention—directly transferable to MRD-guided post-RT adjuvant therapy—while omitting multiplicity correction across 95-gene correlative screens.
- **Target-Trial Covariate Balance & Negative Outcome Controls — `PMC8693691` (`PMID: 34942066`, *NEJM*, 2021, *"Comparative Effectiveness of BNT162b2 and mRNA-1273 Vaccines in U.S. Veterans"*):** Demonstrates pragmatic observational rigor via 1:1 matching (`SMD <= 0.1`), 500-sample bootstrap CIs, and **negative outcome controls** for residual confounding, while illustrating why censoring non-target deaths in KM ignores competing risks.
- **Proactive Sex/Ig Confounder Filtering & BH-FDR — `PMC7618359` (`PMID: 39747433`, *Nature Immunology*, 2025, *"A stromal inflammasome Ras-safeguard against Myc driven lymphomagenesis"*):** Models preclinical analytical hygiene by proactively excluding **sex-chromosome (`X/Y`) and immunoglobulin genes** prior to differential testing (`DESeq2`), pruning redundant GO terms (`clusterProfiler` `simplify 0.7`), and enforcing BH-FDR control throughout.

### Divergence Between Clinical and Preclinical/Basic-Science Norms
- **Clinical / Translational Standard:** Strict pre-analytical chain-of-custody (Streck/PAXgene vs. K2-EDTA double-spin), bilirubin-corrected hemolysis QC, CLIA-aligned probit `LoD95` (`10^-4` to `10^-7`), `>= 98–99%` healthy/patient-swap `LoB` specificity + `>= 90–95%` benign-disease specificity, matched-WBC CHIP + TiN carryover filtering, landmarked/Mantel-Byar/Fine-Gray/`CIRI` survival, and external validation (`PMC13793582`).
- **Preclinical (Mouse/PDX) & Basic-Science Standard:** Extreme input scarcity (`100–500 uL` plasma, `0.5–10 ng` cfDNA, `~350 hGE/ng` mouse genome), competitive FASTQ-level human-vs-mouse disambiguation (`xengsort`/`BBSplit`) + non-tumor mouse plasma bleed-through controls (`<= 0.1%`) in PDX, strain-specific germline masks in syngeneic mice, `X/Y` + Ig exclusion (`PMC7618359`), and explicit input-adjusted `LoD95`.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Never substitute legacy bulk callers, clipped fragmentomics BAMs, or time-fixed baseline survival models.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard (with Primary Citations) |
|---|---|---|
| Pre-Analytical Collection & QC | Single-spin; K2-EDTA `> 6 h` RT; raw `A414` (excludes icteric patients); `>300 bp` cutoff penalizing dinucleosomes; SPRI rescue for fragmentomics | **Double-spin** (`1,600–2,000 × g` -> `>= 14,000–16,000 × g`); K2-EDTA `<= 4 h` or Streck/PAXgene `<= 96 h` ambient; **bilirubin/lipemia-corrected oxy-Hb** (`A414 - A385` / Harboe `<= 0.25` OD); TapeStation **HMW (`> 700–1,000 bp`) `<= 15%`** (`HARD STOP > 20%`); **forbid SPRI `0.6x/1.8x` rescue for fragmentomics** |
| Alignment, UMI/Duplex & BAM Forking | Non-UMI dedup; `fgbio` `--min-reads 1 1` (redundant with `2 1`); running fragmentomics *after* `ClipBam`; `2%` bulk contam cutoff | `bwa-mem2` (`GRCh38`) -> **FORK unclipped BAM to fragmentomics/end-motifs BEFORE `ClipBam`**; SNV branch: **`fgbio CallDuplexConsensusReads --min-reads 2 1 1`** (standard) or **`3 2 1` / `4 2 2`** (high-spec) -> **`FilterConsensusReads --min-reads ... --min-base-quality 30`** -> `ClipBam` (`3–5 bp`); next-gen single-molecule duplex **`CODEC`** (`PMID: 37106072`) / **`ppmSeq`** (`PMID: 40832334`); `Somalier` `IBS >= 0.85` + sex; contam **`<= 0.5%`** (on `>= 50–100` backbone SNPs) |
| Error Polishing & Ultra-Low-VAF MRD | Bulk `Mutect2`/`VarScan2` `< 1%` VAF; raw VAF `%` only; focal-CN-biased `VAF_mean` | **`iDES`** (`PMID: 27018799`, `n >= 24–40` matched PoN); targeted **`CAPP-Seq`** (`PMID: 24705333`), **`PhasED-Seq`** (`PMID: 34295015`, `<= 10^-7` error), **`MAESTRO`** (`PMID: 35296839`, 10,000-locus enrichment duplex), or WGS ML-denoised **`MRD-EDGE`** (`PMID: 38877116`); report **VAF (%) + `MM/mL` + CN-adjusted tumor `hGE/mL`** |
| Matched-WBC CHIP & TiN Carryover | Plasma-only calling; `30x` germline WGS; `< 500x` WBC warning only; ignoring buffy-coat TiN in high-burden patients | Matched WBC at **`>= min(1,000x, 0.5x plasma)`** + **`>= 80%` binomial CHIP power**; exclude `WBC_alt >= 2` OR (`WBC_alt == 1 & WBC_VAF >= 0.0005`) unless plasma enriched (`>= 3x`, `p < 0.001`) or tumor clonal (`CCF >= 0.50`); **global TiN regression (`WBC_VAF ~ plasma_VAF`)** to rescue high-burden buffy-coat carryover |
| Fragmentomics, sWGS CN & Promoter Expression | Linear `\|Spearman rho\|` alone; pooled `ComBat(mod=~outcome)`; raw Shannon PFE (depth-biased); unadjusted `ichorCNA TFx=0` | **Non-linear GC gates** (GAM `R^2 < 0.01`, max GC-decile dev `< 2%`, `\|rho\| < 0.05`); **control-only reference-batch normalization**; **`DELFI`** (`PMID: 31189957`, LRT `p < 0.05` & DeLong CI `> 0` over **`ichorCNA`**, `PMID: 29109393`, `3%` TFx floor); **`EPIC-Seq`** (`PMID: 35361996`, **per-TSS downsampling `200` frags or Miller-Madow + local CN normalization**); **`Griffin`** (`PMID: 36460677`, `>= 100` frags/site, `~190 bp` FFT) |
| Analytical `LoD95`, `LoB` & Exact Power | `1 - prod(q_i)` single-locus power bug; calling `< 5 ng` MRD-negative; healthy young donors only | **Probit `LoD95`** (`>= 5` levels, `R^2 >= 0.95`); healthy & patient-swap **`LoB` specificity `>= 98–99%`** + **age/comorbidity-matched benign-disease specificity `>= 90–95%`**; **exact Poisson-Binomial `P(>= 2 independent regions)` or Monte Carlo LLR power** (`>= 80%`, capping `D_eff` by `hGE_in * eta`) |
| Longitudinal MRD & Dynamic Risk | Time-fixed `t=0` Cox by EMR/MRD; post-hoc RMST `tau`; KM censoring non-cancer death; resubstitution AUC | **Landmark Cox** (`draw_time <= t_L < event_time`, `PMC13374710`, `PMC13793582`), **Mantel-Byar / time-dependent Cox** (`PMID: 42345353`), **`CIRI`** Bayesian dynamic updating (`PMID: 31348889`, `EPV >= 10`, `\|CITL\| <= 0.15`, slope `[0.8, 1.2]`, paired bootstrap `delta-C`/`delta-IBS` + DCA net benefit), **`CONNECTOR`** (left-censored for plasma); **Fine-Gray/CIF** when competing CIF `>= 5%` (`>= 10%` events); pre-specified RMST `tau` |

### Step-by-Step Execution Order

1. **Pre-Analytical Plasma Isolation, Bilirubin-Corrected Hemolysis & HMW-gDNA QC:**
   - **Tubes & timing:** Collect `>= 10–20 mL` whole blood (`>= 4–8 mL` plasma for clinical MRD). Process **K2-EDTA** within `<= 4 h` (hard stop `> 6 h`) or **Streck Cell-Free DNA BCT / PAXgene ccfDNA** within `<= 96 h` (hard stop `> 120 h`) at ambient `18–25°C` (never refrigerate/freeze whole blood). Never confound tube type with outcome (`Chi-squared/Fisher p >= 0.05` or mandatory batch-stratified modeling).
   - **Double-spin protocol:** Spin 1 (`1,600–2,000 × g`, `10 min`, brake off; archive buffy coat at `-80°C` for matched WBC CHIP sequencing) -> Spin 2 (`>= 14,000–16,000 × g`, `10 min`) to deplete residual leukocytes/platelets. Limit `-80°C` plasma to `<= 2` freeze-thaw cycles.
   - **Bilirubin/lipemia-corrected hemolysis gate:** Quantify free oxyhemoglobin using multi-wavelength correction (**`A414 - A385`** or Harboe formula `Hb_mg_L = 167.2*A415 - 83.6*A380 - 83.6*A450`; PASS `<= 0.25` corrected OD / `<= 300 mg/L`, WARN `0.25–0.30`, **HARD STOP `> 0.30` / `> 500 mg/L`**). Never use raw `A414`, which falsely rejects icteric hepatobiliary/liver-metastasis patients (creating informative missingness).
   - **HMW gDNA (`> 700–1,000 bp`) QC & SPRI fragmentomics ban:** On TapeStation cfDNA ScreenTape/Bioanalyzer, confirm mononucleosomal modal peak (`160–170 bp` human) and **HMW gDNA (`> 700–1,000 bp`) `<= 15%`** (WARN `15–20%`, **HARD STOP `> 20%`**; never threshold at `> 300 bp`, which falsely penalizes physiological `~320–360 bp` dinucleosomal cfDNA!). **Prohibit SPRI `0.6x/1.8x` HMW rescue for any fragmentomics (`DELFI`/`EPIC-Seq`/`Griffin`) workflow**, because delayed-spin leukocyte lysis also releases `200–600 bp` gDNA fragments that pass `0.6x` SPRI (permit SPRI rescue *only* for targeted SNV genotyping with explicit QC flag).
   - **Species- & PDX-aware input `hGE` accounting:**
     $$\text{hGE}_{\text{in}} = \text{cfDNA\_input\_ng} \times f_{\text{species}} \times c_{\text{species}}$$
     where $c_{\text{human}} = 303\text{ hGE/ng}$ (`0.0033 ng/hGE`, `~3.05 Gb`), $c_{\text{mouse}} = 350.9\text{ hGE/ng}$ (`0.00285 ng/hGE`, `GRCm39 ~2.73 Gb`), and for chimeric PDX plasma $f_{\text{human}}$ is the disambiguated human read fraction (`f = 1.0` for pure human/mouse). Require `>= 3,000` human `hGE` (`>= 10 ng`, hard floor `>= 1,500 hGE` / `5 ng`) for `10^-4` clinical MRD.

2. **Alignment, BAM Forking (Pre-`ClipBam`), UMI/Duplex Consensus & Identity Verification:**
   - Align paired-end reads (`2x100` or `2x150 bp`) via `bwa-mem2` to `GRCh38` (alt-aware decoy; `GRCm39` for mouse; FASTQ-level `xengsort`/`BBSplit` prior to alignment for PDX).
   - **CRITICAL PIPELINE FORK — Unclipped BAM for Fragmentomics vs. Clipped Duplex BAM for SNV/MRD:**
     - **Branch A (Fragmentomics / `DELFI` / `EPIC-Seq` / `Griffin` / `4-mer` End-Motifs):** Extract deduplicated proper pairs (`0x2`, `MAPQ >= 30`) directly from the **unclipped** BAM (`GroupReadsByUmi` / `MarkDuplicates` without `ClipBam`) so native 5' `4-mer` end-motifs and true fragment lengths are preserved intact.
     - **Branch B (Ultra-Low-VAF SNV / MRD):** Run **`fgbio`** duplex consensus: `ExtractUmisFromBam` -> `GroupReadsByUmi --strategy=Paired --edits=1` -> **`fgbio CallDuplexConsensusReads`** with exact 3-tuple `--min-reads`: use **`--min-reads 2 1 1`** (standard balanced duplex: `>=1` AB, `>=1` BA, `>=2` total; note 2-arg `--min-reads 1 1` and `2 1` are mathematically identical in `fgbio`!) OR **`--min-reads 3 2 1`** / **`4 2 2`** (high-specificity duplex, `--min-input-base-quality=20`) -> **`fgbio FilterConsensusReads --min-reads 2 1 1`** (or `3 2 1`/`4 2 2`, `--min-base-quality=30 --max-read-error-rate=0.025 --max-base-error-rate=0.1`) -> **`fgbio ClipBam`** clipping `3–5 bp` from 5'/3' ends to suppress end-repair `C>T`/`G>T` artifacts. For next-gen single-molecule WGS/panel duplex, adopt **`CODEC`** (`PMID: 37106072`) or **`ppmSeq`** (`PMID: 40832334`, flow-based single-read duplex achieving `>= 40%` duplex recovery).
   - **Conversion & family-size gates:** Track duplex molecular conversion efficiency (`unique duplex molecules / hGE_in`: **`>= 20%` PASS**, `10–20%` WARN, **`< 10%` FAIL**; SSCS `>= 40%`) and median SSCS family size (`>= 3` PASS, `2` WARN, `< 2` FAIL).
   - **Identity & contamination (`<= 0.5%`):** Run `Somalier` across plasma, matched WBC, and tumor (`IBS >= 0.85` same patient; cross-patient `IBS < 0.30`; `sex_concordant == True`). Run `VerifyBamID2` / `CalculateContamination` (**`<= 0.25%` PASS**, `0.25–0.50%` WARN, **HARD STOP `> 0.50%`**). *Small-panel & mouse/PDX caveat:* Default 1000G `VerifyBamID2` SVD panels fail on mouse/PDX and targeted panels `< 100–300 kb` unless **`>= 50–100` polymorphic human backbone SNPs (`MAF > 0.10`)** are captured; otherwise estimate contamination from alternate-allele pileups across panel homozygous SNPs.

3. **Background Error Polishing, Ultra-Low-VAF MRD Calling & CN-Adjusted Dual Quantification:**
   - **Matched Healthy-Donor Background Polishing (`iDES`, `PMID: 27018799`):** Build a tube-, kit-, and sequencer-matched healthy plasma PoN (`n >= 24–40`). Fit locus- and substitution-specific Weibull/Beta-Binomial error distributions (separating `G>T`/`C>A` oxidative stereo-bias and `C>T` deamination), masking sites with `e_site > 1e-3` (SSCS) or `> 1e-4` (duplex), ENCODE blacklists, homopolymers (`>= 7 bp`), and `Umap k50 < 0.80`.
   - **Target Polished Error Floors & 2026 Assay Selection:**
     - `iDES` / SSCS (`CAPP-Seq`, `PMID: 24705333`): `<= 5 × 10^-5` per base
     - Duplex consensus (`fgbio` / `MAESTRO`, `PMID: 35296839` / `CODEC`, `PMID: 37106072` / `ppmSeq`, `PMID: 40832334`): `<= 1 × 10^-6` per base
     - **Phased variants (`PhasED-Seq`, `PMID: 34295015` — `>= 2` SNVs within `< 150 bp` on one molecule):** `<= 1 × 10^-7` per phased locus
     - **WGS tumor-informed ML-denoised MRD (`MRD-EDGE`, `PMID: 38877116`):** Tracks `1,000–10,000+` tumor SNVs + SCNAs at `15–30x` WGS via deep-learning read-level artifact suppression + fragment-length weighting
   - **Tumor-Informed & Tumor-Agnostic Calling:**
     - *Tumor-informed:* Track `>= 16` (recommended `32–50+` clonal trunk SNVs `CCF >= 0.80`, `>= 50–100` phased regions for `PhasED-Seq`, or `>= 1,000` loci for `MAESTRO`/`MRD-EDGE`), excluding sex chromosomes, germline SNPs (`gnomAD v4 AF_popmax >= 0.001`), and WBC-detected CHIP. Require joint sample-level LLR/Monte Carlo `p < 0.005–0.01` calibrated on held-out **in-silico patient-swap controls** for **`>= 98–99%` specificity** AND `>= 2` independent supporting duplex molecules across `>= 2` distinct non-overlapping regions (or validated `PhasED-Seq` phased-read criteria).
     - *Tumor-agnostic:* Require `>= 2` duplex molecules (or `>= 3` SSCS molecules with strand balance `0.20–0.80`), PoN Beta-Binomial `BH-FDR < 0.01`, variant positioned **`>= 8 bp` from native unclipped fragment ends** (`>= 3–5 bp` interior to `ClipBam` ends), and mandatory Step 4 WBC CHIP subtraction.
   - **Biophysically Exact Dual Quantification (`VAF`, `MM/mL`, and CN-Adjusted Tumor `hGE/mL`):**
     - Define **Mutant Molecules per mL (`MM/mL`)** explicitly (distinct from tumor `hGE/mL`, which differs by a factor of `2` for diploid heterozygous SNVs!):
       $$\text{MM/mL} = \text{VAF}_{\text{neutral}} \times \frac{\text{total cfDNA (ng/mL)}}{g_{\text{species}}}$$
       where $g_{\text{human}} = 0.0033\text{ ng/hGE}$ and $g_{\text{mouse}} = 0.00285\text{ ng/hGE}$.
     - Restrict $\text{VAF}_{\text{neutral}}$ strictly to **copy-neutral clonal trunk SNVs (`CN_tot = 2, multiplicity m = 1`)** (excluding focal amplifications such as `EGFR`, `MYC`, `ERBB2` that distort longitudinal kinetics!), OR compute copy-number/multiplicity-adjusted tumor fraction $\widehat{\text{TFx}}$ across clonal loci (`VAF_i = TFx * m_i / (TFx * CN_i + (1 - TFx) * 2)`) and report **Tumor Haploid Genome Equivalents per mL**:
       $$\text{ctDNA (tumor hGE/mL)} = \widehat{\text{TFx}} \times \frac{\text{total cfDNA (ng/mL)}}{g_{\text{species}}} \quad (\approx 2 \times \text{MM/mL for diploid } m=1)$$

4. **Matched-WBC CHIP Filtering & Global Tumor-in-Normal (TiN) Carryover Control:**
   - Sequence matched buffy-coat/PBMC DNA with identical capture/UMI chemistry to a **hard depth floor of `>= min(1,000x, 0.5x plasma unique depth)`** AND verify **`>= 80%` binomial detection power in WBC to observe `>= 1` alt read at `WBC_VAF = 0.5 * plasma_VAF`** for any plasma call `>= 0.2%` VAF (never rely on `30x` germline WGS!).
   - **Global TiN Buffy-Coat Carryover Regression (High-Burden Guardrail):** In patients with high ctDNA (`> 5–10%`), residual plasma in poorly washed buffy coats introduces Tumor-in-Normal (TiN) carryover that would otherwise falsely discard true tumor drivers as CHIP. Regress `WBC_VAF` on `plasma_VAF` through the origin across confirmed clonal tumor SNVs to estimate carryover slope $\hat{\beta}_{\text{TiN}} = \sum (p_i w_i) / \sum p_i^2$. When $\hat{\beta}_{\text{TiN}} > 0.005$ (`> 0.5%` carryover), treat WBC support with `WBC_VAF <= 2 * beta_TiN * plasma_VAF` as TiN carryover rather than CHIP.
   - **Quantitative Plasma-vs-WBC Triage:** Screen *all* plasma candidates (prioritizing `DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `CHEK2`, `ATM`, `JAK2`, `SF3B1`, `SRSF2`, `U2AF1`, `GNAS`, `CBL`, `BCOR`, `IDH1/2`). **Exclude as WBC-matched CHIP** any non-TiN-explained variant with **`WBC_alt >= 2` OR (`WBC_alt == 1` AND `WBC_VAF >= 0.0005`)** UNLESS either: (1) one-sided Fisher's exact `p < 0.001` **AND** `plasma_VAF / WBC_VAF >= 3.0`, OR (2) solid-tumor clonal confirmation (`CCF >= 0.50`).
   - **Orthogonal Fragment-Length Confirmation:** Mutant ctDNA fragments are shorter (`~135–150 bp`) than hematopoietic/CHIP cfDNA (`~167 bp`; one-sided Mann-Whitney `p < 0.05` and `median_mut - median_wt <= -10 bp`) — use strictly as supporting evidence, never replacing matched WBC sequencing. In archival plasma-only cohorts without WBCs, quarantine all canonical CHIP genes unless tissue-confirmed.

5. **Non-Linear GC- & Control-Only Batch-Calibrated Fragmentomics (`DELFI`, `EPIC-Seq`, `Griffin`, `ichorCNA`):**
   - **Unclipped BAM & Hygiene:** Start strictly from the **unclipped** BAM (Branch A, pre-`ClipBam`), proper pairs `0x2`, `MAPQ >= 30`, masking ENCODE blacklists, centromeres, `Umap k50 < 0.80`, and **sex chromosomes (`X/Y`) + Ig loci** (`PMC7618359`) unless sex-stratified. Process **`>= 20–30` batch/tube-matched healthy controls per batch** (hard floor `>= 12`) AND **age/comorbidity-matched non-malignant inflammatory/post-RT benign disease controls** (radiation pneumonitis, COPD, cirrhosis, benign nodules).
   - **Mandatory Linear + Non-Linear GC-Bias Gates:** Fit per-sample LOESS (`span = 0.75`) GC correction against healthy controls. Because monotonic `|Spearman rho| < 0.05` is mathematically blind to symmetric concave/inverted-U PCR GC dropout (`rho = 0`!), enforce ALL three gates on every sample:
     1. **`|Spearman rho| < 0.05`**
     2. **GAM / LOESS non-linear residual `R^2 < 0.01`**
     3. **Max GC-decile median deviation `< 2.0%` (`0.02`)**
   - **Leak-Free Batch Normalization (Prohibit Pooled `ComBat` with Outcome):** **Never** run `ComBat(mod = ~outcome)` or fit scaling/PCA across train + test splits. Use **control-only reference-batch normalization (`ref.batch` or per-batch Z-scoring fit strictly on training-fold healthy controls)**, freezing parameters for out-of-fold test samples. Verify post-correction healthy-control median Z-score `in [-0.3, 0.3]` and **`PERMANOVA batch p > 0.05`**.
   - **Modality-Specific Quantitative Rules:**
     - **`ichorCNA` (`PMID: 29109393`):** `1 Mb` bins (`0.1–1x` sWGS), healthy PoN; enforce **`TFx >= 0.03` (`3%`)** analytical floor — never call `TFx < 0.03` MRD-negative.
     - **`DELFI` (`PMID: 31189957`):** `>= 1–2x` sWGS (`>= 20–30M` paired reads), GC-corrected short (`100–150 bp`) / long (`151–220 bp`) ratios across `~473–504` autosomal `5 Mb` bins. Prove **SCNA independence over `ichorCNA`** via: (i) nested logistic/Cox **LRT `p < 0.05`**, (ii) **paired DeLong `delta-AUC` 95% CI `> 0`**, AND (iii) standalone subgroup **`AUC` reported strictly within `ichorCNA TFx < 0.03`** samples.
     - **`EPIC-Seq` (`PMID: 35361996`):** Deep targeted promoter capture (`>= 500–2,000x`) across TSS `[-1,000, +1,000 bp]` computing PFE and NDR (`[-150, +50]` vs. flanking `[-1000, -500]`/`[+500, +1000]`). **Eliminate Miller-Madow finite-sample entropy depth bias** by **downsampling every TSS to a uniform unique-fragment floor (e.g., `200` fragments/promoter; drop TSS below floor)** OR applying **Miller-Madow / Chao-Shen bias correction** validated via in-silico depth-downsampling (`r >= 0.95`). **Eliminate focal-CN confounding** (`EGFR`/`MYC`/`ERBB2` amplifications mimicking open chromatin) by normalizing TSS coverage/PFE against local flanking `[-5, -1 kb]` / `[+1, +5 kb]` CN segments.
     - **`Griffin` (`PMID: 36460677`):** `>= 1–5x` WGS composite TFBS coverage (`+/- 1,000 bp`, `15 bp` smoothing, `>= 1,000–10,000` sites/TF) adjusted for local SCNA; enforce **`>= 100` unique aggregate fragments/site** AND confirmed **FFT `~190 bp` (`180–200 bp`) nucleosome periodicity power ratio `>= 2.0`** over background.
     - **`4-mer` End-Motifs (`CCCA`/MDS):** Compute strictly on Branch A unclipped native ends within single-chemistry batches; require inter-batch healthy-control **`PERMANOVA p > 0.05`** AND **Jensen-Shannon divergence `JSD < 0.005`**.

6. **Analytical Validation: Probit `LoD95`, Benign/Swap Specificity & Exact Sample-Level Power:**
   - **Probit `LoD95` & Linearity:** Spike sheared/MNase-digested reference cfDNA into healthy donor plasma across `>= 5` dilution tiers (`>= 10–20` replicates near LoD); report **probit `LoD95` with 95% CI** and log-log quantitative linearity **`R^2 >= 0.95`** above `LoD95`.
   - **Three-Tier Specificity & Replicate Stability Controls:**
     1. Healthy-donor & non-matched **in-silico patient-swap `LoB`**: sample-level FP **`<= 2.0%`** (target `<= 1.0%`, specificity **`>= 98–99%`**).
     2. **Age- and comorbidity-matched non-malignant benign disease specificity** (pneumonitis, COPD, cirrhosis, benign nodules): **`>= 90–95%`** (reported separately from healthy donors!).
     3. **In-silico depth-downsampling (`r >= 0.95`)** AND **intra-individual technical replicate `CV <= 15%`** above `3 × LoD95` (biological stable-disease CV documented so clinical progression/EMR thresholds exceed `>= 3x` assay CV).
   - **Exact Sample-Level Detection Power (`P_det`) & Uninformative-Draw Quarantine:** Group tracked loci into $R$ **non-overlapping independent genomic regions** (each `< 150 bp` phased cluster counts as **1** region, never multiple independent SNVs!). Propagate library conversion efficiency $\eta$ into effective unique duplex depth $D_{\text{eff},r} = \min(D_r,\, \lfloor \text{hGE}_{\text{in}} \cdot \eta \rfloor)$ and CN/multiplicity-adjusted expected VAF $v_{\text{eff},r}$. Let $q_r = \text{BinomCDF}(k_{\min,r} - 1;\, D_{\text{eff},r},\, v_{\text{eff},r})$ be the region miss probability. For a `>= 2` independent regions calling rule, compute the **exact Poisson-Binomial probability**:
     $$P_{\text{det}}(\ge 2\text{ independent regions}) = 1 - \prod_{r=1}^{R} q_r - \sum_{j=1}^{R} (1 - q_j)\prod_{r \neq j} q_r$$
     (or exact Monte Carlo `>= 1,000` simulations against the calibrated joint LLR threshold for `PhasED-Seq`/`MRD-EDGE`, capping $D_{\text{eff},r}$ by $\text{hGE}_{\text{in}} \cdot \eta$). Quarantine any MRD-negative draw with `hGE_in < 1,500` (human) or **`P_det < 0.80`** as **`"MRD_uninformative_low_input"`**.

7. **Longitudinal MRD Kinetics & Dynamic Risk Survival Modeling (Zero Immortal-Time Bias):**
   - **Immortal-Time-Free Architectures (Choose & Audit Explicitly):**
     1. **Landmark Survival (`PMC13374710`, `PMC13793582`):** Pre-specify landmark $t_L$ (mid-RT week 3–4 EMR; post-RT week 4–12 MRD). Enforce **`draw_time <= t_L < event_time`** for every row (blocking both immortal-time bias and post-landmark exposure leakage), report exact excluded early-event counts, and model `t_landmark = event_time - t_L`.
     2. **Mantel-Byar / Time-Dependent Cox (`PMID: 42345353`):** Encode serial ctDNA (`MRD+/-`, `log10(tumor_hGE_per_mL + eps)`, `>= 2.0–2.5 log10` EMR drop) in counting-process `(patient_id, t_start, t_stop, draw_time, event)` format enforcing `t_start < t_stop`, **zero overlapping intervals per patient**, and **`draw_time <= t_start`**.
     3. **Bayesian Dynamic Risk Updating (`CIRI`, `PMID: 31348889`):** Combine baseline prior (stage, volume, subtype, baseline `tumor hGE/mL`) with sequential conditional updates from mid-RT EMR, post-RT MRD, and interim imaging. Enforce **`EPV >= 10`** (or explicit ridge/LASSO shrinkage when `EPV < 10`), fit strictly inside **patient-blocked nested/repeated CV (`>= 5` folds × `10` repeats; 0% corpus CV gap)** + **external validation** (`PMC13793582`, 8.9% gap), and prove clinical value via: **calibration-in-the-large `|CITL| <= 0.15`**, **calibration slope `in [0.80, 1.20]`**, **paired bootstrap `delta-C` and `delta-IBS` (95% CI excluding `0`)**, AND **Decision Curve Analysis (DCA) positive net benefit** over clinical-only baseline.
     4. **Trajectory Clustering (`CONNECTOR`, `PMC13793582` / `JMbayes2`):** Fit inside training folds only, explicitly handling **left-censoring below per-sample `LoD95`** and `"MRD_uninformative_low_input"` plasma draws, landmarking strictly after the clustering window.
   - **Competing Risks, PH/RMST & Complete-Universe BH-FDR:** Mandate **Aalen-Johansen CIF + Gray's test + Fine-Gray regression** alongside cause-specific Cox whenever **competing-event CIF `>= 5%` OR competing events comprise `>= 10%` of total events** (`PMC13374710`, `PMID: 42345353`). Run Schoenfeld PH tests; if violated (`p < 0.05`), report **RMST at an a priori pre-specified truncation horizon `tau`** (preventing post-hoc `tau`-shopping) or time-varying effects. Enforce exact **BH-FDR across ALL `n_total_hypotheses_tested`** (`PMC7618359`, prohibiting pre-filtered p-hacking).

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

### Quantitative Gate Matrix

| Gate ID | Metric / Check | PASS | WARN | HARD STOP (FAIL) |
|---|---|---|---|---|
| `pre_analytical_qc` | EDTA / Streck delay; bilirubin-corr oxy-Hb OD; TapeStation **HMW (`>700–1000 bp`)**; SPRI frag ban | EDTA `<= 4 h`; Streck `<= 96 h`; corr-OD `<= 0.25`; HMW `<= 15%`; no SPRI for frag | EDTA `4–6 h`; corr-OD `0.25–0.30`; HMW `15–20%` | EDTA `> 6 h`; Streck `> 120 h`; corr-OD `> 0.30`; HMW `> 20%`; SPRI used for fragmentomics |
| `umi_conversion_depth` | Duplex conversion efficiency; median SSCS family size; unclipped BAM fork; PoN `n` | Conv `>= 20%`; family `>= 3`; unclipped fork; PoN `n >= 24`; err `<= 5e-5` (SSCS) / `1e-6` (dup) | Conv `10–20%`; family `2`; PoN `15–23` | Conv `< 10%`; family `< 2`; clipped BAM used for frag; no UMI `< 1%` VAF; PoN `< 15` |
| `input_hge_power` | Species/PDX-adjusted `hGE_in`; exact Poisson-Binomial/MC `P_det` (`>= 2` regions) | Human `hGE >= 3,000`; `P_det >= 0.80` | Human `hGE 1,500–3,000` | Human `hGE < 1,500` or `P_det < 0.80` called `"negative"` (must be `"MRD_uninformative_low_input"`) |
| `identity_contam` | `Somalier` plasma–WBC–tumor IBS; cross-patient IBS; sex; contamination (`>= 50–100` SNPs) | Matched `>= 0.85`; cross `< 0.30`; sex match; contam `<= 0.25%` | Contam `0.25–0.50%` | Matched `< 0.85`; cross `>= 0.30`; sex mismatch; contam `> 0.50%` |
| `wbc_chip_tin` | WBC depth; `>= 80%` CHIP power; `WBC_alt >= 2` or `alt=1 & VAF >= 0.0005`; TiN regression | `wbc_depth >= min(1000, 0.5*p_dep)`; power `>= 80%`; `0` CHIP leaks; TiN slope estimated | Archival tumor-only CHIP quarantine | Underpowered WBC; `>= 1` non-TiN CHIP call in MRD+ without `>= 3x` plasma enrichment (`p < 0.001`) |
| `frag_gc_batch_cn` | `\|rho\|`, **GAM `R^2`**, **GC-decile dev**; control-only batch norm; `PERMANOVA`; `4-mer` JSD; `EPIC-Seq`/`Griffin` QC | `\|rho\| < 0.05`, **`R^2 < 0.01`**, **dev `< 2%`**; `n >= 20` ctrl/batch; `PERMANOVA p > 0.05`; `JSD < 0.005`; `downsample r >= 0.95`; `Griffin >= 100` frags & FFT `>= 2.0` | `n = 12–19` ctrl/batch; benign spec `90–95%` | Any GC gate failed; pooled `ComBat(mod=~outcome)`; batch/tube confounded `p < 0.05` unadjusted; benign spec `< 90%`; `DELFI` LRT `p >= 0.05` or DeLong CI `<= 0` |
| `analytical_lod_lob` | Probit `LoD95` + `R^2`; healthy & patient-swap `LoB` FP; PDX mouse bleed-through; replicate CV | `LoD95` + 95% CI; `R^2 >= 0.95`; `LoB` FP `<= 1.0%`; PDX bleed `<= 0.1%`; CV `<= 15%` | `LoB` FP `1.0–2.0%`; CV `15–20%` | Missing `LoD95`; `R^2 < 0.95`; `LoB` FP `> 2.0%` (`< 98%` spec); PDX bleed `> 0.1%` |
| `survival_fdr_rigor` | `draw_time <= t_L < event_time`; Mantel-Byar intervals; competing risks; PH/RMST `tau`; CV; full-universe BH-FDR | `0` leaks/overlaps; Fine-Gray when CIF `>= 5%`/`>= 10%` events; pre-specified `tau`; `\|CITL\| <= 0.15`, slope `[0.8, 1.2]`; `len(stats) == n_total` | PH `p < 0.05` mitigated by pre-specified RMST | Any immortal-time/exposure leak; patient CV overlap; missing `cv_fold`; pre-filtered BH-FDR |

### Mandatory Negative & Stability Controls (7 Executable Requirements)
1. **In-Silico Patient-Swap Control (Tumor-Informed MRD):** Query each patient's mutation panel against `>= 20` unrelated patients' plasma BAMs (same batch); require empirical sample-level FP **`<= 2.0%`** (target `<= 1.0%`).
2. **Batch-Matched Healthy-Donor Blank (`LoB`) Control:** `>= 20–40` healthy donor plasmas identically processed; require `LoB` FP `<= 2.0%`, healthy median Z-score `in [-0.3, 0.3]`, `PERMANOVA batch p > 0.05`, and `4-mer` `JSD < 0.005`.
3. **Age- & Comorbidity-Matched Benign-Disease Specificity Control:** Evaluate non-malignant inflammatory/post-RT mimics (radiation pneumonitis, COPD, cirrhosis, benign pulmonary nodules); require specificity **`>= 90–95%`** reported separately from healthy donors.
4. **Matched-WBC CHIP + Global TiN Carryover Control:** Verify `0` un-enriched WBC-matched CHIP variants leak into MRD positivity while confirming global TiN slope (`WBC_VAF ~ plasma_VAF`) protects true clonal drivers in high-burden buffy coats.
5. **Spike-In Probit `LoD95`, In-Silico Depth Downsampling & Technical Replicate CV Controls:** Confirm probit `LoD95` (`>= 5` tiers, `R^2 >= 0.95`), depth-downsampling fragmentomic/`EPIC-Seq` stability (`r >= 0.95`), and intra-individual technical replicate `CV <= 15%` above `3 × LoD95`.
6. **Non-Tumor Mouse Plasma Bleed-Through Control (PDX Only):** Run non-tumor-bearing mouse plasma through `xengsort`/`BBSplit` + human pipeline; require **`<= 0.1%`** mouse-to-human bleed-through and mask conserved cross-mapping driver exons (`KRAS`, `TP53`, `CTNNB1`).
7. **Immortal-Time / Negative-Outcome & Permutation Survival Control (`PMC8693691`):** Verify `0` rows violate `draw_time <= landmark_time < event_time` (or `draw_time <= t_start < t_stop` non-overlapping) and confirm label-permuted MRD classifiers yield null C-index/AUC within `[0.45, 0.55]`.

### Executable `verify.py` Audit Gate Contract (Synchronized with On-Disk `verify.py`)

Every pipeline run under this skill MUST execute the on-disk [`verify.py`](verify.py) entry point (`verify_liquid_biopsy_pipeline` and `compute_exact_mrd_power`) before generating final figures or tables. **All safety flags default strictly to `False` (zero honor-system bypasses):**

```python
from verify import compute_exact_mrd_power, verify_liquid_biopsy_pipeline

# Example exact sample-level MRD power check (>= 2 independent non-overlapping regions,
# capping effective duplex depth by tube-level hGE_in * duplex_conversion_eff):
p_det = compute_exact_mrd_power(
    region_depths=effective_region_depths,   # min(D_r, floor(hGE_in * eta))
    region_kmins=region_kmins,               # site-specific PoN k_min per independent region
    region_vafs=cn_adjusted_region_vafs,     # expected VAF at target LoD
    min_regions_required=2,
)

# Full hardened multi-table audit (all safety booleans default to False; raises AssertionError on any CRITICAL fail):
audit = verify_liquid_biopsy_pipeline(
    sample_qc_df=sample_qc_df,               # requires hemolysis_corr_od, hmw_gdna_frac, duplex_conversion_frac,
                                             # median_sscs_family_size, ctdna_mm_per_ml / ctdna_tumor_hge_per_ml,
                                             # detection_power_at_lod, Somalier IBS, sex_concordant, contamination_frac
    variants_df=variants_df,                 # enforces wbc_depth >= min(1000, 0.5*p_dep), >=80% WBC CHIP power,
                                             # WBC_alt >= 2 or (alt==1 & VAF>=0.0005), + global TiN carryover slope
    fragmentomics_df=fragmentomics_df,       # enforces unclipped_bam_used, spri_rescue_used=False,
                                             # |post_loess_gc_rho| < 0.05, gc_gam_r2 < 0.01, gc_decile_max_dev < 0.02,
                                             # sex_chroms_excluded, healthy_z_score in [-0.3, 0.3], batch Chi2 check
    survival_df=survival_df,                 # enforces draw_time <= landmark_time < event_time OR Mantel-Byar
                                             # non-overlapping draw_time <= t_start < t_stop, patient-blocked cv_fold
    stats_df=stats_df,                       # enforces len(stats_df) == n_total_hypotheses_tested + exact BH-FDR
    benchmark_qc=benchmark_qc,               # pon_healthy_n >= 24, lod95_vaf, spikein_r2 >= 0.95, lob_fp_rate <= 0.02,
                                             # benign_disease_specificity >= 0.90, permanova_batch_p > 0.05,
                                             # end_motif_jsd < 0.005, downsample_corr >= 0.95, delfi_lrt_p < 0.05,
                                             # delfi_delong_ci_lo > 0.0, griffin_min_site_frags >= 100, griffin_fft_190bp_ratio >= 2.0
    assay_mode="tumor_informed_mrd",
    species="human",
    n_total_hypotheses_tested=len(stats_df),
    landmark_time=12.0,
    uses_time_dependent_cox=False,
    competing_risks_modeled=True,
    ph_checked=True,
    rmst_tau_prespecified=True,
    patient_blocked_cv=True,
    cv_evaluated=True,
    has_matched_wbc=True,
    batch_stratified_analysis=True,
    spri_rescue_used=False,
)
assert audit["verdict"] == "PASS"
```

---

## 5. Radiation Oncology & Multi-Species (Human / Mouse / PDX / Cell Line) Edge Cases

### Radiation Oncology Clinical & Translational Edge Cases
1. **Acute RT Normal-Tissue cfDNA Surge (Denominator Dilution) & Early Kinetic Flare (Days 1–14):**
   - Mucosal/marrow/lymphocyte apoptosis during RT inflates total cfDNA `2–10x`, artificially depressing raw ctDNA VAF (`%`), while acute tumor lysis during days `1–7` of SBRT/chemoRT produces transient **kinetic flares** reflecting radiosensitivity rather than progression.
   - **Required rule:** Always track **CN-adjusted `ctDNA (tumor hGE/mL)` and `MM/mL`** alongside VAF (`%`). Do not score days `1–14` flares as progression; assess **mid-RT EMR** at **weeks 3–4 (`>= 2.0–2.5 log10` drop)** and **post-RT MRD** at **`>= 4 weeks` (optimal `4–12 weeks`) post-RT**.
2. **Radiation-Induced Lymphopenia, Expanding Therapy-Related CHIP & High-Burden TiN:**
   - Thoracic/pelvic/craniospinal RT selects for DDR-mutant CHIP (`PPM1D`, `TP53`, `CHEK2`) that can expand from `< 0.05%` pre-RT to `> 1–5%` post-RT.
   - **Required rule:** Re-sequence **timepoint-matched post-RT WBCs** whenever *de novo* DDR variants appear post-RT, and run **global TiN plasma-carryover regression (`WBC_VAF ~ plasma_VAF`)** in high-burden (`> 5–10%` ctDNA) patients so buffy-coat plasma carryover never filters true tumor variants.
3. **CNS Radiation Necrosis vs. Recurrence & BBB Shedding Limits:**
   - Primary brain tumors and isolated brain metastases shed minimal plasma ctDNA (`< 10–30%` sensitivity). Prioritize **CSF ctDNA** (lumbar puncture / Ommaya) with ultra-low-input UMI duplex (`1–5 ng`), or pair targeted plasma `EPIC-Seq`/`PhasED-Seq` while explicitly qualifying low plasma NPV.
4. **Low-Shedding SBRT Tumors & Viral-Driven RadOnc Cancers (HPV / EBV):**
   - Early-stage (`< 2 cm`) lung adenocarcinoma, prostate, and renal tumors routinely shed `< 0.01%` VAF; escalate to **`PhasED-Seq`**, **`MAESTRO`**, **`MRD-EDGE`**, or **`EPIC-Seq`/`DELFI`**.
   - **Viral ctDNA (`HPV16/18`, `EBV BamHI-W`) quantitative gates:** Require **viral breadth-of-coverage `>= 30–50%`** of the targeted viral genome/region to exclude single-amplicon PCR carryover, and quantify **chimeric host–virus integration junction reads** (`>= 2` unique consensus split reads at identical breakpoint) to distinguish episomal (`~135–150 bp`) vs. integrated viral fragmentation kinetics.

### Multi-Species Edge Cases (Mouse / PDX / Cell Line)
5. **Syngeneic & GEMM Mouse Liquid Biopsy (`GRCm39 / mm39`):**
   - **Volume & `350 hGE/ng` scaling:** Non-terminal serial bleeds (`100–200 uL` plasma) yield only `0.5–5 ng` cfDNA (`~175–1,750` mouse `hGE` using **`350.9 hGE/ng`**, `0.00285 ng/hGE`, NOT human `303 hGE/ng`!). Recompute mouse-specific `LoD95` and exact `P_det` from actual `hGE` and track `>= 500–2,000` WGS tumor-informed loci to compensate.
   - **Murine germline & sex/Ig filtering:** Mouse cfDNA has a shorter nucleosome repeat (`~185–190 bp`); mask against **matched-strain tail/ear germline DNA and Mouse Genomes Project SNPs** (never human `gnomAD`), and exclude `X/Y` and Ig loci (`PMC7618359`).
6. **Patient-Derived Xenograft (PDX) Mouse Plasma:**
   - **FASTQ-level mate-synchronized disambiguation:** Use FASTQ-level competitive classifiers (**`xengsort`** or **`BBSplit`**) *prior* to `fgbio GroupReadsByUmi` (avoiding legacy post-alignment BAM filter `XenofilteR`, which desynchronizes UMI/mate pairs), requiring both R1 and R2 to assign unambiguously to `GRCh38` (`edit-distance margin > 2`).
   - **Mandatory bleed-through control & PDX `hGE` scaling:** Run a **non-tumor mouse plasma negative control** verifying **`<= 0.1%` mouse-to-human bleed-through** and masking conserved cross-mapping driver exons (`KRAS`, `TP53`, `CTNNB1`). Scale human input `hGE` strictly by human read fraction (`cfDNA_ng * f_human * 303`). **Do NOT** score PDX human cfDNA directly against human healthy-donor `DELFI`/`EPIC-Seq` baselines without cross-species nuclease/clearance calibration.
7. **Basic Science / Cell-Line Models (Conditioned Media & Spike-In Standards):**
   - Irradiated cell-line culture media lacks physiological `DNASE1L3` cleavage and hepatic clearance, yielding oligonucleosomal ladders (`180/360/540 bp`) and necrotic HMW DNA (`> 1,000 bp`). Restrict cell-line DNA to **MNase/sheared analytical spike-in `LoD95` controls in healthy donor plasma** or **mechanistic in vitro DNA-release assays**; **never** train clinical `DELFI`/`EPIC-Seq`/`Griffin` classifiers on conditioned media.

---

## 6. Publication Figure & Methods Reporting Checklist

Before submitting any manuscript, figure, or supplementary table, verify every item below:

- [ ] **Complete Pre-Analytical & Assay Disclosure (Main Methods):** Report tube type, draw-to-spin latency, double-spin speeds, freeze-thaw count, **bilirubin/lipemia-corrected oxy-Hb OD**, **HMW (`> 700–1,000 bp`) gDNA %**, input `ng` and species/PDX-adjusted `hGE`, `GRCh38`/`GRCm39` build, **unclipped-BAM fork prior to `ClipBam`**, `fgbio` 3-arg `--min-reads` duplex parameters (`2 1 1` / `3 2 1` / `4 2 2`) or `CODEC`/`ppmSeq`/`MRD-EDGE`/`MAESTRO` parameters, duplex conversion %, SSCS family size, `iDES`/PoN size (`n >= 24`), and matched-WBC depth (closing supplemental deferral gaps in `PMC10401070` and `PMC13793582`).
- [ ] **Per-Sample QC & CN-Adjusted Dual-Quantification Table:** Report `patient_id`, `timepoint`, `tube_type`, `spin_delay_hr`, `hemolysis_corr_od`, `hmw_gdna_frac`, `cfdna_ng_per_ml`, `hge_input`, `Somalier` matched/cross IBS & `sex_concordant`, contamination % (and SNP panel count), median duplex depth, duplex conversion %, `VAF (%)`, **`ctdna_mm_per_ml`**, **CN-adjusted `ctdna_tumor_hge_per_ml`**, exact Poisson-Binomial/MC `P_det`, and MRD call (`"MRD_uninformative_low_input"` separated from `"negative"`).
- [ ] **WBC-Matched CHIP & TiN Carryover Accounting:** Report total plasma variants, matched-WBC depth & CHIP detection power, WBC-matched CHIP filtered (`PPM1D`, `TP53`, `CHEK2`, `DNMT3A`, `TET2`, `ASXL1`), global TiN slope rescues in high-burden draws, plasma-enriched rescues (`>= 3x`, `p < 0.001`), and mutant-vs-WT fragment-length shifts.
- [ ] **Analytical `LoD95`, Multi-Tier Specificity & Stability Figure:** Show probit `LoD95` + 95% CI, log-log `R^2 >= 0.95`, healthy + **patient-swap `LoB` specificity (`>= 98–99%`)**, **age/comorbidity-matched benign-disease specificity (`>= 90–95%`)**, in-silico depth-downsampling correlation (`r >= 0.95`), technical replicate `CV <= 15%`, and (for PDX) non-tumor mouse bleed-through (`<= 0.1%`).
- [ ] **Fragmentomics / `EPIC-Seq` / `Griffin` Calibration & Independence Diagnostics:** Show per-sample linear + **non-linear GC residuals** (`|rho| < 0.05`, GAM `R^2 < 0.01`, decile dev `< 2%`), control-only reference-batch PCA/`PERMANOVA` (`p > 0.05`), `4-mer` `JSD < 0.005`, `DELFI` **SCNA independence over `ichorCNA`** (LRT `p < 0.05`, DeLong `delta-AUC` CI `> 0`, subgroup AUC in `TFx < 0.03`), `EPIC-Seq` downsampling/Miller-Madow + local-CN controls, and `Griffin` `>= 100` frags/site + `~190 bp` FFT check.
- [ ] **Immortal-Time-Free Longitudinal Kinetics & `CIRI` Dynamic Risk Figures:** Present `log10(tumor_hGE/mL)` trajectories; **landmarked KM/Aalen-Johansen CIF** (`draw_time <= t_L < event_time`, reporting excluded counts; `PMC13374710`, `PMC13793582`) or **Mantel-Byar/Fine-Gray** (`PMID: 42345353`, triggered at competing CIF `>= 5%` / `>= 10%` events) with Schoenfeld PH + pre-specified RMST `tau`; and **patient-blocked CV + external-validation** `CIRI` (`PMID: 31348889`) time-dependent `AUC(t)`, `|CITL| <= 0.15`, slope `[0.8, 1.2]`, paired bootstrap `delta-C`/`delta-IBS`, and DCA net benefit (closing `0.0%` CV, `5.4%` PH/competing risks, and `8.9%` external validation corpus gaps).
- [ ] **Complete-Universe Multiplicity, Code & Data Availability:** Report exact BH-FDR across all `n_total_hypotheses_tested` (`21.4%` corpus rate), and deposit anonymized per-sample QC/ctDNA/fragmentomics tables, `verify.py` logs, and containerized code to `dbGaP`/`EGA`/`Zenodo`/`GitHub` with persistent DOI (`16.1%` corpus gap).

---

## 7. Red-Team Hardening Notes

- **Mathematical, Biophysical & `fgbio` Pipeline Corrections (Critique 1):** Replaced the broken single-locus `1 - prod(q_i)` power equation with the exact **Poisson-Binomial `P(>= 2 independent non-overlapping regions)`** formula (and Monte Carlo LLR alternative) propagating library conversion efficiency $\eta$ into `D_eff,r`; disambiguated **`MM/mL` (mutant molecules/mL)** from **CN-adjusted `tumor hGE/mL`** (`2x` factor for diploid `m=1`, restricting to copy-neutral clonal SNVs or ploidy-adjusted `TFx`); corrected murine genome scaling to **`350.9 hGE/ng` (`GRCm39`)** and PDX human `hGE` to `cfDNA_ng * f_human * 303`; fixed `fgbio CallDuplexConsensusReads` 3-tuple `--min-reads` (`2 1 1` vs. `3 2 1`/`4 2 2`) + mandatory `FilterConsensusReads --min-reads`; and forked **unclipped BAMs** to fragmentomics/`4-mer` end-motifs strictly *prior* to `fgbio ClipBam`, clarifying `>= 8 bp` end-distance on native unclipped coordinates.
- **Leakage, Non-Linear GC/Depth/CN, Hemolysis & PDX Fixes (Critique 2):** Added non-linear GC gates (GAM `R^2 < 0.01`, max GC-decile dev `< 2%`); banned pooled `ComBat(mod=~outcome)` in favor of **control-only reference-batch normalization**; mandated `EPIC-Seq` per-TSS fragment downsampling (`200` frags) or Miller-Madow correction + local flanking CN normalization; replaced raw `A414` with **bilirubin/lipemia-corrected oxy-Hb** (`A414 - A385`/Harboe) and prohibited SPRI `0.6x/1.8x` rescue for fragmentomics; switched PDX disambiguation to mate-synchronized FASTQ-level **`xengsort`/`BBSplit`** pre-UMI with a **`<= 0.1%` non-tumor mouse plasma bleed-through control**; and specified the `>= 50–100` backbone-SNP floor for `VerifyBamID2`.
- **On-Disk `verify.py` Reconciliation & Audit Loophole Closure (Critique 3):** Reconciled and hardened on-disk [`verify.py`](verify.py) (flipped all honor-system booleans to `False`, raised specificity gate `95% -> 98%`, replaced `>300 bp` dinucleosome penalty with `hmw_gdna_pct > 20%`, verified `pytest test_planted_traps.py` passes); closed survival (`draw_time <= t_L < event_time`, Mantel-Byar interval non-overlap, mandatory `cv_fold`), multiplicity (`len(stats_df) == n_total_hypotheses_tested`), batch/tube confounding (`Chi-squared/PERMANOVA/healthy Z-center`), and WBC CHIP loopholes (`>= min(1000x, 0.5x plasma)` hard floor, `>= 80%` CHIP power, `WBC_alt == 1 & VAF >= 0.0005`, and **global TiN plasma-carryover regression**).
- **Missing Controls & Quantitative Cutoffs (Critique 4):** Added age/comorbidity-matched **benign-disease specificity (`>= 90–95%`)**, **in-silico depth-downsampling (`r >= 0.95`)**, and **intra-individual replicate CV (`<= 15%`)** controls; quantified `DELFI` SCNA independence (LRT `p < 0.05`, DeLong CI `> 0`, `TFx < 0.03` subgroup AUC), `CIRI` modeling (`EPV >= 10`, `|CITL| <= 0.15`, slope `[0.8, 1.2]`, paired bootstrap `delta-C`/`delta-IBS`, DCA net benefit, pre-specified RMST `tau`, competing-risks trigger `CIF >= 5%` / `>= 10%` events), duplex conversion (`>= 20%`), SSCS family size (`>= 3`), `4-mer` `JSD < 0.005`, `Griffin` (`>= 100` frags/site, `~190 bp` FFT `>= 2.0`), and viral ctDNA breadth (`>= 30–50%`) + chimeric integration cutoffs.
- **Citation Audit & 2024–2026 Framework Integration (Critique 5):** Corrected `PMC13374710` title (*"Continuous or Fixed-Duration Maintenance Therapy in Multiple Myeloma"*), replaced unresolvable `PMC13793576` with verified `PMID: 42345353` / DOI `10.1182/blood.2025032681`, qualified `PMC13793582` as bone-marrow NGF MRD requiring left-censoring adaptation for plasma cfDNA, and anchored all 12 core/modern frameworks (`CAPP-Seq`, `iDES`, `ichorCNA`, `DELFI`, `CIRI`, `PhasED-Seq`, `MAESTRO`, `EPIC-Seq`, `Griffin`, `CODEC`, `MRD-EDGE`, `ppmSeq`) with verified primary PMIDs.
