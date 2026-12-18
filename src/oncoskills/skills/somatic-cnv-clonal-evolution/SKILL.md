---
name: somatic-cnv-clonal-evolution
description: Enforces top-journal methodological rigor for matched tumor-normal and tumor-only somatic SNV/indel and radiation-induced SV/chromothripsis calling, germline/CHIP and FFPE/8-oxoG filtering, allele-specific CNV and purity/ploidy estimation, and longitudinal CCF/phylogenetic clonal evolution across pre-/post-RT biopsies.
version: "2.0.0"
empirical_basis: "Esfahani Lab 15-Journal Europe PMC Corpus (N=56 papers; Somatic Calling/CNV/Clonal Evolution archetype n=6 [10.7%])"
verifier: verify.py
---

# Somatic Variant Calling, Copy Number, Structural Variants & Clonal Evolution Rigor

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Target Domain:** Matched tumor-normal vs. tumor-only SNV/indel calling (`GATK4 Mutect2` + `DeepSomatic`/`Sage` + Panel of Normals), radiation-induced structural variants & chromothripsis (`GRIDSS2`/`PURPLE`/`LINX`, `ShatterSeek`/`JaBbA`), germline & CHIP contamination triage (`gnomAD v4`, somatic hotspot whitelist, exact normal-DNA-fraction testing), FFPE deamination & 8-oxoG artifact removal, allele-specific CNV & purity/ploidy estimation (`PURPLE`/`ASCAT v3`/`FACETS`/`Battenberg`/`PureCN`/`Numbat`), and longitudinal CCF / phylogenetic clonal evolution (`PyClone-VI`, `CONIPHER`, `Pairtree`, `sitka`) across pre-/post-RT biopsies.

---

## 1. When to Use / When NOT to Use

### Use This Skill When
- Calling somatic SNVs, indels, or structural variants (SVs, balanced inversions, chromothripsis) from bulk WES, WGS, or hybrid-capture DNA panels (matched tumor-normal or tumor-only with a matched-chemistry Panel of Normals) in radiation oncology cohorts.
- Estimating allele-specific copy number (ASCN), tumor purity ($\alpha$), ploidy ($\psi$), loss of heterozygosity (LOH), and whole-genome doubling (WGD) status (`PURPLE`, `ASCAT v3`, `FACETS`, `Battenberg`, `PureCN`), or haplotype-phased single-cell CNV/phylogeny reconstruction (`Numbat`, `sitka`).
- Computing multiplicity-aware Cancer Cell Fractions (CCF), subclonal clusters (`PyClone-VI`, `DPClust`, `MOBSTER`), WGD/CIN timing (`GRITIC`), or longitudinal clone phylogenies (`CONIPHER`, `Pairtree`, `Orchard`, `sitka`) across paired pre-RT, on-treatment, and post-RT/recurrent biopsies.
- Evaluating therapy-induced mutational signatures (`SigProfilerExtractor`, `mSigAct` with absolute burdens per callable Mb, COSMIC `ID8` radiation-associated NHEJ deletions, chemotherapy footprints) or masking SCNAs before downstream multi-omic/spatial modeling.

### Do NOT Use This Skill When
- **Ultra-low-VAF ctDNA / minimal residual disease (MRD, VAF `< 0.5%`):** Standard bulk somatic callers (`Mutect2`/`DeepSomatic`/`Sage`) fail below ~2–5% VAF without UMI duplex consensus error suppression (`fgbio`, `TwinStrand` duplex sequencing, `PhasED-Seq`, `CAPP-Seq`).
- **Clinical germline predisposition testing (`BRCA1/2`, `ATM`, `TP53` Li-Fraumeni, `PALB2`):** Use germline haplotype callers (`GATK HaplotypeCaller`, `DeepVariant`) with ACMG/AMP classification rather than somatic callers.
- **Bulk RNA-seq differential expression or pathway analysis:** Route to `bulk-rnaseq-deg-batch-rigor` (using ASCN outputs from this skill to mask/adjust SCNA cis-expression confounding).
- **Clinical survival, local-control, or ML prognostic modeling from genomic summaries (TMB, WGD, clonal diversity):** Route to `survival-competing-risks-radonc` or `small-n-biomarker-automl-validation`.

### Hard-Stop Failure Modes (Un-Overrideable — Abort Downstream Analysis Immediately)
1. **Sample swap, sex discordance, or severe cross-sample contamination:** Same-patient tumor-normal or longitudinal pair fails SNP genotype concordance (`Somalier`/`NGSCheckMate` `IBS < 0.85`), unrelated patients show `IBS >= 0.30`, genetic sex contradicts clinical sex (`sex_concordant == False`), OR `GATK CalculateContamination` exceeds `> 5%` (`2–5%` triggers mandatory contamination-aware modeling and warning).
2. **Naive tumor-only somatic calling without PoN, ancestry-aware `gnomAD`, and purity-coupled germline classification:** Calling "somatic" mutations or TMB on tumor-only DNA via raw VAF thresholds without a matched-chemistry Panel of Normals (`n >= 40` normals), `gnomAD v4` `AF_popmax < 0.001` (with somatic hotspot whitelist triage), and Bayesian somatic/germline classification (`PureCN`, `POSTERIOR.SOMATIC >= 0.80`) inflates TMB and fabricates clonal drivers, disproportionately harming non-European ancestry patients.
3. **Unfiltered FFPE deamination (`C>T`/`G>A`) or oxidative (`G>T`/`C>A` 8-oxoG) orientation artifacts:** Proceeding to TMB, mutational signature fitting, or subclonal clustering without `LearnReadOrientationModel` + `FilterMutectCalls` / `SOBDetector`—or when *any individual sample* retains skewed low-VAF (`< 0.15`) `C>T`/`G>A` or `G>T`/`C>A` orientation bias (`|f1r2_frac - 0.5| > 0.40`)—invalidates clonal and signature inference.
4. **Unresolved CHIP contamination (blood-matched or tumor-only):** Equating normal cell fraction `(1 - alpha)` to normal DNA fraction (ignoring tumor ploidy/CN), failing to screen `normal_alt >= 2` blood variants in canonical CHIP genes (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `CHEK2`, `JAK2`, `SF3B1`, `SRSF2`), blindly stripping `gnomAD`-leaked hotspots without triage, or reporting unquarantined low-CCF CHIP variants in tumor-only samples as tumor subclones.
5. **Miscalibrated or forged CCF / unidentifiable purity:** Computing CCF from raw `VAF`/`2 * VAF`, defaulting `cn_norm = 2.0` on male sex chromosomes, allowing fractional or out-of-bounds `multiplicity` outside `{1 .. cn_tot - cn_minor}`, running bulk `PyClone-VI` at `purity < 0.20`, or exhibiting a per-sample unsupervised clonal CCF mode outside `[0.90, 1.10]`.
6. **Binary VCF subtraction or unpowered/LOH-confounded longitudinal calls:** Comparing independent per-sample VCFs across pre-/post-RT biopsies without joint force-genotyping, labeling loci with comparator homozygous deletion (`CN_tot == 0`) or LOH loss as `"extinct"`, or calling `"post-RT de novo"`/`"extinct"` when beta-binomial detection power (`rho >= 0.01`) is `< 80%`.
7. **Patient-level pseudoreplication, compositional signature distortion, or unnormalized callable territory:** Treating longitudinal/multi-region biopsies or Visium spots from the same patient as independent observations, testing *relative* signature percentages (`% SBS1`, `% ID8`) instead of absolute burdens per callable Mb / CLR / NB count models with `offset(log(callable_Mb))`, dividing TMB by a fixed nominal panel/exome size, or applying naive gene-level BH-FDR across spatially autocorrelated CNV bins.

---

## 2. Empirical Consensus & Rigor Gaps (from our 15-Journal Corpus)

Audit of our **15-journal Europe PMC computational oncology corpus (`N = 56` papers)** shows that the **Somatic Calling/CNV/Clonal Evolution** archetype comprises **6/56 papers (10.7%)**. Across the full `N = 56` corpus, core quantitative rigor and reproducibility practices remain severely under-reported:

| Rigor Indicator | All Corpus (`N = 56`) | Specific Risk in Somatic Calling, CNV, SV & Clonal Evolution |
|---|---:|---|
| Multiple-testing correction | **21.4%** (12/56) | Uncorrected enrichment, SCNA-recurrence, or signature tests yield false drivers |
| Code or data availability | **16.1%** (9/56) | Calling parameters deferred to Supplementary text; non-reproducible VCF/CNV/SV pipelines |
| External validation cohort | **8.9%** (5/56) | Chemistry-, FFPE-, or capture-kit-specific artifacts mistaken for biology |
| Batch correction addressed | **5.4%** (3/56) | FFPE-vs-frozen, sequencing-depth, and center shifts confound longitudinal comparisons |
| PH check or competing risks | **5.4%** (3/56) | Invalid prognostic survival claims attached to TMB, WGD, or subclonal diversity |
| Cross-validation used | **0.0%** (0/56) | Overfit genomic/clonal classifiers with inflated apparent separation |

Top software tools reported in this matched cluster are `sitka`, `dittoSeq`, `Cell2location`, `SCpubR`, `Tangram`, `decoupleR`, `CellCharter`, and `Squidpy`—highlighting the convergence of somatic CNA/phylogenetics (`sitka`, `Numbat`, `GRITIC`) with single-cell and spatial multi-omics, alongside persistent gaps in calling transparency, patient-level blocking, and spatial autocorrelation control.

