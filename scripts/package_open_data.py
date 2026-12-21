#!/usr/bin/env python3
"""Package all non-PHI GPU- and API-computed OncoSkills community research artifacts
into `oncoskills_github/docs/open_data/` for direct 1-click download on
https://oncoskills.stanford.edu (with SHA-256 checksums and open_data_manifest.json).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import tarfile
from pathlib import Path
from typing import Dict, List

import numpy as np

ROOT = Path("/Users/mohammadesfahani/Dropbox/Research/Esfahani_lab/Projects/AutoML-BFx")
D10 = ROOT / "oncoskills_10k" / "data"
BAYES = ROOT / "oncoskills_10k" / "bayes_router"
ABL = ROOT / "oncoskills_10k" / "benchmark_ablation" / "data"
FIG1_CONC = ROOT / "oncoskills_10k" / "benchmark_ablation" / "fig1_concordance"
REAL = ROOT / "oncoskills_10k" / "real_cohorts"
PKG_SRC = ROOT / "oncoskills_pkg" / "src" / "oncoskills"
DEV = ROOT / "oncoskills_pilot" / "eval_benchmark" / "data"

OUT_DIRS = [
    ROOT / "oncoskills_pkg" / "docs" / "open_data",
    ROOT / "oncoskills_github" / "docs" / "open_data",
]


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _gzip_file(src: Path, dst: Path) -> None:
    with src.open("rb") as fin, gzip.open(dst, "wb", compresslevel=9) as fout:
        shutil.copyfileobj(fin, fout)


def _tar_gz_files(files: List[Path], dst: Path) -> None:
    with tarfile.open(dst, "w:gz", compresslevel=9) as tf:
        for f in files:
            if f.is_file():
                tf.add(f, arcname=f.name)


def main() -> None:
    primary = OUT_DIRS[0]
    primary.mkdir(parents=True, exist_ok=True)
    for f in primary.glob("*"):
        if f.is_file():
            f.unlink()

    entries: List[Dict] = []

    def _reg(fname: str, title: str, category: str, compute_source: str, description: str, records: str) -> None:
        p = primary / fname
        sz = p.stat().st_size
        entries.append({
            "filename": fname,
            "url": f"open_data/{fname}",
            "title": title,
            "category": category,
            "compute_source": compute_source,
            "records": records,
            "bytes": sz,
            "size_human": f"{sz / (1024 * 1024):.2f} MB" if sz >= 1024 * 1024 else f"{sz / 1024:.1f} KB",
            "sha256": _sha256(p),
            "description": description,
        })

    # 1. 12,813-paper 120B open-weight GPU extractions
    _gzip_file(D10 / "tierB_gpt_oss_120b.jsonl", primary / "tierB_gpt_oss_120b_12813.jsonl.gz")
    _reg(
        "tierB_gpt_oss_120b_12813.jsonl.gz",
        "12,813-Paper 120B Semantic Methodology Extractions",
        "Corpus Extractions (GPU)",
        "openai/gpt-oss-120b · 1×80 GB Sherlock GPU (88 min)",
        "Structured JSONL methodology schemas (study setting, organism, cancer type, modalities, open-vocabulary software tools, statistical rigor indicators) extracted across all 12,813 flagship cancer manuscripts (21 journals, 2010–2026).",
        "12,813 manuscripts",
    )

    # 2. 12,813-paper Tier-2A deterministic extractions
    shutil.copy2(D10 / "extracted_tierA.jsonl.gz", primary / "tierA_deterministic_12813.jsonl.gz")
    _reg(
        "tierA_deterministic_12813.jsonl.gz",
        "12,813-Paper Deterministic Tier-2A Extractions",
        "Corpus Extractions (GPU)",
        "Deterministic Python regex baseline",
        "Lifecycle-tagged software tools, modalities, study settings, and 6 rigor indicators mined deterministically across all 12,813 manuscripts for reproducible regex-vs-semantic McNemar benchmarking.",
        "12,813 manuscripts",
    )

    # 3. 12,813-paper BGE-small-en-v1.5 dense embeddings (float16 NPZ with PMCID + year index)
    gt_data = json.loads((DEV / "ground_truth_extracted.json").read_text())["ground_truth"]
    test_pmcids = {r["pmcid"] for r in gt_data}
    pmcids, years_arr, journals_arr = [], [], []
    with gzip.open(D10 / "corpus_10k.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["pmcid"] in test_pmcids:
                continue
            pmcids.append(str(rec["pmcid"]))
            years_arr.append(int(rec.get("year") or 2020))
            journals_arr.append(str(rec.get("journal") or ""))
    emb_f32 = np.load(BAYES / "bge_small_train_12813.npy")
    assert emb_f32.shape[0] == len(pmcids), f"Embedding count {emb_f32.shape[0]} != pmcid count {len(pmcids)}"
    np.savez_compressed(
        primary / "bge_small_embeddings_12813_fp16.npz",
        embeddings=emb_f32.astype(np.float16),
        pmcids=np.array(pmcids),
        years=np.array(years_arr, dtype=np.int16),
        journals=np.array(journals_arr),
    )
    _reg(
        "bge_small_embeddings_12813_fp16.npz",
        "12,813-Paper Dense BGE-small-en-v1.5 Embeddings",
        "Embeddings & Router Weights",
        "BAAI/bge-small-en-v1.5 (384-d, float16 NPZ)",
        "L2-normalized 384-dimensional Title+Abstract embeddings aligned with PMCIDs, publication years, and journals across all 12,813 disjoint training papers.",
        "12,813 × 384 matrix",
    )

    # 4. Calibrated Empirical-Bayes priors + Neural Router weights + Quarterly Emergence
    _tar_gz_files(
        [
            PKG_SRC / "bayes_priors_2026q4.json",
            PKG_SRC / "neural_router_bge_2026q4.json",
            PKG_SRC / "emerging_quarters.json",
        ],
        primary / "calibrated_router_models_2026q4.tar.gz",
    )
    _reg(
        "calibrated_router_models_2026q4.tar.gz",
        "Calibrated Bayesian Priors, Neural Router Weights & Emergence Snapshots",
        "Embeddings & Router Weights",
        "12,813-paper OOF Platt calibration",
        "Exact JSON artifacts powering oncoskills CLI, MCP, and browser-local portal: recency-weighted Beta-Binomial priors, 384-d neural LLR weights + OOD SVD manifold, and quarterly Beta-Binomial emergence counts.",
        "17 skills + 5 emerging",
    )

    # 5. 200-paper 3-model commercial frontier concordance audit (Claude Sonnet 5.5 + GPT-5.6-sol)
    _tar_gz_files(
        [
            FIG1_CONC / "concordance_claude-sonnet-5-5_200.jsonl",
            FIG1_CONC / "concordance_gpt-5.6-sol_200.jsonl",
            FIG1_CONC / "fig1_cross_model_concordance_summary.json",
        ],
        primary / "cross_model_concordance_200.tar.gz",
    )
    _reg(
        "cross_model_concordance_200.tar.gz",
        "200-Paper 3-Model Frontier Extraction Concordance Audit",
        "API Benchmarks & Audits",
        "Claude Sonnet 5.5 + GPT-5.6-sol (Stanford AI Gateway)",
        "Full per-paper JSONL re-extractions and inter-model kappa/Spearman summary across 200 stratified flagship manuscripts comparing openai/gpt-oss-120b against two independent commercial frontier models.",
        "200 papers × 3 models",
    )

    # 6. 200-candidate high-reasoning biophysical critic audit
    _gzip_file(D10 / "high_reasoning_critic_200.jsonl", primary / "biophysical_critic_200.jsonl.gz")
    _reg(
        "biophysical_critic_200.jsonl.gz",
        "High-Reasoning Biophysical Cross-Modality Critic Audits",
        "Corpus Extractions (GPU)",
        "openai/gpt-oss-120b · high reasoning effort (A100-80GB)",
        "Structured feasibility scores, verdicts (conditional vs. rejected invalid), biophysical bottlenecks, and mathematical adaptation specs across 200 stratified cross-modality transfer hypotheses (167 complete).",
        "200 candidates (167 complete)",
    )

    # 7. Multi-agent scaling law (324 runs) + 100-paper 2x2x3 ablations + OncoGuard-15/Hard + 40 real-patient runs
    trace_files = sorted(ABL.glob("*.json")) + [REAL / "agent_ablation_results" / "real_cohort_agent_ablation.json"]
    _tar_gz_files(trace_files, primary / "agent_benchmarks_and_scaling_traces.tar.gz")
    _reg(
        "agent_benchmarks_and_scaling_traces.tar.gz",
        "All LLM & Multi-Agent Benchmark Traces (Blinded-100, OncoGuard, k=1..10 Scaling, Real Cohorts)",
        "API Benchmarks & Audits",
        "Claude Haiku/Sonnet/Opus 5.5, GPT-5.6-sol, Gemini Flash/Pro",
        "Complete raw JSON responses, generated code, execution verdicts, and token-cost logs for all blinded 100-paper 2×2×3 ablations, OncoGuard-15, OncoGuard-Hard, 324-run 1–10 agent scaling study, and 40 live real-patient cohort runs.",
        "40 JSON trace files",
    )

    # 8. Statistical hardening, forward temporal holdout, clustered inference & non-oncology transfer
    audit_files = [
        BAYES / "bayesian_ablation_sensitivity_results.json",
        BAYES / "forward_temporal_validation_results.json",
        BAYES / "bayes_router_benchmark_results.json",
        BAYES / "k25_saturation_sweep.json",
        ABL / "clustered_inference_audit.json",
        REAL / "real_cohorts_validation_results.json",
        REAL / "non_oncology_gse157103_validation.json",
        D10 / "cancer_type_robustness_audit.json",
        D10 / "treatment_modality_robustness_audit.json",
        D10 / "longitudinal_analytics.json",
        D10 / "cross_modality_scout_8k.json",
    ]
    _tar_gz_files(audit_files, primary / "statistical_hardening_and_validation_results.tar.gz")
    _reg(
        "statistical_hardening_and_validation_results.tar.gz",
        "Statistical Hardening, Forward Temporal Holdout & Real-Cohort Validation Results",
        "Validation & Source Summaries",
        "Deterministic Python / scikit-learn / statsmodels",
        "Machine-readable JSON outputs for the 9-model Bayesian ablation, 2023–2026 forward temporal holdout (49,616 decisions), dataset-clustered GEE/permutation audits, LOCO/LOTO robustness, K=25 saturation, 2,590-patient cohorts, and GSE157103 non-oncology transfer.",
        "11 validation JSONs",
    )

    # Write manifest & SHA256SUMS.txt
    total_bytes = sum(e["bytes"] for e in entries)
    manifest = {
        "release": "v2026.Q4",
        "license": "Apache-2.0 (code/weights) / CC-BY-4.0 (derived open-access literature metadata & benchmark traces)",
        "phi_status": "ZERO PHI — derived exclusively from public PMC full-text articles, public cBioPortal/GEO cohorts, and synthetic benchmarks.",
        "total_bytes": total_bytes,
        "total_size_human": f"{total_bytes / (1024 * 1024):.2f} MB",
        "artifacts": entries,
    }
    (primary / "open_data_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    sums = "\n".join(f"{e['sha256']}  {e['filename']}" for e in entries) + "\n"
    (primary / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")

    # Mirror cleanly to oncoskills_github/docs/open_data/
    for dst in OUT_DIRS[1:]:
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(primary, dst)

    print(f"Packaged {len(entries)} open-data community artifacts ({manifest['total_size_human']} total):")
    for e in entries:
        print(f"  - {e['filename']:50s} {e['size_human']:>9s}  ({e['records']})")


if __name__ == "__main__":
    main()
