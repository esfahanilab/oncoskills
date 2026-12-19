#!/usr/bin/env python3
"""Update or append a quarterly Emerging Skills snapshot in `emerging_quarters.json`.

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

    skills_out: List[Dict[str, Any]] = []
    for sp in EMERGING_PREVIEW_SKILLS:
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
            "early_pct": p_early,
            "recent_hits": h_recent,
            "recent_pct": p_recent,
            "rolling_5y_hits": h_5y,
            "rolling_5y_pct": p_5y,
            "latest_year": anchor_year,
            "latest_year_pct": annual_pct[-1],
            "latest_year_hits": annual_hits[-1],
            "fold_vs_baseline": fold,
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

    skills_out.sort(key=lambda x: (-x["recent_pct"], -x["fold_vs_baseline"]))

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
        "watchlist": rel_json["corpus_snapshot"]["emerging_skill_candidates"],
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
        "schema_version": "1.0",
        "latest_quarter": quarters[0]["quarter"],
        "promotion_rules": {
            "established_floor_5y_pct": 5.0,
            "emergence_surge_latest_2y_pct": 2.0,
            "emergence_surge_fold": 2.0,
            "emergence_surge_p_bh": 0.01,
            "min_monotonic_steps": 2,
        },
        "quarters": quarters,
    }
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {args.out} ({args.out.stat().st_size / 1024:.1f} KB) — quarters: {[q['quarter'] for q in quarters]}")
    for s in snap["skills"]:
        print(
            f"  {s['title']:44s} | {s['recent_window']}: {s['recent_pct']:4.2f}% ({s['recent_hits']:3d}) "
            f"| {s['latest_year']}: {s['latest_year_pct']:4.2f}% | fold={s['fold_vs_baseline']:4.1f}x "
            f"| CA_z={s['trend_z_full']:5.2f} (p={s['trend_p_full']:.1e})"
        )


if __name__ == "__main__":
    main()
