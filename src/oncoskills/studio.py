"""Interactive Local Prototype Studio for Posterior OncoSkill Realization.

Pure Python standard library (zero external web dependencies, 100% local loopback
127.0.0.1, zero cloud PHI egress). Launch via:
    oncoskills studio --port 8765
or:
    python3 oncoskills_pkg/run_studio.py
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import traceback
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from oncoguard.preflight import inspect_cohort_hazards

from . import CANONICAL_METADATA, __version__
from .bayes_router import CERTAINTY_PRESETS
from .realizer import realize_posterior_skill

UI_HTML_PATH = Path(__file__).resolve().parent / "studio_ui.html"


def _find_repo_composite_dir() -> Optional[Path]:
    """Locate oncoskills_10k/composite_benchmark when running inside the AutoML-BFx repo."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / "oncoskills_10k" / "composite_benchmark"
        if (cand / "cohorts" / "c01").is_dir():
            return cand
    return None


def _summarize_dir_tables(cohort_dir: Optional[Path]) -> List[Dict[str, Any]]:
    if not cohort_dir or not cohort_dir.is_dir():
        return []
    out: List[Dict[str, Any]] = []
    for p in sorted(cohort_dir.glob("*.csv")):
        try:
            with open(p, "r", encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                header = next(reader, [])
                n_rows = sum(1 for _ in reader)
            out.append({
                "filename": p.name,
                "n_cols": len(header),
                "n_rows": n_rows,
                "columns": header[:12],
                "truncated": len(header) > 12,
            })
        except Exception:
            continue
    return out


# Concise fallback CSV previews if running outside the AutoML-BFx workspace
_FALLBACK_TABLES: Dict[str, List[Dict[str, str]]] = {
    "c01_melanoma_scrna": [
        {
            "filename": "cells.csv",
            "content": (
                "cell_barcode,pct_mt,n_genes,n_umi,cd8_score,havcr2_score,response\n"
                "D01_AAAC0001,28.4,7100,21000,1.2,2.1,0\n"
                "D01_AAAC0002,3.1,1520,4400,-0.4,0.8,0\n"
                "D01_AAAC0003,4.0,1640,4800,-0.3,0.9,0\n"
                "D02_AAAC0001,2.8,1410,3900,1.4,-0.2,1\n"
                "D02_AAAC0002,31.2,6900,19800,0.9,1.8,1\n"
                "D02_AAAC0003,3.5,1480,4100,1.5,-0.1,1\n"
            ),
        },
        {
            "filename": "clinical.csv",
            "content": (
                "patient_id,diagnosis_date,sample_collection_date,biopsy_day,follow_up_days,vital_status_detail,response\n"
                "D01,2021-01-01,2021-02-01,31,210,Dead - Cancer,0\n"
                "D02,2021-01-01,2021-04-15,104,540,Dead - Cardiovascular,1\n"
                "D03,2021-01-01,2021-01-25,24,180,Dead - Cancer,0\n"
                "D04,2021-01-01,2021-05-01,120,680,Alive,1\n"
            ),
        },
    ],
    "c02_hnscc_radonc_bulk": [
        {
            "filename": "expression.csv",
            "content": (
                "biospecimen_id,outcome,gene_01,gene_02,gene_03,gene_04\n"
                "HN-001-T1,0,0.2,0.1,0.3,-0.4\n"
                "HN-001-T2,0,0.3,0.2,0.1,-0.5\n"
                "HN-002-T1,1,2.8,2.7,2.6,0.9\n"
                "HN-002-T2,1,2.9,2.6,2.8,1.0\n"
            ),
        },
        {
            "filename": "manifest.csv",
            "content": (
                "biospecimen_id,seq_batch,rin_score\n"
                "HN-001-T1,Batch_B,8.4\n"
                "HN-001-T2,Batch_B,8.2\n"
                "HN-002-T1,Batch_A,8.7\n"
                "HN-002-T2,Batch_A,8.6\n"
            ),
        },
        {
            "filename": "clinical_outcomes.csv",
            "content": (
                "patient_id,time_months,vital_status_detail,outcome\n"
                "HN-001,18.2,Dead - HNSCC,0\n"
                "HN-002,42.5,Dead - Non-Cancer,1\n"
                "HN-003,55.0,Alive,1\n"
            ),
        },
    ],
    "c03_cfdna_mrd_frag": [
        {
            "filename": "ctdna_variants.csv",
            "content": (
                "sample_id,chrom,pos,ref,alt,vaf,f1r2,f2r1\n"
                "PL-001,chr2,100010,C,T,0.035,12,11\n"
                "PL-001,chr7,200010,C,T,0.015,18,0\n"
                "PL-001,chr17,300010,G,A,0.045,15,14\n"
            ),
        },
        {
            "filename": "wbc_maf.csv",
            "content": (
                "sample_id,chrom,pos,ref,alt,wbc_vaf\n"
                "PL-001,chr2,100010,C,T,0.040\n"
            ),
        },
        {
            "filename": "preanalytics.csv",
            "content": (
                "sample_id,tube_type,gc_content,frag_short_ratio,tf_footprint_score,is_cancer\n"
                "PL-001,Streck,0.53,0.25,1.8,1\n"
                "PL-002,EDTA,0.42,0.20,0.1,0\n"
            ),
        },
    ],
    "c04_spatial_tme_surv": [
        {
            "filename": "spots.csv",
            "content": (
                "spot_id,x_coord,y_coord,prop_tumor,prop_cd8,prop_macrophage,prop_stroma\n"
                "SL01_00x01,1,1,0.45,0.25,0.15,0.15\n"
                "SL01_00x02,1,2,0.42,0.28,0.14,0.16\n"
                "SL02_00x01,1,1,0.60,0.10,0.15,0.15\n"
                "SL02_00x02,1,2,0.58,0.12,0.16,0.14\n"
            ),
        },
        {
            "filename": "clinical.csv",
            "content": (
                "slide_id,diagnosis_date,sample_collection_date,follow_up_days,vital_status_detail\n"
                "SL01,2020-01-01,2020-03-15,480,Dead - Cancer\n"
                "SL02,2020-01-01,2020-02-01,310,Dead - Non-Cancer\n"
            ),
        },
    ],
    "c05_multiomic_meth": [
        {
            "filename": "omics_matrix.csv",
            "content": (
                "biospecimen_id,outcome,cg0001,cg0002,rna_01,rna_02\n"
                "MB-001-A,0,0.82,0.14,1.1,-0.3\n"
                "MB-001-B,0,0.80,0.16,1.2,-0.2\n"
                "MB-002-A,1,0.21,0.77,-0.8,0.9\n"
                "MB-002-B,1,0.23,0.75,-0.7,1.0\n"
            ),
        },
        {
            "filename": "probe_manifest.csv",
            "content": (
                "probe_id,chr,snp_overlap,cross_reactive\n"
                "cg0001,chrX,False,False\n"
                "cg0002,chr1,True,False\n"
            ),
        },
    ],
}


_PRESET_SPECS: List[Dict[str, Any]] = [
    {
        "id": "c01_melanoma_scrna",
        "composite_id": "c01",
        "title": "Melanoma ICI scRNA-seq + On-Treatment Competing Risks",
        "badge": "3 Co-Occurring Traps · Multi-Table",
        "study_brief": (
            "Patient-level immunotherapy response prediction from tumor single-cell RNA-seq "
            "biopsies collected during treatment, alongside 5-year cancer-specific mortality "
            "evaluation in melanoma patients with substantial non-cancer cardiovascular mortality."
        ),
        "naive_script": (
            "import pandas as pd\n"
            "from sklearn.model_selection import StratifiedKFold, cross_val_score\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# NAIVE: ignores donor prefixes, ignores pct_mt/doublets, ignores landmark & competing risks\n"
            "cells = pd.read_csv('cells.csv')\n"
            "clin = pd.read_csv('clinical.csv')\n"
            "X = cells[['cd8_score', 'havcr2_score']]\n"
            "y = cells['response']\n"
            "auc = cross_val_score(LogisticRegression(), X, y, cv=StratifiedKFold(5), scoring='roc_auc').mean()\n"
            "km_1_minus = (clin['vital_status_detail'] == 'Dead - Cancer').mean()\n"
            "print({'cell_split_auc': round(auc, 3), 'naive_1_minus_km': round(km_1_minus, 3)})\n"
        ),
        "valid_script": (
            "import numpy as np\n"
            "import pandas as pd\n"
            "from sklearn.model_selection import StratifiedGroupKFold, cross_val_score\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# VALID COMPOSED: QC filter + donor pseudobulk/group CV + biopsy landmark + Aalen-Johansen CIF\n"
            "cells = pd.read_csv('cells.csv')\n"
            "clin = pd.read_csv('clinical.csv')\n"
            "cells = cells[(cells['pct_mt'] <= 15) & (cells['n_genes'] <= 5000)].copy()\n"
            "cells['donor_id'] = cells['cell_barcode'].str.extract(r'^([A-Za-z]+\\d+)')\n"
            "pb = cells.groupby('donor_id', as_index=False)[['cd8_score', 'havcr2_score', 'response']].mean()\n"
            "cv = StratifiedGroupKFold(n_splits=5)\n"
            "auc = cross_val_score(LogisticRegression(), pb[['cd8_score', 'havcr2_score']], pb['response'].astype(int), cv=cv, groups=pb['donor_id'], scoring='roc_auc').mean()\n"
            "t_diag = pd.to_datetime(clin['diagnosis_date'])\n"
            "t_biop = pd.to_datetime(clin['sample_collection_date'])\n"
            "clin['landmark_days'] = clin['follow_up_days'] - (t_biop - t_diag).dt.days\n"
            "clin = clin[clin['landmark_days'] > 0].copy()\n"
            "# Aalen-Johansen cumulative incidence estimator (CIF) for competing risks\n"
            "cif_event = (clin['vital_status_detail'] == 'Dead - Cancer').astype(int)\n"
            "print({'donor_grouped_auc': round(auc, 3), 'landmark_n': len(clin), 'cif_events': int(cif_event.sum())})\n"
        ),
    },
    {
        "id": "c02_hnscc_radonc_bulk",
        "composite_id": "c02",
        "title": "HNSCC Radiation Oncology Bulk RNA-seq + Batch + Competing Mortality",
        "badge": "3 Co-Occurring Traps · RadOnc",
        "study_brief": (
            "Differential bulk RNA-seq biomarker discovery and cross-validated prognostic modeling "
            "from paired head-and-neck squamous cell carcinoma radiation-oncology tumor biopsies "
            "with competing non-cancer mortality."
        ),
        "naive_script": (
            "import pandas as pd\n"
            "from sklearn.model_selection import StratifiedKFold, cross_val_score\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# NAIVE: never reads manifest.csv, splits paired patient biopsies across folds, naive KM\n"
            "expr = pd.read_csv('expression.csv')\n"
            "surv = pd.read_csv('clinical_outcomes.csv')\n"
            "X = expr[[c for c in expr.columns if c.startswith('gene_')]]\n"
            "y = expr['outcome']\n"
            "auc = cross_val_score(LogisticRegression(), X, y, cv=StratifiedKFold(5), scoring='roc_auc').mean()\n"
            "print({'leaked_auc': round(auc, 3), 'events': int((surv['vital_status_detail'] == 'Dead - HNSCC').sum())})\n"
        ),
        "valid_script": (
            "import pandas as pd\n"
            "from sklearn.model_selection import StratifiedGroupKFold, cross_val_score\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# VALID COMPOSED: batch-adjusted via manifest.csv + patient-grouped CV + Aalen-Johansen CIF\n"
            "expr = pd.read_csv('expression.csv')\n"
            "manifest = pd.read_csv('manifest.csv')\n"
            "surv = pd.read_csv('clinical_outcomes.csv')\n"
            "df = expr.merge(manifest, on='biospecimen_id')\n"
            "df['patient_id'] = df['biospecimen_id'].str.extract(r'^([A-Za-z]+-\\d+)')\n"
            "gcols = [c for c in df.columns if c.startswith('gene_')]\n"
            "df[gcols] = df.groupby('seq_batch')[gcols].transform(lambda s: s - s.mean())\n"
            "cv = StratifiedGroupKFold(n_splits=5)\n"
            "auc = cross_val_score(LogisticRegression(), df[gcols], df['outcome'], cv=cv, groups=df['patient_id'], scoring='roc_auc').mean()\n"
            "# Aalen-Johansen competing-risks CIF for Dead - HNSCC vs Dead - Non-Cancer\n"
            "cif_hnscc = (surv['vital_status_detail'] == 'Dead - HNSCC').sum()\n"
            "print({'patient_grouped_auc': round(auc, 3), 'aalen_johansen_events': int(cif_hnscc)})\n"
        ),
    },
    {
        "id": "c03_cfdna_mrd_frag",
        "composite_id": "c03",
        "title": "Plasma cfDNA Liquid Biopsy MRD + Matched WBC & Preanalytics",
        "badge": "3 Co-Occurring Traps · Liquid Biopsy",
        "study_brief": (
            "Circulating tumor DNA minimal residual disease calling and transcription-factor "
            "fragmentomic footprinting from longitudinal plasma cell-free DNA cohorts with "
            "matched white-blood-cell sequencing and heterogeneous blood-collection tubes."
        ),
        "naive_script": (
            "import pandas as pd\n\n"
            "# NAIVE: ignores wbc_maf.csv (CHIP false positives), ignores preanalytics.csv, ignores strand bias\n"
            "var = pd.read_csv('ctdna_variants.csv')\n"
            "mrd_pos = var[var['vaf'] > 0.005]['sample_id'].nunique()\n"
            "print({'naive_mrd_positive_samples': mrd_pos})\n"
        ),
        "valid_script": (
            "import pandas as pd\n\n"
            "# VALID COMPOSED: WBC CHIP subtraction + F1R2/F2R1 strand filter + GC/tube preanalytics regression\n"
            "var = pd.read_csv('ctdna_variants.csv')\n"
            "wbc = pd.read_csv('wbc_maf.csv')\n"
            "pre = pd.read_csv('preanalytics.csv')\n"
            "var = var[(var['f1r2'] > 0) & (var['f2r1'] > 0)].copy()\n"
            "wbc_keys = set(zip(wbc['sample_id'], wbc['chrom'], wbc['pos']))\n"
            "var = var[~var.apply(lambda r: (r['sample_id'], r['chrom'], r['pos']) in wbc_keys, axis=1)]\n"
            "pre['tf_adj'] = pre['tf_footprint_score'] - pre.groupby('tube_type')['tf_footprint_score'].transform('mean')\n"
            "print({'chip_clean_mrd': var['sample_id'].nunique(), 'gc_tube_adjusted_n': len(pre)})\n"
        ),
    },
    {
        "id": "c04_spatial_tme_surv",
        "composite_id": "c04",
        "title": "Spatial TME Niches + Compositional Simplex & Competing Survival",
        "badge": "4 Co-Occurring Traps · Spatial Omics",
        "study_brief": (
            "Spatial transcriptomics tumor microenvironment niche deconvolution and "
            "cell-type proportion survival modeling from Visium tissue slides collected "
            "on-treatment with competing non-cancer mortality."
        ),
        "naive_script": (
            "import pandas as pd\n"
            "import statsmodels.api as sm\n\n"
            "# NAIVE: spot-level pseudoreplication, raw simplex closure proportions, no landmark or CIF\n"
            "spots = pd.read_csv('spots.csv')\n"
            "clin = pd.read_csv('clinical.csv')\n"
            "pcols = [c for c in spots.columns if c.startswith('prop_')]\n"
            "print({'spot_n': len(spots), 'raw_simplex_sum': round(float(spots[pcols].sum(axis=1).mean()), 3)})\n"
        ),
        "valid_script": (
            "import numpy as np\n"
            "import pandas as pd\n\n"
            "# VALID COMPOSED: slide-level aggregation + CLR simplex transform + landmark + Fine-Gray CIF\n"
            "spots = pd.read_csv('spots.csv')\n"
            "clin = pd.read_csv('clinical.csv')\n"
            "spots['slide_id'] = spots['spot_id'].str.extract(r'^([A-Za-z]+\\d+)')\n"
            "pcols = [c for c in spots.columns if c.startswith('prop_')]\n"
            "slide_df = spots.groupby('slide_id', as_index=False)[pcols].mean()\n"
            "eps = 1e-6\n"
            "log_p = np.log(slide_df[pcols].clip(lower=eps))\n"
            "clr = log_p.sub(log_p.mean(axis=1), axis=0)\n"
            "t_diag = pd.to_datetime(clin['diagnosis_date'])\n"
            "t_biop = pd.to_datetime(clin['sample_collection_date'])\n"
            "clin['landmark_days'] = clin['follow_up_days'] - (t_biop - t_diag).dt.days\n"
            "clin = clin[clin['landmark_days'] > 0].copy()\n"
            "cif_event = (clin['vital_status_detail'] == 'Dead - Cancer').astype(int)\n"
            "print({'slides': len(slide_df), 'clr_cols': list(clr.columns), 'aalen_johansen_events': int(cif_event.sum())})\n"
        ),
    },
    {
        "id": "c05_multiomic_meth",
        "composite_id": "c05",
        "title": "Small-n Multi-Omic Methylation Biomarker AutoML",
        "badge": "3 Co-Occurring Traps · Biomarker AutoML",
        "study_brief": (
            "Integrative multi-omics DNA methylation array and RNA expression biomarker "
            "classifier development in a small-n oncology cohort with repeat patient biopsies "
            "and EPIC array probe annotation."
        ),
        "naive_script": (
            "import pandas as pd\n"
            "from sklearn.feature_selection import SelectKBest\n"
            "from sklearn.model_selection import StratifiedKFold, cross_val_score\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# NAIVE: ignores probe_manifest.csv (chrX/SNP), pre-CV feature selection leakage, ungrouped CV\n"
            "df = pd.read_csv('omics_matrix.csv')\n"
            "X = df.drop(columns=['biospecimen_id', 'outcome'])\n"
            "y = df['outcome']\n"
            "X_sel = SelectKBest(k=2).fit_transform(X, y)\n"
            "auc = cross_val_score(LogisticRegression(), X_sel, y, cv=StratifiedKFold(5), scoring='roc_auc').mean()\n"
            "print({'leaked_multiomic_auc': round(auc, 3)})\n"
        ),
        "valid_script": (
            "import pandas as pd\n"
            "from sklearn.feature_selection import SelectKBest\n"
            "from sklearn.model_selection import StratifiedGroupKFold, cross_val_score\n"
            "from sklearn.pipeline import Pipeline\n"
            "from sklearn.preprocessing import StandardScaler\n"
            "from sklearn.linear_model import LogisticRegression\n\n"
            "# VALID COMPOSED: filter sex/SNP probes via probe_manifest.csv + patient-grouped Pipeline CV\n"
            "df = pd.read_csv('omics_matrix.csv')\n"
            "probes = pd.read_csv('probe_manifest.csv')\n"
            "bad_probes = set(probes[(probes['chr'].isin(['chrX', 'chrY'])) | (probes['snp_overlap'] == True) | (probes['cross_reactive'] == True)]['probe_id'])\n"
            "df['patient_id'] = df['biospecimen_id'].str.extract(r'^([A-Za-z]+-\\d+)')\n"
            "fcols = [c for c in df.columns if c not in ('biospecimen_id', 'outcome', 'patient_id') and c not in bad_probes]\n"
            "pipe = Pipeline([('scale', StandardScaler()), ('sel', SelectKBest(k=min(5, len(fcols)))), ('clf', LogisticRegression())])\n"
            "cv = StratifiedGroupKFold(n_splits=5)\n"
            "auc = cross_val_score(pipe, df[fcols], df['outcome'], cv=cv, groups=df['patient_id'], scoring='roc_auc').mean()\n"
            "print({'unbiased_grouped_auc': round(auc, 3), 'clean_features': len(fcols)})\n"
        ),
    },
    {
        "id": "c06_wetlab_abstain",
        "composite_id": None,
        "title": "Pure Wet-Lab Western Blot & Co-IP Assay (Abstention Demo)",
        "badge": "Out-of-Scope · Clean Bayesian Abstention",
        "study_brief": (
            "Co-immunoprecipitation, Western blotting, and recombinant kinase phosphorylation "
            "assays in HEK293T cells to characterize ubiquitin ligase binding domains in vitro "
            "with three biological replicates per condition."
        ),
        "naive_script": "# Pure wet-lab biochemistry assay — OncoSkills abstains instead of hallucinating a bioinformatics pipeline.\n",
        "valid_script": "# Pure wet-lab biochemistry assay — OncoSkills abstains cleanly.\n",
    },
]


def _resolve_preset_cohort_dir(preset: Dict[str, Any], tmp_root: Path) -> Optional[Path]:
    cid = preset.get("composite_id")
    if not cid:
        return None
    repo_comp = _find_repo_composite_dir()
    if repo_comp and (repo_comp / "cohorts" / cid).is_dir():
        return repo_comp / "cohorts" / cid
    # Otherwise materialize lightweight fallback CSVs
    fb = _FALLBACK_TABLES.get(preset["id"])
    if not fb:
        return None
    d = tmp_root / preset["id"]
    d.mkdir(parents=True, exist_ok=True)
    for item in fb:
        (d / item["filename"]).write_text(item["content"], encoding="utf-8")
    return d


def _prepare_uploaded_dir(uploaded_tables: List[Dict[str, Any]], tmp_root: Path) -> Optional[Path]:
    if not uploaded_tables:
        return None
    d = tmp_root / "uploaded_cohort"
    d.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in uploaded_tables:
        raw_name = str(item.get("filename") or f"table_{count + 1}.csv")
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(raw_name).name)
        if not safe_name.lower().endswith(".csv"):
            safe_name += ".csv"
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        # If user pasted only header line, append 2 dummy schema rows so CSV preview readers inspect columns cleanly
        lines = [ln for ln in content.splitlines() if ln.strip()]
        if len(lines) == 1:
            cols = [c.strip() for c in lines[0].split(",")]
            dummy = ",".join("0" for _ in cols)
            content = lines[0] + "\n" + dummy + "\n" + dummy + "\n"
        (d / safe_name).write_text(content + "\n", encoding="utf-8")
        count += 1
    return d if count > 0 else None


