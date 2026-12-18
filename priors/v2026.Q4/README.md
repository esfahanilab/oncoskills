# OncoSkills Empirical-Bayes Priors Release (`v2026.Q4`)

- **Package Version:** `oncoskills 2026.4.0`
- **Training Corpus:** `N = 12,813` flagship cancer research manuscripts (21 journals, 2010–2026; strictly disjoint from the frozen 100-paper evaluation cohort)
- **Recency Decay:** Exponential decay `lambda = 0.32` / year (2.17-year half-life, Kish effective-sample-size normalized)
- **Conjugate Hyperprior:** `Beta(1.0, 2.0)`
- **License:** Apache 2.0 (code & model parameters) / CC-BY-4.0 (tabular summaries)
- **Copyright & Privacy Guarantee:** Contains **zero** copyrighted article full text, abstracts, or Methods excerpts, and **zero** patient data or protected health information (PHI).

## Included Files

1. **`bayes_priors_2026q4.json`** — Complete, pure-stdlib runtime Empirical-Bayes router artifact (Beta–Binomial setting priors, multinomial setting classifier, 5-fold out-of-fold Platt-calibrated text-LLR weights, and era trajectories for all 17 canonical OncoSkills).
2. **`skill_priors_by_setting.csv`** — Tidy machine-readable table of conjugate Beta–Binomial parameters (`beta_alpha`, `beta_beta`, `effective_n`, `prior_mean`, `ci95_low`, `ci95_high`) across all 17 skills × (Overall + 5 study settings: Clinical, Translational, Pre-Clinical, Basic Science, Computational).
3. **`skill_text_llr_top_tokens.csv`** — Top 25 positive and top 10 negative calibrated TF-IDF log-likelihood tokens per skill plus 1D Platt `slope` and `llr_offset` for full interpretability.
4. **`corpus_pmcid_manifest.csv.gz`** — Copyright-clean index of all `12,813` training PMCIDs (`pmcid`, `journal`, `year`, `study_setting`, and 6 binary semantic rigor indicators). Researchers can legally re-harvest source XMLs directly from PubMed Central / AWS Open Data using `oncoskills_10k/stage1_pmc_bulk_collector.py`.
5. **`SHA256SUMS.txt`** — Cryptographic checksums for archival verification.

## Quick Python Usage

```python
import json
from oncoskills.bayes_router import EmpiricalBayesRouter

# Inspect conjugate priors directly
priors = json.load(open("bayes_priors_2026q4.json"))
print(priors["priors_by_setting"]["Clinical"]["survival-competing-risks-radonc"])

# Or pass a custom/subspecialty-updated prior JSON directly into the router
router = EmpiricalBayesRouter(artifact_path="bayes_priors_2026q4.json")
decision = router.route(text="Early detection cfDNA EM-seq lung cancer classifier", certainty_mode="translational")
print(decision.active_skills)
```