### Corpus Exemplars & Documented Methodological Lessons
- **Single-Cell WGS CNA Phylogenetics (Corpus Preview & Primary Studies) — PMC7617125 (`PMID: 34597592`, Gabbutt & Graham, *Cancer Cell*, 2021; secondary Preview commentary):** Reviews the primary clonal-fitness framework established by **Salehi et al. (*Nature*, 2021; `PMID: 34163070` / `PMC8396073`)** and the `sitka` two-pass phylogenetic method (**Salehi et al., *Peer Community Journal*, 2023**), combining large-scale single-cell WGS CNA profiling (`42,000` cells) with `sitka` phylogenetics and Wright-Fisher population-genetics modeling, validated experimentally in prospective PDX clone-mixing transplants rather than held-out patient cohorts.
- **Haplotype-Aware snRNA-seq CNV + Spatial Integration — PMC12994606 (`PMID: 41576930`, *Cancer Cell*, 2026, *"IGSF11-VISTA is a critical and targetable immune checkpoint axis in diffuse midline glioma"*):** Pairs snRNA-seq (`Seurat`, `scanpy`, `DoubletFinder`, `Numbat`) with 10x Visium spatial transcriptomics (`Cell2location`, `Tangram`, `CellCharter`, `Squidpy`, `COMMOT`, `CellChat`, `decoupleR`) and deposits new data on Zenodo, though it generates no original code and omits statistical details in the available excerpt—underscoring the need for patient-level pseudobulk and spatial-autocorrelation (`Moran's I`) controls when linking CNV clones to spatial domains.
- **WGD Timing, Kataegis Filtering & Null Calibration — PMC7616501 (`PMID: 38943574`, *Cancer Discovery*, 2024, *"The History of Chromosomal Instability in Genome-Doubled Tumors"*):** `GRITIC` explicitly filters out kataegis SNVs violating constant mutation-rate assumptions, calibrates non-parsimony penalties on simulated ground truth, and normalizes post-WGD chromosomal gain rates against WGD-timing-matched uniform null distributions.
- **Therapy-Induced Mutational Footprints & Signature LRT Controls — PMC11145171 (`PMID: 38501975`, *Cancer Discovery*, 2024, *"Origins of Second Malignancies in Children and Mutational Footprint of Chemotherapy in Normal Tissues"*):** Combines `120x` bulk WGS, error-correcting duplex sequencing (`TwinStrand`), and likelihood-ratio mutational signature testing (`mSigAct` with synthetic specificity and confidence-interval controls) to detect therapy-induced mutations in normal tissues—though small sample size (`n = 4`) and deferral of calling parameters to Supplementary Methods limit standalone reproducibility.
- **SCNA Masking Before Multi-Omic Inference — PMC10264249 (`PMID: 36424487`, *Nature Biotechnology*, 2023 [Epub Nov 2022], *"Functional analysis of structural variants in single cells using Strand-seq"*):** `scNOVA` masks somatic copy-number-altered genes prior to differential nucleosome-occupancy testing, adjusts batch via `ComBat-seq` (unsupervised) and mixed-model random effects (inference), benchmarks `DESeq2` vs. PLS-DA stratified by subclonal cell fraction (`< 10%` vs. `>= 10%`), and enforces `10%` FDR control throughout.

---

## 3. Modern 2026 Consensus Protocol

Follow this exact ordered workflow. Never substitute unmaintained legacy heuristics when a modern, quantitatively calibrated standard applies.

| Pipeline Stage | Legacy / Anti-Pattern (Avoid) | 2026 Modern Consensus Standard |
|---|---|---|
| Alignment, Recalibration & Identity | Legacy `BQSR` on NovaSeq X binned Q-scores; unverified pairing; omitting sex check | `bwa-mem2` (`GRCh38`) -> `GATK4 MarkDuplicates`; use **DRAGEN/STR recalibration** (classic `BQSR` deprecated on binned-Q NovaSeq X/Ultima platforms); per-sample callable territory via `Mosdepth`+`bedtools`; `Somalier` identity (`IBS >= 0.85` matched, `< 0.30` cross-patient) + **genetic-vs-clinical sex check**; `CalculateContamination` (`<= 2%`); `DeTiN` |
| Matched Tumor-Normal SNV/Indel Calling | Legacy single-caller `VarScan2` / unmaintained Python-2 `Strelka2` (2018) | Orthogonal consensus **`GATK4 Mutect2`** (`--f1r2-tar-gz`, PoN, `gnomAD v4`) + **`DeepSomatic`** (*Nat Biotechnol* 2025) and/or **`Sage`** (Hartwig); **joint union force-genotyping** with depth-scaled PoN locus-error test across all longitudinal biopsies |
| Tumor-Only Calling (Fallback Only) | Raw VAF filters (`0.05 < VAF < 0.40`); global `gnomAD` AF; no hotspot whitelist | Matched-chemistry **PoN (`n >= 40` normals)** + `gnomAD v4` **`AF_popmax < 0.001`** paired with **somatic hotspot whitelist** (MSK Cancer Hotspots/OncoKB) + **`PureCN`** (`POSTERIOR.SOMATIC >= 0.80`) + tumor-only CHIP quarantine |
| FFPE, 8-oxoG & CHIP Filtering | Ignoring `G>T`/`C>A` 8-oxoG; `(1 - alpha)` normal-fraction bug; `1.5x/3x` heuristic | **`LearnReadOrientationModel`** + `FilterMutectCalls` + **`SOBDetector`** on *both* `C>T`/`G>A` and `G>T`/`C>A` evaluated **per sample**; exact **$f_{\text{norm\_DNA}}$** binomial/Fisher CHIP triage triggered at **`normal_alt >= 2`** + `DeTiN` rescue |
| Allele-Specific CNV, Purity, Ploidy & WGD | Total log2R only; legacy `ABSOLUTE` (2012) alone; `inferCNV` alone for LOH | Matched bulk: **`PURPLE`** (Hartwig), **`ASCAT v3`**, **`FACETS`**, or **`Battenberg`** (WGS subclonal CNAs); Tumor-only capture: **`PureCN`**; scRNA/snRNA-seq: haplotype-phased **`Numbat`** (`PMC12994606`); scWGS: **`sitka`** (Salehi et al. 2023); `GISTIC2.0` for cohort focal/arm recurrence |
| Radiation-Induced SV & Chromothripsis (WGS) | Omitting SV calling; single caller without SV PoN; visual chromothripsis calls | **`GRIDSS2` + `PURPLE` + `LINX`** (matched SV PoN + blacklist) OR consensus **`Manta` + `SvABA` + `Delly`** (`>= 2` callers, `>= 4` split/discordant reads); **`ShatterSeek`** & **`JaBbA`** for balanced inversions and chromothripsis |
| CCF, Subclonal Clustering & Phylogenetics | Raw VAF; `cn_norm=2` on male X/Y; legacy `ClonEvol` (2017); global/uncrossed trees | Multiplicity-aware CCF (integer $m \in \{1..M\}$, explicit `cn_norm`) -> **`PyClone-VI`** / **`DPClust`** / **`MOBSTER`** -> per-patient **`CONIPHER`** / **`Pairtree`** / **`Orchard`** (bulk) or **`sitka`** (scWGS) enforcing rooted-DAG, CI-propagated sum condition & multi-timepoint crossing rule |
| Timing, Signatures & Multi-Omic Coupling | Relative `%` signature tests; fixed exome denominator; spot-level Wilcoxon; unmasked SCNA | **`GRITIC`** (kataegis excluded + WGD-timing-matched null, `PMC7616501`); **`SigProfilerExtractor`** + **`mSigAct`** LRT using **absolute burdens per callable Mb** / CLR / NB `offset(log(callable_Mb))`; SCNA masking (`|log2R|>0.30` / LOH) + cis-null check + patient-blocked / spatial (`Moran's I`) models |

### Step-by-Step Execution Order

1. **Alignment, Callable Territory, Identity, Sex & Contamination Verification (`GRCh38`):**
   - Align with `bwa-mem2` to `GRCh38` (alt-aware decoy) and mark duplicates (`GATK4 MarkDuplicates`). Use **DRAGEN/STR recalibration** on binned-Q platforms (NovaSeq X/Ultima; reserve classic `BQSR` strictly for legacy continuous-Q instruments).
   - Verify deduplicated depth floors: **Bulk WGS** `>= 60x` tumor / `>= 30x` normal (`>= 90–120x` for subclonal evolution or normal-tissue footprints, `PMC11145171`); **Bulk WES** `>= 100x` tumor / `>= 50x` normal (`>= 150x` for FFPE); **Targeted panels** `>= 500x` unique depth (`>= 2,000x` UMI duplex for low-VAF).
   - Compute **per-sample callable territory (`callable_mb`)** strictly via `Mosdepth` + `bedtools intersect`: target bases simultaneously satisfying `tumor_depth >= 20`, `normal_depth >= 15` (matched T/N), and `Umap k50 >= 0.80`. **Never** divide TMB or signature burdens by a fixed nominal panel/exome length.
   - Run `Somalier` across *all* BAMs: require `IBS >= 0.85` same-patient, `max_cross_patient_ibs < 0.30`, and **genetic-vs-clinical sex concordance (`sex_concordant == True`, using X-heterozygosity so male somatic ChrY loss `LOY` does not cause false failures)**.
   - Run `GATK CalculateContamination` (`<= 2.0%` pass; `2.0–5.0%` warn + contamination-aware filtering; **HARD STOP `> 5.0%`**) and `DeTiN` (`TiN > 1.0%` triggers TiN rescue).

