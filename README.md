# OncoSkills & OncoGuard (`v2026.Q4`)

**Empirical-Bayes domain skills, executable statistical guardrails, and deterministic preflight verification for AI-assisted computational oncology.**

Developed by the Esfahani Lab, Department of Radiation Oncology, Stanford University School of Medicine.

- **Web Portal (100% Browser-Local, Zero PHI Egress):** `https://oncoskills.stanford.edu` (static bundle in [`docs/`](docs/))
- **Open Data Community Archive (`14.44 MB`, 11 SHA-256 verified archives):** `https://oncoskills.stanford.edu/#opendata` ([`docs/open_data/`](docs/open_data/))
- **Empirical Priors Release (`v2026.Q4`):** [`priors/v2026.Q4/`](priors/v2026.Q4/)
- **Python Package (`oncoskills` + `oncoguard` + MCP server):** [`src/`](src/)

---

## Overview

General-purpose LLMs and coding agents write syntactically valid Python and R pipelines in seconds, yet clean execution (`exit 0`) routinely hides silent methodological failures: patient-level data leakage across cross-validation folds, single-cell donor pseudoreplication, naive `1 - KM` mortality overestimation under competing risks, unadjusted pre-analytical batch/tube confounding, FFPE C>T strand-bias artifacts, and immortal-time bias.

