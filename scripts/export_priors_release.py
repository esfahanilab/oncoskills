#!/usr/bin/env python3
"""Export a copyright-clean, zero-PHI, Zenodo-ready public release of the OncoSkills
Empirical-Bayes priors (oncoskills_priors_release/v2026.Q4/).

Exports ONLY aggregate statistical parameters and copyright-clean PMCID metadata:
  1. bayes_priors_2026q4.json       - Exact 145 KB runtime Empirical-Bayes router artifact
  2. skill_priors_by_setting.csv    - Tidy 17 x (overall + 5 settings) conjugate Beta-Binomial table (alpha, beta, mean, 95% CI)
  3. skill_text_llr_top_tokens.csv  - Top calibrated positive/negative text-LLR vocabulary weights per skill
  4. corpus_pmcid_manifest.csv.gz   - Copyright-clean 12,813-paper PMCID manifest (PMCID, journal, year, setting, binary rigor flags; ZERO full text/abstracts)
  5. SHA256SUMS.txt                 - Cryptographic verification manifest
  6. README.md                      - Zenodo / Nature Methods data card & loading examples
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
PKG_SRC = ROOT / "oncoskills_pkg" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from oncoskills import CANONICAL_METADATA, __version__
from oncoskills.bayes_router import ARTIFACT_PATH

DATA_DIR = ROOT / "oncoskills_10k" / "data"
OUT_DIR = ROOT / "oncoskills_priors_release" / "v2026.Q4"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def export_priors_release() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    priors = json.loads(ARTIFACT_PATH.read_text(encoding="utf-8"))
    all_skills = priors["core_skills"] + priors["transfer_skills"]
    settings = priors["settings"]

    # 1. Exact runtime JSON artifact
    dst_json = OUT_DIR / ARTIFACT_PATH.name
    shutil.copy2(ARTIFACT_PATH, dst_json)

    # 2. Tidy CSV of conjugate Beta-Binomial priors (Overall + 5 settings)
    csv_priors = OUT_DIR / "skill_priors_by_setting.csv"
    with open(csv_priors, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "skill_slug",
            "tier",
            "domain_summary",
            "setting",
            "beta_alpha",
            "beta_beta",
            "effective_n",
            "prior_mean",
            "ci95_low",
            "ci95_high",
        ])
        for sk in all_skills:
            tier, summary = CANONICAL_METADATA.get(sk, ("Core", sk))
            # Overall prior
            ov = priors["priors_overall"][sk]
            a, b = float(ov["alpha"]), float(ov["beta"])
            ci = ov["ci95"]
            w.writerow([sk, tier, summary, "Overall", f"{a:.4f}", f"{b:.4f}", f"{a + b:.2f}", f"{ov['mean']:.6f}", f"{ci[0]:.6f}", f"{ci[1]:.6f}"])
            # Setting-stratified priors
            for st in settings:
                ent = priors["priors_by_setting"][st][sk]
                a, b = float(ent["alpha"]), float(ent["beta"])
                ci = ent["ci95"]
                w.writerow([sk, tier, summary, st, f"{a:.4f}", f"{b:.4f}", f"{a + b:.2f}", f"{ent['mean']:.6f}", f"{ci[0]:.6f}", f"{ci[1]:.6f}"])

    # 3. Interpretable calibrated text-LLR top vocabulary tokens per skill
    csv_tokens = OUT_DIR / "skill_text_llr_top_tokens.csv"
    with open(csv_tokens, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["skill_slug", "platt_slope", "llr_offset", "direction", "rank", "token", "weight"])
        for sk in all_skills:
            tm = priors["skill_text_models"][sk]
            slope = float(tm["slope"])
            offset = float(tm["llr_offset"])
            weights = list(tm["weights"].items())
            pos = sorted([kv for kv in weights if kv[1] > 0], key=lambda kv: -kv[1])[:25]
            neg = sorted([kv for kv in weights if kv[1] < 0], key=lambda kv: kv[1])[:10]
            for rank, (tok, wt) in enumerate(pos, start=1):
                w.writerow([sk, f"{slope:.6f}", f"{offset:.6f}", "positive", rank, tok, f"{wt:.6f}"])
            for rank, (tok, wt) in enumerate(neg, start=1):
                w.writerow([sk, f"{slope:.6f}", f"{offset:.6f}", "negative", rank, tok, f"{wt:.6f}"])

    # 4. Copyright-clean 12,813-paper PMCID manifest (ZERO full text, ZERO abstracts, ZERO Methods text)
    meta_by_pmcid: Dict[str, Dict[str, Any]] = {}
    with gzip.open(DATA_DIR / "corpus_10k.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            meta_by_pmcid[str(r["pmcid"])] = {"journal": r["journal"], "year": int(r["year"])}

    manifest_gz = OUT_DIR / "corpus_pmcid_manifest.csv.gz"
    rigor_cols = ["fdr", "batch_correction", "cross_validation", "external_validation", "ph_or_competing_risks", "code_or_data_avail"]
    n_manifest = 0
    with gzip.open(manifest_gz, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pmcid", "journal", "year", "study_setting", *rigor_cols])
        with open(DATA_DIR / "tierB_gpt_oss_120b.jsonl", "r", encoding="utf-8") as tf:
            for line in tf:
                rec = json.loads(line)
                pmcid = str(rec.get("pmcid", ""))
                if pmcid not in meta_by_pmcid:
                    continue
                ext = rec.get("extracted") or {}
                rig = ext.get("statistical_rigor") or {}
                w.writerow([
                    pmcid,
                    meta_by_pmcid[pmcid]["journal"],
                    meta_by_pmcid[pmcid]["year"],
                    ext.get("study_setting", ""),
                    *[1 if bool(rig.get(c)) else 0 for c in rigor_cols],
                ])
                n_manifest += 1

    # 5. Zenodo / Nature Methods README data card
    readme_txt = f"""# OncoSkills Empirical-Bayes Priors Release (`v2026.Q4`)

