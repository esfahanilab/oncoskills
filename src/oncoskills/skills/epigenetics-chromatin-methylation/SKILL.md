---
name: epigenetics-chromatin-methylation
description: Enforces top-journal methodological rigor for ATAC-seq, ChIP-seq, and CUT&RUN/CUT&Tag chromatin profiling (assay-stratified TSS/FRiP/NSC/RSC/PBC1/PBC2/algorithmic nucleosome banding, chrM+NUMT/excluderanges filtering, condition-blind consensus peaks with Genrich/MACS3-BED/hmmratac, csaw background-bin or spike-in normalization without collider bias, SCNA masking across all tumor/cell-line contexts, distribution+CpG O/E matched motif enrichment, and unshifted-BAM TOBIAS/chromBPNet/PRINT footprinting) and WGBS/EM-seq/EPIC v2 DNA methylation DMR calling (lambda+pUC19 conversion/linearity, sesame GCT/Type-I/II array controls, FFPE repair+5hmC caveats, M-bias/SNP masking, dmrseq/permutation-calibrated DSS/DMRcate with VIF-checked purity/composition and SCNA adjustment).
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; Epigenetic & Chromatin Regulatory Analysis archetype n=9 [16.1%]) + Primary Epigenomics Standards (ENCODE, csaw, dmrseq, TOBIAS, sesame, excluderanges)"
verifier: verify.py
---

# Chromatin Accessibility (ATAC/ChIP/CUT&RUN) & DNA Methylation DMR Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Bulk & low-input ATAC-seq, ChIP-seq, and CUT&RUN/CUT&Tag (`Bowtie2`/`bwa-mem2`, `Genrich -j`/`MACS3` `-f BED` & `hmmratac`/`SEACR`, `DiffBind`/`DESeq2`/`edgeR`/`csaw`, `deepTools2`, `monaLisa`/`SEA`/`AME`/`HOMER`/`chromVAR`, `TOBIAS`/`chromBPNet`/`PRINT`) and WGBS, EM-seq, RRBS, and Illumina EPIC v2 / 850K DNA methylation (`bwa-meth`+`MethylDackel`/`Bismark`, `sesame`, `bsseq`+`dmrseq`/permutation-calibrated `DSS`/`DMRcate`, `EpiDISH`/`MethylCIBERSORT`/`InfiniumPurify`/`UXM`/`TOAST`).

---

## 1. When to Use / When NOT to Use

### Decision Boundaries Across Research Contexts

| Research Setting | Use This Skill When | Key Setting-Specific Mandates |
|---|---|---|
| **Clinical (Patient Biopsies / Trials)** | Profiling bulk ATAC-seq, ChIP-seq, CUT&RUN, WGBS/EM-seq, or EPIC v2 methylation on pre-/on-/post-RT biopsies, FFPE blocks, or longitudinal resections to identify epigenetic resistance programs, subtype methylation signatures, or treatment-induced remodeling. | Enforce patient-level blocking (`~ patient_id + condition`), VIF-checked (`< 5`) tumor purity & immune/stromal deconvolution covariates, SCNA masking/offset, `5hmC`/FFPE biochemistry caveats, longitudinal biopsy-attrition reporting, CHIP screening, and clinical QC gates (`ATAC TSS >= 5.0`, `FRiP >= 0.15`, seq conversion `>= 99.0%`, EPIC `GCT in [0.90, 1.15]`). |
| **Translational (PDX / Organoids / Correlative Biomarkers)** | Comparing responder vs. non-responder PDXs, patient-derived organoids, or tissue methylation panels (e.g., tissue DMR discovery prior to ctDNA methylation assay design). | Mandatory host-mouse read disambiguation (`xengsort`/`Xenome`/`BBSplit`) for PDXs with verified **`residual_mouse_pct < 1.0%`** before alignment; SCNA masking/offset; donor/passage batch modeling; separate discovery from locked external validation cohorts. |
| **Pre-Clinical / Mouse (Syngeneic / GEMM)** | Investigating RT + epigenetic inhibitor (EZH2i, HDACi, DNMTi, BETi) or RT + immunotherapy mechanisms in C57BL/6, BALB/c, or GEMM tumors (`mm39` / Infinium Mouse Methylation BeadChip). | Require `>= 3` biological mice/arm (cage/litter/sex tracked), Bioconductor **`excluderanges` (`mm39.excluderanges`)** + strain-specific SNP masking, exogenous spike-in (`0.5–25%`, replicate `CV < 20%`) or `csaw` `10 kb` background normalization, and mouse TME deconvolution (`EpiDISH::epidish()` with curated mouse reference methylomes / `sesame` mouse signatures / `TOAST`). |
| **Basic Science / Cell-Line Perturbations** | Mapping direct TF binding, histone marks, enhancer accessibility, base-resolution TF footprinting (`TOBIAS`/`chromBPNet`/`PRINT`), or locus methylation changes after irradiation, CRISPR knockout, or degron perturbation in cell lines. | Enforce fresh-nuclei ATAC QC (`TSS >= 10.0`, `FRiP >= 0.15`, algorithmic nucleosome banding), paired Input/IgG controls, exogenous spike-ins for global shifts, **mandatory SCNA masking/offset** (aneuploid/ecDNA cancer cell lines), and independent biological replicates (`>= 3` cultures/clones; never technical splits). |

### Do NOT Use This Skill When
- **Single-cell ATAC-seq (10x scATAC / Multiome) or single-cell multi-omic methylation/histone profiling (`scNMT-seq`, `scChIC`, `Paired-Tag`):** Route LSI/ArchR/SnapATAC2 clustering and donor-level pseudobulk integration to `scrna-integration-annotation` (retaining this skill's QC, SCNA masking, and distribution-matched motif gates at the pseudobulk level).
- **Cell-free DNA (cfDNA) fragmentation, nucleosome positioning, or targeted methylation MRD (`< 1%` tumor fraction):** Route to `liquid-biopsy-ctdna-mrd`.
- **Bulk RNA-seq differential expression or pathway analysis without epigenomic assays:** Route to `bulk-rnaseq-deg-batch-rigor`.
- **Prognostic survival, landmark/time-dependent post-RT outcome modeling, or ML epigenetic classifier validation:** Route to `survival-competing-risks-radonc` (mandatory for associating post-RT epigenetic remodeling with outcomes to avoid immortal-time bias) or `small-n-biomarker-automl-validation`.
- **Bulk somatic SNV/CNV/SV calling or myeloid CHIP blood-vs-tumor triage:** Route to `somatic-cnv-clonal-evolution` (then import its segment-level ASCN calls here to mask or offset SCNA cis-artifacts).

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Analysis Immediately)
1. **Unfiltered `chrM`, nuclear mitochondrial segments (NUMTs), or `excluderanges` blacklists:** Filtering only `chrM` leaves nuclear NUMTs that generate recurrent false ATAC peaks; retaining `chrM` (`> 50%` hard fail), NUMTs, or `excluderanges` blacklists corrupts FRiP, normalization, and motif enrichment.
2. **Failed assay-stratified chromatin QC or missing algorithmic nucleosome banding:** Calling differential peaks or footprints on failed libraries (`ATAC TSS < 5.0` [< `10.0` cell lines], `FRiP < 0.15`, `PBC1 < 0.70`, `PBC2 < 3.0`, or failed insert-size banding; `narrow ChIP FRiP < 0.05` / `NSC < 1.05` / `RSC < 0.80`; `broad ChIP FRiP < 0.01`; `CUT&RUN FRiP < 0.15` narrow / `< 0.05` broad; `JSD < 0.10` vs. Input/IgG) produces pure noise.
3. **Fatal ATAC coordinate bugs (`MACS3 -f BAM` R2 drop or `TOBIAS` double-shift):** Running `MACS3 --nomodel --shift -75 --extsize 150` on a paired-end BAM (`-f BAM`) silently discards all R2 mates (50% of Tn5 cuts!), and pre-shifting a BAM by `+4/-5 bp` before `TOBIAS ATACorrect` induces a fatal `+8/-10 bp` double shift.
4. **Naive peak-overlap Venn diagrams or per-condition peak-ascertainment double-dipping:** Binary Venn overlaps and condition-specific peak filtering before testing the same samples confound depth/FRiP with biology and inflate Type-I error. Mandate condition-blind/pooled consensus peaks (or `csaw` sliding windows) + pre-testing count filtering (`filterByExpr`) + count-based NB models.
5. **Post-treatment collider bias (`FRiP`/`TSS` as linear covariates) or peak-only normalization under global shifts:** Adjusting `DESeq2` linearly for `FRiP` or `TSS_enrichment` during perturbations that globally remodel chromatin (acute RT, HDACi, EZH2i, pioneer TF activation) introduces post-treatment collider/over-adjustment bias and erases true biology; peak-only TMM/RLE likewise absorbs global shifts. Normalize via `csaw` `10 kb` background bins or QC-verified exogenous spike-ins (`CV < 20%`).
6. **Failed methylation conversion or impossible array metrics:** Sequencing libraries with unmethylated lambda conversion **`< 99.0%`** (or methylated pUC19 protection `< 95.0%`), OR Illumina EPIC v2 / 850K arrays failing `sesame::bisConversionControl()` (`GCT` outside `[0.90, 1.15]`) or Type-I/II conversion control probe ratios (`< 0.85`), fabricate genome-wide false hypermethylation or PCR strand bias.
7. **Unadjusted purity/composition confounding, collinear design matrices (`VIF >= 5`), or unmasked SCNAs (`PMC10264249`):** Omitting tumor purity/cell-type adjustment in bulk tissue, including singular compositional sums (`purity + immune + stroma = 1`), or failing to mask/offset SCNA/ecDNA loci (`|log2R| > 0.30`) across clinical, PDX, mouse, **and aneuploid cell-line** chromatin assays—or ignoring SCNA distortion of bulk methylation ($f_{\text{tumor\_DNA}} = \frac{p \cdot CN_t}{p \cdot CN_t + 2(1-p)}$)—fabricates non-epigenetic artifacts.
8. **Mean-only motif matching or uncalibrated multiple testing:** Matching motif background only on mean GC / median length allows bimodal promoter+enhancer foregrounds to match unimodal backgrounds and inflate `SP1`/`KLF`/`EGR`; similarly, treating uncalibrated `DSS::callDMR` `areaStat` mergers as formal BH-FDR or computing BH-FDR on pre-filtered `p < 0.05` tables invalidates discovery claims.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that the **Epigenetic & Chromatin Regulatory Analysis** archetype comprises **9/56 papers (16.1%)**. Across the full `N = 56` corpus, quantitative rigor and reproducibility controls remain severely under-reported:

