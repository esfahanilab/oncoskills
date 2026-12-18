---
name: sc-spatial-competing-risks-landmark
description: Cross-modality OncoSkill transferring Clinical Trial Fine-Gray competing-risks subdistribution hazards, Aalen-Johansen Cumulative Incidence Functions (CIF), and explicit landmark survival modeling into translational scRNA-seq and Spatial Transcriptomics outcome studies. Eliminates immortal-time bias from on-treatment/post-RT biopsies, naive 1-KM overestimation under competing non-cancer mortality, and simplex-closure collinearity when modeling cell-type/niche proportions (enforcing CLR/scCODA transforms before multivariable regression).
version: "1.0.0"
empirical_basis: "N=8,584 Flagship Corpus Cross-Modality Transfer Scout (Clinical Trials -> scRNA-seq/Spatial, Feasibility 9.0/10, Pure Target Adoption 0.0%)"
verifier: verify.py
---

# Competing-Risks & Landmark Survival for scRNA-seq & Spatial Biomarkers

**Library:** `OncoSkills` (Esfahani Lab, Stanford Radiation Oncology)  
**Cross-Modality Origin:** Clinical Oncology Competing-Risks (`Fine-Gray`/`Aalen-Johansen`) & Landmark Survival (4.3% pure Clinical) $\rightarrow$ **scRNA-seq & Spatial Transcriptomics** (0.0% pure adoption across 8,584 flagship papers, 2010–2026).

---

## 1. Biophysical & Statistical Principle
Translational single-cell and spatial studies linking immune-cell abundances or spatial niches to clinical recurrence/local failure routinely commit three fatal errors:
1. **Immortal-Time Bias:** Patients who undergo an on-treatment or post-radiotherapy biopsy MUST survive event-free until biopsy acquisition time $t_0$. Measuring survival from diagnosis ($t=0$) rather than landmarking at $t_0$ artificially inflates survival for biopsied responders.
2. **Competing-Risks Overestimation:** In Radiation Oncology and elderly cancer cohorts, non-cancer death or distant metastasis competes with local recurrence. Treating competing deaths as independent censoring (`1 - KM`) systematically overestimates cumulative recurrence incidence.
3. **Simplex-Closure Collinearity:** Cell-type or niche fractions per patient sum to `1.0` ($\sum_k p_{i,k} = 1$). Entering all raw proportions directly into a Cox/Fine-Gray model induces exact multicollinearity and unstable inverted hazard ratios.

---

## 2. Mandatory Hard-Stop Rigor Gates (Enforced by `verify.py`)
1. **Landmarking & Zero Immortal-Time Bias (`CRITICAL`):** For on-treatment or post-intervention scRNA/spatial biopsies (`biopsy_time > 0`), survival clock MUST start at the landmark time $t_0$ and ZERO included patients may have an event or censoring timestamp earlier than $t_0$.
2. **Competing-Risks Estimator Gate (`CRITICAL`):** Whenever competing events account for `>= 10%` of total events (or `>= 5%` of cohort), naive Kaplan-Meier (`1 - KM`) is blocked; MUST report **Aalen-Johansen CIF** + **Fine-Gray subdistribution HR** (alongside cause-specific Cox HR for etiological interpretation).
3. **Compositional Simplex Transform Gate (`CRITICAL`):** Raw cell-type/niche proportions summing to `1.0` MUST NOT be passed simultaneously into regression without **Centered Log-Ratio (CLR)**, **ILR**, or explicit reference-category omission (`scCODA`/compositional basis).
4. **Events-Per-Variable (EPV) Adequacy (`MAJOR`):** Maintain `>= 10` primary events per regression degree of freedom (or apply ridge/LASSO penalization inside patient-grouped CV when `EPV < 10`).

---

## 3. Setting & Organism Boundaries
- **Clinical / Translational Human Cohorts:** On-treatment ICI biopsies, pre/post-RT tissue profiling, longitudinal relapse cohorts.
- **Pre-Clinical Mouse Survival:** Apply competing-risks when non-tumor endpoints (radiation toxicity, euthanasia for weight loss/ulceration unrelated to tumor burden) exceed 10% of animals.
- **Do NOT Use When:** Endpoint is pure all-cause Overall Survival (OS) with strictly pre-treatment baseline biopsies and zero competing events (route to `survival-competing-risks-radonc` standard Cox/RMST path).