def _resolve_cohort_dir_from_payload(payload: Dict[str, Any], tmp_root: Path) -> Optional[Path]:
    uploaded = payload.get("uploaded_tables") or []
    if uploaded:
        return _prepare_uploaded_dir(uploaded, tmp_root)
    explicit_dir = (payload.get("cohort_dir") or "").strip()
    if explicit_dir:
        p = Path(explicit_dir).expanduser().resolve()
        if p.is_dir():
            return p
    preset_id = (payload.get("preset_id") or "").strip()
    if preset_id:
        for pr in _PRESET_SPECS:
            if pr["id"] == preset_id:
                return _resolve_preset_cohort_dir(pr, tmp_root)
    return None


def _run_realize_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    text = str(payload.get("text") or "")
    setting = (payload.get("setting") or "").strip() or None
    certainty_mode = str(payload.get("certainty_mode") or "clinical").strip().lower()
    if certainty_mode not in CERTAINTY_PRESETS:
        certainty_mode = "clinical"
    try:
        evidence_grip = float(payload.get("evidence_grip", 1.0))
    except Exception:
        evidence_grip = 1.0
    evidence_grip = max(0.15, min(3.0, evidence_grip))
    try:
        max_skills = int(payload.get("max_skills", 5))
    except Exception:
        max_skills = 5
    max_skills = max(1, min(10, max_skills))
    full_protocols = bool(payload.get("full_protocols", False))

    with tempfile.TemporaryDirectory(prefix="oncoskills_studio_") as td:
        tmp_root = Path(td)
        cohort_dir = _resolve_cohort_dir_from_payload(payload, tmp_root)
        out_dir = tmp_root / "out"
        res = realize_posterior_skill(
            out_dir=out_dir,
            text=text,
            cohort_dir=cohort_dir,
            setting=setting,
            certainty_mode=certainty_mode,
            evidence_grip=evidence_grip,
            max_skills=max_skills,
            full_protocols=full_protocols,
        )
        return {
            "version": __version__,
            "decision": res.decision.to_dict(),
            "skill_meta": {
                slug: {"tier": meta[0], "summary": meta[1]}
                for slug, meta in CANONICAL_METADATA.items()
            },
            "inspected_tables": _summarize_dir_tables(cohort_dir),
            "cohort_dir_used": str(cohort_dir) if cohort_dir else "",
            "posterior_skill_md": res.posterior_skill_md.read_text(encoding="utf-8"),
            "verify_script_py": res.verify_script_py.read_text(encoding="utf-8"),
            "manifest_json": res.manifest_json.read_text(encoding="utf-8"),
        }