2. **Somatic SNV/Indel Calling & Longitudinal Force-Genotyping:**
   - **Matched tumor-normal:** Run `GATK4 Mutect2` (`--f1r2-tar-gz`, matched-chemistry PoN, `gnomAD v4`) alongside **`DeepSomatic`** and/or **`Sage`** (demoting unmaintained Python-2 `Strelka2` to legacy fallback only). Retain `PASS` variants supported by `>= 2` callers (or `Mutect2` alone for complex MNVs/indels with `TLOD >= 6.3`, `MQ >= 40`, `MQRankSum >= -12.5`, `ReadPosRankSum >= -8.0`, `alt_reads >= 4`, `depth >= 20`, `normal_depth >= 15`, `VAF >= 0.05` in bulk WES/WGS).
   - **Tumor-only fallback:** Require matched-capture-kit, matched-preservation PoN (`n >= 40` unrelated normals; reject variants in `>= 2` PoN samples) + `PureCN` (`POSTERIOR.SOMATIC >= 0.80`).
   - **Longitudinal / multi-region cohorts (Mandatory):** Form the union of all `PASS` loci per patient and force-genotype every patient biopsy (`Mutect2` multi-sample / `bam-readcount` with `min_bq=20`, `min_mq=20`).
     - **Force-called presence test (depth-scaled):** Compare `(alt_comp, d_comp)` against the site-specific PoN background error rate $e_{\text{site}}$ (floor $e_{\text{site}} = 0.001$): define $k_{\min} = \max\left(3,\, \min\{k : 1 - \text{BinomCDF}(k - 1;\, d_{\text{comp}},\, e_{\text{site}}) < 0.01\}\right)$ so high-depth (`>= 500x`) panels cannot trigger background-error false positives.
     - **Comparator CN-loss quarantine & Beta-Binomial power:** If `comparator_cn_tot == 0` (homozygous deletion) OR `comparator_cn_minor == 0` with unexcluded mutant-allele LOH (`comparator_multiplicity == 0` or unphased LOH), label the locus **`"uninformative_cn_loss"`** (never `"extinct"`). Otherwise compute expected comparator VAF using comparator-specific `purity`, `cn_tot`, `cn_norm`, `multiplicity`, and `CCF_target = min(1.0, ccf_partner)` (or pre-specified minimum detectable subclonal CCF `>= 0.10`):
       $$p_{\text{exp}} = \frac{\alpha_{\text{comp}} \cdot \text{CCF}_{\text{target}} \cdot m_{\text{comp}}}{\alpha_{\text{comp}} \cdot CN_{\text{tot,comp}} + (1 - \alpha_{\text{comp}}) \cdot CN_{\text{norm,comp}}}$$
       Label a locus `"post_rt_de_novo"`, `"de_novo"`, or `"extinct"` **only** if **Beta-Binomial detection power** (overdispersion $\rho \ge 0.01$) satisfies $P_{\text{BetaBinom}}(\text{alt} \ge k_{\min} \mid d_{\text{comp}}, p_{\text{exp}}, \rho) \ge 0.80$; else label **`"uninformative_low_power"`**.