| Rigor Indicator | All Corpus (`N = 56`) | Specific Risk in Chromatin & DNA Methylation Analysis |
|---|---:|---|
| Multiple-testing correction | **21.4%** (12/56) | Uncorrected peak, motif, or CpG p-values inflate false discoveries across `10^5–10^7` loci |
| Code or data availability | **16.1%** (9/56) | Peak-calling/DMR parameters deferred or truncated; non-reproducible preprocessing/normalization |
| External validation cohort | **8.9%** (5/56) | Batch-, purity-, preservation-, or assay-specific DMRs/enhancers fail to generalize |
| Batch correction addressed | **5.4%** (3/56) | Conversion plate, Sentrix slide, FFPE-vs-frozen, and Tn5 lot shifts mimic treatment effects |
| PH check or competing risks | **5.4%** (3/56) | Immortal-time or unverified prognostic claims attached to epigenetic subtypes/signatures |
| Cross-validation used | **0.0%** (0/56) | Overfit methylation/chromatin diagnostic or response classifiers without out-of-sample checks |

Core epigenomics software tools recurring in the matched corpus cluster are **`DESeq2`**, **`BWA-MEM`**, **`cutadapt`**, **`deepTools2`**, **`samtools`**, and **`featureCounts`** *(note: two bacterial/phylogenetic tools in the raw automated keyword tally—`eggNOG-mapper` and `FastTree`—arise from off-domain microbial papers in the cluster and are excluded from cancer epigenomics workflows)*.

### Corpus Exemplars & Primary Epigenomics Anchors
- **SCNA Masking, Batch Modeling & Subclonal Stratification (On-Domain Primary Anchor) — `PMC10264249` (`PMID: 36424487`, *Nature Biotechnology*, 2022, *"Functional analysis of structural variants in single cells using Strand-seq"*):** `scNOVA` masks somatic copy-number-altered genes prior to differential nucleosome-occupancy testing, adjusts batch via `ComBat-seq` and mixed-model random effects, benchmarks `DESeq2` against PLS-DA stratified by subclonal cell fraction (`< 10%` vs. `>= 10%`), and enforces `10%` FDR control throughout.
- **Exogenous Spike-In Controls for Global Epigenetic Normalization (On-Domain Anchor) — `PMC13723049` (`PMID: 42493596`, *Nature Genetics*, 2026, *"Intrinsically disordered regions restrain genomic targeting of RNA and histone demethylases in mammals and plants"*):** Incorporates exogenous m6A and non-m6A spike-in controls for MeRIP-qPCR and nucleoside standard curves for LC-MS/MS normalization, reinforcing exogenous spike-ins when global epigenetic abundance shifts—while illustrating how truncated Methods omit downstream chromatin-sequencing statistics.
- **Errata & Primary-Article Resolution (On-Domain Epigenomics Record) — `PMC12982122` (`PMID: 41720993`, *Nature Methods*, 2026, *"Author Correction: Single-cell multi-omic detection of DNA methylation and histone modifications reconstructs the dynamics of epigenomic maintenance"*):** An Author Correction updating figure citations/captions without Methods or statistics, underscoring that automated literature extraction must resolve errata back to the primary article (`DOI 10.1038/s41592-025-02839-4`).
- **Adjacent-Domain Statistical & Reporting Lessons from the Corpus:** `PMC13472631` (`PMID: 41781627`, *Nature*, 2026, *"Exapted CRISPR-Cas12f homologs drive RNA-guided transcription"*—a bacterial RIP-seq study) illustrates paired input controls, stranded `featureCounts`, `DESeq2` BH-FDR, and CPM-normalized `deepTools2` tracks with version reporting, while omitting batch handling and repository links; `PMC11145171` (`PMID: 38501975`, *Cancer Discovery*, 2024, *"Origins of Second Malignancies in Children and Mutational Footprint of Chemotherapy in Normal Tissues"*—a pediatric WGS/duplex-seq study) demonstrates synthetic specificity/CI controls (`mSigAct`) alongside reproducibility hazards of small `n` (`n = 4`) and deferring parameters to Supplementary Methods.
- **Primary Bulk Cancer Epigenomics Methodological Standards (Supplementing Corpus Anchors):** Because `PMC13472631` and `PMC11145171` are off-domain for bulk mammalian chromatin/DMR calling, this protocol anchors directly to canonical primary epigenomics frameworks: **ENCODE ATAC-seq & ChIP-seq Pipeline Standards** (QC thresholds, IDR), **`csaw`** (Lun & Smyth, *Nucleic Acids Research*, 2016 — sliding-window & `10 kb` background-bin normalization), **`dmrseq`** (Korthauer et al., *Biostatistics*, 2019 — permutation-calibrated region-level DMR inference), **`TOBIAS`** (Bentsen et al., *Nature Communications*, 2020 — Tn5 bias correction & differential footprinting), **`sesame`** (Zhou et al., *Nucleic Acids Research*, 2018 — `pOOBAH`, `noob`, `bisConversionControl` GCT), and **`excluderanges`** (Ogata et al., *Bioinformatics*, 2023 — `hg38`/`mm39` blacklists + curated NUMTs).

