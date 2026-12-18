# OncoSkills & OncoGuard (`v2026.Q4`)

**Empirical-Bayes domain skills, executable statistical guardrails, and deterministic preflight verification for AI-assisted computational oncology.**

Developed by the Esfahani Lab, Department of Radiation Oncology, Stanford University School of Medicine.

- **Web Portal (100% Browser-Local, Zero Data Leaves Your Machine):** `https://oncoskills.stanford.edu` (static bundle in [`docs/`](docs/))
- **Empirical Priors Release (`v2026.Q4`):** [`priors/v2026.Q4/`](priors/v2026.Q4/)
- **Python Package (`oncoskills` + `oncoguard`):** [`src/`](src/)

---

## Overview

General-purpose LLMs and coding agents write syntactically valid Python and R pipelines in seconds, yet clean execution (`exit 0`) routinely hides silent methodological failures: patient-level data leakage across cross-validation folds, single-cell donor pseudoreplication, naive `1 - KM` mortality overestimation under competing risks, unadjusted pre-analytical batch/tube confounding, FFPE C>T strand-bias artifacts, and immortal-time bias.

- **OncoSkills (`oncoskills`)** provides **17 empirically derived, recency-weighted executable skills** (14 core computational oncology domains + 3 biophysically audited cross-modality transfers), derived from 12,813 open-access oncology articles across 21 journals (2010–2026). Each skill pairs a setting- and organism-stratified `SKILL.md` protocol with a deterministic Python verifier (`verify.py`) and an adversarial planted-trap unit suite (**62/62** traps blocked).
- **OncoGuard (`oncoguard`)** provides a zero-dependency, ground-truth-free structural preflight gate (`oncoguard check`) that inspects raw multi-table cohort schemas and candidate scripts before execution.
- **Browser-Local Studio (`docs/index.html`)** runs the full Empirical-Bayes router and CSV header schema inspector strictly inside local browser memory—zero bytes leave the user's computer—and exports both a validated `Core + Transfer` skill bundle and an optional `Comprehensive` bundle with empirically surfaced Emerging Preview skills.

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
oncoguard check analysis.py --data ./my_oncology_cohort/ --json
```
Exit code `0` indicates no structural hazards detected; exit code `2` blocks execution and reports the exact statistical or biophysical hazard(s).

### 5. Connect via Model Context Protocol (MCP) — Zero PHI Upload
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
Open [`docs/index.html`](docs/index.html) directly in any browser (works offline via `file://`), or launch the local server:
```bash
python3 run_studio.py
```

---

## License & Contact

Released under the **Apache 2.0** license ([`LICENSE`](LICENSE)).  
Contact: Mohammad Shahrokh Esfahani (`shahrokh@stanford.edu`).
