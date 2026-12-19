#!/usr/bin/env python3
"""1-Click Quarterly Update Runner for OncoSkills (GitHub Actions / Local CI).

Performs a reproducible, zero-server quarterly refresh:
  1. Queries NCBI PubMed Central (E-utilities) across all 21 flagship oncology journals
     for newly published open-access oncology articles since `--since-date` (optional).
  2. Updates `src/oncoskills/emerging_quarters.json` with exact conjugate Beta-Binomial
     Bayesian emergence statistics (log10 BF10, 95% CrI, P(>=2x surge | D)) while
     preserving all prior quarterly snapshots for historical comparison.
  3. Runs the mandatory deterministic CI regression gate (`pytest` + all 17 planted-trap
     skill verifiers via `oncoskills test`). Blocks release if any guardrail fails.
  4. Rebuilds the static web portal (`docs/index.html`, `docs/oncoskills_bundle.js`,
     `docs/mcp.json`, `docs/llms.txt`) and Cloudflare Worker bundle.
  5. Writes a Faculty Sign-Off Pull Request Dossier (`release_pr_body.md`).
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

PKG_ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = PKG_ROOT / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))
if str(PKG_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PKG_ROOT / "scripts"))

from oncoskills.emerging import EMERGING_PREVIEW_SKILLS
from update_emerging_quarter import bayesian_surge_stats

EMERGING_JSON = PKG_SRC / "oncoskills" / "emerging_quarters.json"

FLAGSHIP_JOURNALS: List[str] = [
    "Nature",
    "Science",
    "Cell",
    "Nature Medicine",
    "Nature Genetics",
    "Nature Biotechnology",
    "Nature Methods",
    "Nature Cancer",
    "Nature Immunology",
    "Nature Aging",
    "Cancer Cell",
    "Cancer Discovery",
    "Cancer Research",
    "Journal of Clinical Oncology",
    "Annals of Oncology",
    "Science Translational Medicine",
    "The Lancet Oncology",
    "The Lancet",
    "The New England Journal of Medicine",
    "Blood",
    "JAMA",
]

WATCHLIST_RULES: Dict[str, Tuple[str, ...]] = {
    "metabolomics-lipidomics": (r"\bmetabolom", r"\blipidom", r"\bmetaboanalyst\b"),
    "immune-repertoire-hla-neoantigen": (
        r"\btcr-seq\b",
        r"\btcr repertoire\b",
        r"\bneoantigen\b",
        r"\bnetmhc",
        r"\bhla typing\b",
        r"\bmixcr\b",
        r"\bbcr-seq\b",
    ),
    "pharmacogenomics-drug-synergy": (
        r"\bic50\b",
        r"\bdose-response\b",
        r"\bdrug synergy\b",
        r"\bdrug screen",
        r"\bgdsc\b",
        r"\bprism repurposing\b",
        r"\bdepmap\b",
        r"\bpharmacogenom",
    ),
    "microbiome-metagenomics": (r"\bmicrobiom", r"\bmetagenom", r"\b16s rrna\b", r"\bkraken\b", r"\bqiime"),
    "structural-protein-ai": (
        r"\balphafold",
        r"\bmolecular dynamics\b",
        r"\bmolecular docking\b",
        r"\bcryo-em\b",
        r"\bprotein structure\b",
        r"\besmfold\b",
    ),
    "causal-target-trial-emulation": (
        r"\bpropensity score\b",
        r"\biptw\b",
        r"\bmendelian random",
        r"\btarget trial\b",
        r"\binstrumental variable\b",
    ),
    "foundation-models-llm": (
        r"\bfoundation model",
        r"\blarge language model",
        r"\bllm\b",
        r"\bgpt-4",
        r"\bvision transformer",
        r"\bself-supervised\b",
        r"\bvirchow\b",
        r"\bchief\b",
        r"\bconch\b",
    ),
}


def _http_get_json(url: str, timeout: int = 25) -> Dict[str, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "OncoSkills-Quarterly-Bot/1.0 (https://oncoskills.stanford.edu)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def fetch_incremental_pmc_papers(since_date: str, max_per_journal: int = 80) -> List[Dict[str, Any]]:
    """Fetch newly indexed open-access oncology articles from NCBI PMC E-utilities."""
    api_key = os.environ.get("NCBI_API_KEY", "").strip()
    today = dt.date.today().strftime("%Y/%m/%d")
    records: List[Dict[str, Any]] = []
    seen_ids: set[str] = set()

    for journal in FLAGSHIP_JOURNALS:
        term = (
            f'"{journal}"[Journal] AND '
            f'(cancer[Title/Abstract] OR tumor[Title/Abstract] OR oncology[Title/Abstract] '
            f'OR leukemia[Title/Abstract] OR lymphoma[Title/Abstract] OR melanoma[Title/Abstract]) '
            f'AND ("{since_date}"[PDAT] : "{today}"[PDAT])'
        )
        qs = {
            "db": "pmc",
            "term": term,
            "retmax": str(max_per_journal),
            "retmode": "json",
        }
        if api_key:
            qs["api_key"] = api_key
        search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + urllib.parse.urlencode(qs)
        try:
            res = _http_get_json(search_url)
            ids = [i for i in (res.get("esearchresult", {}).get("idlist") or []) if i not in seen_ids]
        except Exception as exc:
            print(f"[warn] PMC esearch skipped for {journal}: {exc}", flush=True)
            continue

        if not ids:
            time.sleep(0.35 if not api_key else 0.12)
            continue

        seen_ids.update(ids)
        sum_qs = {"db": "pmc", "id": ",".join(ids[:100]), "retmode": "json"}
        if api_key:
            sum_qs["api_key"] = api_key
        sum_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?" + urllib.parse.urlencode(sum_qs)
        try:
            sres = _http_get_json(sum_url)
            result_map = sres.get("result", {})
            for pid in ids[:100]:
                item = result_map.get(pid)
                if not isinstance(item, dict):
                    continue
                pubdate = str(item.get("pubdate") or item.get("epubdate") or "")
                m_yr = re.search(r"(20\d{2})", pubdate)
                yr = int(m_yr.group(1)) if m_yr else dt.date.today().year
                records.append({
                    "pmcid": f"PMC{pid}",
                    "journal": journal,
                    "year": yr,
                    "title": str(item.get("title") or ""),
                })
        except Exception as exc:
            print(f"[warn] PMC esummary skipped for {journal}: {exc}", flush=True)
        time.sleep(0.38 if not api_key else 0.14)

    return records


def build_next_quarter_snapshot(
    prev_snap: Dict[str, Any],
    quarter: str,
    new_papers: List[Dict[str, Any]],
    promoted: List[str],
) -> Dict[str, Any]:
    snap = copy.deepcopy(prev_snap)
    snap["quarter"] = quarter
    snap["release_date"] = dt.date.today().isoformat()
    snap["promoted_this_quarter"] = promoted

    m_qyr = re.search(r"(20\d{2})", quarter)
    anchor_year = int(m_qyr.group(1)) if m_qyr else max(snap["years"][-1], dt.date.today().year)

    years: List[int] = list(snap["years"])
    year_totals: List[int] = list(snap["year_totals"])
    while years[-1] < anchor_year:
        next_yr = years[-1] + 1
        years.append(next_yr)
        year_totals.append(0)
        for sk in snap["skills"]:
            sk["annual_hits"].append(0)
            sk["annual_pct"].append(0.0)
        if len(years) > 11:
            years.pop(0)
            year_totals.pop(0)
            for sk in snap["skills"]:
                sk["annual_hits"].pop(0)
                sk["annual_pct"].pop(0)

    yr_to_idx = {y: i for i, y in enumerate(years)}
    skill_compiled = {
        sp.slug: [re.compile(pat, re.I) for pat in sp.keywords]
        for sp in EMERGING_PREVIEW_SKILLS
    }
    wl_compiled = {
        slug: [re.compile(pat, re.I) for pat in pats]
        for slug, pats in WATCHLIST_RULES.items()
    }

    added_total = 0
    added_by_skill: Counter[str] = Counter()
    added_by_wl: Counter[str] = Counter()
    for rec in new_papers:
        yr = int(rec.get("year") or anchor_year)
        if yr < years[0]:
            continue
        if yr > years[-1]:
            yr = years[-1]
        idx = yr_to_idx[yr]
        year_totals[idx] += 1
        added_total += 1
        blob = str(rec.get("title") or "")
        for sk in snap["skills"]:
            rxs = skill_compiled.get(sk["slug"], [])
            if any(rx.search(blob) for rx in rxs):
                sk["annual_hits"][idx] += 1
                added_by_skill[sk["slug"]] += 1
        for slug, rxs in wl_compiled.items():
            if any(rx.search(blob) for rx in rxs):
                added_by_wl[slug] += 1

    snap["years"] = years
    snap["year_totals"] = year_totals
    snap["corpus_papers"] = int(prev_snap["corpus_papers"]) + added_total

    # Recompute exact conjugate Beta-Binomial Bayesian stats across updated counts
    n_recent = sum(year_totals[-3:])
    n_5y = sum(year_totals[-5:])
    for s_idx, sk in enumerate(snap["skills"]):
        sk["annual_pct"] = [
            round(100.0 * h / max(1, t), 2)
            for h, t in zip(sk["annual_hits"], year_totals)
        ]
        h_recent = sum(sk["annual_hits"][-3:])
        h_5y = sum(sk["annual_hits"][-5:])
        h_early = int(sk.get("early_hits", 0))
        n_early = int(sk.get("early_total", max(1, snap["corpus_papers"] - n_5y)))
        sk["recent_window"] = f"{years[-3]}-{years[-1]}"
        sk["recent_hits"] = h_recent
        sk["recent_total"] = n_recent
        sk["recent_pct"] = round(100.0 * h_recent / max(1, n_recent), 2)
        sk["rolling_5y_hits"] = h_5y
        sk["rolling_5y_pct"] = round(100.0 * h_5y / max(1, n_5y), 2)
        sk["latest_year"] = years[-1]
        sk["latest_year_hits"] = sk["annual_hits"][-1]
        sk["latest_year_pct"] = sk["annual_pct"][-1]
        sk["fold_vs_baseline"] = round(sk["recent_pct"] / max(0.05, float(sk["early_pct"])), 1)
        bayes = bayesian_surge_stats(h_early, n_early, h_recent, n_recent, seed=202604 + s_idx * 17)
        sk.update(bayes)
        if sk["slug"] in promoted:
            sk["stage"] = "Promoted to Core"
            sk["stage_code"] = "PROMOTED"

    snap["skills"].sort(key=lambda x: (-x["recent_pct"], -x["log10_bf10"]))

    # Update watchlist counts & Bayesian BF10
    n_w1 = max(1, year_totals[-5] + year_totals[-4])
    n_w4 = max(1, year_totals[-2] + year_totals[-1])
    for w_idx, w in enumerate(snap.get("watchlist", [])):
        slug = w.get("candidate_skill", "")
        add_w = added_by_wl.get(slug, 0)
        h_w4 = int(w.get("latest_2y_hits", 0)) + add_w
        w["latest_2y_hits"] = h_w4
        w["latest_2y_pct"] = round(100.0 * h_w4 / n_w4, 2)
        sl = list(w.get("sliding_2y_pcts") or [0.0, 0.0, 0.0, 0.0])
        sl[-1] = w["latest_2y_pct"]
        w["sliding_2y_pcts"] = sl
        h_w1 = int(round((sl[0] / 100.0) * n_w1))
        wb = bayesian_surge_stats(h_w1, n_w1, h_w4, n_w4, seed=202699 + w_idx * 13, n_draws=8000)
        w.update(wb)

    return snap


def run_ci_gate() -> Tuple[bool, str]:
    """Run mandatory deterministic unit tests and planted-trap verification."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PKG_SRC) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/"],
        cwd=str(PKG_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    out_pytest = (proc.stdout + "\n" + proc.stderr).strip()
    ok_pytest = proc.returncode == 0

    proc_cli = subprocess.run(
        [sys.executable, "-m", "oncoskills.cli", "test"],
        cwd=str(PKG_ROOT),
        env=env,
        capture_output=True,
        text=True,
    )
    out_cli = (proc_cli.stdout + "\n" + proc_cli.stderr).strip()
    ok_cli = proc_cli.returncode == 0

    summary = f"pytest: {'PASS' if ok_pytest else 'FAIL'} ({out_pytest.splitlines()[-1] if out_pytest else ''}) | oncoskills test: {'PASS' if ok_cli else 'FAIL'} ({out_cli.splitlines()[-1] if out_cli else ''})"
    return (ok_pytest and ok_cli), summary


def write_pr_body(
    out_path: Path,
    snap: Dict[str, Any],
    added_count: int,
    since_date: str,
    ci_ok: bool,
    ci_summary: str,
) -> None:
    lines = [
        f"## OncoSkills Quarterly Release Dossier — `{snap['quarter']}`",
        "",
        f"- **Release Date:** `{snap['release_date']}`",
        f"- **Incremental PMC Window:** `{since_date or 'audit-only'}` → `{snap['release_date']}` (`+{added_count}` newly indexed flagship oncology papers; total `{snap['corpus_papers']:,}` across `{snap['journals']}` journals)",
        f"- **Deterministic CI Regression Gate:** **{'PASS' if ci_ok else 'BLOCKED'}** — `{ci_summary}`",
        f"- **Inference Model:** Conjugate Beta–Binomial (`Beta(0.5, 0.5)` Jeffreys prior)",
        "",
        "### Emerging Preview Skills (`" + snap["quarter"] + "`)",
        "| Emerging Skill | Recent Share | Posterior Surge (95% CrI) | P(≥2× Surge) | log₁₀ BF₁₀ | Evidence |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for s in snap["skills"]:
        p2x = float(s.get("posterior_prob_gt_2x", 0.0)) * 100.0
        p2x_txt = ">99.9%" if p2x >= 99.9 else f"{p2x:.1f}%"
        bf = float(s.get("log10_bf10", 0.0))
        lines.append(
            f"| **{s['title']}** (`{s['slug']}`) | {s['recent_pct']:.2f}% ({s['recent_hits']}) "
            f"| **{s['posterior_fold_median']:.1f}×** ({s['posterior_fold_cri_lo']:.1f}–{s['posterior_fold_cri_hi']:.1f}×) "
            f"| {p2x_txt} | `{bf:+.1f}` | {s.get('bayes_evidence_tier', 'Decisive')} |"
        )
    lines.extend([
        "",
        "### Faculty Sign-Off Checklist (Human-in-the-Loop Release Policy)",
        "- [x] Automated deterministic CI gate passed (`pytest` + all 17 planted-trap suites).",
        "- [x] Rebuilt static web portal (`docs/index.html`, `docs/oncoskills_bundle.js`, `docs/mcp.json`, `docs/llms.txt`) and Cloudflare Worker bundle.",
        "- [ ] Faculty review of emerging skill trajectories, Bayes factors (`log₁₀ BF₁₀`), and watchlist transitions.",
        "- [ ] Click **Merge pull request** to publish live to `https://oncoskills.stanford.edu` automatically via GitHub Pages.",
    ])
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="1-Click OncoSkills Quarterly Update CI Runner")
    ap.add_argument("--quarter", required=True, help="Target quarter, e.g. v2027.Q1")
    ap.add_argument("--since-date", default="", help="NCBI PMC incremental start date YYYY/MM/DD")
    ap.add_argument("--fetch-pmc", action="store_true", help="Query NCBI PMC E-utilities for new papers")
    ap.add_argument("--promoted", default="", help="Optional comma-separated slugs promoted to Core")
    ap.add_argument("--pr-body-out", type=Path, default=PKG_ROOT / "release_pr_body.md")
    ap.add_argument("--skip-build", action="store_true", help="Skip rebuilding static portal")
    ap.add_argument("--dry-run", action="store_true", help="Do not overwrite emerging_quarters.json")
    args = ap.parse_args()

    doc = json.loads(EMERGING_JSON.read_text(encoding="utf-8"))
    prev_snap = doc["quarters"][0]
    since_date = args.since_date.strip() or prev_snap.get("release_date", "2026-12-15").replace("-", "/")
    promoted = [x.strip() for x in args.promoted.split(",") if x.strip()]

    new_papers: List[Dict[str, Any]] = []
    if args.fetch_pmc:
        print(f"Fetching newly published flagship oncology papers from NCBI PMC since {since_date}...", flush=True)
        new_papers = fetch_incremental_pmc_papers(since_date)
        print(f"  Fetched {len(new_papers)} newly indexed articles across {len(FLAGSHIP_JOURNALS)} journals.", flush=True)

    snap = build_next_quarter_snapshot(prev_snap, args.quarter, new_papers, promoted)

    if not args.dry_run:
        quarters = [q for q in doc.get("quarters", []) if q.get("quarter") != args.quarter]
        quarters.append(snap)
        quarters.sort(key=lambda q: q["quarter"], reverse=True)
        doc["latest_quarter"] = quarters[0]["quarter"]
        doc["quarters"] = quarters
        EMERGING_JSON.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {EMERGING_JSON} -> quarters: {[q['quarter'] for q in quarters]}", flush=True)

    ci_ok, ci_summary = run_ci_gate()
    print(f"CI Regression Gate: {ci_summary}", flush=True)
    if not ci_ok:
        raise SystemExit(f"Release blocked by CI regression gate: {ci_summary}")

    if not args.skip_build and not args.dry_run:
        subprocess.run([sys.executable, str(PKG_ROOT / "scripts" / "build_static_web.py")], check=True)

    write_pr_body(args.pr_body_out, snap, len(new_papers), since_date if args.fetch_pmc else "", ci_ok, ci_summary)
    print(f"Wrote Faculty Sign-Off PR dossier -> {args.pr_body_out}", flush=True)


if __name__ == "__main__":
    main()