3. **Ancestry-Aware Germline, Hotspot Whitelist, CHIP & FFPE/8-oxoG Filtering:**
   - **Germline & Somatic Hotspot Whitelist:** Exclude variants with `gnomAD v4` **`AF_popmax >= 0.001`** across *any* ancestry group **EXCEPT** curated **somatic hotspot whitelist** sites (MSK Cancer Hotspots / OncoKB, including blood-CHIP-leaked hotspots `JAK2 p.V617F`, `DNMT3A p.R882`, `TP53` hotspots, `SF3B1 p.K700E`, `IDH1 p.R132`, `IDH2 p.R140`, `KRAS G12/G13`, `BRAF V600E`, `PIK3CA`), which bypass blind `gnomAD` deletion and route directly to quantitative CHIP/TiN triage below. Mask ENCODE blacklists, homopolymers (`>= 7 bp` indels), and `Umap k50 < 0.80`.
   - **Exact Normal-DNA-Fraction CHIP Triage:** Trigger screening on *any* canonical CHIP gene (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `TP53`, `CHEK2`, `JAK2`, `SF3B1`, `SRSF2`, `GNAS`, `CBL`, `BCOR`, `IDH1`, `IDH2`) whenever **`normal_alt >= 2`** (regardless of `normal_vaf` in deep blood panels) OR `normal_vaf >= 0.02`. Compute exact **normal DNA fraction**:
     $$f_{\text{norm\_DNA}} = \frac{(1 - \alpha) \cdot CN_{\text{norm}}}{\alpha \cdot CN_{\text{tot}} + (1 - \alpha) \cdot CN_{\text{norm}}}$$
     and upper 95% Clopper-Pearson blood VAF bound $p_{\text{blood,upper}}$ from `(normal_alt, normal_depth)`. Because infiltrating leukocytes are a subset of normal stroma, leukocyte-derived tumor VAF is bounded above by $p_{\text{chip\_max}} = f_{\text{norm\_DNA}} \cdot p_{\text{blood,upper}}$. **Reject as leukocyte-infiltrating CHIP** unless `(alt_tumor, depth_tumor)` significantly exceeds $p_{\text{chip\_max}}$ (one-sided exact binomial test $p < 0.01$); rescue TiN tumor drivers (`TP53`/`ATM`/`CHEK2`) only when `DeTiN` confirms TiN AND tumor enrichment passes $p < 0.001$.
   - **Tumor-Only CHIP Quarantine:** In tumor-only sequencing, quarantine myeloid/DDR CHIP calls (`DNMT3A`, `TET2`, `ASXL1`, `PPM1D`, `JAK2`, `SF3B1`, `SRSF2`) with `CCF < 0.25` (or upper 95% CI `< 0.50` when tumor clonal mode `>= 0.90`) as **`"suspected_CHIP_quarantine"`** unless confirmed tumor-intrinsic.
   - **Per-Sample FFPE & 8-oxoG Orientation Filtering:** Run `LearnReadOrientationModel` + `FilterMutectCalls` + `SOBDetector` (`OBQ >= 20`) and evaluate **strictly per `sample_id`** on *both* `C>T`/`G>A` (FFPE cytosine deamination) and `G>T`/`C>A` (8-oxoG oxidation). Reject individual calls with `|f1r2_frac - 0.5| > 0.40` at `VAF < 0.15`; fail the sample if `>= 2` low-VAF (`< 0.15`) calls in either class exceed `|f1r2_frac - 0.5| > 0.40` with skew rate `> 5%`, OR if low-VAF `C>T` fraction exceeds clonal (`VAF >= 0.20`) `C>T` fraction by `> 2.0x` (Fisher's exact $p < 0.05$ with `>= 2` low-VAF `C>T` calls—no `n >= 20` targeted-panel skip!).

4. **Allele-Specific Copy Number (ASCN), Purity, Ploidy, WGD & Cohort Recurrence:**
   - **Matched bulk WES/WGS:** Fit ASCN via **`PURPLE`** (Hartwig), **`ASCAT v3`**, **`FACETS`** (`cval = 150–300` WES, `500–1000` WGS), or **`Battenberg`** (subclonal WGS CNAs); use **`PureCN`** for tumor-only hybrid capture (demoting legacy `ABSOLUTE` to secondary cross-check only).
   - **Single-cell modalities:** Use haplotype-phased **`Numbat`** for snRNA/scRNA-seq (`PMC12994606`) and **`sitka`** for scWGS (Salehi et al. 2023; reviewed in `PMC7617125`).
   - **Explicit quantitative ASCN fit gates (per sample):**
     - Diploid baseline centering: **`|median(log2R_diploid_het_segs) - dipLogR| <= 0.10`** across germline het segments with `BAF in [0.47, 0.53]`.
     - Germline neutral BAF & fit error: `diploid_het_baf_median in [0.47, 0.53]` and `baf_rmse <= 0.15`.
     - Integer CN adherence: **length-weighted autosomal fraction with `|CN_raw - round(CN_raw)| > 0.25` must be `<= 0.25`** (`non_integer_cn_frac <= 0.25`).
     - Purity & ploidy bounds: `purity in [0.20, 1.00]` for bulk clonal inference (`WARN` `[0.20, 0.30]`), `ploidy in [1.4, 6.0]`.
     - **Diploid vs. WGD tie-break rule:** Declare WGD when `>= 50%` of the autosomal genome has major CN $M \ge 2$. Whenever the top two purity/ploidy solutions have **`|delta_logLik| < 10`** (or top-2 modes within `5%` posterior weight), resolve WGD by confirming a distinct pre-WGD `m = 2` clonal SNV VAF peak at **`2.0 +/- 0.15x`** the `m = 1` peak inside `2+2`/`2+0` segments (or `GRITIC` timing confirmation).
   - **Cohort SCNA recurrence:** Because adjacent CNV bins/genes are strongly spatially autocorrelated, **prohibit** naive gene-level BH-FDR; use **`GISTIC2.0`** (`q < 0.25` focal discovery, `< 0.10` confirmatory) or chromosome-arm mixed models.

5. **Radiation-Induced Structural Variant (SV) & Chromothripsis Calling (WGS):**
   - For all bulk WGS RadOnc studies (pre-/post-RT and secondary malignancies), run **`GRIDSS2` + `PURPLE` + `LINX`** (with matched-chemistry SV PoN and centromere/telomere/ENCODE blacklist filtering) OR orthogonal consensus **`Manta` + `SvABA` + `Delly`** (`>= 2` callers, `>= 4` supporting split/discordant reads, `QUAL >= 30`, SV PoN exclusion).
   - Explicitly classify **radiation-associated SV signatures**:
     - **Balanced inversions:** Reciprocal head-to-head and tail-to-tail junctions with breakpoint offset `<= 5 kb` and no net copy-number loss.
     - **NHEJ deletions & microhomology:** Stratify SV junction microhomology (`0–1 bp` NHEJ vs. `>= 2 bp` MMEJ/alt-EJ).
     - **Chromothripsis & complex rearrangements:** Call via **`ShatterSeek`** (`>= 6` oscillating CN states across `>= 10` interleaved intra-chromosomal SVs, fragment-join randomness `p > 0.05`, exponential breakpoint-distance clustering `p < 0.05`) and/or **`JaBbA`** junction-balanced genome graphs.

6. **Multiplicity-Aware CCF, Subclonal Clustering & Per-Patient Phylogenetics:**
   - **Rate-violation & CN-hygiene exclusions:** Exclude kataegis clusters (`>= 6` SNVs with mean inter-mutation distance `< 1 kb`, `PMC7616501` `GRITIC`) and unresolved subclonal CN segments (unless modeled jointly by `Battenberg`/`DPClust`).
   - **Strict integer multiplicity & explicit `cn_norm`:** Enforce `cn_minor <= floor(cn_tot / 2)`, integer `multiplicity` strictly within **`1 <= m <= cn_tot - cn_minor`**, and explicit sex-aware `cn_norm` (`2` autosomes; `1` male non-PAR X/Y; `2` female X—never silently default `cn_norm = 2.0`):
     $$\text{CCF} = \frac{\text{VAF}}{\alpha \cdot m} \left[\alpha \cdot CN_{\text{tot}} + (1 - \alpha) \cdot CN_{\text{norm}}\right]$$
   - **Per-sample unsupervised clonal peak check:** Compute the clonal peak **per `sample_id`** via an **unsupervised Gaussian KDE mode** over `CCF in [0.50, 1.50]` on clean diploid-neutral (`CN_tot = 2, CN_minor = 1, m = 1`) or synonymous non-kataegis SNVs (never trust an agent-supplied `is_clonal` flag). Require `clonal_mode in [0.90, 1.10]` and `< 5%` of non-kataegis variants with `CCF > 1.30` in *every* sample.
   - **Clustering & merging (`PyClone-VI` / `DPClust` / `MOBSTER`):** Restrict to `depth >= 30` (WES) or `>= 20` (WGS); require `>= 5` mutations (`>= 10` target) per subclone. Merge clusters with overlapping 95% credible intervals (or posterior `P(|CCF_i - CCF_j| < 0.10) > 0.50`).
   - **Per-patient phylogeny (`CONIPHER` / `Pairtree` / `Orchard` / `sitka`; demoting legacy `ClonEvol` to plotting fallback):** For each `patient_id` independently, enforce:
     1. **Rooted-DAG acyclicity** and a **single truncal root** (`CCF ~ 1.0`, 95% CI overlapping `1.0` across all patient biopsies).
     2. **CI-propagated sum condition & monotonicity** at every timepoint $t$ using $\sigma_{c,t} = (\text{CCF}_{c,t,\text{hi}} - \text{CCF}_{c,t,\text{lo}})/3.92$:
        $$\sum_{c \in \text{children}(p)} \text{CCF}_{c,t} \le \text{CCF}_{p,t} + 1.96 \sqrt{\sigma_{p,t}^2 + \sum_{c \in \text{children}(p)} \sigma_{c,t}^2}$$
     3. **Multi-timepoint crossing rule:** Forbid ancestor-descendant nesting between clusters $A$ and $B$ whenever `CCF_A(t1)_lo > CCF_B(t1)_hi` AND `CCF_B(t2)_lo > CCF_A(t2)_hi` across any two biopsies $(t_1, t_2)$ of that patient.
     4. **Topology support:** Require posterior/bootstrap edge support **`>= 0.80`** on all edges to report a unique tree; otherwise report all admissible topologies.

7. **Mutational Timing, Compositional-Safe Signatures, SCNA Masking & Patient-Blocked Multi-Omics:**
   - **WGD/CIN timing:** Use `GRITIC` with simulation-calibrated non-parsimony penalties and WGD-timing-matched uniform null distributions (`PMC7616501`).
   - **Compositional-safe mutational signatures (`COSMIC v3.4`):** Require `>= 50` SNVs (`>= 20` indels for `ID8`) per sample and cosine reconstruction similarity `>= 0.85` (`>= 0.90` preferred). Use `SigProfilerExtractor` (*de novo*, `n >= 20`) and `mSigAct` LRT with synthetic specificity & CI controls (`PMC11145171`). **Never** test pre- vs. post-RT shifts on relative signature percentages alone (compositional closure artifact): test **absolute mutations per callable Mb** plus CLR-transformed proportions or **negative-binomial count models with `offset(log(callable_Mb))` and `(1 | patient_id)` random intercepts**.
   - **Multi-omic & spatial coupling:** Define **SCNA-altered genes** explicitly as **`|log2R| > 0.30`**, **`CN_tot != round(ploidy)`**, OR **`CN_minor == 0` (LOH)**; mask or adjust these loci before RNA/chromatin testing (`PMC10264249` `scNOVA`) and confirm **null residual cis-CNV/expression correlation (`|Spearman rho| < 0.05` or `p > 0.05`)**. Enforce paired/patient-blocked tests (`Wilcoxon signed-rank`, `McNemar`, mixed effects `(1 | patient_id)`) for longitudinal/multi-region cohorts, and **patient-level pseudobulk + `Moran's I` / spatial mixed models** when coupling CNV clones to Visium/spatial transcriptomics (`PMC12994606`).

---

## 4. Mandatory Pre-Analysis Guardrails & Negative Controls

### Mandatory Pre-Flight & Negative Control Checklist
- [ ] **Identity, sex & contamination verified:** `Somalier` `IBS >= 0.85` same-patient, `max_cross_patient_ibs < 0.30`, `sex_concordant == True`, `CalculateContamination <= 2.0%` (hard stop `> 5.0%`), and `DeTiN` evaluated.
- [ ] **Negative control 1 — Per-sample diploid germline BAF, `dipLogR` & unsupervised clonal CCF calibration:** In *every* sample, `diploid_het_baf_median in [0.47, 0.53]`, `|dip_logr_delta| <= 0.10`, `baf_rmse <= 0.15`, `non_integer_cn_frac <= 0.25`, and unsupervised KDE clonal CCF mode on diploid-neutral/synonymous SNVs lies in `[0.90, 1.10]`.
- [ ] **Negative control 2 — Per-sample FFPE (`C>T`/`G>A`) & 8-oxoG (`G>T`/`C>A`) orientation audit:** Evaluated strictly per `sample_id` (no cohort pooling, no targeted-panel `n >= 20` skip).
- [ ] **Negative control 3 — Normal-vs-Normal (N-vs-N) empirical FP benchmark (Executable Gate):** Run exact calling/filtering pipeline on `>= 3` matched-chemistry N-vs-N pairs (including FFPE normals if profiling FFPE); require **`n_vs_n_fp_per_mb < 0.5`** (`< 0.1/Mb` target for matched T/N).
- [ ] **Negative control 4 — Reference spike-in / in-silico BAM-mixing benchmark (Executable Gate):** Validate caller + ASCN pipeline on a reference truth set (e.g., SEQC2 `HCC1395` diluted in silico to `20%` purity, plus FFPE reference when profiling FFPE); require **`spikein_sensitivity >= 0.85`** and **`spikein_precision >= 0.90`**.
- [ ] **Negative control 5 — `mSigAct` synthetic specificity & SCNA cis-null check (Executable Gates):** When reporting signature discoveries, require `mSigAct` synthetic false-positive rate **`< 0.05`** (`cosine_similarity >= 0.85`). When coupling somatic calls to transcriptomic/chromatin testing, verify masked/adjusted residual cis-CNV/expression correlation has **`|Spearman rho| < 0.05` or `p > 0.05`**.
- [ ] **Negative control 6 — Coverage-downsampling sensitivity check (`> 2x` depth asymmetry, Executable Gate):** Whenever paired pre-/post-RT or FFPE/frozen biopsies within a patient differ in mean deduplicated depth by `> 2.0x`, downsample the higher-depth BAM to match and verify **`>= 90%` Jaccard concordance** on clonal SNVs and invariant evolutionary/signature conclusions.

### Executable Enforcement (`verify.py` Contract & Hardened Audit Gates)
Every AI agent executing this skill **MUST** call `verify_somatic_calls` directly from `verify.py` (no `ImportError` swallowing) **AND** enforce every non-overrideable hardening assertion in `run_hardened_somatic_audit` below, halting immediately if any `CRITICAL` gate fails. All boolean provenance flags default to **`False`** and must be backed by verifiable quantitative columns.

| Gate Name | Severity | Hardened Rule Enforced (`verify.py` + Mandatory Anti-Bypass Contract) | Failure Remediation |
|---|---|---|---|
| `verify_py_base_contract` | **CRITICAL** | Direct `from verify import verify_somatic_calls` (no `ImportError` fallback), bridging `gnomad_popmax_af -> gnomad_af` and passing explicit boolean states | Fix import path / resolve every `CRITICAL` failure from `verify.py` |
| `sample_identity_sex_contam` | **CRITICAL** | Mandatory columns (`ibs_matched >= 0.85`, `max_cross_patient_ibs < 0.30`, `sex_concordant == True`, `contamination <= 0.05` [`WARN > 0.02`], `callable_mb > 0`, `mean_depth > 0`) | Quarantine swapped, sex-discordant, or contaminated BAMs |
| `germline_hotspot_and_chip` | **CRITICAL** | Zero non-hotspot variants with `gnomad_popmax_af >= 0.001`; tumor-only requires `pon_filtered=True`, `pon_n >= 40`, `germline_classifier_used=True`, `purecn_posterior_somatic >= 0.80`, and CHIP quarantine (`CCF < 0.25`); matched T/N screens `normal_alt >= 2` OR `normal_vaf >= 0.02` using exact $f_{\text{norm\_DNA}}$ binomial test (`p < 0.01`) | Apply `gnomAD v4` + hotspot whitelist, matched-kit PoN, `PureCN`, and exact $f_{\text{norm\_DNA}}$ CHIP triage |
| `per_sample_ffpe_oxog` | **CRITICAL** | Evaluated **per `sample_id`** (never pooled, no `n >= 20` skip): requires `f1r2_frac`; FFPE requires `orientation_filter_applied=True`; fails if `>= 2` low-VAF (`< 0.15`) `C>T`/`G>A` **or `G>T`/`C>A`** calls exceed `|f1r2_frac - 0.5| > 0.40` with rate `> 5%` (or single extreme call `> 0.45`), OR `C>T` low-VAF/clonal enrichment `> 2.0x` | Run `LearnReadOrientationModel` + `SOBDetector` per sample; audit FFPE & 8-oxoG strata |
| `ascn_fit_and_ploidy_bounds` | **CRITICAL** | Mandatory per-sample `purity in [0.20, 1.00]`, `ploidy in [1.4, 6.0]`, `diploid_het_baf_median in [0.47, 0.53]`, `baf_rmse <= 0.15`, `|dip_logr_delta| <= 0.10`, `non_integer_cn_frac <= 0.25` | Refit ASCN (`PURPLE`/`ASCAT v3`/`FACETS`/`PureCN`); exclude `< 20%` purity bulk samples |
| `ccf_multiplicity_kde_mode` | **CRITICAL** | Mandatory explicit `cn_norm` (validated against `chrom`/`sex`, never silently `2.0`), integer `cn_minor <= cn_tot // 2`, integer `multiplicity in [1, cn_tot - cn_minor]`, exact CCF formula (`< 0.02`), **per-sample** `< 5%` `CCF > 1.30`, and **unsupervised KDE clonal mode in `[0.90, 1.10]`** | Recompute integer multiplicity & sex-aware `cn_norm`; refit ASCN if KDE mode shifts |
| `per_patient_phylogeny_rules` | **CRITICAL** | Scoped **per `patient_id`**: rooted-DAG acyclicity, single truncal root (`CCF ~ 1.0`), `n_mutations >= 5`, **CI-propagated sum condition & monotonicity**, **multi-timepoint crossing rule**, and edge support `>= 0.80` for unique tree | Re-run `CONIPHER`/`Pairtree`; resolve branching vs. linear nesting; report all admissible trees |
| `longitudinal_betabinom_power` | **CRITICAL** | Requires `force_called=True`, comparator CN-loss quarantine (`comparator_cn_tot == 0` or LOH loss cannot be `"extinct"`), depth-scaled PoN `k_min`, Beta-Binomial power (`rho >= 0.01`, `CCF_target = min(1.0, ccf_partner)`) `>= 0.80`, and `downsample_jaccard >= 0.90` when within-patient depth ratio `> 2.0x` | Force-genotype union loci; relabel underpowered/LOH sites; verify downsampling concordance |
| `benchmarks_fdr_blocking_scna` | **CRITICAL** | Enforces executable `benchmark_qc` (`n_vs_n_pairs >= 3`, `n_vs_n_fp_per_mb < 0.5`, `spikein_sensitivity >= 0.85`, `spikein_precision >= 0.90`, `msigact_synthetic_fp_rate < 0.05` when signatures tested); exact BH-FDR (`< 1e-4`), `patient_blocked_test=True` when patients repeat, `scna_masked=True` + cis-null (`|rho| < 0.05` or `p > 0.05`) for multi-omic tests | Run N-vs-N, SEQC2 spike-in, and `mSigAct` benchmarks; enforce patient blocking & SCNA cis-null check |

**Required Executable Agent Audit Block (Run Before Finalizing Any Somatic/CNV/SV/Evolution Output):**
```python
from collections import deque
import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist, betabinom, binom, gaussian_kde
from statsmodels.stats.multitest import multipletests
from verify import verify_somatic_calls  # Direct import: never swallow ImportError

CHIP_GENES = {
    "DNMT3A", "TET2", "ASXL1", "PPM1D", "TP53", "CHEK2",
    "JAK2", "SF3B1", "SRSF2", "GNAS", "CBL", "BCOR", "IDH1", "IDH2",
}
MYELOID_CHIP_QUARANTINE = {"DNMT3A", "TET2", "ASXL1", "PPM1D", "JAK2", "SF3B1", "SRSF2"}

def _kde_clonal_mode(values: np.ndarray) -> float:
    vals = values[(values >= 0.50) & (values <= 1.50)]
    if len(vals) == 0:
        return float("nan")
    if len(vals) < 5 or float(np.std(vals)) < 1e-4:
        return float(np.median(vals))
    grid = np.linspace(0.50, 1.50, 201)
    return float(grid[int(np.argmax(gaussian_kde(vals)(grid)))])

def _depth_scaled_kmin(depth: int, pon_error_rate: float = 0.001, alpha: float = 0.01) -> int:
    k = 3
    while k < depth and (1.0 - float(binom.cdf(k - 1, depth, pon_error_rate))) >= alpha:
        k += 1
    return k

def run_hardened_somatic_audit(
    variants_df: pd.DataFrame,
    sample_qc_df: pd.DataFrame,
    benchmark_qc: dict,                     # Mandatory N-vs-N, spike-in & optional mSigAct benchmarks
    clusters_df: pd.DataFrame = None,
    tree_edges_by_patient: dict = None,     # {patient_id: [(parent_id, child_id, edge_support), ...]}
    stats_df: pd.DataFrame = None,
    calling_mode: str = "matched_tn",       # "matched_tn" or "tumor_only"
    pon_filtered: bool = False,
    pon_n: int = 0,
    germline_classifier_used: bool = False,
    purity_estimated: bool = False,
    orientation_filter_applied: bool = False,
    force_called: bool = False,
    patient_blocked_test: bool = False,
    scna_masked: bool = False,
    multiomic_cis_check: dict = None,       # {"spearman_rho": float, "p_value": float} when multi-omic stats_df passed
    signature_testing_claimed: bool = False,
    unique_tree_claimed: bool = True,
    hotspot_whitelist: set = None,          # set of (gene, hgvsp) or variant_id strings
    betabinom_rho: float = 0.01,
):
    failures, warnings = [], []
    hotspot_whitelist = hotspot_whitelist or set()

    # 1. Unified v1 verify.py base contract (never bypassed)
    maf_for_v1 = variants_df.copy()
    if "gnomad_af" not in maf_for_v1.columns and "gnomad_popmax_af" in maf_for_v1.columns:
        # Exclude curated hotspot-whitelisted variants from v1's raw gnomad_af check (triaged in Gate 3)
        maf_for_v1["gnomad_af"] = maf_for_v1["gnomad_popmax_af"]
        if "variant_id" in maf_for_v1.columns and hotspot_whitelist:
            maf_for_v1.loc[maf_for_v1["variant_id"].isin(hotspot_whitelist), "gnomad_af"] = 0.0
    has_ffpe = (
        "preservation_type" in sample_qc_df.columns
        and (sample_qc_df["preservation_type"].astype(str).str.upper() == "FFPE").any()
    )
    base = verify_somatic_calls(
        maf_df=maf_for_v1,
        matched_normal=(calling_mode == "matched_tn"),
        pon_filtered=pon_filtered,
        purity_estimated=purity_estimated,
        ffpe_cohort=bool(has_ffpe),
        ffpe_filter_applied=orientation_filter_applied,
    )
    failures.extend(
        g["message"] for g in base["gates"] if g["severity"] == "CRITICAL" and not g["passed"]
    )

    # 2. Mandatory sample-level identity, sex concordance, contamination, callable territory & ASCN gates
    req_qc = {
        "sample_id", "patient_id", "preservation_type", "sex", "sex_concordant",
        "purity", "ploidy", "contamination", "ibs_matched", "max_cross_patient_ibs",
        "diploid_het_baf_median", "baf_rmse", "dip_logr_delta", "non_integer_cn_frac",
        "callable_mb", "mean_depth",
    }
    missing_qc = req_qc - set(sample_qc_df.columns)
    if missing_qc:
        failures.append(f"CRITICAL sample_qc: missing mandatory columns {sorted(missing_qc)}.")
    else:
        if sample_qc_df["sample_id"].duplicated().any():
            failures.append("CRITICAL sample_identity: duplicated sample_id entries.")
        if (sample_qc_df["ibs_matched"] < 0.85).any():
            failures.append("CRITICAL sample_identity: sample(s) failed same-patient IBS >= 0.85.")
        if (sample_qc_df["max_cross_patient_ibs"] >= 0.30).any():
            failures.append("CRITICAL sample_identity: cross-patient IBS >= 0.30 (swap/contamination).")
        if (~sample_qc_df["sex_concordant"].astype(bool)).any():
            failures.append("CRITICAL sex_concordance: genetic sex contradicts clinical sex.")
        if (sample_qc_df["contamination"] > 0.05).any():
            failures.append("CRITICAL contamination: sample(s) exceed 5% cross-sample contamination.")
        if ((sample_qc_df["contamination"] > 0.02) & (sample_qc_df["contamination"] <= 0.05)).any():
            warnings.append("WARN contamination: sample(s) in 2–5% range; confirm contamination-aware filtering.")
        if (sample_qc_df["callable_mb"] <= 0).any() or (sample_qc_df["mean_depth"] <= 0).any():
            failures.append("CRITICAL callable_territory: non-positive callable_mb or mean_depth.")
        if not purity_estimated or (sample_qc_df["purity"] < 0.20).any():
            failures.append("CRITICAL ascn_purity: purity_estimated=False or purity < 0.20 for bulk CCF.")
        if ((sample_qc_df["ploidy"] < 1.4) | (sample_qc_df["ploidy"] > 6.0)).any():
            failures.append("CRITICAL ascn_ploidy: ploidy outside [1.4, 6.0].")
        if ((sample_qc_df["diploid_het_baf_median"] < 0.47) | (sample_qc_df["diploid_het_baf_median"] > 0.53)).any():
            failures.append("CRITICAL ascn_baf: diploid het BAF median outside [0.47, 0.53].")
        if (sample_qc_df["baf_rmse"] > 0.15).any():
            failures.append("CRITICAL ascn_fit: BAF-model RMSE > 0.15.")
        if (sample_qc_df["dip_logr_delta"].abs() > 0.10).any():
            failures.append("CRITICAL ascn_diplogr: |median(diploid_het_log2R) - dipLogR| > 0.10.")
        if (sample_qc_df["non_integer_cn_frac"] > 0.25).any():
            failures.append("CRITICAL ascn_integer_fit: >25% of autosomal length has |CN_raw - round(CN_raw)| > 0.25.")

    # 3. Mandatory variant columns, germline/hotspot whitelist, exact f_norm_DNA CHIP & tumor-only gates
    req_var = {
        "sample_id", "patient_id", "chrom", "pos", "ref", "alt", "gene",
        "vaf", "alt_reads", "depth", "f1r2_frac", "gnomad_popmax_af",
        "purity", "cn_tot", "cn_minor", "cn_norm", "multiplicity", "ccf", "consequence",
    }
    if calling_mode == "matched_tn":
        req_var |= {"normal_alt", "normal_depth", "normal_vaf"}
    elif calling_mode == "tumor_only":
        req_var |= {"purecn_posterior_somatic"}
    missing_var = req_var - set(variants_df.columns)
    if missing_var:
        failures.append(f"CRITICAL variants_schema: missing mandatory columns {sorted(missing_var)}.")
        assert False, "HARDENED SOMATIC AUDIT FAILED:\n- " + "\n- ".join(failures)

    is_whitelisted = (
        variants_df["variant_id"].isin(hotspot_whitelist)
        if "variant_id" in variants_df.columns
        else pd.Series(False, index=variants_df.index)
    )
    non_wl_germ = variants_df[(~is_whitelisted) & (variants_df["gnomad_popmax_af"].fillna(0.0) >= 0.001)]
    if len(non_wl_germ):
        failures.append(f"CRITICAL germline_hygiene: {len(non_wl_germ)} non-hotspot variant(s) with gnomAD popmax AF >= 0.001.")

    if calling_mode == "tumor_only":
        if not (pon_filtered and pon_n >= 40 and germline_classifier_used):
            failures.append("CRITICAL tumor_only_hygiene: requires PoN (n>=40) + PureCN germline classifier.")
        if (variants_df["purecn_posterior_somatic"] < 0.80).any():
            failures.append("CRITICAL tumor_only_hygiene: retained variant(s) with PureCN POSTERIOR.SOMATIC < 0.80.")
        quar = variants_df[variants_df["gene"].isin(MYELOID_CHIP_QUARANTINE) & (variants_df["ccf"] < 0.25)]
        if len(quar):
            failures.append(f"CRITICAL tumor_only_chip: {len(quar)} unquarantined low-CCF (<0.25) myeloid CHIP call(s).")
    else:
        chip_cand = variants_df[
            variants_df["gene"].isin(CHIP_GENES)
            & ((variants_df["normal_alt"] >= 2) | (variants_df["normal_vaf"] >= 0.02))
        ]
        n_chip_fail = 0
        for _, row in chip_cand.iterrows():
            nd, na = int(row["normal_depth"]), int(row["normal_alt"])
            p_blood_hi = 1.0 if na >= nd else float(beta_dist.ppf(0.975, na + 1, nd - na))
            f_norm_dna = ((1.0 - row["purity"]) * row["cn_norm"]) / (
                row["purity"] * row["cn_tot"] + (1.0 - row["purity"]) * row["cn_norm"]
            )
            p_chip_max = min(1.0, f_norm_dna * p_blood_hi)
            # One-sided exact binomial test: does tumor alt count significantly exceed leukocyte-infiltrate bound?
            p_enrich = 1.0 - float(binom.cdf(int(row["alt_reads"]) - 1, int(row["depth"]), max(p_chip_max, 1e-6)))
            if p_enrich >= 0.01:
                n_chip_fail += 1
        if n_chip_fail:
            failures.append(f"CRITICAL chip_contamination: {n_chip_fail} blood-matched CHIP call(s) failed f_norm_DNA enrichment (p<0.01).")

    # 4. Per-sample FFPE (C>T/G>A) & 8-oxoG (G>T/C>A) orientation gates (no sample-size skip, no pooling)
    qc_map = sample_qc_df.set_index("sample_id")
    for sid, sub in variants_df.groupby("sample_id"):
        pres = str(qc_map.loc[sid, "preservation_type"]).upper() if sid in qc_map.index else "UNKNOWN"
        if pres == "FFPE" and not orientation_filter_applied:
            failures.append(f"CRITICAL ffpe_artifact [{sid}]: FFPE sample lacks LearnReadOrientationModel/SOBDetector filtering.")
        for label, mask in [
            ("C>T/G>A", ((sub["ref"] == "C") & (sub["alt"] == "T")) | ((sub["ref"] == "G") & (sub["alt"] == "A"))),
            ("G>T/C>A", ((sub["ref"] == "G") & (sub["alt"] == "T")) | ((sub["ref"] == "C") & (sub["alt"] == "A"))),
        ]:
            low_sub = sub[mask & (sub["vaf"] < 0.15)]
            if len(low_sub) > 0:
                skewed = (np.abs(low_sub["f1r2_frac"] - 0.5) > 0.40)
                if (int(skewed.sum()) >= 2 and float(skewed.mean()) > 0.05) or (
                    len(low_sub) == 1 and float(np.abs(low_sub["f1r2_frac"].iloc[0] - 0.5)) > 0.45
                ):
                    failures.append(f"CRITICAL orientation_artifact [{sid}]: {label} low-VAF orientation skew ({int(skewed.sum())}/{len(low_sub)}).")
        ct_mask = ((sub["ref"] == "C") & (sub["alt"] == "T")) | ((sub["ref"] == "G") & (sub["alt"] == "A"))
        low_all, clonal_all = sub[sub["vaf"] < 0.15], sub[sub["vaf"] >= 0.20]
        n_low_ct = int((ct_mask & (sub["vaf"] < 0.15)).sum())
        if n_low_ct >= 2 and len(low_all) > 0 and len(clonal_all) > 0:
            low_frac = n_low_ct / len(low_all)
            clonal_frac = float((ct_mask & (sub["vaf"] >= 0.20)).sum()) / len(clonal_all)
            if clonal_frac > 0 and (low_frac / clonal_frac) > 2.0:
                failures.append(f"CRITICAL ffpe_artifact [{sid}]: low-VAF C>T enrichment {low_frac/clonal_frac:.2f}x (>2.0x vs clonal).")

    # 5. Integer CN/multiplicity bounds, explicit sex-aware cn_norm & per-sample unsupervised KDE clonal CCF mode
    if not (
        np.all(np.isclose(variants_df["cn_tot"], np.round(variants_df["cn_tot"])))
        and np.all(np.isclose(variants_df["cn_minor"], np.round(variants_df["cn_minor"])))
        and np.all(np.isclose(variants_df["multiplicity"], np.round(variants_df["multiplicity"])))
    ):
        failures.append("CRITICAL ccf_integer_bounds: cn_tot, cn_minor, and multiplicity must be integers.")
    cn_major = variants_df["cn_tot"] - variants_df["cn_minor"]
    if (variants_df["cn_minor"] < 0).any() or (variants_df["cn_minor"] > variants_df["cn_tot"] / 2.0 + 1e-6).any():
        failures.append("CRITICAL ccf_cn_bounds: cn_minor violates 0 <= cn_minor <= cn_tot / 2.")
    if ((variants_df["multiplicity"] < 1) | (variants_df["multiplicity"] > cn_major)).any():
        failures.append("CRITICAL ccf_multiplicity: multiplicity outside integer range [1, cn_tot - cn_minor].")

    # Validate male non-PAR X/Y cn_norm == 1 (never blindly 2.0)
    if "sex" in qc_map.columns:
        sex_series = variants_df["sample_id"].map(qc_map["sex"]).astype(str).str.upper()
        male_xy = sex_series.isin(["M", "MALE"]) & variants_df["chrom"].astype(str).str.upper().isin(["X", "CHRX", "Y", "CHRY"])
        if male_xy.any() and (variants_df.loc[male_xy, "cn_norm"] != 1).any():
            failures.append("CRITICAL sex_cn_norm: male X/Y variant(s) have cn_norm != 1 (2x CCF bias).")

    ccf_exp = (variants_df["vaf"] / (variants_df["purity"] * variants_df["multiplicity"])) * (
        variants_df["purity"] * variants_df["cn_tot"] + (1.0 - variants_df["purity"]) * variants_df["cn_norm"]
    )
    if float(np.max(np.abs(variants_df["ccf"] - ccf_exp))) >= 0.02:
        failures.append("CRITICAL ccf_formula: reported CCF diverges from multiplicity-aware ASCN formula (>=0.02).")

    for sid, sub in variants_df.groupby("sample_id"):
        non_kat = sub[~sub["is_kataegis"]] if "is_kataegis" in sub.columns else sub
        if float((non_kat["ccf"] > 1.30).mean()) >= 0.05:
            failures.append(f"CRITICAL ccf_bounds [{sid}]: >=5% of variants have unphysical CCF > 1.30.")
        dip_neut = non_kat[(non_kat["cn_tot"] == 2) & (non_kat["cn_minor"] == 1) & (non_kat["multiplicity"] == 1)]
        syn = non_kat[non_kat["consequence"].astype(str).str.contains("synonymous", case=False, na=False)]
        cal_pool = dip_neut if len(dip_neut) >= 15 else (syn if len(syn) >= 15 else non_kat)
        if len(cal_pool) < 15:
            warnings.append(f"WARN ccf_calibration [{sid}]: <15 calibration SNVs; KDE mode imprecise.")
        mode_ccf = _kde_clonal_mode(cal_pool["ccf"].values)
        if np.isnan(mode_ccf) or not (0.90 <= mode_ccf <= 1.10):
            failures.append(f"CRITICAL ccf_calibration [{sid}]: unsupervised KDE clonal mode={mode_ccf:.3f} outside [0.90, 1.10].")

    # 6. Per-patient phylogeny: rooted-DAG, single truncal root, CI-propagated sum condition & crossing rule
    if clusters_df is not None:
        req_cl = {"patient_id", "sample_id", "cluster_id", "ccf", "ccf_lo", "ccf_hi", "n_mutations"}
        if not req_cl.issubset(clusters_df.columns):
            failures.append(f"CRITICAL clusters_schema: missing {sorted(req_cl - set(clusters_df.columns))}.")
        else:
            if (clusters_df["n_mutations"] < 5).any():
                failures.append("CRITICAL cluster_support: bulk subclone declared with < 5 supporting mutations.")
            if tree_edges_by_patient:
                for pid, edges in tree_edges_by_patient.items():
                    p_cl = clusters_df[clusters_df["patient_id"] == pid]
                    nodes = set(p_cl["cluster_id"].unique())
                    children, parents = {n: [] for n in nodes}, {n: [] for n in nodes}
                    for edge in edges:
                        p_node, c_node = edge[0], edge[1]
                        edge_sup = edge[2] if len(edge) > 2 else 0.0
                        if unique_tree_claimed and edge_sup < 0.80:
                            failures.append(f"CRITICAL tree_support [{pid}]: edge ({p_node}->{c_node}) support={edge_sup:.2f} < 0.80.")
                        children.setdefault(p_node, []).append(c_node)
                        parents.setdefault(c_node, []).append(p_node)
                    roots = [n for n in nodes if len(parents[n]) == 0]
                    if len(roots) != 1 or any(len(parents[n]) > 1 for n in nodes):
                        failures.append(f"CRITICAL tree_topology [{pid}]: must be rooted tree with 1 truncal root (roots={roots}).")
                    else:
                        # BFS reachability verifies acyclicity & connectivity
                        seen, q = set(), deque(roots)
                        while q:
                            cur = q.popleft()
                            if cur in seen:
                                failures.append(f"CRITICAL tree_cycle [{pid}]: cycle detected at {cur}.")
                                break
                            seen.add(cur)
                            q.extend(children.get(cur, []))
                        if seen != nodes:
                            failures.append(f"CRITICAL tree_topology [{pid}]: disconnected/cyclic nodes {nodes - seen}.")
                        # Verify truncal root CCF ~ 1.0 across all patient samples
                        root_rows = p_cl[p_cl["cluster_id"] == roots[0]]
                        if ((root_rows["ccf_hi"] < 0.90) | (root_rows["ccf_lo"] > 1.10)).any():
                            failures.append(f"CRITICAL truncal_root [{pid}]: root {roots[0]} 95% CI excludes clonal [0.90, 1.10].")
                        # Ancestor reachability for crossing rule
                        ancestors = {n: set() for n in nodes}
                        for n in nodes:
                            q2 = deque(children.get(n, []))
                            while q2:
                                d = q2.popleft()
                                if n not in ancestors[d]:
                                    ancestors[d].add(n)
                                    q2.extend(children.get(d, []))
                        # CI-propagated sum condition & edge monotonicity per sample
                        for sid, grp in p_cl.groupby("sample_id"):
                            gmap = grp.set_index("cluster_id")
                            for p_node, kids in children.items():
                                if not kids or p_node not in gmap.index:
                                    continue
                                sig_p = (gmap.loc[p_node, "ccf_hi"] - gmap.loc[p_node, "ccf_lo"]) / 3.92
                                kid_ccfs = [gmap.loc[k, "ccf"] for k in kids if k in gmap.index]
                                kid_sigs = [(gmap.loc[k, "ccf_hi"] - gmap.loc[k, "ccf_lo"]) / 3.92 for k in kids if k in gmap.index]
                                slack = 1.96 * float(np.sqrt(sig_p ** 2 + sum(s ** 2 for s in kid_sigs)))
                                if sum(kid_ccfs) > float(gmap.loc[p_node, "ccf"]) + slack:
                                    failures.append(f"CRITICAL phylogeny_sum [{pid}/{sid}]: parent {p_node} violates CI-propagated sum condition.")
                        # Multi-timepoint crossing rule
                        sids = list(p_cl["sample_id"].unique())
                        for i in range(len(sids)):
                            for j in range(i + 1, len(sids)):
                                g1 = p_cl[p_cl["sample_id"] == sids[i]].set_index("cluster_id")
                                g2 = p_cl[p_cl["sample_id"] == sids[j]].set_index("cluster_id")
                                shared = list(set(g1.index) & set(g2.index))
                                for a in shared:
                                    for b in shared:
                                        if a == b:
                                            continue
                                        if (g1.loc[a, "ccf_lo"] > g1.loc[b, "ccf_hi"]) and (g2.loc[b, "ccf_lo"] > g2.loc[a, "ccf_hi"]):
                                            if (a in ancestors[b]) or (b in ancestors[a]):
                                                failures.append(f"CRITICAL crossing_rule [{pid}]: nested ({a}, {b}) cross with non-overlapping CIs across {sids[i]}/{sids[j]}.")

    # 7. Longitudinal force-calling, LOH quarantine, Beta-Binomial power & >2x depth downsampling
    is_longitudinal = "patient_id" in sample_qc_df.columns and sample_qc_df["patient_id"].duplicated().any()
    if is_longitudinal:
        if not force_called:
            failures.append("CRITICAL longitudinal_power: multi-timepoint cohorts require joint pileup force-calling.")
        for pid, p_qc in sample_qc_df.groupby("patient_id"):
            if len(p_qc) >= 2 and (p_qc["mean_depth"].max() / max(p_qc["mean_depth"].min(), 1e-6)) > 2.0:
                if float(benchmark_qc.get("downsample_jaccard", 0.0)) < 0.90:
                    failures.append(f"CRITICAL depth_asymmetry [{pid}]: >2x depth ratio requires downsample_jaccard >= 0.90.")
        req_long = {
            "evolution_label", "ccf_partner", "comparator_depth", "comparator_purity",
            "comparator_cn_tot", "comparator_cn_minor", "comparator_cn_norm", "comparator_multiplicity",
        }
        if not req_long.issubset(variants_df.columns):
            failures.append(f"CRITICAL longitudinal_schema: missing {sorted(req_long - set(variants_df.columns))}.")
        else:
            priv = variants_df[variants_df["evolution_label"].isin(["post_rt_de_novo", "de_novo", "extinct"])]
            n_loh_bad, n_under = 0, 0
            for _, r in priv.iterrows():
                if r["evolution_label"] == "extinct" and (r["comparator_cn_tot"] == 0 or r["comparator_multiplicity"] == 0 or r["comparator_cn_minor"] == 0):
                    n_loh_bad += 1
                    continue
                ccf_t = max(0.10, min(1.0, float(r["ccf_partner"])))
                p_exp = (r["comparator_purity"] * ccf_t * r["comparator_multiplicity"]) / (
                    r["comparator_purity"] * r["comparator_cn_tot"] + (1.0 - r["comparator_purity"]) * r["comparator_cn_norm"]
                )
                p_exp = float(np.clip(p_exp, 1e-6, 1.0 - 1e-6))
                d_comp = int(r["comparator_depth"])
                e_site = float(r["pon_error_rate"]) if "pon_error_rate" in r and pd.notna(r["pon_error_rate"]) else 0.001
                k_min = _depth_scaled_kmin(d_comp, max(e_site, 0.001), alpha=0.01)
                conc = (1.0 - betabinom_rho) / betabinom_rho
                power = 1.0 - float(betabinom.cdf(k_min - 1, d_comp, p_exp * conc, (1.0 - p_exp) * conc))
                if power < 0.80:
                    n_under += 1
            if n_loh_bad:
                failures.append(f"CRITICAL loh_quarantine: {n_loh_bad} 'extinct' call(s) occur at comparator CN=0/LOH (must be 'uninformative_cn_loss').")
            if n_under:
                failures.append(f"CRITICAL longitudinal_power: {n_under} 'de_novo'/'extinct' call(s) failed Beta-Binomial power >= 0.80.")

    # 8. Executable negative-control benchmarks (N-vs-N, SEQC2 spike-in, mSigAct specificity)
    if benchmark_qc.get("n_vs_n_pairs", 0) < 3 or benchmark_qc.get("n_vs_n_fp_per_mb", 99.0) >= 0.5:
        failures.append("CRITICAL benchmark_n_vs_n: require >=3 N-vs-N pairs with FP rate < 0.5 SNVs/Mb.")
    if benchmark_qc.get("spikein_sensitivity", 0.0) < 0.85 or benchmark_qc.get("spikein_precision", 0.0) < 0.90:
        failures.append("CRITICAL benchmark_spikein: require 20%-purity spike-in sensitivity >= 0.85 & precision >= 0.90.")
    if signature_testing_claimed:
        if benchmark_qc.get("msigact_synthetic_fp_rate", 1.0) >= 0.05 or benchmark_qc.get("signature_cosine_min", 0.0) < 0.85:
            failures.append("CRITICAL benchmark_signatures: require mSigAct synthetic FP < 0.05 and cosine >= 0.85.")

    # 9. Downstream statistical BH-FDR, patient-level blocking & SCNA masking cis-null verification
    if stats_df is not None:
        if is_longitudinal and not patient_blocked_test:
            failures.append("CRITICAL pseudoreplication: repeated patients require patient_blocked_test=True.")
        fdr_col = "fdr" if "fdr" in stats_df.columns else ("padj" if "padj" in stats_df.columns else None)
        if fdr_col is None or "p_value" not in stats_df.columns:
            failures.append("CRITICAL multiple_testing_fdr: stats_df requires 'p_value' and 'fdr'/'padj'.")
        else:
            valid = stats_df[["p_value", fdr_col]].dropna()
            bh_exp = multipletests(valid["p_value"].values, method="fdr_bh")[1]
            if float(np.max(np.abs(valid[fdr_col].values - bh_exp))) >= 1e-4:
                failures.append("CRITICAL multiple_testing_fdr: reported FDR diverges from exact BH-FDR (>=1e-4).")
        if multiomic_cis_check is not None:
            if not scna_masked:
                failures.append("CRITICAL scna_masking: multi-omic tests require scna_masked=True.")
            rho = abs(float(multiomic_cis_check.get("spearman_rho", 1.0)))
            pval = float(multiomic_cis_check.get("p_value", 0.0))
            if not (rho < 0.05 or pval > 0.05):
                failures.append(f"CRITICAL scna_cis_null: residual cis-CNV/expression correlation (|rho|={rho:.3f}, p={pval:.3g}).")

    assert not failures, "HARDENED SOMATIC/CNV/CLONAL AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings, "base_audit": base}
```

---

## 5. Radiation Oncology & Clinical Edge Cases

1. **Post-RT Low Purity, Necrosis & Fibrotic Desmoplasia:** Curative or neoadjuvant RT destroys tumor cellularity and induces stromal fibrosis and immune infiltration, routinely driving post-RT biopsy purity below `20%` (`5–15%`).
   - **Required rule:** Never run bulk `PyClone-VI` or claim clonal extinction when post-RT `purity < 0.20` without deep UMI/duplex targeted validation (`>= 1,000x` unique depth), laser-capture microdissection, or single-cell profiling (`Numbat`/`sitka`). Quarantine comparator loci with homozygous deletion (`CN_tot == 0`) or LOH loss as `"uninformative_cn_loss"`, and report Beta-Binomial detection power (`rho >= 0.01`) for every absent pre-RT clone.
2. **Radiation-Induced Mutational & SV Signatures (`ID8` / Balanced Inversions / Chromothripsis) vs. Clonal Selection:** Ionizing radiation generates DSBs repaired by NHEJ, leaving **COSMIC `ID8`** deletions (`>= 5 bp`, `0–1 bp` microhomology), **balanced inversions**, and **chromothripsis**—not an acute burst of clonal SNVs immediately post-RT.
   - **Required rule:** Always pair WGS SNV/indel analysis with SV/chromothripsis calling (`GRIDSS2`/`PURPLE`/`LINX` + `ShatterSeek`/`JaBbA`). Distinguish *selection of pre-existing resistant subclones* (detected via force-calling in pre-RT) from *de novo RT-induced mutations* (requiring post-RT clonal expansion to reach bulk VAF `>= 5%`). Never compare *relative* signature percentages across pre-/post-RT; test **absolute mutations per callable Mb** or NB count models with `offset(log(callable_Mb))` and `(1 | patient_id)`.
3. **Age- and Therapy-Related CHIP (`PPM1D`, `TP53`, `CHEK2`, `DNMT3A`) in Older RT Patients:** Elderly and previously chemo/RT-treated patients carry `5–25%` blood CHIP prevalence enriched for `PPM1D`, `TP53`, and `CHEK2`.
   - **Required rule:** Trigger CHIP triage at **`normal_alt >= 2`** (even if `normal_vaf < 0.02`), use exact **$f_{\text{norm\_DNA}}$** (not `(1 - alpha)`, which errs by `1.5x` in WGD tumors) with a one-sided binomial enrichment test (`p < 0.01`), exempt curated hotspots from blind `gnomAD` deletion via a somatic hotspot whitelist, and quarantine low-CCF (`< 0.25`) myeloid CHIP calls in tumor-only samples.
4. **Asymmetric Preservation (FFPE Pre-RT Biopsy vs. Fresh-Frozen Post-RT Resection):** Pairing archival FFPE cores with fresh-frozen resections introduces both `C>T` deamination artifacts and lower effective callable territory in FFPE.
   - **Required rule:** Enforce identical per-sample `LearnReadOrientationModel` + `SOBDetector` filtering (`C>T`/`G>A` and `G>T`/`C>A`), compute per-sample `callable_mb`, and whenever pre-/post-RT depths differ by `> 2.0x`, run a BAM-downsampling sensitivity check requiring **`>= 90%` Jaccard concordance** on clonal SNVs.
5. **Spatial Sampling Bias & Multi-Region/Spatial Multi-Omic Coupling:** A single core biopsy samples `< 1%` of a solid tumor; apparent pre-/post-RT "clonal sweeps" may reflect baseline spatial heterogeneity.
   - **Required rule:** Qualify single-region longitudinal comparisons as spatially confounded; separate truly truncal (`CCF ~ 1.0` across baseline regions) from spatially private clones. When integrating somatic CNV subclones (`Numbat`/`sitka`) with Visium/spatial transcriptomics (`CellCharter`/`Squidpy`, `PMC12994606`), aggregate to **patient-level pseudobulk** and test spatial autocorrelation (`Moran's I` / spatial mixed models) rather than spot-level Wilcoxon tests.
6. **Whole-Genome Doubling (WGD), Chromosomal Instability (CIN) & Radioresistance:** WGD buffers lethal radiation-induced deletions and alters ploidy between primary and recurrent tumors.
   - **Required rule:** Resolve ambiguous diploid/WGD fits (`|delta_logLik| < 10`) using the `2.0 +/- 0.15x` pre-WGD `m = 2` SNV VAF peak in `2+2`/`2+0` segments, normalize post-WGD gain rates against WGD-timing-matched uniform nulls (`PMC7616501` `GRITIC`), and stratify diploid vs. WGD tumors in SCNA-burden analyses.
7. **Second Malignancies & Polyclonal Normal-Tissue Footprints:** Following `PMC11145171`, detecting therapy-induced footprints in normal tissues or small-`n` radiation-induced sarcomas requires `>= 120x` WGS or UMI duplex sequencing (`TwinStrand`) paired with `mSigAct` LRT synthetic specificity controls (`< 5%` FP) and explicit small-`n` caveats (`n < 10`).

---

## 6. Publication Figure & Methods Reporting Checklist

Before submitting any manuscript, figure, or supplementary table, verify every item below:

- [ ] **Complete Calling & Parameter Disclosure (Main Methods):** State `GRCh38`, aligner/recalibration (noting DRAGEN/STR vs. legacy `BQSR`), SNV/indel consensus (`Mutect2` + `DeepSomatic`/`Sage`), WGS SV/chromothripsis pipeline (`GRIDSS2`/`PURPLE`/`LINX`, `ShatterSeek`/`JaBbA`), PoN size/chemistry, `gnomAD v4` `AF_popmax < 0.001` + somatic hotspot whitelist, FFPE/8-oxoG filter thresholds, ASCN parameters, and tree-inference parameters (closing deferral gaps noted in `PMC11145171` & `PMC12994606`).
- [ ] **Mandatory Per-Sample QC Table:** Report `patient_id`, `timepoint`, `preservation_type`, `sex` + `Somalier` `sex_concordant`, sequencing assay, mean deduplicated depth, **per-sample `callable_mb`**, `Somalier` matched & max cross-patient IBS, `CalculateContamination` %, `DeTiN` TiN, `purity`, `ploidy`, `WGD`, `dip_logr_delta`, `diploid_het_baf_median`, `baf_rmse`, `non_integer_cn_frac`, and unsupervised KDE `clonal_ccf_mode`.
- [ ] **ASCN, SV & Chromothripsis Diagnostic Figures:** Show genome-wide log2R, BAF, and integer major/minor CN tracks with $\alpha$, $\psi$, WGD, and BAF residuals; for WGS RadOnc cohorts, include Circos / `LINX` / `ShatterSeek` / `JaBbA` panels annotating balanced inversions, NHEJ microhomology (`0–1 bp`), and chromothripsis criteria.
- [ ] **Longitudinal 2D CCF Plot with Beta-Binomial Power & LOH Overlay:** Plot `CCF_pre` vs. `CCF_post` with 95% CIs, color-coded by `PyClone-VI` cluster, explicitly distinguishing Beta-Binomial power-verified (`>= 80%`) *de novo*/extinct clones from shaded `"uninformative_low_power"` and `"uninformative_cn_loss"` (CN=0/LOH) loci.
- [ ] **Per-Patient Validated Clonal Phylogeny:** Show `CONIPHER`/`Pairtree`/`Orchard`/`sitka` trees with exact posterior edge support (`>= 0.80` for unique topology; all admissible trees enumerated otherwise), confirming rooted-DAG structure, CI-propagated sum condition, and multi-timepoint crossing rule.
- [ ] **Benchmarks, Compositional-Safe Signatures & Multi-Omic Hygiene:** Report N-vs-N FP rate (`< 0.5/Mb`), 20%-purity spike-in (`HCC1395`) sensitivity/precision, `> 2x` depth downsampling Jaccard (`>= 90%`), per-sample FFPE/8-oxoG F1R2/F2R1 balance, **absolute mutations per callable Mb** + CLR/NB `offset(log(callable_Mb))` + `mSigAct` synthetic specificity (`< 5%`), `GISTIC2.0` recurrence, patient-blocked tests, `Moran's I` for spatial coupling, and SCNA-masked cis-null confirmation (`|rho| < 0.05` or `p > 0.05`).
- [ ] **Code, Container & Data Availability:** Deposit filtered somatic MAF/VCF, SV BEDPE, ASCN segment tables, clone assignments, and containerized scripts to `dbGaP`/`EGA`/`Zenodo`/`GitHub` with persistent DOI (closing the **16.1%** corpus code/data gap).

---

## 7. Red-Team Hardening Notes

- **Audit Contract & Anti-Bypass Fixes (Directive 1):** Unified `SKILL.md` directly with `verify.py::verify_somatic_calls` (removing `ImportError` swallowing), flipped all honor-system boolean flags to `False`, made identity/sex/ASCN/orientation/`cn_norm` columns mandatory, added per-sample `G>T`/`C>A` (8-oxoG) checks without targeted-panel sample-size skips, enforced integer `multiplicity in [1, cn_tot - cn_minor]`, and replaced agent-supplied `is_clonal` flags with per-sample unsupervised KDE clonal-mode verification.
- **Biostatistical & Biological Corrections (Directives 2–3):** Upgraded longitudinal power to Beta-Binomial (`rho >= 0.01`) with depth-scaled PoN `k_min`, comparator-specific `multiplicity`, and CN=0/LOH quarantine; replaced `(1 - alpha)` CHIP heuristics with exact $f_{\text{norm\_DNA}}$ binomial testing triggered at `normal_alt >= 2` plus somatic hotspot whitelisting and tumor-only CHIP quarantine; enforced per-patient rooted-DAG, CI-propagated sum-condition, and multi-timepoint crossing-rule checks; added patient-level blocking, spatial `Moran's I` pseudobulk rules, per-sample `callable_mb` normalization, compositional-safe absolute/NB signature modeling, and `GISTIC2.0` genomic-autocorrelation control.
- **Quantitative Thresholds, Modern Tools & Provenance (Directives 4–5):** Replaced all vague cutoffs (`dipLogR <= 0.10`, WGD `|delta_logLik| < 10` tie-break, `non_integer_cn_frac <= 0.25`, `>= 0.80` edge support, SCNA cis-null `|rho| < 0.05`, `>= 90%` downsampling Jaccard), promoted N-vs-N, SEQC2 spike-in, and `mSigAct` synthetic specificity into executable gates, modernized 2026 callers (`DeepSomatic`/`Sage`, `PURPLE`/`ASCAT v3`, DRAGEN/STR recalibration, `GRIDSS2`/`LINX`/`ShatterSeek`/`JaBbA` WGS SV/chromothripsis), and corrected primary vs. Preview provenance (`PMC7617125` vs. Salehi et al. `PMID: 34163070` / `PMC8396073` and `PMC10264249` 2023 print date).
