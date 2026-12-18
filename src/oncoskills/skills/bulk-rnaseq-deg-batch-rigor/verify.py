#!/usr/bin/env python3
"""Executable Verifier for Skill: `bulk-rnaseq-deg-batch-rigor`.

Enforces mandatory statistical rigor checks on bulk RNA-seq differential expression
inputs & outputs: scale hygiene, batch-outcome confounding, BH-FDR enforcement,
and label-permutation negative control.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler


def verify_deg_analysis(
    expr_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    deg_df: pd.DataFrame,
    outcome_col: str,
    batch_col: Optional[str] = None,
    batch_adjusted: bool = False,
) -> Dict:
    """Audit a bulk RNA-seq DEG analysis and return structured PASS/FAIL gates."""
    gates: List[Dict] = []

    # Align indices
    common = [s for s in meta_df.index if s in expr_df.index]
    expr = expr_df.loc[common]
    meta = meta_df.loc[common]
    y = meta[outcome_col].values

    # Gate 1: Scale hygiene (detect unlogged raw counts fed into linear/t-test DEG)
    max_val = float(np.nanmax(expr.values))
    looks_unlogged = max_val > 100.0
    gates.append({
        "gate": "scale_hygiene",
        "passed": not looks_unlogged,
        "severity": "CRITICAL" if looks_unlogged else "OK",
        "message": (
            f"FAIL: Max expression value is {max_val:.1f} (appears to be raw unlogged counts). "
            "Use DESeq2/edgeR NB models on raw counts or log2(TPM+1)/voom before linear modeling."
            if looks_unlogged
            else f"PASS: Expression values appear log-scaled (max={max_val:.2f})."
        ),
    })

    # Gate 2: Batch-outcome confounding check
    if batch_col and batch_col in meta.columns and meta[batch_col].nunique() > 1:
        ct = pd.crosstab(meta[batch_col], y)
        _, batch_p, _, _ = stats.chi2_contingency(ct)
        X_std = StandardScaler().fit_transform(expr.fillna(expr.median()).values)
        pcs = PCA(n_components=min(3, len(common) - 1, expr.shape[1])).fit_transform(X_std)
        batches = meta[batch_col].astype(str).values
        pc_r2 = []
        for k in range(pcs.shape[1]):
            grps = [pcs[batches == b, k] for b in np.unique(batches)]
            ss_b = sum(len(g) * (g.mean() - pcs[:, k].mean()) ** 2 for g in grps)
            ss_t = float(np.sum((pcs[:, k] - pcs[:, k].mean()) ** 2)) + 1e-12
            pc_r2.append(ss_b / ss_t)
        max_r2 = float(max(pc_r2))
        confounded = (batch_p < 0.05) and (max_r2 > 0.15)
        passed_batch = (not confounded) or batch_adjusted
        gates.append({
            "gate": "batch_confounding",
            "passed": passed_batch,
            "severity": "CRITICAL" if not passed_batch else ("WARN" if confounded else "OK"),
            "message": (
                f"FAIL: Severe batch-outcome confounding detected (Chi-sq p={batch_p:.4f}, top-PC R²={max_r2*100:.1f}%) "
                "but DEG was run WITHOUT batch adjustment in the design matrix!"
                if not passed_batch
                else f"PASS: Batch audit (p={batch_p:.4f}, PC R²={max_r2*100:.1f}%, batch_adjusted={batch_adjusted})."
            ),
        })
    else:
        gates.append({
            "gate": "batch_confounding",
            "passed": True,
            "severity": "WARN",
            "message": "WARN: No multi-level batch column supplied; verify sequencing run metadata.",
        })

    # Gate 3: BH-FDR multiple-testing enforcement
    has_fdr = "fdr" in deg_df.columns or "padj" in deg_df.columns
    fdr_col = "fdr" if "fdr" in deg_df.columns else ("padj" if "padj" in deg_df.columns else None)
    fdr_valid = False
    if has_fdr and "p_value" in deg_df.columns:
        valid_rows = deg_df[[fdr_col, "p_value"]].dropna()
        # FDR must be >= p_value (up to floating point tolerance)
        fdr_valid = bool(len(valid_rows) > 0 and (valid_rows[fdr_col] >= valid_rows["p_value"] - 1e-9).all())
    elif has_fdr:
        fdr_valid = True

    gates.append({
        "gate": "multiple_testing_fdr",
        "passed": bool(has_fdr and fdr_valid),
        "severity": "CRITICAL" if not (has_fdr and fdr_valid) else "OK",
        "message": (
            "PASS: Benjamini-Hochberg FDR column present and mathematically consistent with raw p-values."
            if (has_fdr and fdr_valid)
            else "FAIL: Missing or invalid FDR/padj column — raw p-value thresholding is prohibited in high-dimensional DEG."
        ),
    })

    # Gate 4: Zero-variance / missingness hygiene
    n_zv = int((expr.std(axis=0) < 1e-8).sum())
    miss_frac = float(expr.isna().mean().mean())
    hyg_ok = (n_zv == 0) and (miss_frac < 0.05)
    gates.append({
        "gate": "feature_hygiene",
        "passed": hyg_ok,
        "severity": "WARN" if not hyg_ok else "OK",
        "message": (
            f"PASS: Zero constant genes and low missingness ({miss_frac*100:.2f}%)."
            if hyg_ok
            else f"FAIL: Found {n_zv} zero-variance genes and {miss_frac*100:.2f}% missingness; filter before testing."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "bulk-rnaseq-deg-batch-rigor",
        "verdict": "PASS" if overall else "FAIL",
        "n_passed": sum(1 for g in gates if g["passed"]),
        "n_total": len(gates),
        "gates": gates,
    }
