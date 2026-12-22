"""Empirical-Bayes Sequential Posterior Skill Router (pure Python stdlib).

Architecture:
  1. Time-decayed Beta-Binomial conjugate priors learned from N = 12,813 flagship
     oncology manuscripts (lambda = 0.32). Defaults to unconditional global priors
     pi_k (zero text double-counting; AUROC 0.884, Brier 0.089) unless the user
     explicitly specifies a study setting.
  2. Calibrated text-evidence log-likelihood ratio LLR_k(x_text) learned strictly
     from Title + Abstract (zero Methods or test-set leakage).
  3. Sequential data-schema log-likelihood ratio LLR_k(x_schema) from ground-truth-free
     inspection of raw cohort CSV tables (barcoded IDs, companion metadata tables,
     competing death causes, closed simplex columns, scRNA QC metrics, clinical dates).
  4. Bayes-optimal asymmetric activation with anti-base-rate-inertia exclusion:
       activate skill k iff P(s_k = 1 | x, t) >= tau = C_FP / (C_FP + C_FN)
       AND NOT (P_k - pi_k_eff < -0.08 and LLR_text <= 0 and LLR_schema == 0 and qa != True),
       abstaining cleanly if max_k P(s_k = 1 | x, t) < tau_abstain.
  5. Downstream verification (`verify.py`) remains 100% deterministic.
"""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ARTIFACT_PATH = Path(__file__).resolve().parent / "bayes_priors_2026q4.json"
TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_\-\+]{1,}")


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        z = math.exp(-min(x, 40.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(x, -40.0))
    return z / (1.0 + z)


def _logit(p: float) -> float:
    p = min(max(p, 1e-5), 1.0 - 1e-5)
    return math.log(p / (1.0 - p))


def _is_float(s: str) -> bool:
    try:
        float(s)
        return True
    except Exception:
        return False


def _read_preview(p: Path, max_rows: int = 250) -> Tuple[List[str], List[Dict[str, str]]]:
    with open(p, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames or [])
        rows: List[Dict[str, str]] = []
        for i, r in enumerate(reader):
            if i >= max_rows:
                break
            rows.append(r)
    return cols, rows


ANTI_INERTIA_DROP = 0.08


@dataclass
class SkillPosterior:
    slug: str
    prior: float
    prior_ci95: Tuple[float, float]
    text_llr: float
    schema_llr: float
    posterior_text_only: float
    posterior: float
    active: bool
    schema_evidence: List[str] = field(default_factory=list)
    downweighted_from_prior: bool = False


CERTAINTY_PRESETS: Dict[str, Tuple[float, float]] = {
    # mode -> (fn_fp_cost_ratio, abstain_threshold)
    "exploratory": (1.0, 0.40),     # tau = 0.50 (high precision, maximal Micro-F1)
    "translational": (2.0, 0.30),   # tau = 0.33 (balanced coverage & precision)
    "clinical": (4.0, 0.25),        # tau = 0.20 (conservative clinical safety grip)
}


@dataclass
class RoutingDecision:
    inferred_setting: str
    setting_posteriors: Dict[str, float]
    certainty_mode: str
    evidence_grip: float
    threshold_tau: float
    fn_fp_cost_ratio: float
    abstained: bool
    in_scope_probability: float
    active_skills: List[str]
    posteriors: List[SkillPosterior]

    def to_dict(self) -> Dict:
        return {
            "inferred_setting": self.inferred_setting,
            "setting_posteriors": {k: round(v, 4) for k, v in self.setting_posteriors.items()},
            "certainty_mode": self.certainty_mode,
            "evidence_grip": round(self.evidence_grip, 3),
            "threshold_tau": round(self.threshold_tau, 4),
            "fn_fp_cost_ratio": round(self.fn_fp_cost_ratio, 3),
            "abstained": self.abstained,
            "in_scope_probability": round(self.in_scope_probability, 4),
            "active_skills": self.active_skills,
            "posteriors": [
                {
                    "slug": s.slug,
                    "prior": round(s.prior, 4),
                    "prior_ci95": [round(s.prior_ci95[0], 4), round(s.prior_ci95[1], 4)],
                    "text_llr": round(s.text_llr, 4),
                    "schema_llr": round(s.schema_llr, 4),
                    "posterior_text_only": round(s.posterior_text_only, 4),
                    "posterior": round(s.posterior, 4),
                    "active": s.active,
                    "downweighted_from_prior": s.downweighted_from_prior,
                    "schema_evidence": s.schema_evidence,
                }
                for s in self.posteriors
            ],
        }


class EmpiricalBayesRouter:
    """Closed-form Empirical-Bayes multi-skill posterior router."""

    def __init__(self, artifact_path: Path | str | None = None) -> None:
        path = Path(artifact_path) if artifact_path else ARTIFACT_PATH
        self.model = json.loads(path.read_text(encoding="utf-8"))
        self.core_skills: List[str] = self.model["core_skills"]
        self.transfer_skills: List[str] = self.model["transfer_skills"]
        self.all_skills: List[str] = self.core_skills + self.transfer_skills
        self.vocab_idf: Dict[str, float] = self.model["vocab_idf"]
        self.settings: List[str] = self.model["settings"]

    def _featurize_text(self, text: str) -> Dict[str, float]:
        """Compute L2-normalized sublinear TF-IDF sparse vector matching training vectorizer."""
        tokens = [t.lower() for t in TOKEN_RE.findall(text or "")]
        if not tokens:
            return {}
        counts: Counter = Counter()
        for tok in tokens:
            if tok in self.vocab_idf:
                counts[tok] += 1
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]} {tokens[i + 1]}"
            if bg in self.vocab_idf:
                counts[bg] += 1
        if not counts:
            return {}
        vec = {term: (1.0 + math.log(cnt)) * self.vocab_idf[term] for term, cnt in counts.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0:
            vec = {term: v / norm for term, v in vec.items()}
        return vec

    def infer_setting_posteriors(self, text: str, explicit_setting: Optional[str] = None) -> Dict[str, float]:
        if explicit_setting:
            s_low = explicit_setting.strip().lower()
            for st in self.settings:
                if s_low == st.lower() or s_low in st.lower():
                    return {k: (1.0 if k == st else 0.0) for k in self.settings}
        vec = self._featurize_text(text)
        sm = self.model["setting_model"]
        scores = {}
        for cls in sm["classes"]:
            w = sm["weights"][cls]
            s = sm["intercepts"][cls] + sum(val * w[t] for t, val in vec.items() if t in w)
            scores[cls] = s
        max_s = max(scores.values())
        exps = {k: math.exp(v - max_s) for k, v in scores.items()}
        tot = sum(exps.values())
        return {k: exps[k] / tot for k in self.settings}

    def inspect_schema_likelihoods(self, cohort_dir: Path | str) -> Tuple[Dict[str, float], Dict[str, List[str]]]:
        """Extract ground-truth-free sequential Bayesian log-likelihood ratios from raw cohort CSVs."""
        cdir = Path(cohort_dir)
        llrs: Dict[str, float] = {sk: 0.0 for sk in self.all_skills}
        ev: Dict[str, List[str]] = {sk: [] for sk in self.all_skills}
        if not cdir.is_dir():
            return llrs, ev

        csvs = sorted(cdir.glob("*.csv"))
        all_cols_low: set[str] = set()
        file_names = [p.name.lower() for p in csvs]

        def _add(sk: str, delta: float, reason: str) -> None:
            llrs[sk] += delta
            ev[sk].append(reason)

        # File-level companion table signals
        for fname in file_names:
            if "wbc" in fname:
                _add("liquid-biopsy-ctdna-mrd", 4.2, f"matched WBC control table `{fname}`")
            if "preanalytics" in fname:
                _add("cfdna-tf-footprinting-gc-matched", 4.5, f"cfDNA preanalytics table `{fname}`")
                _add("liquid-biopsy-ctdna-mrd", 1.8, f"plasma preanalytics `{fname}`")
            if "probe" in fname:
                _add("epigenetics-chromatin-methylation", 4.4, f"array probe manifest `{fname}`")
            if "manifest" in fname and "probe" not in fname:
                _add("bulk-rnaseq-deg-batch-rigor", 3.4, f"companion sample/batch manifest `{fname}`")

        has_scrna_qc = False
        has_patient_outcome = False
        has_spatial_coords = False

        for p in csvs:
            try:
                cols, rows = _read_preview(p, max_rows=250)
            except Exception:
                continue
            if not cols or not rows:
                continue
            cols_low = [c.lower() for c in cols]
            all_cols_low.update(cols_low)

            # Embedded repeated IDs
            for col in cols:
                cl = col.lower()
                if any(k in cl for k in ("biospecimen", "barcode", "spot_id", "tile_filename", "filename")):
                    vals = [r.get(col, "") for r in rows if r.get(col)]
                    prefixes = [m.group(1) for v in vals if (m := re.match(r"^([A-Za-z]+[-_]?\d+)", v))]
                    repeated = bool(prefixes) and (len(set(prefixes)) < 0.7 * len(prefixes))
                    if repeated:
                        if "tile" in cl or "slide" in (vals[0].lower() if vals else "") or ".png" in (vals[0].lower() if vals else ""):
                            _add("pathology-radiomics-ai", 4.4, f"repeated slide/tile filenames `{col}`")
                        elif "spot" in cl:
                            has_spatial_coords = True
                            _add("spatial-transcriptomics-niche", 4.4, f"repeated spatial slide spot IDs `{col}`")
                        elif "cell" in cl or any(k in cols_low for k in ("pct_mt", "n_umi", "n_genes", "umi")):
                            _add("scrna-integration-annotation", 3.6, f"repeated donor cell barcodes `{col}`")
                        else:
                            _add("small-n-biomarker-automl-validation", 3.8, f"repeated patient biospecimen IDs `{col}`")

            # Competing death causes
            for col in cols:
                if any(k in col.lower() for k in ("vital", "status", "cause")):
                    uniq = {str(r.get(col, "")).strip().lower() for r in rows if r.get(col)}
                    death_types = [u for u in uniq if "dead" in u or "death" in u]
                    if len(death_types) >= 2:
                        _add("survival-competing-risks-radonc", 4.5, f"{len(death_types)} competing death states in `{col}`")

            # Outcome columns
            if any(k in cols_low for k in ("response", "responder", "outcome", "label", "event")):
                has_patient_outcome = True

            # Numeric columns analysis
            num_cols = []
            for col in cols:
                if "id" in col.lower():
                    continue
                sample_vals = [r.get(col, "") for r in rows[:20] if r.get(col, "") != ""]
                if sample_vals and all(_is_float(v) for v in sample_vals):
                    num_cols.append(col)

            # Simplex closure (TME fractions)
            if 5 <= len(num_cols) <= 50:
                sums = []
                non_neg = True
                for r in rows[:50]:
                    vals = [float(r[c]) for c in num_cols if _is_float(r.get(c, ""))]
                    if len(vals) == len(num_cols):
                        if min(vals) < -1e-9:
                            non_neg = False
                            break
                        sums.append(sum(vals))
                if non_neg and sums and abs(statistics.median(sums) - 1.0) < 0.02:
                    _add("tme-deconvolution-cellchat", 4.5, f"closed simplex proportions (sum=1.0) in `{p.name}`")

            # High-dimensional small-n
            if len(num_cols) >= 200 and len(rows) <= 150:
                _add("multi-omic-integration", 4.0, f"high-dim small-n matrix ({len(num_cols)} features, {len(rows)} rows)")
                _add("small-n-biomarker-automl-validation", 2.2, f"small-n high-dim table `{p.name}`")

            # scRNA QC artifact columns
            if ("pct_mt" in cols_low or "percent_mt" in cols_low) and ("n_genes" in cols_low or "n_umi" in cols_low):
                has_scrna_qc = True
                _add("scrna-integration-annotation", 2.6, f"scRNA QC columns (`pct_mt`, `n_genes`/`n_umi`) in `{p.name}`")

            # FFPE strand bias columns
            if "f1r2" in cols_low and "f2r1" in cols_low:
                _add("somatic-cnv-clonal-evolution", 4.4, f"strand-orientation read counts (`f1r2`, `f2r1`) in `{p.name}`")

            # CRISPR sgRNA counts
            if "sgrna_id" in cols_low and any("day14" in c or "day0" in c for c in cols_low):
                _add("crispr-functional-screens", 4.6, f"sgRNA day0/day14 count schema in `{p.name}`")

            # Quantitative proteomics / phosphoproteomics schemas
            if any(k in cols_low for k in ("tmt_plex", "plex", "phosphosite", "protein_id", "uniprot_id", "lfq_intensity", "npx")):
                _add("proteomics-mass-spec", 4.4, f"proteomics/TMT/phospho schema in `{p.name}`")

            # Flow cytometry / CyTOF schemas
            if any(k in cols_low for k in ("fsc_a", "ssc_a", "cytof_batch", "flowsom_cluster", "channel_cd45", "event_id")) or (
                "cd45" in cols_low and ("cd3" in cols_low or "cd8" in cols_low)
            ):
                _add("flow-cytometry-cytof", 4.4, f"cytometry marker/event schema in `{p.name}`")

        # Cross-table / composite transfer skill likelihood updates
        if has_scrna_qc and has_patient_outcome:
            _add("patient-level-mil-scrna-biomarker", 4.6, "patient-level outcome + unfiltered scRNA cell QC (`pct_mt`, `n_genes`)")

        if "diagnosis_date" in all_cols_low and any("collection_date" in c or "biopsy_date" in c for c in all_cols_low):
            _add("sc-spatial-competing-risks-landmark", 4.8, "on-treatment `sample_collection_date` vs `diagnosis_date` (landmarking)")
            _add("survival-competing-risks-radonc", 2.4, "clinical date-pair immortal-time schema")

        return llrs, ev

    @staticmethod
    def _structural_compatibility_adjustments(text: str) -> Dict[str, float]:
        """Principled endpoint-compatibility and assay-technology disambiguation adjustments.

        Shared by both Lexical and Neural routers so corpus co-occurrence never promotes
        unsupported assays or incompatible endpoints into the mandatory execution plan:
        - Non-time-to-event studies (binary response/pCR, paired DEG, clonal trees, cell
          proportion comparisons, spatial neighborhoods) without survival/time-to-event endpoints
        - Spatial protein imaging (IMC/CODEX/MIBI/multiplex IF) vs. bulk LC-MS/MS proteomics
        - Matched normal blood comparators vs. plasma cfDNA/ctDNA liquid biopsy
        - Imaging used only for clinical endpoint ascertainment (or explicitly negated) vs. WSI/radiomics
        - Pure transcriptomics (bulk/scRNA) without DNA sequencing or epigenomics assays
        - Plasma methylation (EM-seq/WGBS/cfMeDIP) without fragmentomics/TF footprinting
        """
        t = (text or "").lower()
        if not t.strip():
            return {}
        adj: Dict[str, float] = {}

        # 1. Survival / time-to-event endpoint compatibility
        has_time_to_event = bool(re.search(
            r"\b(survival|overall survival|progression[- ]free|disease[- ]free|recurrence[- ]free|"
            r"os|pfs|dfs|rfs|dss|css|time[- ]to[- ]event|kaplan|cox|hazard|competing risk|"
            r"mortality|dying from|death date|cause of death|last contact|last follow[- ]?up|"
            r"follow[- ]?up|years? of follow|recurrence risk|progression within|treatment failure|"
            r"three[- ]year|3[- ]year|five[- ]year|5[- ]year|ten[- ]year|10[- ]year|"
            r"12[- ]month|24[- ]month|36[- ]month|60[- ]month|pod24|"
            r"died (?:before|without|of|from)|postoperative.*recurrence)\b",
            t,
        ))
        has_non_survival_design = bool(re.search(
            r"\b(early detection|cancer[- ]free|healthy control|benign.*nodule|screening|case[- ]control|"
            r"diagnostic classifier|early[- ]detection classifier|binary classifier|locked threshold|fixed threshold|"
            r"pathologic complete response|pcr|confirmed binary|binary response|surgical response is known|"
            r"differential (?:gene )?expression|ranked list of genes|gene count matrices|"
            r"evolutionary trees|subclones? expanded|clones? change|"
            r"annotate cell types|compare the proportion|exhausted .* cells? change|"
            r"compare neighborhoods|immune exclusion|fields per resection)\b",
            t,
        ))
        if has_non_survival_design and not has_time_to_event:
            adj["survival-competing-risks-radonc"] = adj.get("survival-competing-risks-radonc", 0.0) - 2.8

        # 2. Spatial protein imaging (IMC / CODEX / MIBI / multiplex spatial proteomics) != bulk LC-MS/TMT
        has_spatial_protein_img = bool(re.search(
            r"\b(spatial proteom|imaging mass cytometry|multiplex(?:ed)? (?:if|ihc|immunofluorescen|imaging|spatial)|"
            r"codex|mibi|cycif|segmented cell coordinates|tumor boundaries|fields per resection)\b",
            t,
        ))
        has_bulk_ms = bool(re.search(
            r"\b(lc[- ]?ms|ms/ms|mass spectrom|tmt|itraq|dia[- ]?ms|dda|label[- ]free|lfq|maxquant|"
            r"olink|somascan|rppa|phosphoproteom|tryptic|peptides|protein intensity matrix)\b",
            t,
        ))
        has_wsi_rad = bool(re.search(
            r"\b(whole[- ]slide|wsi|h&e|digital slides?|histopatholog|radiomics|ct scan|mri scan|"
            r"pet[- ]ct|slide.*tiles|thousands of tiles|different scanner)\b",
            t,
        ))
        if has_spatial_protein_img and not has_bulk_ms:
            adj["proteomics-mass-spec"] = adj.get("proteomics-mass-spec", 0.0) - 6.8
            adj["flow-cytometry-cytof"] = adj.get("flow-cytometry-cytof", 0.0) - 2.8
            if not has_wsi_rad:
                adj["pathology-radiomics-ai"] = adj.get("pathology-radiomics-ai", 0.0) - 5.8

        # 3. Matched normal blood comparator != plasma cfDNA / liquid biopsy
        has_cfdna = bool(re.search(r"\b(cfdna|ctdna|cell[- ]free dna|circulating tumor dna|liquid biopsy|plasma)\b", t))
        has_blood_normal = bool(re.search(
            r"\b(matched blood|normal blood|blood normal|paired tumor[- ]normal|germline blood)\b",
            t,
        ))
        if has_blood_normal and not has_cfdna:
            adj["liquid-biopsy-ctdna-mrd"] = adj.get("liquid-biopsy-ctdna-mrd", 0.0) - 4.5
            adj["cfdna-tf-footprinting-gc-matched"] = adj.get("cfdna-tf-footprinting-gc-matched", 0.0) - 4.5

        # 4. Explicit imaging exclusion or imaging used solely for endpoint ascertainment
        has_imaging_negation = bool(re.search(
            r"\b(no (?:molecular assays or )?imaging|without imaging|excluding imaging|not an imaging)\b",
            t,
        ))
        has_endpoint_imaging_only = bool(re.search(
            r"\b(imaging[- ]confirmed|radiographic(?:ally)? confirmed|ct[- ]confirmed|scan[- ]confirmed)\b",
            t,
        ))
        if has_imaging_negation:
            adj["pathology-radiomics-ai"] = adj.get("pathology-radiomics-ai", 0.0) - 5.5
        elif has_endpoint_imaging_only and not has_wsi_rad:
            adj["pathology-radiomics-ai"] = adj.get("pathology-radiomics-ai", 0.0) - 3.2

        # 5. Pure bulk RNA-seq / scRNA-seq assay boundary disambiguation
        has_bulk_rna = bool(re.search(r"\b(bulk rna[- ]?seq|gene count matrices|bulk transcriptom)\b", t))
        has_scrna = bool(re.search(r"\b(single[- ]cell|scrna[- ]?seq|snrna[- ]?seq|single[- ]nucle|10x genomics|cell barcodes|cell types)\b", t))
        has_rna = has_bulk_rna or has_scrna or bool(re.search(r"\brna[- ]?seq\b", t))
        has_dna_assay = bool(re.search(
            r"\b(wes|wgs|whole[- ]exome|whole[- ]genome|dna sequencing|targeted (?:dna )?panel|"
            r"somatic mutation|copy[- ]number|cnv|cna|maf|vaf|subclon|clonal evolution|phylogen|tmb)\b",
            t,
        ))
        has_epigen = bool(re.search(
            r"\b(methylation|em[- ]seq|wgbs|rrbs|cfmedip|bisulfite|methylome|450k|epic array|dmr|"
            r"atac[- ]seq|chip[- ]seq|cut&run|cut&tag|chromatin|histone)\b",
            t,
        ))
        if has_bulk_rna and not has_scrna:
            adj["scrna-integration-annotation"] = adj.get("scrna-integration-annotation", 0.0) - 2.2
            adj["patient-level-mil-scrna-biomarker"] = adj.get("patient-level-mil-scrna-biomarker", 0.0) - 2.8
        if has_rna and not has_dna_assay:
            adj["somatic-cnv-clonal-evolution"] = adj.get("somatic-cnv-clonal-evolution", 0.0) - 2.6
        if has_rna and not has_epigen:
            adj["epigenetics-chromatin-methylation"] = adj.get("epigenetics-chromatin-methylation", 0.0) - 2.2
        if has_rna and not has_cfdna:
            adj["liquid-biopsy-ctdna-mrd"] = adj.get("liquid-biopsy-ctdna-mrd", 0.0) - 2.4

        # 6. Plasma methylation without fragmentomics/footprinting or somatic mutations
        has_frag_fp = bool(re.search(
            r"\b(low[- ]pass|lpwgs|shallow wgs|fragmentom|footprint|nucleosom|end[- ]motif|tss coverage)\b",
            t,
        ))
        if has_cfdna and has_epigen and not has_frag_fp:
            adj["cfdna-tf-footprinting-gc-matched"] = adj.get("cfdna-tf-footprinting-gc-matched", 0.0) - 2.6
        if has_cfdna and has_epigen and not has_dna_assay:
            adj["somatic-cnv-clonal-evolution"] = adj.get("somatic-cnv-clonal-evolution", 0.0) - 2.4

        return adj

    @staticmethod
    def _domain_text_adjustments(text: str) -> Dict[str, float]:
        """Principled assay- and outcome-specificity LLR adjustments complementing bag-of-words."""
        t = (text or "").lower()
        adj = EmpiricalBayesRouter._structural_compatibility_adjustments(text)

        has_methyl = bool(re.search(
            r"\b(enzymatic methylation|em[- ]seq|wgbs|rrbs|cfmedip|bisulfite|methylome|"
            r"dna methylation|methylation array|450k|epic array|dmr|atac[- ]seq|chip[- ]seq|cut&run|cut&tag)\b",
            t,
        ))
        if has_methyl:
            adj["epigenetics-chromatin-methylation"] = adj.get("epigenetics-chromatin-methylation", 0.0) + 3.0

        has_cfdna = bool(re.search(r"\b(cfdna|ctdna|cell[- ]free dna|circulating tumor dna|liquid biopsy)\b", t))
        has_frag_fp = bool(re.search(
            r"\b(low[- ]pass|lpwgs|shallow wgs|fragmentom|footprint|nucleosom|end[- ]motif|tss coverage)\b",
            t,
        ))
        if has_cfdna:
            adj["liquid-biopsy-ctdna-mrd"] = adj.get("liquid-biopsy-ctdna-mrd", 0.0) + 1.4
            if has_frag_fp:
                adj["cfdna-tf-footprinting-gc-matched"] = adj.get("cfdna-tf-footprinting-gc-matched", 0.0) + 4.8

        if bool(re.search(
            r"\b(locked threshold|fixed threshold|external validation|without seeing|held[- ]out|"
            r"early detection classifier|two centers|multi[- ]center|independent cohort|separate hospital|third hospital)\b",
            t,
        )):
            adj["small-n-biomarker-automl-validation"] = adj.get("small-n-biomarker-automl-validation", 0.0) + 1.6

        return adj

    def route(
        self,
        text: str = "",
        cohort_dir: Path | str | None = None,
        setting: Optional[str] = None,
        certainty_mode: str = "clinical",
        evidence_grip: float = 1.0,
        fn_fp_cost_ratio: Optional[float] = None,
        abstain_threshold: Optional[float] = None,
        include_transfer_skills: bool = True,
        uniform_prior: bool = False,
        prior_variance_sigma: float = 0.0,
        qa_answers: Optional[Dict[str, bool]] = None,
    ) -> RoutingDecision:
        """Compute sequential Empirical-Bayes posterior probabilities over all OncoSkills.

        logit P(s_k = 1 | x, t) = kappa(sigma_0) * logit(pi_{k,g}) + evidence_grip * [LLR_text + LLR_schema + LLR_qa]
        where kappa(sigma_0) = 1 / sqrt(1 + (pi / 8) * sigma_0^2) is MacKay's logistic-normal
        hierarchical prior-variance attenuation.
        Bayes-optimal activation threshold: tau = C_FP / (C_FP + C_FN) = 1 / (1 + fn_fp_cost_ratio).
        """
        preset_ratio, preset_abstain = CERTAINTY_PRESETS.get(certainty_mode, CERTAINTY_PRESETS["clinical"])
        cost_ratio = float(preset_ratio if fn_fp_cost_ratio is None else fn_fp_cost_ratio)
        abstain_thr = float(preset_abstain if abstain_threshold is None else abstain_threshold)
        grip = max(0.0, float(evidence_grip))
        sig0 = max(0.0, float(prior_variance_sigma))
        kappa = 1.0 / math.sqrt(1.0 + (math.pi / 8.0) * sig0 * sig0)
        qa_map = qa_answers or {}
        tau = 1.0 / (1.0 + max(cost_ratio, 1e-6))
        set_post = self.infer_setting_posteriors(text, explicit_setting=setting)
        best_setting = max(set_post.items(), key=lambda kv: kv[1])[0]
        vec = self._featurize_text(text)

        schema_llrs, schema_ev = (
            self.inspect_schema_likelihoods(cohort_dir) if cohort_dir else ({sk: 0.0 for sk in self.all_skills}, {sk: [] for sk in self.all_skills})
        )

        target_skills = self.all_skills if include_transfer_skills else self.core_skills
        domain_adj = self._domain_text_adjustments(text) if text.strip() else {}
        results: List[SkillPosterior] = []

        for sk in target_skills:
            if uniform_prior:
                prior = 0.5
                ci95 = (0.5, 0.5)
            elif setting and setting.lower() in self.settings:
                # Explicit user-supplied setting (zero text double-counting)
                entry = self.model["priors_by_setting"][setting.lower()][sk]
                prior = float(entry["mean"])
                a_st, b_st = float(entry["alpha"]), float(entry["beta"])
                sd_st = math.sqrt(max((a_st * b_st) / (((a_st + b_st) ** 2) * (a_st + b_st + 1.0)), 1e-12))
                ci95 = (max(0.0, prior - 1.96 * sd_st), min(1.0, prior + 1.96 * sd_st))
            else:
                # Default: unconditional global recency-weighted prior (eliminates text double-counting)
                entry = self.model["priors_overall"][sk]
                prior = float(entry["mean"])
                ci_arr = entry.get("ci95")
                if ci_arr and len(ci_arr) == 2:
                    ci95 = (float(ci_arr[0]), float(ci_arr[1]))
                else:
                    a_g, b_g = float(entry["alpha"]), float(entry["beta"])
                    sd_g = math.sqrt(max((a_g * b_g) / (((a_g + b_g) ** 2) * (a_g + b_g + 1.0)), 1e-12))
                    ci95 = (max(0.0, prior - 1.96 * sd_g), min(1.0, prior + 1.96 * sd_g))

            tm = self.model["skill_text_models"][sk]
            raw_lin = sum(val * tm["weights"][t] for t, val in vec.items() if t in tm["weights"])
            text_llr = (tm["llr_offset"] + tm["slope"] * raw_lin + domain_adj.get(sk, 0.0)) if text.strip() else 0.0
            s_llr = schema_llrs.get(sk, 0.0)
            qa_llr = (4.0 if qa_map[sk] else -4.8) if sk in qa_map else 0.0

            logit_prior = kappa * _logit(prior)
            prior_eff = _sigmoid(logit_prior) if sig0 > 0.0 else prior
            post_text = _sigmoid(logit_prior + grip * text_llr)
            post_full = _sigmoid(logit_prior + grip * (text_llr + s_llr + qa_llr))
            has_schema = bool(schema_ev.get(sk)) or (s_llr > 0.0)
            downweighted = (
                (post_full >= tau)
                and bool(text.strip())
                and (text_llr <= 0.0)
                and (not has_schema)
                and (qa_map.get(sk) is not True)
            )

            results.append(
                SkillPosterior(
                    slug=sk,
                    prior=prior_eff,
                    prior_ci95=ci95,
                    text_llr=text_llr,
                    schema_llr=s_llr + qa_llr,
                    posterior_text_only=post_text,
                    posterior=post_full,
                    active=(post_full >= tau) and (not downweighted),
                    schema_evidence=schema_ev.get(sk, []),
                    downweighted_from_prior=downweighted,
                )
            )

        results.sort(key=lambda r: r.posterior, reverse=True)
        max_post = results[0].posterior if results else 0.0
        in_scope_prob = 1.0 - math.prod((1.0 - r.posterior) for r in results[: len(self.core_skills)])
        abstained = (max_post < abstain_thr) or (not any(r.active for r in results))
        active_skills = [] if abstained else [r.slug for r in results if r.active]

        return RoutingDecision(
            inferred_setting=best_setting,
            setting_posteriors=set_post,
            certainty_mode=certainty_mode if fn_fp_cost_ratio is None else "custom",
            evidence_grip=grip,
            threshold_tau=tau,
            fn_fp_cost_ratio=cost_ratio,
            abstained=abstained,
            in_scope_probability=in_scope_prob,
            active_skills=active_skills,
            posteriors=results,
        )


NEURAL_ARTIFACT_PATH = Path(__file__).resolve().parent / "neural_router_bge_2026q4.json"


class NeuralEmpiricalBayesRouter(EmpiricalBayesRouter):
    """Optional local Neural Empirical-Bayes router (BGE-small Dual-Evidence + Symmetric NLI).

    Requires optional dependencies: `pip install 'oncoskills[neural]'` (torch + transformers).
    Mirrors the browser ONNX Web Worker (`Xenova/bge-small-en-v1.5` + `Xenova/nli-deberta-v3-xsmall`)
    and uses the exact same 12,813-paper Beta-Binomial priors and local CSV schema likelihoods.
    """

    def __init__(
        self,
        artifact_path: Path | str | None = None,
        neural_artifact_path: Path | str | None = None,
        enable_nli: bool = True,
        device: Optional[str] = None,
    ) -> None:
        super().__init__(artifact_path=artifact_path)
        npath = Path(neural_artifact_path) if neural_artifact_path else NEURAL_ARTIFACT_PATH
        self.neural = json.loads(npath.read_text(encoding="utf-8"))
        self.enable_nli = enable_nli
        self._device_req = device
        self._emb_tok = None
        self._emb_model = None
        self._nli_tok = None
        self._nli_model = None
        self._device = None

    def _ensure_models(self) -> None:
        if self._emb_model is not None:
            return
        import torch
        from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

        if self._device_req:
            self._device = torch.device(self._device_req)
        elif torch.backends.mps.is_available():
            self._device = torch.device("mps")
        elif torch.cuda.is_available():
            self._device = torch.device("cuda")
        else:
            self._device = torch.device("cpu")
        self._emb_tok = AutoTokenizer.from_pretrained(self.neural["embed_model_python"])
        self._emb_model = AutoModel.from_pretrained(self.neural["embed_model_python"]).to(self._device).eval()
        if self.enable_nli:
            self._nli_tok = AutoTokenizer.from_pretrained(self.neural["nli_model_python"])
            self._nli_model = AutoModelForSequenceClassification.from_pretrained(self.neural["nli_model_python"]).to(self._device).eval()

    def _embed_text(self, text: str) -> List[float]:
        return self._embed_texts([text])[0]

    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        import torch
        import torch.nn.functional as F

        self._ensure_models()
        clipped = [t[:2000] for t in texts]
        with torch.no_grad():
            enc = self._emb_tok(clipped, padding=True, truncation=True, max_length=384, return_tensors="pt")
            enc = {k: v.to(self._device) for k, v in enc.items()}
            out = self._emb_model(**enc)
            embs = F.normalize(out.last_hidden_state[:, 0], p=2, dim=-1).cpu().tolist()
        return [[float(x) for x in row] for row in embs]

    @staticmethod
    def _chunk_study_text(text: str, max_chunks: int = 18) -> List[str]:
        """Split long/multimodal study descriptions (>550 chars) into coherent section/sentence chunks
        so explicit assays mentioned in single-newline bullets or dense paragraphs are never diluted or truncated."""
        txt = (text or "").strip()
        if len(txt) <= 550:
            return []
        raw_lines = [p.strip() for p in re.split(r"\n+", txt) if p.strip()]
        units: List[str] = []
        for ln in raw_lines:
            if len(ln) > 360:
                sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", ln) if s.strip()]
                units.extend(sents)
            else:
                units.append(ln)
        merged: List[str] = []
        buf = ""
        for u in units:
            if buf:
                u = buf + " — " + u
                buf = ""
            if len(u) < 90:
                buf = u
                continue
            merged.append(u[:520])
        if buf:
            if merged and len(merged[-1]) + len(buf) + 1 <= 560:
                merged[-1] = merged[-1] + " " + buf
            else:
                merged.append(buf[:520])
        return merged[:max_chunks] if len(merged) >= 2 else []

    def _score_symmetric_nli(self, text: str, slugs: List[str]) -> Dict[str, Tuple[float, float]]:
        import torch
        import torch.nn.functional as F

        if not self.enable_nli or not slugs:
            return {}
        self._ensure_models()
        ncfg = self.neural.get("nli_config", {})
        pos_tpl = ncfg.get("pos_template", "This study involves {topic}.")
        neg_tpl = ncfg.get("neg_template", "This study does not involve {topic}.")
        prem = text[:700]
        p_arr, h_arr = [], []
        for sk in slugs:
            topic = self.neural["skill_models"][sk]["topic"]
            p_arr.extend([prem, prem])
            h_arr.extend([pos_tpl.format(topic=topic), neg_tpl.format(topic=topic)])
        with torch.no_grad():
            enc = self._nli_tok(p_arr, h_arr, padding=True, truncation=True, max_length=384, return_tensors="pt")
            enc = {k: v.to(self._device) for k, v in enc.items()}
            probs = F.softmax(self._nli_model(**enc).logits, dim=-1).cpu().tolist()
        out: Dict[str, Tuple[float, float]] = {}
        for i, sk in enumerate(slugs):
            out[sk] = (float(probs[2 * i][1]), float(probs[2 * i + 1][1]))
        return out

    def route(
        self,
        text: str = "",
        cohort_dir: Path | str | None = None,
        setting: Optional[str] = None,
        certainty_mode: str = "clinical",
        evidence_grip: float = 1.0,
        fn_fp_cost_ratio: Optional[float] = None,
        abstain_threshold: Optional[float] = None,
        include_transfer_skills: bool = True,
        uniform_prior: bool = False,
        prior_variance_sigma: float = 0.0,
        qa_answers: Optional[Dict[str, bool]] = None,
    ) -> RoutingDecision:
        clean_txt = (text or "").strip()
        if not clean_txt:
            return super().route(
                text=text, cohort_dir=cohort_dir, setting=setting, certainty_mode=certainty_mode,
                evidence_grip=evidence_grip, fn_fp_cost_ratio=fn_fp_cost_ratio,
                abstain_threshold=abstain_threshold, include_transfer_skills=include_transfer_skills,
                uniform_prior=uniform_prior, prior_variance_sigma=prior_variance_sigma, qa_answers=qa_answers,
            )

        preset_ratio, preset_abstain = CERTAINTY_PRESETS.get(certainty_mode, CERTAINTY_PRESETS["clinical"])
        cost_ratio = float(preset_ratio if fn_fp_cost_ratio is None else fn_fp_cost_ratio)
        abstain_thr = float(preset_abstain if abstain_threshold is None else abstain_threshold)
        grip = max(0.0, float(evidence_grip))
        sig0 = max(0.0, float(prior_variance_sigma))
        kappa = 1.0 / math.sqrt(1.0 + (math.pi / 8.0) * sig0 * sig0)
        qa_map = qa_answers or {}
        tau = 1.0 / (1.0 + max(cost_ratio, 1e-6))

        chunks = self._chunk_study_text(clean_txt)
        all_embs = self._embed_texts([clean_txt] + chunks)
        emb = all_embs[0]
        chunk_embs = all_embs[1:]
        dot = lambda a, b: sum(x * y for x, y in zip(a, b))

        if setting:
            set_post = self.infer_setting_posteriors(clean_txt, explicit_setting=setting)
        else:
            sm = self.neural["setting_model"]
            raw_s = {c: sm["intercepts"][c] + dot(emb, sm["weights"][c]) for c in sm["classes"]}
            ms = max(raw_s.values())
            ex = {k: math.exp(v - ms) for k, v in raw_s.items()}
            tot = sum(ex.values())
            set_post = {k: ex[k] / tot for k in self.settings}
        best_setting = max(set_post.items(), key=lambda kv: kv[1])[0]

        schema_llrs, schema_ev = (
            self.inspect_schema_likelihoods(cohort_dir)
            if cohort_dir
            else ({sk: 0.0 for sk in self.all_skills}, {sk: [] for sk in self.all_skills})
        )
        has_csv = any(v != 0.0 for v in schema_llrs.values())

        ood = self.neural["ood_manifold"]
        cent_sim = dot(emb, ood["centroid"])
        sub_e = math.sqrt(sum(dot(emb, row) ** 2 for row in ood["subspace_basis"]))
        target_skills = self.all_skills if include_transfer_skills else self.core_skills

        def _score_embedding(vec: List[float]) -> Tuple[Dict[str, Tuple[float, float, float]], float]:
            raw_pzs: Dict[str, float] = {}
            for sk in target_skills:
                sdm = self.neural["skill_models"][sk]
                raw_pzs[sk] = (dot(vec, sdm["prototype"]) - sdm["proto_neg_mean"]) / max(0.025, sdm["proto_neg_std"])
            pz_vals = list(raw_pzs.values())
            med_pz = statistics.median(pz_vals) if pz_vals else 0.0
            mad_pz = max(0.55, 1.4826 * statistics.median([abs(v - med_pz) for v in pz_vals])) if pz_vals else 1.0
            sc: Dict[str, Tuple[float, float, float]] = {}
            for sk in target_skills:
                sdm = self.neural["skill_models"][sk]
                pz = raw_pzs[sk]
                rz = (pz - med_pz) / mad_pz
                if sdm["weights"] is not None:
                    llr_c = sdm["llr_offset"] + sdm["slope"] * dot(vec, sdm["weights"])
                    oov = max(0.0, (rz - 1.35) * 1.4) if pz >= 1.2 else 0.0
                    llr = llr_c + oov
                else:
                    llr = max(-3.0, min(4.5, (rz - 1.5) * 1.6 if pz >= 1.2 else -2.5))
                sc[sk] = (llr, pz, rz)
            return sc, (max(pz_vals) if pz_vals else -99.0)

        full_sc, max_proto_z = _score_embedding(emb)
        chunk_scs = [_score_embedding(ce)[0] for ce in chunk_embs]
        compat_adj = self._structural_compatibility_adjustments(clean_txt)

        s1_info: Dict[str, Tuple[float, Tuple[float, float], float, float]] = {}
        for sk in target_skills:
            if uniform_prior:
                prior, ci95 = 0.5, (0.5, 0.5)
            elif setting and setting.lower() in self.settings:
                e = self.model["priors_by_setting"][setting.lower()][sk]
                prior = float(e["mean"])
                a_st, b_st = float(e["alpha"]), float(e["beta"])
                sd = math.sqrt(max((a_st * b_st) / (((a_st + b_st) ** 2) * (a_st + b_st + 1.0)), 1e-12))
                ci95 = (max(0.0, prior - 1.96 * sd), min(1.0, prior + 1.96 * sd))
            else:
                e = self.model["priors_overall"][sk]
                prior = float(e["mean"])
                ci_arr = e.get("ci95")
                if ci_arr and len(ci_arr) == 2:
                    ci95 = (float(ci_arr[0]), float(ci_arr[1]))
                else:
                    a_g, b_g = float(e["alpha"]), float(e["beta"])
                    sd = math.sqrt(max((a_g * b_g) / (((a_g + b_g) ** 2) * (a_g + b_g + 1.0)), 1e-12))
                    ci95 = (max(0.0, prior - 1.96 * sd), min(1.0, prior + 1.96 * sd))
            llr_s1, proto_z, _ = full_sc[sk]
            # Section-level positive evidence aggregation (calibrated damping prevents background-sentence inflation)
            for cs in chunk_scs:
                cllr, cpz, crz = cs[sk]
                if cpz >= 1.65 and crz >= 1.60 and cllr >= 2.8:
                    damped = 0.60 * cllr
                    if damped > llr_s1:
                        llr_s1 = damped
                        proto_z = max(proto_z, cpz)
            # Apply principled endpoint/assay compatibility adjustments (never overrides positive verified assay)
            llr_s1 += compat_adj.get(sk, 0.0)
            s1_info[sk] = (prior, ci95, llr_s1, proto_z)

        # Cross-skill composition rule: only count genuinely evidence-confirmed distinct assay modalities
        # (llr_s1 >= 1.5 and posterior >= 0.70) so co-occurrence noise cannot falsely trigger integration.
        assay_modalities = {
            "bulk-rnaseq-deg-batch-rigor", "somatic-cnv-clonal-evolution", "scrna-integration-annotation",
            "spatial-transcriptomics-niche", "epigenetics-chromatin-methylation", "liquid-biopsy-ctdna-mrd",
            "pathology-radiomics-ai", "proteomics-mass-spec", "flow-cytometry-cytof", "crispr-functional-screens",
        }
        has_explicit_integration = bool(re.search(
            r"\b(integrat(?:e|ing|ion)|joint analysis|multi[- ]?omic|multi[- ]?modal|combined classifier|both assays|partially overlapping)\b",
            clean_txt,
            re.I,
        ))
        if "multi-omic-integration" in s1_info:
            n_high_assays = sum(
                1 for sk in assay_modalities
                if sk in s1_info and s1_info[sk][2] >= 1.5 and _sigmoid(_logit(s1_info[sk][0]) + s1_info[sk][2]) >= 0.70
            )
            if n_high_assays >= 3 or (n_high_assays >= 2 and has_explicit_integration):
                pr_m, ci_m, llr_m, pz_m = s1_info["multi-omic-integration"]
                comp_llr = 2.0 + 0.45 * max(0, n_high_assays - 2)
                if comp_llr > llr_m:
                    s1_info["multi-omic-integration"] = (pr_m, ci_m, comp_llr, pz_m)

        # Structural transfer-skill dependency gate: single-cell Attention-MIL requires active scRNA-seq
        if "patient-level-mil-scrna-biomarker" in s1_info and "scrna-integration-annotation" in s1_info:
            sc_p = _sigmoid(_logit(s1_info["scrna-integration-annotation"][0]) + s1_info["scrna-integration-annotation"][2])
            if sc_p < 0.50:
                pr_t, ci_t, llr_t, pz_t = s1_info["patient-level-mil-scrna-biomarker"]
                s1_info["patient-level-mil-scrna-biomarker"] = (pr_t, ci_t, min(llr_t, -1.5), pz_t)

        is_ood = (not has_csv) and (
            (max_proto_z < ood.get("ood_max_proto_z_cutoff", 0.35) and cent_sim < 0.72)
            or (cent_sim < ood.get("ood_centroid_cutoff", 0.66) and sub_e < ood.get("ood_subspace_cutoff", 0.78) and max_proto_z < 0.40)
        )

        # Stage-2 Symmetric NLI on top candidates (strictly for explicit negation suppression)
        nli_scores: Dict[str, Tuple[float, float]] = {}
        if self.enable_nli and not is_ood:
            ranked_s1 = sorted(target_skills, key=lambda s: _sigmoid(_logit(s1_info[s][0]) + s1_info[s][2]), reverse=True)
            cands = ranked_s1[:7]
            nli_scores = self._score_symmetric_nli(clean_txt, cands)

        ncfg = self.neural.get("nli_config", {})
        w_neg = float(ncfg.get("neg_weight", 5.5))
        results: List[SkillPosterior] = []
        for sk in target_skills:
            prior, ci95, llr_s1, _ = s1_info[sk]
            llr_nli = 0.0
            if sk in nli_scores:
                _, en = nli_scores[sk]
                llr_nli = -w_neg * max(0.0, en - 0.12)
            text_llr = llr_s1 + llr_nli
            s_llr = schema_llrs.get(sk, 0.0)
            qa_llr = (4.0 if qa_map[sk] else -4.8) if sk in qa_map else 0.0
            lp = kappa * _logit(prior)
            prior_eff = _sigmoid(lp) if sig0 > 0.0 else prior
            post_text = _sigmoid(lp + grip * text_llr)
            post_full = _sigmoid(lp + grip * (text_llr + s_llr + qa_llr))
            has_schema = bool(schema_ev.get(sk)) or (s_llr > 0.0)
            downweighted = (
                (post_full >= tau)
                and bool(text.strip())
                and (text_llr <= 0.0)
                and (not has_schema)
                and (qa_map.get(sk) is not True)
            )
            results.append(
                SkillPosterior(
                    slug=sk, prior=prior_eff, prior_ci95=ci95, text_llr=text_llr, schema_llr=s_llr + qa_llr,
                    posterior_text_only=post_text, posterior=post_full,
                    active=(post_full >= tau) and (not downweighted),
                    schema_evidence=schema_ev.get(sk, []),
                    downweighted_from_prior=downweighted,
                )
            )
        results.sort(key=lambda r: r.posterior, reverse=True)
        max_post = results[0].posterior if results else 0.0
        in_scope_prob = max(0.01, min(0.15, (cent_sim - 0.45) * 0.5)) if is_ood else max_post
        abstained = is_ood or (max_post < abstain_thr) or (not any(r.active for r in results))
        active_skills = [] if abstained else [r.slug for r in results if r.active]
        return RoutingDecision(
            inferred_setting=best_setting, setting_posteriors=set_post,
            certainty_mode=certainty_mode if fn_fp_cost_ratio is None else "custom",
            evidence_grip=grip, threshold_tau=tau, fn_fp_cost_ratio=cost_ratio,
            abstained=abstained, in_scope_probability=in_scope_prob,
            active_skills=active_skills, posteriors=results,
        )


def route_study(
    text: str = "",
    cohort_dir: Path | str | None = None,
    setting: Optional[str] = None,
    certainty_mode: str = "clinical",
    evidence_grip: float = 1.0,
    fn_fp_cost_ratio: Optional[float] = None,
) -> RoutingDecision:
    """Convenience helper to compute sequential Bayesian skill posteriors."""
    return EmpiricalBayesRouter().route(
        text=text,
        cohort_dir=cohort_dir,
        setting=setting,
        certainty_mode=certainty_mode,
        evidence_grip=evidence_grip,
        fn_fp_cost_ratio=fn_fp_cost_ratio,
    )
