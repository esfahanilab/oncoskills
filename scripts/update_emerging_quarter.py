#!/usr/bin/env python3
"""Update or append a quarterly Emerging Skills snapshot in `emerging_quarters.json`.

Computes exact conjugate Beta-Binomial Bayesian emergence statistics (Jeffreys
Beta(0.5, 0.5) prior) across the flagship oncology corpus:
  - Directed marginal-likelihood Bayes factor log10(BF10): H1 (theta_recent > theta_base) vs H0 (stationary)
  - Posterior median surge fold ratio with exact 95% credible interval (CrI)
  - Posterior surge probabilities P(theta_recent > theta_base | D) and P(theta_recent > 2*theta_base | D)

Also retains Cochran-Armitage trend statistics internally as a frequentist cross-check.

Usage (for each quarterly release vYYYY.Q#):
  python3 oncoskills_pkg/scripts/update_emerging_quarter.py \
    --quarter v2026.Q4 \
    --release-json oncoskills_10k/releases/OncoSkills_Release_2026Q4.json

Then rebuild the static portal:
  python3 oncoskills_pkg/scripts/build_static_web.py
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
PKG_SRC = ROOT / "oncoskills_pkg" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from oncoskills.emerging import EMERGING_PREVIEW_SKILLS

DEFAULT_TIERB = ROOT / "oncoskills_10k" / "data" / "tierB_gpt_oss_120b.jsonl"
DEFAULT_RELEASE = ROOT / "oncoskills_10k" / "releases" / "OncoSkills_Release_2026Q4.json"
OUT_JSON = PKG_SRC / "oncoskills" / "emerging_quarters.json"

EMERGING_DISPLAY_META: Dict[str, Dict[str, Any]] = {
    "spatial-proteomics-multiplex-imaging": {
        "title": "Spatial Proteomics & Multiplex Imaging",
        "stage": "Emerging Preview",
        "stage_code": "EMERGING_PREVIEW",
        "key_tools": ["QuPath", "CODEX", "MIBI-TOF", "CyCIF", "IMC"],
        "sample_prompt": (
            "Multiplex CODEX spatial proteomics cohort quantified with QuPath across 85 lung "
            "adenocarcinoma TMA cores; evaluate spatial immune niches and lateral "
            "cell-segmentation spillover across slides."
        ),
        "preset_id": "spatial_proteomics_fm",
    },
    "single-cell-multiome-cutrun-epigenomics": {
        "title": "Single-Cell Multiome & CUT&RUN Epigenomics",
        "stage": "Emerging Preview",
        "stage_code": "EMERGING_PREVIEW",
        "key_tools": ["Cell Ranger ARC", "ArchR", "Signac", "CUT&RUN", "CUT&Tag"],
        "sample_prompt": (
            "10x Single-Cell Multiome (snRNA-seq + snATAC-seq processed with Cell Ranger ARC "
            "and ArchR) paired with H3K27ac CUT&RUN chromatin profiling across 28 primary "
            "glioblastoma tumors with exogenous spike-in controls."
        ),
        "preset_id": None,
    },
    "foundation-models-biomedical-ai": {
        "title": "Biomedical Foundation Models & Clinical AI",
        "stage": "Fast-Rising Preview",
        "stage_code": "FAST_RISING",
        "key_tools": ["PyTorch", "scVI", "UNI / Virchow", "Prov-GigaPath", "scGPT"],
        "sample_prompt": (
            "Evaluate zero-shot and fine-tuned pathology foundation model embeddings "
            "(Virchow / UNI in PyTorch) against regularized patient-grouped logistic baselines "
            "across two multi-center lung cancer cohorts with locked external validation."
        ),
        "preset_id": "spatial_proteomics_fm",
    },
    "microbiome-metagenomics-oncology": {
        "title": "Oncology Microbiome & Metagenomics",
        "stage": "Emerging Preview",
        "stage_code": "EMERGING_PREVIEW",
        "key_tools": ["phyloseq", "DADA2", "QIIME2", "Kraken2", "ANCOM-BC"],
        "sample_prompt": (
            "Shotgun metagenomics and 16S rRNA tumor/gut microbiome profiling (DADA2, phyloseq, "
            "Kraken2) across 140 immunotherapy-treated melanoma patients with extraction blanks "
            "and antibiotic exposure covariates."
        ),
        "preset_id": None,
    },
    "single-cell-immune-repertoire-tcr-bcr": {
        "title": "Single-Cell Immune Repertoire (TCR/BCR)",
        "stage": "Emerging Preview",
        "stage_code": "EMERGING_PREVIEW",
        "key_tools": ["scRepertoire", "10x V(D)J", "MiXCR", "NetMHCpan", "CDR3"],
        "sample_prompt": (
            "Paired single-cell RNA-seq and 10x V(D)J TCR repertoire sequencing (scRepertoire) "
            "across 42 patients on anti-PD-1 checkpoint blockade; evaluate clonal expansion, "
            "rarefied Shannon entropy, and donor-grouped response prediction."
        ),
        "preset_id": None,
    },
}


def _log_beta(a: float, b: float) -> float:
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def bayesian_surge_stats(
    h_base: int,
    n_base: int,
    h_rec: int,
    n_rec: int,
    a0: float = 0.5,
    b0: float = 0.5,
    seed: int = 202604,
    n_draws: int = 16000,
) -> Dict[str, Any]:
    """Exact conjugate Beta-Binomial surge inference (Jeffreys Beta(0.5, 0.5) prior)."""
    n_base = max(1, int(n_base))
    n_rec = max(1, int(n_rec))
    h_base = max(0, min(int(h_base), n_base))
    h_rec = max(0, min(int(h_rec), n_rec))

    # Exact marginal log-likelihoods under H0 (stationary) vs H1 (two rates)
    log_m0 = _log_beta(a0 + h_base + h_rec, b0 + (n_base - h_base) + (n_rec - h_rec)) - _log_beta(a0, b0)
    log_m1 = (
        (_log_beta(a0 + h_base, b0 + n_base - h_base) - _log_beta(a0, b0))
        + (_log_beta(a0 + h_rec, b0 + n_rec - h_rec) - _log_beta(a0, b0))
    )

    rng = random.Random(seed)
    a_b, b_b = a0 + h_base, b0 + n_base - h_base
    a_r, b_r = a0 + h_rec, b0 + n_rec - h_rec
    ratios: List[float] = []
    gt_1x = 0
    gt_2x = 0
    for _ in range(n_draws):
        t0 = rng.betavariate(a_b, b_b)
        t1 = rng.betavariate(a_r, b_r)
        if t1 > t0:
            gt_1x += 1
        if t1 > 2.0 * t0:
            gt_2x += 1
        ratios.append(t1 / max(1e-9, t0))
    ratios.sort()

    p_gt_1x = gt_1x / n_draws
    p_gt_2x = gt_2x / n_draws
    # Directed Bayes factor: P(D | theta_rec > theta_base) / P(D | theta_rec = theta_base)
    log10_bf10 = (log_m1 - log_m0 + math.log(max(1e-6, 2.0 * p_gt_1x))) / math.log(10.0)

    if log10_bf10 >= 2.0:
        tier = "Decisive"
    elif log10_bf10 >= 1.0:
        tier = "Strong"
    elif log10_bf10 >= 0.5:
        tier = "Substantial"
    elif log10_bf10 > 0.0:
        tier = "Weak"
    else:
        tier = "Stationary"

    return {
        "log10_bf10": round(log10_bf10, 1),
        "bayes_evidence_tier": tier,
        "posterior_fold_median": round(ratios[n_draws // 2], 1),
        "posterior_fold_cri_lo": round(ratios[int(0.025 * n_draws)], 1),
        "posterior_fold_cri_hi": round(ratios[int(0.975 * n_draws)], 1),
        "posterior_prob_gt_1x": round(p_gt_1x, 4),
        "posterior_prob_gt_2x": round(p_gt_2x, 4),
    }


def cochran_armitage(hits: List[int], totals: List[int]) -> Tuple[float, float]:
    k = len(hits)
    scores = list(range(k))
    n_tot = sum(totals)
    r_tot = sum(hits)
    if n_tot <= 0 or r_tot <= 0 or r_tot >= n_tot:
        return 0.0, 1.0
    p_bar = r_tot / n_tot
    t_bar = sum(scores[i] * totals[i] for i in range(k)) / n_tot
    num = sum(scores[i] * (hits[i] - totals[i] * p_bar) for i in range(k))
    var = p_bar * (1.0 - p_bar) * sum(totals[i] * ((scores[i] - t_bar) ** 2) for i in range(k))
    if var <= 0.0:
        return 0.0, 1.0
    z = num / math.sqrt(var)
    p = 0.5 * math.erfc(z / math.sqrt(2.0))
    return round(z, 2), float(f"{p:.3e}")


def compute_quarter_snapshot(
    quarter: str,
    tierb_path: Path,
    release_json_path: Path,
    promoted: List[str],
) -> Dict[str, Any]:
    rel_json = json.loads(release_json_path.read_text(encoding="utf-8"))
    anchor_year = int(rel_json["corpus_snapshot"].get("anchor_year", 2026))
    start_year = max(2016, anchor_year - 10)
    years = list(range(start_year, anchor_year + 1))

    yr_tot: Counter[int] = Counter()
    skill_yr: Dict[str, Counter[int]] = {s.slug: Counter() for s in EMERGING_PREVIEW_SKILLS}
    skill_journals: Dict[str, Counter[str]] = {s.slug: Counter() for s in EMERGING_PREVIEW_SKILLS}
    compiled = {s.slug: [re.compile(k, re.I) for k in s.keywords] for s in EMERGING_PREVIEW_SKILLS}

    with tierb_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            rec = json.loads(line)
            ext = rec.get("extracted")
            if not isinstance(ext, dict):
                continue
            yr = int(rec.get("year") or anchor_year)
            journal = str(rec.get("journal") or "").strip()
            yr_tot[yr] += 1
            blob = " ".join([
                str(rec.get("title") or ""),
                " ".join(str(x) for x in (ext.get("modalities") or [])),
                " ".join(str(x) for x in (ext.get("software_tools") or [])),
                " ".join(str(x) for x in (ext.get("core_statistical_mechanisms") or [])),
            ])
            for slug, rxs in compiled.items():
                if any(rx.search(blob) for rx in rxs):
                    skill_yr[slug][yr] += 1
                    if yr >= anchor_year - 2 and journal:
                        skill_journals[slug][journal] += 1

    year_totals = [yr_tot[y] for y in years]
    n_early = sum(yr_tot[y] for y in range(2010, anchor_year - 4))
    n_recent = sum(yr_tot[y] for y in range(anchor_year - 2, anchor_year + 1))
    n_5y = sum(yr_tot[y] for y in range(anchor_year - 4, anchor_year + 1))
    n_w1 = yr_tot[anchor_year - 4] + yr_tot[anchor_year - 3]
    n_w4 = yr_tot[anchor_year - 1] + yr_tot[anchor_year]

    skills_out: List[Dict[str, Any]] = []
    for idx, sp in enumerate(EMERGING_PREVIEW_SKILLS):
        c = skill_yr[sp.slug]
        meta = EMERGING_DISPLAY_META.get(sp.slug, {
            "title": sp.domain,
            "stage": "Emerging Preview",
            "stage_code": "EMERGING_PREVIEW",
            "key_tools": [],
            "sample_prompt": "",
            "preset_id": None,
        })
        annual_hits = [c[y] for y in years]
        annual_pct = [round(100.0 * c[y] / max(1, yr_tot[y]), 2) for y in years]
        h_early = sum(c[y] for y in range(2010, anchor_year - 4))
        h_recent = sum(c[y] for y in range(anchor_year - 2, anchor_year + 1))
        h_5y = sum(c[y] for y in range(anchor_year - 4, anchor_year + 1))
        p_early = round(100.0 * h_early / max(1, n_early), 2)
        p_recent = round(100.0 * h_recent / max(1, n_recent), 2)
        p_5y = round(100.0 * h_5y / max(1, n_5y), 2)
        fold = round(p_recent / max(0.05, p_early), 1)
        bayes = bayesian_surge_stats(h_early, n_early, h_recent, n_recent, seed=202604 + idx * 17)
        z5, p5 = cochran_armitage(
            [c[y] for y in range(anchor_year - 4, anchor_year + 1)],
            [yr_tot[y] for y in range(anchor_year - 4, anchor_year + 1)],
        )
        z11, p11 = cochran_armitage(annual_hits, year_totals)
        sl_pairs = [(anchor_year - 4 + i, anchor_year - 3 + i) for i in range(4)]
        sl_labels = [f"{a}-{str(b)[2:]}" for a, b in sl_pairs]
        sl_pcts = [round(100.0 * (c[a] + c[b]) / max(1, yr_tot[a] + yr_tot[b]), 2) for a, b in sl_pairs]
        mono = sum(1 for i in range(3) if sl_pcts[i + 1] >= sl_pcts[i] - 1e-9)

        guardrails = []
        for ln in sp.concise_protocol.splitlines():
            m = re.match(r"^\s*\d+\.\s+(.*)$", ln)
            if m:
                guardrails.append(m.group(1).strip())

        skills_out.append({
            "slug": sp.slug,
            "title": meta["title"],
            "domain": sp.domain,
            "stage": meta["stage"],
            "stage_code": meta["stage_code"],
            "prior_mean": sp.prior_mean,
            "empirical_signal": sp.empirical_signal,
            "key_tools": meta["key_tools"],
            "top_journals_recent": [j for j, _ in skill_journals[sp.slug].most_common(4)],
            "early_window": f"2010-{anchor_year - 5}",
            "recent_window": f"{anchor_year - 2}-{anchor_year}",
            "early_hits": h_early,
            "early_total": n_early,
            "early_pct": p_early,
            "recent_hits": h_recent,
            "recent_total": n_recent,
            "recent_pct": p_recent,
            "rolling_5y_hits": h_5y,
            "rolling_5y_pct": p_5y,
            "latest_year": anchor_year,
            "latest_year_pct": annual_pct[-1],
            "latest_year_hits": annual_hits[-1],
            "fold_vs_baseline": fold,
            **bayes,
            "sliding_2y_labels": sl_labels,
            "sliding_2y_pcts": sl_pcts,
            "monotonic_steps": mono,
            "trend_z_full": z11,
            "trend_p_full": p11,
            "trend_z_5y": z5,
            "trend_p_5y": p5,
            "annual_hits": annual_hits,
            "annual_pct": annual_pct,
            "guardrails": guardrails,
            "sample_prompt": meta["sample_prompt"],
            "preset_id": meta["preset_id"],
        })

    skills_out.sort(key=lambda x: (-x["recent_pct"], -x["log10_bf10"]))

    # Enrich rolling 5-year watchlist items with exact conjugate Beta-Binomial BF10 (w4 vs w1)
    watchlist_enriched = []
    for idx, w in enumerate(rel_json["corpus_snapshot"].get("emerging_skill_candidates", [])):
        sl = w.get("sliding_2y_pcts") or [0.0, 0.0, 0.0, 0.0]
        h_w1 = int(round((sl[0] / 100.0) * max(1, n_w1)))
        h_w4 = int(w.get("latest_2y_hits", round((sl[-1] / 100.0) * max(1, n_w4))))
        wb = bayesian_surge_stats(h_w1, max(1, n_w1), h_w4, max(1, n_w4), seed=202699 + idx * 13, n_draws=8000)
        watchlist_enriched.append({**w, **wb})

    return {
        "quarter": quarter,
        "release_date": str(rel_json.get("generated_at", ""))[:10] or f"{anchor_year}-12-15",
        "corpus_papers": int(rel_json["corpus_snapshot"]["total_corpus_papers"]),
        "journals": int(rel_json["corpus_snapshot"]["journals_covered"]),
        "canonical_skills_count": int(rel_json.get("ci_regression_gate", {}).get("skills_tested", 17)),
        "emerging_skills_count": len(skills_out),
        "promoted_this_quarter": promoted,
        "years": years,
        "year_totals": year_totals,
        "skills": skills_out,
        "watchlist": watchlist_enriched,
        "backtest": rel_json["corpus_snapshot"]["emergence_backtest"],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Update quarterly Emerging Skills snapshot JSON")
    ap.add_argument("--quarter", default="v2026.Q4", help="Quarter label, e.g. v2026.Q4 or v2027.Q1")
    ap.add_argument("--tierb", type=Path, default=DEFAULT_TIERB, help="Path to tierB_gpt_oss_120b.jsonl")
    ap.add_argument("--release-json", type=Path, default=DEFAULT_RELEASE, help="Path to OncoSkills_Release_<Q>.json")
    ap.add_argument("--promoted", nargs="*", default=[], help="Slugs promoted to Core in this quarter")
    ap.add_argument("--out", type=Path, default=OUT_JSON, help="Output emerging_quarters.json path")
    args = ap.parse_args()

    snap = compute_quarter_snapshot(args.quarter, args.tierb, args.release_json, list(args.promoted))

    if args.out.is_file():
        doc = json.loads(args.out.read_text(encoding="utf-8"))
        quarters = [q for q in doc.get("quarters", []) if q.get("quarter") != args.quarter]
    else:
        quarters = []
    quarters.append(snap)
    quarters.sort(key=lambda q: q["quarter"], reverse=True)

    payload = {
        "schema_version": "1.1",
        "latest_quarter": quarters[0]["quarter"],
        "inference_model": "Conjugate Beta-Binomial (Jeffreys Beta(0.5, 0.5) prior)",
        "promotion_rules": {
            "established_floor_5y_pct": 5.0,
            "emergence_surge_latest_2y_pct": 2.0,
            "emergence_surge_fold": 2.0,
            "min_log10_bf10": 2.0,
            "min_posterior_prob_surge": 0.99,
            "min_monotonic_steps": 2,
        },
        "quarters": quarters,
    }
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {args.out} ({args.out.stat().st_size / 1024:.1f} KB) — quarters: {[q['quarter'] for q in quarters]}")
    for s in snap["skills"]:
        print(
            f"  {s['title']:44s} | {s['recent_window']}: {s['recent_pct']:4.2f}% "
            f"| post={s['posterior_fold_median']:4.1f}x [{s['posterior_fold_cri_lo']}-{s['posterior_fold_cri_hi']}x] "
            f"| P(>=2x)={100*s['posterior_prob_gt_2x']:5.1f}% | log10(BF10)={s['log10_bf10']:+5.1f} ({s['bayes_evidence_tier']})"
        )


if __name__ == "__main__":
    main()