- **Package Version:** `oncoskills {__version__}`
- **Training Corpus:** `N = {priors['training_corpus_n']:,}` flagship cancer research manuscripts (21 journals, 2010–2026; strictly disjoint from the frozen 100-paper evaluation cohort)
- **Recency Decay:** Exponential decay `lambda = {priors['recency_lambda']}` / year (2.17-year half-life, Kish effective-sample-size normalized)
- **Conjugate Hyperprior:** `Beta({priors['hyperprior_beta'][0]}, {priors['hyperprior_beta'][1]})`
- **License:** Apache 2.0 (code & model parameters) / CC-BY-4.0 (tabular summaries)
- **Copyright & Privacy Guarantee:** Contains **zero** copyrighted article full text, abstracts, or Methods excerpts, and **zero** patient data or protected health information (PHI).

## Included Files

1. **`bayes_priors_2026q4.json`** — Complete, pure-stdlib runtime Empirical-Bayes router artifact (Beta–Binomial setting priors, multinomial setting classifier, 5-fold out-of-fold Platt-calibrated text-LLR weights, and era trajectories for all 17 canonical OncoSkills).
2. **`skill_priors_by_setting.csv`** — Tidy machine-readable table of conjugate Beta–Binomial parameters (`beta_alpha`, `beta_beta`, `effective_n`, `prior_mean`, `ci95_low`, `ci95_high`) across all 17 skills × (Overall + 5 study settings: Clinical, Translational, Pre-Clinical, Basic Science, Computational).
3. **`skill_text_llr_top_tokens.csv`** — Top 25 positive and top 10 negative calibrated TF-IDF log-likelihood tokens per skill plus 1D Platt `slope` and `llr_offset` for full interpretability.
4. **`corpus_pmcid_manifest.csv.gz`** — Copyright-clean index of all `{n_manifest:,}` training PMCIDs (`pmcid`, `journal`, `year`, `study_setting`, and 6 binary semantic rigor indicators). Researchers can legally re-harvest source XMLs directly from PubMed Central / AWS Open Data using `oncoskills_10k/stage1_pmc_bulk_collector.py`.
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
"""
    readme_path = OUT_DIR / "README.md"
    readme_path.write_text(readme_txt, encoding="utf-8")

    # 6. SHA256SUMS.txt
    files_to_hash = [dst_json, csv_priors, csv_tokens, manifest_gz, readme_path]
    sums_lines = [f"{_sha256(p)}  {p.name}" for p in files_to_hash]
    (OUT_DIR / "SHA256SUMS.txt").write_text("\n".join(sums_lines) + "\n", encoding="utf-8")

    print(f"Exported Zenodo-ready prior release -> {OUT_DIR}")
    for p in files_to_hash + [OUT_DIR / "SHA256SUMS.txt"]:
        print(f"  {p.name:32s} : {p.stat().st_size / 1024:7.1f} KB")
    print(f"  PMCID manifest rows              : {n_manifest:,}")


if __name__ == "__main__":
    export_priors_release()