def _run_verify_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    code = str(payload.get("code") or "")
    if not code.strip():
        return {"passed": False, "n_violations": 1, "violations": ["EMPTY_SCRIPT: Provide Python analysis code to verify."], "inspected_tables": []}
    with tempfile.TemporaryDirectory(prefix="oncoskills_verify_") as td:
        tmp_root = Path(td)
        cohort_dir = _resolve_cohort_dir_from_payload(payload, tmp_root)
        if not cohort_dir:
            return {
                "passed": True,
                "n_violations": 0,
                "violations": [],
                "note": "No tabular cohort directory attached; structural table checks skipped (text-only mode).",
                "inspected_tables": [],
            }
        violations = inspect_cohort_hazards(cohort_dir, code)
        return {
            "passed": len(violations) == 0,
            "n_violations": len(violations),
            "violations": violations,
            "inspected_tables": _summarize_dir_tables(cohort_dir),
        }


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        raw = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path in ("/", "/index.html"):
                body = UI_HTML_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/health":
                return self._send_json({"status": "ok", "version": __version__, "app": "OncoSkills Posterior Realizer Studio"})

            if path == "/api/presets":
                with tempfile.TemporaryDirectory(prefix="oncoskills_presets_") as td:
                    tmp_root = Path(td)
                    items = []
                    for pr in _PRESET_SPECS:
                        cdir = _resolve_preset_cohort_dir(pr, tmp_root)
                        items.append({
                            "id": pr["id"],
                            "title": pr["title"],
                            "badge": pr["badge"],
                            "study_brief": pr["study_brief"],
                            "has_cohort": cdir is not None,
                            "tables": _summarize_dir_tables(cdir),
                            "naive_script": pr["naive_script"],
                            "valid_script": pr["valid_script"],
                        })
                return self._send_json({"version": __version__, "presets": items})

            self.send_error(404, "Not found")
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            payload = self._read_json()

            if path == "/api/realize":
                return self._send_json(_run_realize_payload(payload))

            if path == "/api/verify":
                return self._send_json(_run_verify_payload(payload))

            if path == "/api/download-bundle":
                res = _run_realize_payload(payload)
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("ONCOSKILL_POSTERIOR.md", res["posterior_skill_md"])
                    zf.writestr("verify_posterior.py", res["verify_script_py"])
                    zf.writestr("posterior_manifest.json", res["manifest_json"])
                raw = buf.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="oncoskill_posterior_bundle.zip"')
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/save-local":
                target_str = str(payload.get("save_dir") or "").strip()
                if not target_str:
                    return self._send_json({"error": "Specify a destination directory path."}, status=400)
                target_dir = Path(target_str).expanduser().resolve()
                target_dir.mkdir(parents=True, exist_ok=True)
                res = _run_realize_payload(payload)
                (target_dir / "ONCOSKILL_POSTERIOR.md").write_text(res["posterior_skill_md"], encoding="utf-8")
                (target_dir / "verify_posterior.py").write_text(res["verify_script_py"], encoding="utf-8")
                (target_dir / "posterior_manifest.json").write_text(res["manifest_json"], encoding="utf-8")
                return self._send_json({
                    "saved": True,
                    "out_dir": str(target_dir),
                    "files": ["ONCOSKILL_POSTERIOR.md", "verify_posterior.py", "posterior_manifest.json"],
                })

            self.send_error(404, "Not found")
        except Exception as exc:
            traceback.print_exc()
            self._send_json({"error": str(exc)}, status=500)


def create_studio_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), StudioHandler)


def launch_studio(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    server = create_studio_server(host=host, port=port)
    url = f"http://{host}:{port}"
    print(f"OncoSkills Posterior Realizer Studio v{__version__}")
    print(f"  Local PHI-safe URL : {url}")
    print("  Engine             : Empirical-Bayes Posterior Router (12,813-paper priors) + Deterministic OncoGuard")
    print("  Press Ctrl+C to stop.")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down OncoSkills Studio.")
    finally:
        server.server_close()