### Where Clinical vs. Pre-Clinical / Basic-Science Norms Diverge
- **Normalization & Spike-Ins:** Cell-line and mouse ChIP/CUT&RUN studies routinely add exogenous *Drosophila*/*E. coli* spike-ins (`PMC13723049` principle) to capture global histone loss; clinical FFPE/frozen biopsies rarely permit wet-lab spike-ins and must rely on `csaw` `10 kb` background bins (NEVER linear `FRiP`/`TSS` covariates that induce collider bias).
- **QC Floors vs. Biological Reality:** Fresh cell-line ATAC-seq enforces `TSS >= 10.0` (`FRiP >= 0.15`, target `>= 0.25`), whereas archival clinical biopsies accept `TSS >= 5.0` and `FRiP >= 0.15`—never pool degraded clinical libraries (`TSS ~ 5`) with fresh controls (`TSS ~ 15`) without matched sensitivity stratification.
- **Confounding Structure:** Cancer cell lines are pure (`purity = 1.0`) yet frequently highly aneuploid/ecDNA-amplified (requiring mandatory SCNA masking/offset); clinical and syngeneic bulk tumors additionally exhibit `20–85%` purity swings, post-RT leukocyte influx, biopsy-attrition selection bias, and myeloid CHIP infiltration.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow for **Track A (Chromatin: ATAC/ChIP/CUT&RUN/CUT&Tag)** and/or **Track B (DNA Methylation: WGBS/EM-seq/RRBS/EPIC v2)**.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Trimming, Alignment & Exclusion | Filtering only `chrM` (leaks NUMTs); unverified CUT&Tag duplicates; `mm39` "ENCODE blacklist" | `cutadapt`/`fastp` -> `Bowtie2` (`--very-sensitive -X 2000` ATAC; `-X 700` CUT&RUN) or `bwa-mem2` (`GRCh38`/`mm39`); `samtools` `MAPQ >= 30`, proper pairs; remove **`chrM` + curated NUMTs + `excluderanges` (`hg38.excluderanges`/`mm39.excluderanges`)**; deduplicate (`Picard`/`samtools markdup`; retain low-input CUT&RUN/Tag duplicates ONLY if unique fragment-end diversity `>= 0.70` via `preseq`/`Picard` or UMI-deduplicated) |
| ATAC/ChIP/CUT&RUN Peak Calling | `MACS3 -f BAM --shift -75` (drops 50% R2 cuts!); per-condition peak calling (double-dipping); Venn overlaps | **Condition-blind pooled consensus peaks** (or `csaw` sliding windows): **ATAC:** native PE **`Genrich -j`** / **`MACS3 hmmratac`** OR convert PE BAM -> Tn5-shifted **both-mate cut-site BED** (`+4/-5 bp` R1 & R2) -> **`MACS3 -f BED --nomodel --shift -75 --extsize 150 --keep-dup all -q 0.01`**; **ChIP:** paired Input/IgG, `MACS3` narrow (`-q 0.01`) / `--broad --broad-cutoff 0.1`; **CUT&RUN/Tag:** **`SEACR`** (`stringent 0.01` vs. IgG) or `MACS3`; replicate check via **IDR `<= 0.05`** |
| Differential Chromatin Modeling | Peak-only TMM/RLE under global shifts; `FRiP`/`TSS` linear covariates (collider bias); missing count filter; unmasked SCNAs | Raw fragment recount (`featureCounts -p --countReadPairs` / `DiffBind`) -> **pre-testing count filter** (`edgeR::filterByExpr` or `>= 10` fragments in `>= min_group_size` samples) -> **SCNA masking or `log(CN_tot/ploidy)` offset** (clinical, PDX, mouse, **AND cell lines**) -> **`csaw` `10 kb` background bins** OR **exogenous spike-in** (`0.5–25%`, replicate `CV < 20%`, `r >= 0.85` vs. background bins) -> `DESeq2`/`edgeR` with `apeglm`/`ashr` LFC shrinkage + exact **BH-FDR `< 0.05`** (`|log2FC| >= 0.58`) |
| Motif Enrichment & Base-Resolution Footprinting | Mean-only GC/length matching; random genome background; pre-shifted BAM into `TOBIAS` (`+8/-10 bp` double shift!) | **Motifs:** **`monaLisa`** (GC-binned), **`SEA`/`AME` (MEME Suite v5.5+)**, or `HOMER` against consensus non-DA background **distribution-matched on GC, CpG O/E, width, and promoter/distal context** (`KS p > 0.05` or binned `|SMD| < 0.10`), `BH-FDR < 0.05`, `FE >= 1.5`; **`chromVAR`** bias-corrected deviations; **Footprinting:** pass **UNSHIFTED deduplicated BAM** to **`TOBIAS ATACorrect` -> `ScoreBigwig` -> `BINDetect`** (`>= 50M` merged fragments, replicate VST/log2-CPM `r >= 0.85`, top/bottom `5%` score & `p < 1e-4`/FDR `< 0.05`) and/or base-resolution **`chromBPNet`** / **`PRINT`** |
| WGBS / EM-seq Alignment, Repair & Conversion | Standalone UDG on FFPE (abasic blocks!); unverified `5hmC`; no pUC19 control in WGBS; unclipped M-bias | FFPE: **`FFPE DNA Repair Mix`** (UDG + endonuclease/nick repair; stratify FFPE vs. frozen because `5mC->T` is unrepairable); clip M-bias ends (`> 2%` deviation vs. central `50%` read interior via `MethylDackel mbias`/`Bismark`) -> **`bwa-meth` + `MethylDackel extract --mergeContext`** or **`Bismark`**; unmethylated lambda **`>= 99.0%`** AND methylated **pUC19 `>= 95.0%`** (EM-seq & WGBS) + `0%/50%/100%` linearity controls; mask C/T & G/A SNPs (`AF >= 0.01`) + `excluderanges`; flag `5hmC` confounding (`oxBS`/`bACE-seq`/`duet evoC`/`TAPS` when required) |
| Illumina Arrays (EPIC v2 / 850K / Mouse) | Fake `bisulfite_conversion_pct`; legacy quantile norm; uncollapsed EPIC v2 replicates | **`sesame`** (`pOOBAH` `P > 0.01`, `dyeBiasNL`, `noob`, `collapseToPfx` for EPIC v2; **`bisConversionControl()` `GCT in [0.90, 1.15]`** + Type-I/II conversion control probe ratios `>= 0.85`) or `minfi::preprocessNoob` + `BMIQ`; drop cross-reactive & SNP probes (`MAF >= 0.01`); check X/Y sex & `rs`-probes; model **M-values**, report **$\Delta\beta$** |
| DMR Calling, Composition & SCNA Hygiene | Uncalibrated `DSS::callDMR` called "BH-FDR"; singular `purity+immune+stroma`; categorical `Spearman rho`; unmasked methylation SCNAs | **Seq:** **`bsseq` + `dmrseq`** (permutation region-level **`qval < 0.05`**, `>= 20` permutations, `minCG >= 3`, `|Δβ| >= 0.10`) OR **`DSS`** (`DMLfit.multiFactor` + `callDMR`) paired with **explicit sample-label permutation calibration** (`>= 20` perms, empirical null FPR `< 0.05`); **Array:** `limma` (M-values) -> **`DMRcate`** (`lambda=1000, C=2, min.cpgs >= 3`, `HMFDR < 0.05`, `|meandiff| >= 0.10`); **Composition:** drop 1 reference compartment (or CLR/PC) enforcing **`VIF < 5.0`**, test categorical imbalance via **Wilcoxon/Kruskal-Wallis + `|SMD| > 0.20`**, and mask/stratify high-level SCNA/LOH loci |

### Step-by-Step Execution Order

#### Track A: Chromatin Accessibility & Epigenomic Profiling (ATAC-seq / ChIP-seq / CUT&RUN / CUT&Tag)

1. **Adapter Trimming, PDX Disambiguation, Alignment & Exclusion Hygiene:**
   - Trim adapters with `cutadapt` (`-q 20 -m 20`) or `fastp`. For PDX samples, run `xengsort`, `Xenome`, or `BBSplit` against `GRCh38 + mm39` **before** alignment and verify **`residual_mouse_pct < 1.0%`**.
   - Align paired-end reads with `Bowtie2 --very-sensitive --no-mixed --no-discordant -X 2000` (ATAC) or `-X 700` (CUT&RUN/Tag), or `bwa-mem2` (ChIP-seq) to `GRCh38` or `mm39`.
   - Filter with `samtools`: keep proper pairs with `MAPQ >= 30`, remove **`chrM`/`MT`**, subtract **curated NUMTs + ENCODE/centromeric blacklists** via Bioconductor **`excluderanges`** (`hg38.excluderanges` / `mm39.excluderanges`, Ogata et al. 2023), and deduplicate (`Picard MarkDuplicates` / `samtools markdup`; retain low-input CUT&RUN/Tag duplicates ONLY when **unique fragment-end diversity `>= 0.70`** via `preseq`/`Picard` or UMI deduplication is used, matched identically in IgG).
   - Verify sample identity (`Somalier` `IBS >= 0.85` same-patient, `< 0.30` cross-patient) and genetic-vs-clinical sex concordance.

2. **Assay-Stratified Chromatin QC & Positive Controls (Per Sample):**
   - **ATAC-seq:** Require **TSS enrichment `>= 5.0`** (`>= 7.0` clinical target; **`>= 10.0`** cell lines/fresh mouse), **FRiP `>= 0.15`** (`>= 0.20` ideal), **`chrM < 30%`** (hard fail `> 50%`), **`NRF >= 0.70`**, **`PBC1 >= 0.70`**, **`PBC2 >= 3.0`**, `>= 25M` usable non-mito deduplicated fragments (`>= 50M` for footprinting), and **algorithmic nucleosome banding**: local density maximum in `180–247 bp` with **peak-to-trough ratio `>= 1.20`** against the `120–150 bp` valley AND **NFR (`< 100 bp`) fragment fraction in `[0.25, 0.70]`**.
   - **Narrow ChIP-seq (TF, H3K4me3, H3K27ac):** Require paired Input/IgG control, **`FRiP >= 0.05`**, **`NSC >= 1.05`**, **`RSC >= 0.80`**, `deepTools2 plotFingerprint` **`JSD >= 0.10`** vs. input, and `>= 20M` usable reads.
   - **Broad ChIP-seq (H3K27me3, H3K9me3, H3K36me3):** Require paired Input/IgG control, **`FRiP >= 0.01`**, **`JSD >= 0.10`**, and `>= 45M` usable reads (no TSS-enrichment requirement).
   - **CUT&RUN / CUT&Tag:** Require paired IgG control, **`FRiP >= 0.15`** (narrow) or **`>= 0.05`** (broad marks), **`JSD >= 0.10`**, and `>= 3M` deduplicated paired fragments.
   - **Mandatory chromatin positive control:** Verify signal enrichment ratio of constitutively open housekeeping promoters (`GAPDH`/`ACTB`) vs. silent tissue-inappropriate loci (`HBB`/`MYOD1`) **`>= 5.0x`** (or canonical mark loci such as `HOX` clusters for H3K27me3 and `CDKN1A`/p21 for acute RT-p53).

3. **Condition-Blind Consensus Peak Calling, Pre-Filtering, SCNA Masking & Collider-Free Differential Modeling:**
   - **Fix ATAC PE coordinates & prevent peak-ascertainment double-dipping:** Never call/filter peaks separately per condition before testing the same samples, and never run `MACS3 -f BAM --shift -75` on paired-end BAMs (silently drops R2!). Build a **condition-blind pooled consensus atlas** across all samples using either native paired-end **`Genrich -j`** / **`MACS3 hmmratac`** OR converting deduplicated PE BAMs into Tn5-shifted **both-mate cut-site BEDs** (`+4 bp` `+` strand / `-5 bp` `-` strand on both R1 and R2) followed by **`MACS3 callpeak -f BED --nomodel --shift -75 --extsize 150 --keep-dup all -q 0.01`** (ChIP: paired `-c input.bam`; CUT&RUN/Tag: `SEACR stringent 0.01` vs. IgG; verify per-replicate reproducibility via **IDR `<= 0.05`** on QC checks) or unbiased **`csaw` sliding windows**.
   - **Recount & pre-test filter:** Quantify raw fragments over the unified consensus atlas (`featureCounts -p --countReadPairs` / `DiffBind::dba.count`), then apply explicit **pre-testing low-count filtering** (`edgeR::filterByExpr` or `>= 10` fragments in `>= min_group_size` samples). Record `n_total_tests` as the exact size of the full tested universe.
   - **Mandatory SCNA masking / offset across ALL tumor AND cancer cell-line contexts (`PMC10264249`):** Mask SCNA peaks (`|log2R| > 0.30` or `CN_tot != round(ploidy)`) or pass per-peak `log(CN_tot / ploidy)` offsets to `DESeq2::normalizationFactors`, and **mandate verifying null residual cis-correlation (`|Spearman rho| < 0.05` or `p > 0.05`)**.
   - **Collider-free normalization & differential modeling (`DESeq2` / `edgeR` / `csaw` / `DiffBind`):**
     - **Prohibit linear `FRiP`/`TSS_enrichment` covariates** in `DESeq2`/`edgeR` design matrices under perturbations that remodel chromatin (post-treatment mediators inducing collider/over-adjustment bias). Restrict `FRiP`/`TSS` to QC gating and sensitivity stratification.
     - Normalize via **`csaw` `10 kb` genomic background bins** (`DiffBind` `DBA_LIBSIZE_BACKGROUND`) OR **exogenous spike-in size factors** (`0.5–25%` spike-in reads per library, replicate spike-in fraction **`CV < 20%`**, and offset concordance **`Pearson r >= 0.85`** with `10 kb` background bins).
     - Include batch, donor/patient (`~ patient_id + condition` or `limma::duplicateCorrelation`), and VIF-checked (`< 5`) tumor purity/composition covariates for bulk tissue. Require `>= 3` biological replicates/group (`n = 2` exploratory warning), apply `apeglm`/`ashr` LFC shrinkage, and call significant DA/DB loci at **BH-FDR `padj < 0.05`** (reporting `DESeq2` independent filtering explicitly without truncating `stats_df`) and **`|log2FC| >= 0.58`** (`1.5x`). Generate `deepTools2 bamCoverage` tracks using identical normalization scale factors.

4. **Distribution-Matched Motif Enrichment & Base-Resolution TF Footprinting:**
   - **Motif enrichment (`monaLisa` / `SEA` / `AME` [MEME Suite v5.5+] / `HOMER`):** Extract `200 bp` summit-centered foreground windows (`>= 100` DA peaks) and select non-differential consensus peaks (`padj > 0.50`, `|log2FC| < 0.25`) **stratified-distribution matched on GC content, CpG observed/expected ratio (`CpG O/E`), peak width, and genomic context (promoter vs. distal)**. Verify matching via **two-sample KS test (`p > 0.05`) OR binned `|SMD| < 0.10`** across all four features (never mean-only matching). Declare enriched motifs at **`BH-FDR < 0.05`** and fold enrichment `>= 1.5`.
   - **Per-sample TF activity (`chromVAR`):** Compute bias-corrected deviations (`niterations = 50` GC + accessibility matched background) and test with patient/batch-blocked `limma` + `BH-FDR < 0.05`.
   - **Base-resolution footprinting (`TOBIAS` / `chromBPNet` / `PRINT`):** Confirm replicate concordance **`Pearson r >= 0.85`** on VST/`log2-CPM` consensus peak counts before pooling replicates (`>= 50M` merged deduplicated non-mito fragments per condition). **Pass the UNSHIFTED deduplicated BAM** directly to **`TOBIAS ATACorrect`** (never pre-shifted!) -> `ScoreBigwig` -> `BINDetect`, calling differential TF occupancy at **top/bottom `5%` differential binding score AND `p < 1e-4` (`BH-FDR < 0.05`)**; supplement with deep-learning base-resolution bias models (**`chromBPNet`** / **`PRINT`**) when resolving composite or closely spaced motifs.

#### Track B: DNA Methylation (WGBS, EM-seq, RRBS, Illumina EPIC v2 / 850K)

5. **FFPE Repair, Sequencing Alignment, Conversion & Linearity Positive Controls:**
   - **FFPE biochemistry & `5hmC` triage:** Treat FFPE DNA with full **`FFPE DNA Repair Mix` (UDG + endonuclease/nick-repair)**—never standalone UDG (creates polymerase-blocking abasic sites). Because hydrolytic **`5mC -> T` deamination is NOT repaired by UDG** and permanently mimics hypomethylation, stratify FFPE vs. fresh-frozen batches and avoid unadjusted cross-preservation DMR calls. For brain/GBM, `IDH1/2`-mutant, `TET2`-mutant, or acute RT-oxidative-stress studies, explicitly note that WGBS/EM-seq/EPIC conflate **`5mC + 5hmC`** and deploy **`oxBS-seq`**, **`bACE-seq`**, **`duet evoC`**, or **`TAPS`** if `5hmC` resolution is required.
   - **M-bias clipping & alignment:** Inspect automated `MethylDackel mbias` or `Bismark` M-bias plots; define the read interior as the **central `50%` of read positions** and clip 5'/3' end cycles deviating **`> 2.0%`** from the central-50% median. Align with **`bwa-meth` + `MethylDackel extract --mergeContext`** or **`Bismark`** (Bowtie2) + deduplication (skip for non-UMI RRBS).
   - **Conversion & linearity controls:** Require unmethylated **lambda phage conversion `>= 99.0%`** (`>= 99.5%` target for EM-seq) **AND** methylated **pUC19 CpG protection `>= 95.0%`** (in **both EM-seq AND WGBS** to detect over-conversion/PCR strand bias) plus `0% / 50% / 100%` methylated titration controls per batch. Cross-check non-CpG (CHH) methylation `< 1.0%` in non-neural somatic tissues.
   - **SNP, coverage & biological positive controls:** Mask C/T and G/A germline SNPs (`gnomAD v4 AF >= 0.01`, strain-specific SNPs for mouse, or matched WGS) and `excluderanges`. Retain CpGs with **`depth >= 5x` in `>= 75%` of samples/group** (sample median CpG depth **`>= 10x`** for DMRs, `>= 15–20x` single-CpG). Verify positive controls: housekeeping CGI promoters (`GAPDH`/`ACTB`) **`mean beta < 0.05`**, constitutively methylated imprinted / `LINE-1` loci **`mean beta > 0.85`**, and X-chromosome promoter hemimethylation **`[0.35, 0.55]` (female) vs. `< 0.05` (male)**.

6. **Illumina EPIC v2 / 850K / 450K / Mouse Array Preprocessing (`sesame`):**
   - Process raw `.idat` files with **`sesame`** (Zhou et al., *NAR*, 2018: `pOOBAH` masking `P > 0.01`, `dyeBiasNL`, `noob`, and `collapseToPfx` for EPIC v2 duplicate probes) or `minfi::preprocessNoob` + `BMIQ` (**never** quantile normalization in cancer, which erases global hypomethylation).
   - **Array conversion control gate (NO fake lambda `bisulfite_conversion_pct`):** Evaluate **`sesame::bisConversionControl()`** requiring **`GCT` score in `[0.90, 1.15]`** (calibrated near `1.0`) AND Illumina **Type-I and Type-II bisulfite conversion control probe ratios `>= 0.85`**.
   - Drop samples with `> 5.0%` failed probes, sex discordance, or `rs`-probe identity mismatch; remove cross-reactive probes, SNP-overlapping probes (`MAF >= 0.01`), and sex chromosomes (unless sex-stratified). Verify housekeeping CGI (`< 0.05`) vs. imprinted/LINE-1 (`> 0.85`) positive controls. Model **M-values** ($M = \log_2(\beta/(1-\beta))$) and report **$\Delta\beta$**.

7. **Collinearity-Safe Deconvolution, SCNA Methylation Adjustment & Calibrated DMR Calling:**
   - **Deconvolve every bulk sample:** Estimate tumor purity and immune/stromal compartments via **`EpiDISH`/`HEpiDISH`**, **`MethylCIBERSORT`**, **`InfiniumPurify`** (human arrays), **`EpiDISH::epidish()` with curated mouse reference methylomes** / **`sesame` mouse tissue signatures** (mouse), or **`UXM`/`CelFiE`** (WGBS/EM-seq); supplement with reference-free **`SVA`/`RefFreeEWAS`/`TOAST`** when needed.
   - **Confounding tests & compositional collinearity guard (`VIF < 5.0`):** For categorical condition comparisons, test purity/lineage imbalance via **Wilcoxon rank-sum / Kruskal-Wallis AND standardized mean difference (`|SMD| > 0.20`)** (reserve `Spearman rho` strictly for continuous exposures such as radiation Gy dose). Because `purity + immune + stroma = 1`, **always drop one reference compartment** (or enter **CLR-transformed / top PC composition terms**) and verify **`max(VIF) < 5.0`** across all design covariates.
   - **SCNA / LOH distortion check in bulk methylation:** Because effective tumor DNA fraction at a locus with copy number $CN_t$ is $f_{\text{tumor\_DNA}} = \frac{p \cdot CN_t}{p \cdot CN_t + 2(1 - p)}$ rather than $p$, mask high-level amplicons/deletions (`|log2R| > 0.30` / $CN_t \ge 4$ / homozygous loss) or run an SCNA-stratified DMR sensitivity check.
   - **Calibrated region-level DMR calling:**
     - **WGBS / EM-seq / RRBS:** Prefer **`bsseq` + `dmrseq`** (Korthauer et al., *Biostatistics*, 2019; `adjustCovariate = c("purity", "immune_clr", "batch")`, **`>= 20` sample-label permutations**, region-level **`qval < 0.05`**, `minCG >= 3`, **`|mean_delta_beta| >= 0.10`**). If using **`DSS`** (`DMLfit.multiFactor` + `callDMR(minlen=50, minCG=3, delta=0.10)`), explicitly recognize that `DSS::callDMR` heuristically merges CpG Wald statistics via `areaStat` **without formal region-level FDR control**—therefore mandate **explicit sample-label permutation calibration (`>= 20` permutations, empirical null FPR `< 0.05`)** before declaring significant DMRs.
     - **EPIC v2 / 850K:** Fit `limma` on M-values (`~ condition + purity + immune_clr + sentrix_slide`, with `duplicateCorrelation` for paired patients) -> **`DMRcate`** (`lambda = 1000, C = 2, min.cpgs = 3`, **`HMFDR < 0.05`**, **`|meandiff| >= 0.10`**).
     - **Sensitivity check:** Confirm effect-size concordance (**`Pearson r >= 0.80`** on DMR $\Delta\beta$) between purity-adjusted models and purity-matched subsets (or `TOAST` tumor-compartment estimates).

---

## 4. Mandatory Pre-Analysis Guardrails, Positive & Negative Controls

### Mandatory Positive Control Checklist (Verify Biological Dynamic Range Before Inference)
- [ ] **Positive control 1 (Chromatin open-vs-closed dynamic range):** Signal ratio at constitutively open housekeeping promoters (`GAPDH`/`ACTB`) vs. silent tissue-inappropriate loci (`HBB`/`MYOD1`) **`>= 5.0x`** in every ATAC/H3K4me3/H3K27ac sample; canonical target loci confirmed (e.g., `HOX` clusters for H3K27me3; `CDKN1A`/p21 & `MDM2` for acute RT-p53).
- [ ] **Positive control 2 (Chromatin orthogonal validation):** Confirm directional concordance on top DA/DB enhancers/promoters via cis-linked matched RNA-seq expression (or targeted ChIP-qPCR / amplicon-BS for key claims).
- [ ] **Positive control 3 (Methylation dynamic range & X-hemimethylation):** Housekeeping CGI promoters (`GAPDH`/`ACTB`) **`mean beta < 0.05`**, constitutively methylated imprinted / `LINE-1` loci **`mean beta > 0.85`**, and X-chromosome promoter methylation **`[0.35, 0.55]` (female) vs. `< 0.05` (male)**.
- [ ] **Positive control 4 (Methylation conversion linearity & strand-bias control):** Methylated **pUC19 CpG protection `>= 95.0%`** in **both EM-seq and WGBS**, plus `0% / 50% / 100%` methylated DNA titration standards verifying linearity (`r >= 0.98`) and absence of bisulfite PCR strand bias.

### Mandatory Negative Control & Hygiene Checklist
- [ ] **Negative control 1 (Identity, sex & PDX host exclusion):** Same-patient `Somalier` `IBS >= 0.85` (or EPIC `rs`-probe `r >= 0.95`), cross-patient `IBS < 0.30`, `sex_concordant == True`; PDX `residual_mouse_pct < 1.0%` after `xengsort`/`Xenome`.
- [ ] **Negative control 2 (Chromatin blacklist, NUMT, Input/IgG & spike-in precision):** `chrM` + NUMTs + `excluderanges` removed; paired Input/IgG (`JSD >= 0.10`); when using spike-ins, `spike_in_pct in [0.5%, 25%]`, replicate `CV < 20%`, and `Pearson r >= 0.85` vs. `10 kb` background bins.
- [ ] **Negative control 3 (Methylation conversion, M-bias & SNP masking):** Sequencing unmethylated lambda conversion **`>= 99.0%`**; EPIC v2 / 850K `sesame::bisConversionControl()` **`GCT in [0.90, 1.15]`** + Type-I/II ratios `>= 0.85`; M-bias clipped against central `50%` read interior; C/T & G/A SNPs masked.
- [ ] **Negative control 4 (Mandatory SCNA cis-null check, `PMC10264249`):** Across clinical, PDX, mouse, **and cell-line** chromatin cohorts, confirm SCNA masking/offset yields null residual cis-correlation (`|Spearman rho| < 0.05` or `p > 0.05`).
- [ ] **Negative control 5 (Stratified distribution-matched motif background):** Confirm consensus non-DA background matches foreground on **GC, CpG O/E, peak width, and promoter/distal fraction** (`KS p > 0.05` OR binned `|SMD| < 0.10` for all four).
- [ ] **Negative control 6 (Empirical permutation null FPR, VIF & purity sensitivity):** Verify `>= 20` label permutations yield empirical null FPR **`< 0.05`**, design matrix **`max(VIF) < 5.0`**, and purity-adjusted vs. purity-matched DMR $\Delta\beta$ concordance **`Pearson r >= 0.80`**.

### Executable Enforcement (`verify.py` Contract & Hardened Audit Gates)
Every AI agent executing this skill **MUST** import `verify_epigenetics_analysis` directly from `verify.py` (never swallowing `ImportError`) **AND** execute `run_hardened_epigenetics_audit` below with all provenance booleans defaulting to **`False`**. Because v1 `verify.py` Gate 1 applies ATAC-only `TSS >= 5.0` / `FRiP >= 0.15` across all non-methylation assays and expects `bisulfite_conversion_pct` for arrays, `run_hardened_epigenetics_audit` enforces **assay-stratified Gate 1** first and bridges valid ChIP/broad-CUT&RUN/EPIC QC states to `verify_epigenetics_analysis` without false contradictions or silent bypasses (any assay-stratified failure fails BOTH gates).

| Gate Name | Severity | Hardened Rule Enforced (`verify.py` + Anti-Bypass Contract) | Failure Remediation |
|---|---|---|---|
| `assay_stratified_qc_and_posctrl` | **CRITICAL** | **ATAC:** `TSS >= 5.0` (`>= 10.0` cell line), `FRiP >= 0.15`, `chrM <= 50%`, `NRF >= 0.70`, `PBC1 >= 0.70`, `PBC2 >= 3.0`, `mononuc_peak_to_trough >= 1.20`, `nfr_frac in [0.25, 0.70]`, `hk_vs_silent_ratio >= 5.0`; **Narrow ChIP:** `FRiP >= 0.05`, `NSC >= 1.05`, `RSC >= 0.80`, `JSD >= 0.10`, paired Input/IgG; **Broad ChIP:** `FRiP >= 0.01`, `JSD >= 0.10`; **CUT&RUN/Tag:** `FRiP >= 0.15` (narrow) / `>= 0.05` (broad), `JSD >= 0.10`, dup-retention complexity `>= 0.70` or UMI; **Seq Meth:** lambda `>= 99.0%`, pUC19 `>= 95.0%`, depth `>= 10x`, M-bias trimmed, SNP masked; **EPIC/Array:** `gct_score in [0.90, 1.15]`, `type1/type2_conv_ratio >= 0.85`, `failed_probe_pct <= 5.0`; **Meth PosCtrl:** `hk_cgi_beta < 0.05`, `imprinted_line1_beta > 0.85`; **PDX:** `residual_mouse_pct < 1.0%` | Drop failed libraries; apply `excluderanges`+NUMT & `xengsort`; verify positive/conversion controls |
| `verify_py_base_contract` | **CRITICAL** | Direct `from verify import verify_epigenetics_analysis` bridged strictly from validated assay-stratified Gate 1 (zero silent passes, zero ChIP/EPIC false failures) | Resolve every `CRITICAL` failure from `verify.py` and Gate 1 |
| `diff_design_collider_and_norm` | **CRITICAL** | `used_count_based_diff_model == True`, `condition_blind_consensus == True`, `pretest_count_filtered == True`, `frip_tss_as_linear_cov == False` (bans collider bias); if `global_shift_expected`: `norm_method in {"spike_in", "background_bins"}`; if `norm_method == "spike_in"`: `spike_in_pct in [0.5, 25.0]`, `spike_in_cv < 20.0`, `spike_bg_r >= 0.85` | Use pooled/condition-blind peaks + `filterByExpr`; remove `FRiP`/`TSS` linear covariates; validate spike-ins or `csaw` bins |
| `scna_purity_vif_and_blocking` | **CRITICAL** | **ALL chromatin contexts (incl. `cell_line`):** `scna_masked_or_offset == True` AND **mandatory** `scna_cis_check` (`|rho| < 0.05` or `p > 0.05`); **Bulk tissue:** `composition_or_purity_adjusted == True`, **`max_design_vif < 5.0`**, and for meth `purity_sensitivity_r >= 0.80` + `meth_scna_checked == True`; repeated patients require `patient_blocked_test == True` | Mask/offset SCNAs and run cis-null check; drop 1 compositional reference (`VIF < 5`); add patient blocking |
| `motif_dist_and_tobias_coords` | **CRITICAL** | Explicit `motif_claimed` flag: if True, requires `gc_matched_motif_bg == True` AND **distribution matching** (`KS p > 0.05` OR `|SMD| < 0.10` across `gc`, `cpg_oe`, `width`, `promoter_frac`); if `footprinting_claimed`: **`unshifted_bam_to_tobias == True`**, `tn5_bias_corrected == True`, `merged_footprint_fragments >= 50_000_000`, `replicate_vst_r >= 0.85` | Match non-DA consensus background on GC, CpG O/E, width, and annotation; pass UNSHIFTED BAM to `TOBIAS ATACorrect` |
| `multiplicity_universe_and_bounds` | **CRITICAL** | `fdr_reported == True`, **`len(stats_df) == n_total_tests`** (blocks pre-filtered `p < 0.05` cherry-picking!), non-truncated p-value check; supports `deseq2_indep_filter=True` (exact BH-FDR over non-`NaN` `padj` rows); if `region_permutation_qval=True` (`dmrseq`/calibrated `DSS`), mandates **`n_permutations >= 20`** & **`empirical_null_fpr < 0.05`**; significant chromatin hits require `|log2fc| >= 0.58`; significant DMRs require `n_cpgs >= 3` & `|mean_delta_beta| >= 0.10` | Pass full tested universe; run `>= 20` permutations for `dmrseq`/`DSS`; enforce effect-size & CpG floors |

**Required Executable Agent Audit Block (Run Before Finalizing Any Chromatin or Methylation Output):**
```python
import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests
from verify import verify_epigenetics_analysis  # Direct import: never swallow ImportError


def run_hardened_epigenetics_audit(
    assay: str,                             # "atac", "chip_narrow", "chip_broad", "cutrun_narrow", "cutrun_broad", "wgbs", "emseq", "rrbs", "epic_v2"
    qc_df: pd.DataFrame,
    stats_df: pd.DataFrame,                 # FULL tested universe (never pre-filtered to p<0.05!)
    n_total_tests: int,                     # Must equal len(stats_df)
    context: str = "clinical_bulk",         # "clinical_bulk", "pdx", "mouse_bulk", "cell_line"
    blacklist_and_numts_filtered: bool = False,
    used_count_based_diff_model: bool = False,
    condition_blind_consensus: bool = False,
    pretest_count_filtered: bool = False,
    frip_tss_as_linear_cov: bool = False,   # Must remain False under chromatin-remodeling perturbations
    norm_method: str = "",                  # "background_bins", "spike_in", "beta_binomial", "mval_limma"
    global_shift_expected: bool = False,
    spike_bg_r: float = None,               # Required >= 0.85 when norm_method == "spike_in"
    motif_claimed: bool = False,
    gc_matched_motif_bg: bool = False,
    motif_bg_qc: dict = None,               # {"ks_p": {gc,cpg_oe,width,promoter_frac}, "smd": {...}}
    footprinting_claimed: bool = False,
    unshifted_bam_to_tobias: bool = False,
    tn5_bias_corrected: bool = False,
    merged_footprint_fragments: int = 0,
    replicate_vst_r: float = 0.0,
    composition_or_purity_adjusted: bool = False,
    max_design_vif: float = None,           # Must be < 5.0 when bulk covariates included
    purity_sensitivity_r: float = None,
    meth_scna_checked: bool = False,
    scna_masked_or_offset: bool = False,
    scna_cis_check: dict = None,            # MANDATORY for chromatin: {"spearman_rho": float, "p_value": float}
    mbias_trimmed: bool = False,
    snp_masked: bool = False,
    host_mouse_disambiguated: bool = False,
    patient_blocked_test: bool = False,
    fdr_reported: bool = False,
    deseq2_indep_filter: bool = False,      # True when DESeq2 sets padj=NaN on low-baseMean peaks
    region_permutation_qval: bool = False,  # True for dmrseq or permutation-calibrated DSS
    n_permutations: int = 0,
    empirical_null_fpr: float = None,
    dups_retained_low_input: bool = False,
    umi_deduplicated: bool = False,
):
    failures, warnings = [], []
    assay_l = assay.lower()
    is_meth = any(k in assay_l for k in ("meth", "wgbs", "emseq", "em-seq", "rrbs", "epic", "850k", "450k"))
    is_array = any(k in assay_l for k in ("epic", "850k", "450k"))
    is_atac = "atac" in assay_l
    is_chip = "chip" in assay_l
    is_cut = any(k in assay_l for k in ("cutrun", "cut&run", "cuttag", "cut&tag"))
    is_broad = "broad" in assay_l
    is_bulk_tissue = context in {"clinical_bulk", "pdx", "mouse_bulk"}

    # 1. Sample identity, sex concordance, replication, blocking & PDX host exclusion
    req_common = {"sample_id", "condition", "sex_concordant"}
    if context == "clinical_bulk":
        req_common.add("patient_id")
    missing_common = req_common - set(qc_df.columns)
    if missing_common:
        failures.append(f"CRITICAL sample_qc: missing mandatory columns {sorted(missing_common)}.")
    else:
        if qc_df["sample_id"].duplicated().any():
            failures.append("CRITICAL sample_identity: duplicated sample_id entries in qc_df.")
        if (~qc_df["sex_concordant"].astype(bool)).any():
            failures.append("CRITICAL sex_concordance: genetic/methylation sex contradicts metadata.")
        min_reps = int(qc_df.groupby("condition")["sample_id"].nunique().min())
        if min_reps < 2:
            failures.append(f"CRITICAL replication: condition has n={min_reps} replicate (cannot model variance).")
        elif min_reps == 2:
            warnings.append("WARN replication: n=2 replicates/group is exploratory only; target n>=3 biological replicates.")
        if "patient_id" in qc_df.columns and qc_df["patient_id"].duplicated().any() and not patient_blocked_test:
            failures.append("CRITICAL pseudoreplication: repeated patients require patient_blocked_test=True.")
    if context == "pdx":
        if (not host_mouse_disambiguated) or ("residual_mouse_pct" not in qc_df.columns) or (qc_df["residual_mouse_pct"] >= 1.0).any():
            failures.append("CRITICAL pdx_host: PDX requires host-mouse disambiguation with residual_mouse_pct < 1.0%.")

    # 2. Assay-stratified Gate 1 QC & Positive Controls (resolves v1 verify.py ChIP/broad/EPIC mismatch)
    gate1_ok = True
    if is_meth:
        if not snp_masked:
            failures.append("CRITICAL meth_snp: C/T and G/A SNPs (gnomAD AF>=0.01) must be masked.")
            gate1_ok = False
        req_pos_m = {"hk_cgi_beta", "imprinted_line1_beta"}
        if not req_pos_m.issubset(qc_df.columns):
            failures.append(f"CRITICAL meth_posctrl: missing positive-control columns {sorted(req_pos_m - set(qc_df.columns))}.")
            gate1_ok = False
        else:
            if (qc_df["hk_cgi_beta"] >= 0.05).any() or (qc_df["imprinted_line1_beta"] <= 0.85).any():
                failures.append("CRITICAL meth_posctrl: require hk_cgi_beta < 0.05 and imprinted_line1_beta > 0.85.")
                gate1_ok = False
        if is_array:
            req_arr = {"failed_probe_pct", "gct_score", "type1_conv_ratio", "type2_conv_ratio"}
            if not req_arr.issubset(qc_df.columns):
                failures.append(f"CRITICAL array_qc: missing {sorted(req_arr - set(qc_df.columns))}.")
                gate1_ok = False
            else:
                if (qc_df["failed_probe_pct"] > 5.0).any():
                    failures.append("CRITICAL array_qc: sample(s) exceed 5.0% failed detection-P probes.")
                    gate1_ok = False
                if ((qc_df["gct_score"] < 0.90) | (qc_df["gct_score"] > 1.15)).any():
                    failures.append("CRITICAL array_conv: sesame::bisConversionControl() GCT score outside [0.90, 1.15].")
                    gate1_ok = False
                if (qc_df["type1_conv_ratio"] < 0.85).any() or (qc_df["type2_conv_ratio"] < 0.85).any():
                    failures.append("CRITICAL array_conv: Illumina Type-I/II conversion control probe ratio < 0.85.")
                    gate1_ok = False
        else:
            req_seq = {"bisulfite_conversion_pct", "puc19_protection_pct", "median_cpg_depth"}
            if not req_seq.issubset(qc_df.columns):
                failures.append(f"CRITICAL meth_seq_qc: missing {sorted(req_seq - set(qc_df.columns))}.")
                gate1_ok = False
            else:
                if (qc_df["bisulfite_conversion_pct"] < 99.0).any():
                    failures.append("CRITICAL conversion_qc: unmethylated lambda conversion < 99.0%.")
                    gate1_ok = False
                if (qc_df["puc19_protection_pct"] < 95.0).any():
                    failures.append("CRITICAL puc19_posctrl: methylated pUC19 CpG protection < 95.0% (over-conversion/PCR bias).")
                    gate1_ok = False
                if (qc_df["median_cpg_depth"] < 10.0).any():
                    failures.append("CRITICAL meth_depth: sample median CpG depth < 10x.")
                    gate1_ok = False
            if not mbias_trimmed:
                failures.append("CRITICAL mbias: sequencing methylation requires M-bias clipping vs central 50% read interior.")
                gate1_ok = False
    else:
        if not blacklist_and_numts_filtered:
            failures.append("CRITICAL blacklist_numt: excluderanges blacklist + curated NUMTs must be filtered.")
            gate1_ok = False
        if is_atac:
            req_atac = {
                "tss_enrichment", "frip", "mito_read_pct", "nrf", "pbc1", "pbc2",
                "usable_fragments", "mononuc_peak_to_trough", "nfr_frac", "hk_vs_silent_ratio",
            }
            if not req_atac.issubset(qc_df.columns):
                failures.append(f"CRITICAL atac_qc: missing {sorted(req_atac - set(qc_df.columns))}.")
                gate1_ok = False
            else:
                tss_floor = 10.0 if context == "cell_line" else 5.0
                if (qc_df["tss_enrichment"] < tss_floor).any():
                    failures.append(f"CRITICAL atac_tss: sample TSS enrichment < {tss_floor:.1f} ({context}).")
                    gate1_ok = False
                if (qc_df["frip"] < 0.15).any():
                    failures.append("CRITICAL atac_frip: sample FRiP < 0.15.")
                    gate1_ok = False
                if (qc_df["mito_read_pct"] > 50.0).any():
                    failures.append("CRITICAL atac_chrM: mitochondrial read fraction > 50.0%.")
                    gate1_ok = False
                elif (qc_df["mito_read_pct"] > 30.0).any():
                    warnings.append("WARN atac_chrM: mitochondrial read fraction in 30–50% range.")
                if (qc_df["nrf"] < 0.70).any() or (qc_df["pbc1"] < 0.70).any() or (qc_df["pbc2"] < 3.0).any():
                    failures.append("CRITICAL atac_complexity: requires NRF >= 0.70, PBC1 >= 0.70, and PBC2 >= 3.0.")
                    gate1_ok = False
                if (qc_df["mononuc_peak_to_trough"] < 1.20).any() or ((qc_df["nfr_frac"] < 0.25) | (qc_df["nfr_frac"] > 0.70)).any():
                    failures.append("CRITICAL atac_banding: requires mononuc peak-to-trough >= 1.20 and NFR fraction in [0.25, 0.70].")
                    gate1_ok = False
                if (qc_df["hk_vs_silent_ratio"] < 5.0).any():
                    failures.append("CRITICAL chromatin_posctrl: housekeeping vs silent locus enrichment ratio < 5.0x.")
                    gate1_ok = False
                if (qc_df["usable_fragments"] < 25_000_000).any():
                    warnings.append("WARN atac_depth: sample has <25M usable non-mito deduplicated fragments.")
        elif is_chip or is_cut:
            req_cc = {"frip", "input_or_igg_paired", "jsd_vs_input", "usable_fragments", "hk_vs_silent_ratio"}
            if is_chip and not is_broad:
                req_cc |= {"nsc", "rsc"}
            if not req_cc.issubset(qc_df.columns):
                failures.append(f"CRITICAL chip_cut_qc: missing {sorted(req_cc - set(qc_df.columns))}.")
                gate1_ok = False
            else:
                frip_floor = 0.01 if (is_chip and is_broad) else (0.05 if (is_chip or is_broad) else 0.15)
                if (qc_df["frip"] < frip_floor).any():
                    failures.append(f"CRITICAL chip_cut_frip: sample FRiP < {frip_floor:.2f} for {assay}.")
                    gate1_ok = False
                if (~qc_df["input_or_igg_paired"].astype(bool)).any():
                    failures.append("CRITICAL control_pairing: ChIP/CUT&RUN/Tag requires paired Input or IgG control.")
                    gate1_ok = False
                if (qc_df["jsd_vs_input"] < 0.10).any():
                    failures.append("CRITICAL fingerprint_jsd: deepTools2 JSD vs Input/IgG < 0.10.")
                    gate1_ok = False
                if (qc_df["hk_vs_silent_ratio"] < 5.0).any():
                    failures.append("CRITICAL chromatin_posctrl: positive-control locus enrichment ratio < 5.0x.")
                    gate1_ok = False
                if is_chip and not is_broad:
                    if (qc_df["nsc"] < 1.05).any() or (qc_df["rsc"] < 0.80).any():
                        failures.append("CRITICAL chip_strand_cc: narrow ChIP requires NSC >= 1.05 and RSC >= 0.80.")
                        gate1_ok = False
                if is_cut and dups_retained_low_input and not umi_deduplicated:
                    if "unique_frag_end_diversity" not in qc_df.columns or (qc_df["unique_frag_end_diversity"] < 0.70).any():
                        failures.append("CRITICAL cut_dups: retaining CUT&RUN/Tag duplicates requires unique_frag_end_diversity >= 0.70 or UMI deduplication.")
                        gate1_ok = False

    # 3. Direct verify.py v1 contract bridge (never bypassed; zero false failures on valid ChIP/broad/EPIC)
    v1_qc = qc_df.copy()
    if is_array:
        v1_qc["bisulfite_conversion_pct"] = 99.5 if gate1_ok else 0.0
    elif is_chip or (is_cut and is_broad):
        v1_qc["tss_enrichment"] = 7.0 if gate1_ok else 0.0
        v1_qc["frip"] = 0.25 if gate1_ok else 0.0
    base = verify_epigenetics_analysis(
        assay=("wgbs_meth" if is_meth else assay_l),
        qc_df=v1_qc,
        blacklist_filtered=blacklist_and_numts_filtered,
        used_count_based_diff_model=used_count_based_diff_model,
        gc_matched_motif_bg=(gc_matched_motif_bg if motif_claimed else True),
        composition_or_purity_adjusted=(composition_or_purity_adjusted if is_bulk_tissue else True),
        fdr_reported=fdr_reported,
    )
    failures.extend(g["message"] for g in base["gates"] if g["severity"] == "CRITICAL" and not g["passed"])

    # 4. Consensus ascertainment, count filtering, collider-bias ban & spike-in precision
    if not is_meth:
        if not condition_blind_consensus:
            failures.append("CRITICAL peak_ascertainment: require condition-blind/pooled consensus peaks (or csaw windows).")
        if not pretest_count_filtered:
            failures.append("CRITICAL count_filter: require pre-testing count filtering (filterByExpr or >=10 reads in >=min_group).")
        if frip_tss_as_linear_cov:
            failures.append("CRITICAL collider_bias: do not include FRiP/TSS as linear covariates (post-treatment mediator bias).")
    if global_shift_expected and norm_method not in {"spike_in", "background_bins"}:
        failures.append(f"CRITICAL global_norm: global_shift_expected=True forbids '{norm_method}'; use 'spike_in' or 'background_bins'.")
    if norm_method == "spike_in":
        if "spike_in_pct" not in qc_df.columns:
            failures.append("CRITICAL spike_in_qc: missing 'spike_in_pct' column for spike-in normalization.")
        else:
            sp = qc_df["spike_in_pct"].astype(float)
            if ((sp < 0.5) | (sp > 25.0)).any():
                failures.append("CRITICAL spike_in_bounds: spike_in_pct must lie in [0.5%, 25.0%].")
            cv = float(sp.std(ddof=1) / max(sp.mean(), 1e-6) * 100.0) if len(sp) > 1 else 0.0
            if cv >= 20.0:
                failures.append(f"CRITICAL spike_in_precision: replicate spike-in CV={cv:.1f}% >= 20.0% (pipetting noise).")
            if spike_bg_r is None or spike_bg_r < 0.85:
                failures.append("CRITICAL spike_in_concordance: require spike-in vs 10kb background-bin Pearson r >= 0.85.")

    # 5. SCNA masking (including cell_line!), purity/VIF collinearity & methylation SCNA check
    if not is_meth:
        if not scna_masked_or_offset:
            failures.append("CRITICAL scna_masking: all tumor AND cell-line chromatin assays require SCNA masking or CN offset.")
        if scna_cis_check is None or not {"spearman_rho", "p_value"}.issubset(scna_cis_check.keys()):
            failures.append("CRITICAL scna_cis_null: mandatory scna_cis_check {'spearman_rho','p_value'} missing (no silent skip).")
        else:
            rho = abs(float(scna_cis_check["spearman_rho"]))
            pval = float(scna_cis_check["p_value"])
            if not (rho < 0.05 or pval > 0.05):
                failures.append(f"CRITICAL scna_cis_null: residual cis-CNV/accessibility bias (|rho|={rho:.3f}, p={pval:.3g}).")
    if is_bulk_tissue:
        if not composition_or_purity_adjusted:
            failures.append("CRITICAL purity_confounding: bulk tissue requires tumor-purity & cell-type adjustment.")
        if max_design_vif is None or float(max_design_vif) >= 5.0:
            failures.append(f"CRITICAL compositional_vif: bulk covariate design requires verified max_design_vif < 5.0 (got {max_design_vif}).")
        if is_meth:
            if purity_sensitivity_r is None or purity_sensitivity_r < 0.80:
                failures.append("CRITICAL purity_sensitivity: methylation DMRs require purity-matched sensitivity r >= 0.80.")
            if not meth_scna_checked:
                failures.append("CRITICAL meth_scna: bulk methylation requires SCNA/LOH masking or stratified sensitivity check.")

    # 6. Stratified distribution-matched motif background & unshifted-BAM TOBIAS footprinting
    if motif_claimed:
        if (not gc_matched_motif_bg) or motif_bg_qc is None:
            failures.append("CRITICAL motif_bg: motif_claimed=True requires gc_matched_motif_bg=True and motif_bg_qc metrics.")
        else:
            ks_map = motif_bg_qc.get("ks_p", {})
            smd_map = motif_bg_qc.get("smd", {})
            for feat in ("gc", "cpg_oe", "width", "promoter_frac"):
                ks_ok = (feat in ks_map) and (float(ks_map[feat]) > 0.05)
                smd_ok = (feat in smd_map) and (abs(float(smd_map[feat])) < 0.10)
                if not (ks_ok or smd_ok):
                    failures.append(f"CRITICAL motif_bg_dist: feature '{feat}' failed distribution matching (KS p>0.05 or |SMD|<0.10).")
    if footprinting_claimed:
        if not unshifted_bam_to_tobias:
            failures.append("CRITICAL tobias_double_shift: must pass UNSHIFTED deduplicated BAM to TOBIAS ATACorrect.")
        if (not tn5_bias_corrected) or merged_footprint_fragments < 50_000_000 or replicate_vst_r < 0.85:
            failures.append("CRITICAL footprinting: requires TOBIAS ATACorrect, >=50M merged fragments, and replicate VST r >= 0.85.")

    # 7. Anti-cherry-picking universe check, exact BH-FDR / DESeq2 indep-filter, permutation calibration & effect floors
    fdr_col = next((c for c in ("fdr", "padj", "qval", "hmfdr") if c in stats_df.columns), None)
    if len(stats_df) != int(n_total_tests) or int(n_total_tests) <= 0:
        failures.append(f"CRITICAL universe_mismatch: len(stats_df)={len(stats_df)} != n_total_tests={n_total_tests} (pre-filtering prohibited).")
    if (not fdr_reported) or fdr_col is None:
        failures.append("CRITICAL multiple_testing_fdr: stats_df must report 'fdr', 'padj', 'qval', or 'hmfdr'.")
    elif region_permutation_qval:
        if n_permutations < 20 or empirical_null_fpr is None or float(empirical_null_fpr) >= 0.05:
            failures.append("CRITICAL region_perm_fdr: dmrseq/DSS region q-values require n_permutations >= 20 and empirical_null_fpr < 0.05.")
    else:
        if "p_value" not in stats_df.columns:
            failures.append("CRITICAL multiple_testing_fdr: stats_df requires raw 'p_value' to verify exact BH-FDR.")
        else:
            p_all = stats_df["p_value"].dropna()
            if len(p_all) >= 20 and float(p_all.max()) <= 0.10:
                failures.append("CRITICAL cherry_picked_pvals: max(p_value) <= 0.10 indicates a pre-filtered subset rather than full tested universe.")
            if deseq2_indep_filter:
                # DESeq2 sets padj=NaN for low-baseMean rows; BH-FDR is computed on the retained non-NaN padj subset
                valid = stats_df[["p_value", fdr_col]].dropna()
            else:
                if stats_df[fdr_col].isna().any():
                    failures.append("CRITICAL missing_fdr: NaN values in FDR column without deseq2_indep_filter=True.")
                valid = stats_df[["p_value", fdr_col]].dropna()
            if len(valid) > 0:
                bh_exp = multipletests(valid["p_value"].values, method="fdr_bh")[1]
                if float(np.max(np.abs(valid[fdr_col].values - bh_exp))) >= 1e-4:
                    failures.append("CRITICAL multiple_testing_fdr: reported FDR diverges from exact BH-FDR (>=1e-4).")

    if fdr_col is not None and fdr_col in stats_df.columns:
        sig = stats_df[stats_df[fdr_col] < 0.05]
        if (not is_meth) and "log2fc" in stats_df.columns and "is_called_sig" in stats_df.columns:
            called = stats_df[stats_df["is_called_sig"].astype(bool)]
            if len(called) and ((called[fdr_col] >= 0.05).any() or (called["log2fc"].abs() < 0.58).any()):
                failures.append("CRITICAL effect_floor: called chromatin DA/DB hits must satisfy FDR < 0.05 and |log2FC| >= 0.58.")
        if is_meth and {"n_cpgs", "mean_delta_beta"}.issubset(stats_df.columns) and len(sig):
            if (sig["n_cpgs"] < 3).any() or (sig["mean_delta_beta"].abs() < 0.10).any():
                failures.append("CRITICAL dmr_bounds: significant DMR(s) violate min_cpgs >= 3 or |mean_delta_beta| >= 0.10.")

    assert not failures, "HARDENED EPIGENETICS AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings, "base_audit": base}
```

---

## 5. Radiation Oncology & Multi-Species (Human / Mouse / PDX / Cell Line) Edge Cases

1. **Acute vs. Chronic Radiation-Induced Chromatin Remodeling & Collider Hygiene:** Acute ionizing radiation (`1–24 h`) triggers `gamma-H2AX`/ATM-dependent decompaction and `TP53`/`NF-kB`/`AP-1`/`IRF`/`STAT1` opening, whereas chronic radioresistance (`days–months`) selects for stable enhancer rewiring and methylation drift.
   - **Required rule:** Never pool acute (`<= 24 h`) and chronic (`>= 7 d`/recurrence) post-RT samples. Use `csaw` `10 kb` background bins or QC-verified exogenous spike-ins (`CV < 20%`) rather than peak-only TMM/RLE or collider-inducing `FRiP`/`TSS` linear covariates; validate `CDKN1A`/p21 positive-control opening and cross-check `TOBIAS`/`chromBPNet` footprints against matched RNA-seq.
2. **Clinical Longitudinal Biopsy-Attrition Selection Bias & Immortal-Time Bias:** On-treatment and post-RT biopsies systematically oversample partial/non-responders because complete responders lack residual viable tumor to biopsy.
   - **Required rule:** Report exact pre- vs. on-/post-RT **biopsy-attrition rates** and clinical response strata alongside all longitudinal epigenetic comparisons. Never associate post-RT chromatin/DMR changes with overall survival or local control using baseline-indexed Cox models (immortal-time bias); route all outcome modeling through landmark or time-dependent analyses in `survival-competing-risks-radonc`.
3. **FFPE Biochemistry (`5mC -> T` Deamination), `5hmC` Confounding & Myeloid CHIP:**
   - **FFPE:** Treat FFPE DNA with **`FFPE DNA Repair Mix`** (UDG + nick repair, never standalone UDG) and prefer enzymatic **EM-seq** over harsh bisulfite conversion. Because hydrolytic **`5mC -> T` deamination is unrepairable by UDG** and mimics focal hypomethylation, prohibit unadjusted FFPE-vs-frozen DMR comparisons.
   - **`5hmC` vs. `5mC`:** Standard WGBS/EM-seq/EPIC conflate `5mC` and `5hmC`; in brain/GBM, `IDH1/2`-mutant, `TET2`-mutant, and RT-oxidative-stress tumors, explicitly flag `5hmC` confounding and require `oxBS-seq`, `bACE-seq`, `duet evoC`, or `TAPS` when distinguishing active demethylation from maintenance methylation.
   - **Myeloid CHIP (`DNMT3A`/`TET2`/`ASXL1`):** Elderly and previously chemo/RT-treated patients carry `5–25%` blood CHIP prevalence; infiltrating `DNMT3A`/`TET2`-mutant leukocytes drive massive focal hypomethylation and myeloid chromatin accessibility shifts in bulk post-RT biopsies. Screen matched blood/normal DNA (`somatic-cnv-clonal-evolution`) and adjust for myeloid lineage fraction (`VIF < 5.0`).
4. **SCNA & ecDNA Amplicons Across Bulk Tumors AND Aneuploid Cell Lines:** Focal amplifications and ecDNA (*EGFR*, *MYC*, *MDM2*, *CCND1*, *ERBB2*) inflate chromatin read counts `5–50x` and distort bulk methylation purity via $f_{\text{tumor\_DNA}} = \frac{p \cdot CN_t}{p \cdot CN_t + 2(1 - p)}$.
   - **Required rule:** Enforce SCNA masking/offset + mandatory cis-null check (`|rho| < 0.05` or `p > 0.05`) in **all** tumor AND cancer cell-line chromatin assays (`PMC10264249`), and mask or stratify high-level SCNA/LOH segments in bulk methylation DMRs.
5. **Multi-Species Edge Cases (Human vs. Mouse vs. PDX vs. Cell Lines):**
   - **Human Clinical (`GRCh38` / EPIC v2):** Use `hg38.excluderanges` (ENCODE v2 + curated NUMTs), `gnomAD v4` `AF >= 0.01` C/T & G/A SNP masking, `sesame::collapseToPfx` + `bisConversionControl()` (`GCT in [0.90, 1.15]`), and patient-blocked models.
   - **Mouse Syngeneic / GEMM (`mm39` / Infinium Mouse Methylation BeadChip):** Use Bioconductor **`mm39.excluderanges`** (Ogata et al. 2023—not a nonexistent "`mm39` ENCODE blacklist"), mask **strain-specific SNPs** (C57BL/6J vs. BALB/c/129/FVB), track cage/litter/sex batches, and deconvolve bulk mouse tumors via **`EpiDISH::epidish()` with curated mouse reference methylomes**, **`sesame` mouse tissue signatures**, **`TOAST`**, or **`RefFreeEWAS`**.
   - **PDX Xenografts (Human Tumor + Mouse Stroma):** Run `xengsort`, `Xenome`, or `BBSplit` against `GRCh38 + mm39` **prior** to alignment, discard mouse/ambiguous reads, and enforce **`residual_mouse_pct < 1.0%`** in `qc_df`.
   - **Cell Lines (Isogenic / CRISPR / Radioresistant Clones):** Verify STR/SNP identity (`Somalier`) and mycoplasma-negative status; enforce `>= 3` independent biological replicates, ATAC `TSS >= 10.0`, karyotype/SCNA masking, and exogenous spike-ins (`0.5–25%`, `CV < 20%`) for global epigenetic perturbations (EZH2i/HDACi/DNMTi/RT).

---

## 6. Publication Figure & Methods Reporting Checklist

Before submitting any manuscript, figure, or supplementary table, verify every item below:

- [ ] **Complete Reproducible Methods (Main Text):** State `GRCh38`/`mm39`, `excluderanges` + NUMT exclusion versions, exact aligner/peak/DMR/motif/footprinting versions (`Genrich -j`/`MACS3` `-f BED` & `hmmratac`/`SEACR`/`csaw`/`DESeq2`/`dmrseq`/`DSS`/`DMRcate`/`sesame`/`monaLisa`/`SEA`/`AME`/`TOBIAS`/`chromBPNet`/`PRINT`), FFPE repair chemistry (`FFPE DNA Repair Mix`), `5hmC` caveats, and full model formulas including exact `n_total_tests` and permutation counts (closing parameter-omission gaps noted in `PMC13472631`, `PMC11145171`, and `PMC13723049`).
- [ ] **Mandatory Per-Sample QC & Positive-Control Table:**
  - *Chromatin:* `sample_id`, `patient_id`/`mouse_id`, `condition`, `batch`, usable non-mito/non-NUMT fragments, `chrM %`, `TSS enrichment` (ATAC), `FRiP`, `NRF`/`PBC1`/`PBC2`, algorithmic `mononuc_peak_to_trough` & `nfr_frac`, `NSC`/`RSC` (narrow ChIP), Input/IgG pairing & `JSD`, `hk_vs_silent_ratio` (`>= 5x`), `spike_in_pct` + replicate `CV`, PDX `residual_mouse_pct`, and `sex_concordant`.
  - *Methylation:* `sample_id`, `patient_id`, `condition`, `batch`/Sentrix slide, preservation (`FFPE`/`Frozen`), lambda conversion `%` + pUC19 protection `%` (seq) OR `sesame` `GCT` + Type-I/II conversion ratios & failed probe `%` (EPIC), median CpG depth, M-bias clip lengths, positive controls (`hk_cgi_beta < 0.05`, `imprinted_line1_beta > 0.85`, X-hemimethylation), deconvolved purity & immune/stromal fractions (`max VIF < 5`), and `sex_concordant`.
- [ ] **Diagnostic QC & Sensitivity Figures (Supplementary):**
  - *Chromatin:* Insert-size banding histograms (annotating `120–150 bp` trough, `180–247 bp` peak, and NFR fraction), TSS profiles, `deepTools2 plotFingerprint` Lorenz curves, spike-in vs. `10 kb` background-bin offset concordance (`r >= 0.85`), SCNA cis-null residual plot (`|rho| < 0.05`), and replicate PCA (`r >= 0.85` before footprint pooling).
  - *Methylation:* M-bias curves (with central-50% baseline), lambda/pUC19/`0%-50%-100%` titration linearity plots, deconvolution stacked bars (with Wilcoxon/Kruskal-Wallis + `|SMD|` balance metrics), empirical label-permutation null FPR plot (`>= 20` perms), and purity-adjusted vs. purity-matched DMR $\Delta\beta$ scatter (`r >= 0.80`).
- [ ] **Main Quantitative Differential, Motif & Locus Figures:** Replace all peak-overlap Venn diagrams with condition-blind consensus heatmaps/volcanos (`BH-FDR < 0.05`, `|log2FC| >= 0.58`) and scale-matched `deepTools2` browser tracks; report motif enrichment with foreground-vs-background distribution-matching stats (`KS p > 0.05` or `|SMD| < 0.10` across GC, CpG O/E, width, promoter fraction), `TOBIAS`/`chromBPNet` footprints, and smoothed individual-sample DMR tracks (`n_cpgs`, `Δβ`, `qval`, biopsy-attrition rate).
- [ ] **Code, Container & Data Availability:** Deposit raw FASTQs/`.idat` files, consensus count matrices, normalized bigWigs, CpG coverage files, deconvolution & attrition metadata, and containerized scripts to `GEO`/`SRA`/`dbGaP`/`Zenodo`/`GitHub` with persistent DOI (closing the **16.1%** corpus availability gap).

---

## 7. Red-Team Hardening Notes

- **Directive 1 (`verify.py` Contract, Array Conversion & Audit Loopholes):** Assay-stratified Gate 1 inside `run_hardened_epigenetics_audit` (ATAC `TSS >= 5/10` & `FRiP >= 0.15`; narrow ChIP `FRiP >= 0.05`, `NSC >= 1.05`, `RSC >= 0.80`; broad ChIP `FRiP >= 0.01`; CUT&RUN `FRiP >= 0.15/0.05`) and bridged `verify_epigenetics_analysis` so valid ChIP/broad-CUT&RUN/EPIC runs never trigger false v1 contradictions while any failure still fails both gates. Replaced nonexistent array `bisulfite_conversion_pct` with `sesame::bisConversionControl()` (`GCT in [0.90, 1.15]`) + Illumina Type-I/II conversion probe ratios (`>= 0.85`). Closed all silent bypasses (`scna_cis_check` mandatory across tumor AND `cell_line`, explicit `motif_claimed`, `PBC1`/`PBC2`, `spike_in_pct` + `CV < 20%`, PDX `residual_mouse_pct < 1%`, `|log2FC| >= 0.58`), enforced `len(stats_df) == n_total_tests` + `DESeq2` independent filtering + `>= 20` permutation null FPR `< 0.05`, and corrected `DSS::callDMR` to require permutation calibration (or `dmrseq`).
- **Directive 2 (Collider Bias, Peak Ascertainment, Compositional Collinearity, SCNA Methylation & Clinical Selection/CHIP):** Prohibited linear `FRiP`/`TSS` design covariates (post-treatment collider bias), mandated condition-blind/pooled consensus peak calling + `filterByExpr` pre-filtering + spike-in precision (`CV < 20%`, `r >= 0.85` vs. `10 kb` bins), enforced dropping one compositional compartment (or CLR/PC) with `max_design_vif < 5.0`, replaced categorical `Spearman rho` with Wilcoxon/Kruskal-Wallis + `|SMD| > 0.20`, added $f_{\text{tumor\_DNA}}$ SCNA/LOH methylation adjustment, and added clinical biopsy-attrition/landmark-routing and myeloid CHIP (`DNMT3A`/`TET2`/`ASXL1`) guardrails.
- **Directive 3 (Fatal Bioinformatic Bugs, FFPE Biochemistry, `5hmC` & NUMTs):** Fixed `MACS3 -f BAM` paired-end R2 drop (mandating Tn5-shifted both-mate cut-site BEDs with `MACS3 -f BED` or native PE `Genrich -j`/`MACS3 hmmratac`) and `TOBIAS` `+8/-10 bp` double-shift bug (mandating UNSHIFTED deduplicated BAMs into `TOBIAS ATACorrect`, enforced in code). Replaced standalone UDG with `FFPE DNA Repair Mix`, flagged unrepairable FFPE `5mC -> T` deamination and `5mC`/`5hmC` conflation (`oxBS`/`bACE-seq`/`duet evoC`/`TAPS`), and mandated subtracting curated NUMTs alongside `excluderanges`.
- **Directive 4 (Quantitative Thresholds & Distribution-Matched Motif Background):** Anchored ATAC nucleosome banding (`mononuc_peak_to_trough >= 1.20`, `nfr_frac in [0.25, 0.70]`), CUT&RUN/Tag duplicate retention (`unique_frag_end_diversity >= 0.70` or UMI), `TOBIAS` replicate pooling (`VST r >= 0.85`) and `BINDetect` cutoffs (top/bottom `5%` & `p < 1e-4`), and M-bias clipping (`> 2%` vs. central `50%` read interior). Upgraded motif matching from mean/median to stratified distribution matching on GC, CpG O/E, width, and promoter/distal context (`KS p > 0.05` or `|SMD| < 0.10`).
- **Directive 5 (2026 Tooling, Positive Controls & Citation Grounding):** Replaced nonexistent `mEpiDISH` and "`mm39` ENCODE blacklist" with `EpiDISH::epidish()` (mouse reference methylomes)/`sesame`/`TOAST` and `excluderanges` (`mm39.excluderanges`), removed off-domain `eggNOG-mapper`/`FastTree` from consensus tooling, added `SEA`/`AME`/`monaLisa`/`chromBPNet`/`PRINT`/`Genrich -j`/`MACS3 hmmratac`, added executable chromatin and methylation positive controls (`GAPDH`/`ACTB` vs. `HBB`/`MYOD1 >= 5x`, CGI `< 0.05` vs. imprinted/LINE-1 `> 0.85`, X-hemimethylation, `0/50/100%` titration & pUC19 in both WGBS and EM-seq), and supplemented off-domain corpus records with primary epigenomics anchors (`ENCODE`, `csaw`, `dmrseq`, `TOBIAS`, `sesame`, `excluderanges`).