- **OncoSkills (`oncoskills`)** provides **17 empirically derived, recency-weighted executable skills** (14 core computational oncology domains + 3 biophysically audited cross-modality transfers) grounded in **12,813 flagship cancer manuscripts across 21 journals (2010–2026)** (validated against **679 full-length flagship PDFs** across nine Clinical, Translational, and Basic/Methods journals, **500 out-of-training open peer-review files** across four publishers including 118 untouched bioRxiv/medRxiv Version 1 preprints, and a **6-judge blinded human evaluation** across five real-patient oncology projects). Each skill pairs a setting- and organism-stratified `SKILL.md` protocol with a deterministic Python verifier (`verify.py`) and an adversarial planted-trap unit suite (**62/62** traps blocked).
- **OncoGuard (`oncoguard`)** provides a zero-dependency, ground-truth-free three-tier structural preflight gate (`HARD_ERROR`, `CONTEXT_DEPENDENT`, `ADVISORY_DIAGNOSTIC`) that inspects raw multi-table cohort schemas and candidate scripts before execution.
- **Browser-Local Studio (`docs/index.html`)** runs a two-stage browser-local ONNX neural router (`Xenova/bge-small-en-v1.5` INT8 + `Xenova/deberta-v3-base-tasksource-nli` FP16 zero-pad, with instant offline lexical fallback), local `.pdf`/`.docx`/`.txt`/`.md` 1-page project-summary ingestion, and local `.csv`/`.tsv` header inspection strictly inside browser memory (zero bytes leave the user's machine) to compile traceable, study-specific `ONCOSKILL_POSTERIOR.md` protocols.

---

## Quickstart

### Install locally
```bash
pip install -e . --no-build-isolation --no-deps
# Optional scientific stack for running all 62 planted-trap unit suites:
pip install -e ".[science]"
```

### 1. Inspect and verify all 17 canonical OncoSkills
```bash
oncoskills list
oncoskills show survival-competing-risks-radonc
oncoskills test
```

### 2. Install OncoSkills into your AI coding agent
```bash
# Preview first
oncoskills install-agent --target claude --dry-run

# Install into Claude Code, Gemini CLI, Codex, or Cursor
oncoskills install-agent --target claude
oncoskills install-agent --target gemini
oncoskills install-agent --target codex
oncoskills install-agent --target cursor
```

### 3. Synthesize a per-study Posterior OncoSkill bundle
```bash
oncoskills realize \
  --text "Single-cell RNA-seq of melanoma immunotherapy biopsies predicting patient response" \
  --data ./my_oncology_cohort/ \
  --certainty clinical \
  --grip 1.0 \
  --out ./my_project/
```

### 4. Run the ground-truth-free OncoGuard preflight gate
```bash
oncoguard check analysis.py --data ./my_oncology_cohort/
oncoguard check analysis.py --data ./my_oncology_cohort/ --hard-only --json
```
Exit code `0` indicates no blocking structural hazards detected; exit code `2` blocks execution and reports the exact statistical or biophysical hazard(s).

### 5. Connect via Model Context Protocol (MCP) with Zero PHI Upload
Run the pure-stdlib local MCP server so **Claude Code, Claude Desktop, Cursor, Gemini CLI, or Codex** can route studies, realize skill bundles, and execute deterministic `oncoguard` preflight checks directly on local or Stanford Sherlock cohorts:
```bash
pip install git+https://github.com/esfahanilab/oncoskills.git
claude mcp add oncoskills -- oncoskills mcp
```
Or add to your agent's MCP config (`claude_desktop_config.json`, `.cursor/mcp.json`, etc.):
```json
{
  "mcpServers": {
    "oncoskills": {
      "command": "oncoskills",
      "args": ["mcp"]
    }
  }
}
```
Exposed MCP tools: `oncoskills_list_skills`, `oncoskills_route_study`, `oncoskills_realize_bundle`, `oncoskills_get_skill`, `oncoguard_preflight_check`. Machine-readable discovery manifests are published at `docs/mcp.json` and `docs/llms.txt`.

### 6. Launch the local Web Studio
Open [`docs/index.html`](docs/index.html) directly in any browser (works offline via `file://`), visit `https://oncoskills.stanford.edu`, or launch the local server:
```bash
python3 run_studio.py
```

---

## Open Data Community Archive (`docs/open_data/`)

All GPU- and API-derived research outputs (`14.44 MB` total, SHA-256 verified in [`docs/open_data/SHA256SUMS.txt`](docs/open_data/SHA256SUMS.txt), zero PHI, zero copyrighted PDF prose) are openly shared under Apache 2.0 / CC-BY-4.0:
- `tierB_gpt_oss_120b_12813.jsonl.gz` & `tierA_deterministic_12813.jsonl.gz`: Structured methodology extractions across all 12,813 flagship manuscripts.
- `bge_small_embeddings_12813_fp16.npz`: 12,813 × 384 float16 `BAAI/bge-small-en-v1.5` corpus embeddings.
- `fullpdf_flagship_bge_embeddings_fp16.npz` & `fullpdf_flagship_truncation_audit.json`: 3 × 679 × 384 multi-view full-PDF embeddings (Title+Abstract, uncapped Methods, Full Body) across 9 Clinical, Translational, and Basic/Methods flagship journals plus the 616-paper truncation & 230,181-pair distance geometry audit.
- `multijournal_500_peer_review_benchmark.tar.gz`: 500 out-of-training open peer-review files, 118 bioRxiv/medRxiv v1 pairs, 94 full-text v1 lacking-skill audits, and 12,813-paper UMAP coordinates.
- `calibrated_router_models_2026q4.tar.gz`, `cross_model_concordance_200.tar.gz`, `biophysical_critic_200.jsonl.gz`, `agent_benchmarks_and_scaling_traces.tar.gz`, and `statistical_hardening_and_validation_results.tar.gz`.

---

## Citation

See [`CITATION.cff`](CITATION.cff):

> Ashtari, A.\*, Koepp, A.\*, Shi, J., Osswald, L., Mutter, J., Jun, S., Shi, W., Dehghannasiri, R. & Esfahani, M. S. OncoSkills translates scientific literature into executable safeguards for AI-assisted cancer research (2026). `https://github.com/esfahanilab/oncoskills`

---

## License & Contact

Released under the **Apache 2.0** license ([`LICENSE`](LICENSE)).  
Contact: Mohammad Shahrokh Esfahani (`shahrokh@stanford.edu`).
