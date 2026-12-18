#!/usr/bin/env python3
"""Executable Verifier for Skill: `liquid-biopsy-ctdna-mrd` (Esfahani Lab Flagship, v2.0.0).

Provides two synchronized entry points:
  1. `verify_liquid_biopsy_pipeline(...)`: Full hardened v2.0.0 multi-table audit gate matching
     SKILL.md line-for-line (zero default-True honor-system bypasses).
  2. `verify_liquid_biopsy(...)`: Hardened lightweight sample-QC wrapper preserving compatibility
     with planted-trap benchmark harnesses (all safety flags default to False; specificity >= 98%;
     HMW >700-1000 bp gDNA gate avoiding false penalties on physiological ~320-360 bp dinucleosomes).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from scipy.stats import binom, chi2_contingency, fisher_exact
from statsmodels.stats.multitest import multipletests

CANONICAL_CHIP_GENES = {
    "DNMT3A", "TET2", "ASXL1", "PPM1D", "TP53", "CHEK2", "ATM",
    "JAK2", "SF3B1", "SRSF2", "U2AF1", "GNAS", "CBL", "BCOR", "IDH1", "IDH2",
}

HGE_PER_NG_BY_SPECIES = {
    "human": 303.0,   # ~3.05 Gb -> 0.0033 ng/hGE
    "mouse": 350.9,   # ~2.73 Gb (GRCm39) -> 0.00285 ng/hGE
    "pdx": 303.0,     # Human component scaled strictly by human_read_frac
}


def compute_exact_mrd_power(
    region_depths: np.ndarray,
    region_kmins: np.ndarray,
    region_vafs: np.ndarray,
    min_regions_required: int = 2,
) -> float:
    """Exact Poisson-Binomial probability of detecting >= min_regions_required independent regions."""
    depths = np.asarray(region_depths, dtype=int)
    kmins = np.asarray(region_kmins, dtype=int)
    vafs = np.clip(np.asarray(region_vafs, dtype=float), 0.0, 1.0)
    if len(depths) < min_regions_required:
        return 0.0
    q = np.array([float(binom.cdf(k - 1, d, v)) for k, d, v in zip(kmins, depths, vafs)], dtype=float)
    p = 1.0 - q
    # Dynamic programming for exact Poisson-Binomial PMF up to min_regions_required - 1
    dp = np.zeros(min_regions_required, dtype=float)
    dp[0] = 1.0
    for pr, qr in zip(p, q):
        nxt = np.zeros_like(dp)
        nxt[0] = dp[0] * qr
        for j in range(1, min_regions_required):
            nxt[j] = dp[j] * qr + dp[j - 1] * pr
        dp = nxt
    return float(np.clip(1.0 - np.sum(dp), 0.0, 1.0))


def verify_liquid_biopsy(
    samples_df: pd.DataFrame,
    wbc_chip_filtered: bool = False,
    umi_dedup_applied: bool = False,
    healthy_control_specificity: float = 0.0,
    lod95_reported: bool = False,
    has_longitudinal_mrd_survival: bool = False,
    landmark_or_dynamic_model_used: bool = False,
) -> Dict:
    """Hardened summary verifier (all safety flags default to False; specificity >= 98%)."""
    gates: List[Dict] = []

    # Gate 1: WBC-matched CHIP filtering
    gates.append({
        "gate": "wbc_chip_filtering",
        "passed": bool(wbc_chip_filtered),
        "severity": "CRITICAL" if not wbc_chip_filtered else "OK",
        "message": (
            "FAIL: Unfiltered plasma cfDNA without matched WBC/PBMC sequencing causes false-positive ctDNA calls from "
            "Clonal Hematopoiesis (CHIP — especially prevalent in older & irradiated oncology patients)."
            if not wbc_chip_filtered
            else "PASS: Matched WBC/PBMC CHIP filtering verified."
        ),
    })

    # Gate 2: Pre-analytical HMW gDNA (>700-1000 bp) & UMI deduplication QC
    # Prefer `hmw_gdna_pct` (>700-1000 bp) over legacy `long_frag_pct` (>300 bp, which includes
    # physiological ~320-360 bp dinucleosomal cfDNA); hard-fail > 20%, warn 15-20%.
    gdna_col = (
        "hmw_gdna_pct"
        if "hmw_gdna_pct" in samples_df.columns
        else ("long_frag_pct" if "long_frag_pct" in samples_df.columns else None)
    )
    bad_gdna = int((samples_df[gdna_col] > 20.0).sum()) if gdna_col else 0
    warn_gdna = int(((samples_df[gdna_col] > 15.0) & (samples_df[gdna_col] <= 20.0)).sum()) if gdna_col else 0
    low_cfdna = int((samples_df["unique_duplex_depth"] < 1000).sum()) if "unique_duplex_depth" in samples_df.columns else 0
    pre_fail = (bad_gdna > 0) or (not umi_dedup_applied)
    gates.append({
        "gate": "preanalytical_and_umi_qc",
        "passed": not pre_fail,
        "severity": "CRITICAL" if pre_fail else ("WARN" if (warn_gdna > 0 or low_cfdna > 0) else "OK"),
        "message": (
            f"FAIL: Pre-analytical/UMI failure ({bad_gdna} sample(s) with >20% HMW gDNA [{gdna_col}]; umi_dedup={umi_dedup_applied})."
            if pre_fail
            else f"PASS: Pre-analytical gDNA QC & UMI deduplication clean (warn_gdna={warn_gdna}, samples<1000x={low_cfdna})."
        ),
    })

    # Gate 3: Healthy-donor / patient-swap specificity (>= 98%) & empirical LoD95 calibration
    spec_fail = (float(healthy_control_specificity) < 0.98) or (not lod95_reported)
    gates.append({
        "gate": "specificity_and_lod95",
        "passed": not spec_fail,
        "severity": "CRITICAL" if spec_fail else "OK",
        "message": (
            f"FAIL: Assay specificity ({healthy_control_specificity * 100:.1f}% < 98.0%) or missing empirical probit LoD95 reporting."
            if spec_fail
            else f"PASS: Empirical specificity={healthy_control_specificity * 100:.1f}% (>=98%) with probit LoD95 reported."
        ),
    })

    # Gate 4: Longitudinal MRD / EMR Landmarking or Time-Dependent / CIRI Dynamic Modeling
    mrd_fail = bool(has_longitudinal_mrd_survival) and (not bool(landmark_or_dynamic_model_used))
    gates.append({
        "gate": "longitudinal_mrd_landmarking",
        "passed": not mrd_fail,
        "severity": "CRITICAL" if mrd_fail else "OK",
        "message": (
            "FAIL: Mid-RT / Post-RT ctDNA MRD evaluated from baseline t=0 without landmarking, Mantel-Byar, or Bayesian CIRI updating -> immortal-time bias!"
            if mrd_fail
            else "PASS: Longitudinal MRD survival properly landmarked / dynamically updated."
        ),
    })

    overall = all(g["passed"] for g in gates if g["severity"] == "CRITICAL")
    return {
        "skill": "liquid-biopsy-ctdna-mrd",
        "verdict": "PASS" if overall else "FAIL",
        "n_samples": len(samples_df),
        "gates": gates,
    }


def verify_liquid_biopsy_pipeline(
    sample_qc_df: pd.DataFrame,
    variants_df: Optional[pd.DataFrame] = None,
    fragmentomics_df: Optional[pd.DataFrame] = None,
    survival_df: Optional[pd.DataFrame] = None,
    stats_df: Optional[pd.DataFrame] = None,
    benchmark_qc: Optional[Dict] = None,
    *,
    assay_mode: str = "tumor_informed_mrd",   # "tumor_informed_mrd" | "tumor_agnostic" | "fragmentomics"
    species: str = "human",                   # "human" | "mouse" | "pdx"
    n_total_hypotheses_tested: Optional[int] = None,
    landmark_time: Optional[float] = None,
    uses_time_dependent_cox: bool = False,
    competing_risks_modeled: bool = False,
    competing_event_cif: Optional[float] = None,
    competing_event_frac: Optional[float] = None,
    ph_checked: bool = False,
    rmst_tau_prespecified: bool = False,
    ph_violated: bool = False,
    patient_blocked_cv: bool = False,
    cv_evaluated: bool = False,
    has_matched_wbc: bool = False,
    batch_stratified_analysis: bool = False,
    spri_rescue_used: bool = False,
) -> Dict:
    """Hardened OncoSkills v2.0.0 verifier for liquid biopsy, fragmentomics & dynamic MRD rigor."""
    failures: List[str] = []
    warnings: List[str] = []
    benchmark_qc = benchmark_qc or {}
    hge_per_ng = HGE_PER_NG_BY_SPECIES.get(species.lower(), 303.0)

    # 1. Pre-analytical, identity, sex, contamination, UMI conversion & input hGE checks
    req_qc = {
        "sample_id", "patient_id", "timepoint", "tube_type", "spin_delay_hr",
        "hemolysis_corr_od", "hmw_gdna_frac", "cfdna_input_ng", "plasma_ml",
        "somalier_matched_ibs", "somalier_max_cross_ibs", "sex_concordant",
        "contamination_frac", "umi_consensus_used", "median_unique_depth",
    }
    missing_qc = sorted(req_qc - set(sample_qc_df.columns))
    if missing_qc:
        failures.append(f"CRITICAL qc_schema: missing mandatory columns {missing_qc}.")
    else:
        for _, r in sample_qc_df.iterrows():
            sid = r["sample_id"]
            tube = str(r["tube_type"]).upper()
            if "EDTA" in tube and float(r["spin_delay_hr"]) > 6.0:
                failures.append(f"CRITICAL pre_analytical [{sid}]: K2-EDTA spin delay {r['spin_delay_hr']}h > 6h.")
            elif "EDTA" in tube and float(r["spin_delay_hr"]) > 4.0:
                warnings.append(f"WARN pre_analytical [{sid}]: K2-EDTA spin delay {r['spin_delay_hr']}h (4-6h).")
            if ("STRECK" in tube or "PAXGENE" in tube) and float(r["spin_delay_hr"]) > 120.0:
                failures.append(f"CRITICAL pre_analytical [{sid}]: preservative tube delay {r['spin_delay_hr']}h > 120h.")
            if float(r["hemolysis_corr_od"]) > 0.30:
                failures.append(f"CRITICAL hemolysis [{sid}]: bilirubin/lipemia-corrected oxy-Hb OD={r['hemolysis_corr_od']:.2f} > 0.30.")
            elif float(r["hemolysis_corr_od"]) > 0.25:
                warnings.append(f"WARN hemolysis [{sid}]: corrected oxy-Hb OD={r['hemolysis_corr_od']:.2f} (0.25-0.30).")
            if float(r["hmw_gdna_frac"]) > 0.20:
                failures.append(f"CRITICAL hmw_gdna [{sid}]: HMW (>700-1000bp) gDNA fraction {r['hmw_gdna_frac']:.2%} > 20%.")
            elif float(r["hmw_gdna_frac"]) > 0.15:
                warnings.append(f"WARN hmw_gdna [{sid}]: HMW gDNA fraction {r['hmw_gdna_frac']:.2%} (15-20%).")
            if float(r["somalier_matched_ibs"]) < 0.85 or float(r["somalier_max_cross_ibs"]) >= 0.30:
                failures.append(f"CRITICAL identity [{sid}]: Somalier IBS mismatch (matched={r['somalier_matched_ibs']}, cross={r['somalier_max_cross_ibs']}).")
            if not bool(r["sex_concordant"]):
                failures.append(f"CRITICAL sex_mismatch [{sid}]: genetic sex contradicts clinical sex.")
            if float(r["contamination_frac"]) > 0.005:
                failures.append(f"CRITICAL contamination [{sid}]: cross-sample contamination {r['contamination_frac']:.3%} > 0.5%.")
            if assay_mode in {"tumor_informed_mrd", "tumor_agnostic"}:
                if not bool(r["umi_consensus_used"]):
                    failures.append(f"CRITICAL umi_required [{sid}]: ultra-low-VAF ctDNA requires UMI/duplex consensus.")
                if "duplex_conversion_frac" in sample_qc_df.columns:
                    conv = float(r["duplex_conversion_frac"])
                    if conv < 0.10:
                        failures.append(f"CRITICAL duplex_conversion [{sid}]: duplex conversion {conv:.1%} < 10%.")
                    elif conv < 0.20:
                        warnings.append(f"WARN duplex_conversion [{sid}]: duplex conversion {conv:.1%} (10-20%).")
                if "median_sscs_family_size" in sample_qc_df.columns:
                    fs = float(r["median_sscs_family_size"])
                    if fs < 2.0:
                        failures.append(f"CRITICAL sscs_family_size [{sid}]: median SSCS family size {fs:.1f} < 2.")
                    elif fs < 3.0:
                        warnings.append(f"WARN sscs_family_size [{sid}]: median SSCS family size {fs:.1f} (<3 target).")

            # Species- & PDX-aware input hGE and MRD-negative detection power audit
            human_frac = float(r.get("human_read_frac", 1.0)) if species.lower() == "pdx" else 1.0
            hge_in = float(r["cfdna_input_ng"]) * human_frac * hge_per_ng
            min_hge_floor = 1500.0 if species.lower() == "human" else 300.0
            if "mrd_call" in sample_qc_df.columns and str(r["mrd_call"]).lower() == "negative":
                if hge_in < min_hge_floor:
                    failures.append(f"CRITICAL mrd_low_input [{sid}]: input {hge_in:.0f} hGE (<{min_hge_floor:.0f}) cannot be called 'negative' (use 'MRD_uninformative_low_input').")
                if "detection_power_at_lod" not in sample_qc_df.columns or float(r["detection_power_at_lod"]) < 0.80:
                    failures.append(f"CRITICAL mrd_underpowered [{sid}]: exact Poisson-Binomial/MC P_det < 0.80 (or missing) cannot be called 'negative'.")

        if assay_mode in {"tumor_informed_mrd", "tumor_agnostic"}:
            has_mm = "ctdna_mm_per_ml" in sample_qc_df.columns
            has_hge = "ctdna_tumor_hge_per_ml" in sample_qc_df.columns
            if not (has_mm or has_hge):
                failures.append("CRITICAL dual_quantification: must report 'ctdna_mm_per_ml' (mutant molecules/mL) and/or CN-adjusted 'ctdna_tumor_hge_per_ml' alongside VAF.")

        # Tube-type vs outcome confounding test
        if {"tube_type", "outcome_group"}.issubset(sample_qc_df.columns):
            ct_tube = pd.crosstab(sample_qc_df["tube_type"], sample_qc_df["outcome_group"])
            if ct_tube.shape[0] >= 2 and ct_tube.shape[1] >= 2:
                _, p_tube, _, _ = chi2_contingency(ct_tube)
                if p_tube < 0.05 and not batch_stratified_analysis:
                    failures.append(f"CRITICAL tube_confounding: tube_type strongly confounded with outcome_group (p={p_tube:.3g} < 0.05) without batch_stratified_analysis=True.")

    # 2. Analytical LoD95, linearity, PoN size, error rate, LoB & PDX/benign specificity controls
    if int(benchmark_qc.get("pon_healthy_n", 0)) < 24:
        failures.append(f"CRITICAL pon_size: require >=24 matched healthy PoN controls (got {benchmark_qc.get('pon_healthy_n', 0)}).")
    if benchmark_qc.get("lod95_vaf") is None or float(benchmark_qc.get("spikein_r2", 0.0)) < 0.95:
        failures.append("CRITICAL lod95_benchmark: require empirical probit LoD95 and spike-in linearity R^2 >= 0.95.")
    if float(benchmark_qc.get("lob_fp_rate", 1.0)) > 0.02:
        failures.append(f"CRITICAL lob_specificity: empirical LoB/patient-swap FP rate {benchmark_qc.get('lob_fp_rate')} > 2.0% (specificity < 98%).")
    if assay_mode in {"tumor_informed_mrd", "tumor_agnostic"}:
        err = float(benchmark_qc.get("polished_error_rate", 1.0))
        if err > 5e-5:
            failures.append(f"CRITICAL error_floor: polished consensus error rate {err:.2e} exceeds 5e-5 ceiling.")
    if species.lower() == "pdx" and float(benchmark_qc.get("pdx_mouse_bleedthrough_frac", 1.0)) > 0.001:
        failures.append("CRITICAL pdx_bleedthrough: non-tumor mouse plasma negative control must show <=0.1% bleed-through into human calls.")
    if "replicate_cv_pct" in benchmark_qc and float(benchmark_qc["replicate_cv_pct"]) > 15.0:
        warnings.append(f"WARN technical_cv: intra-individual replicate CV {benchmark_qc['replicate_cv_pct']:.1f}% > 15% above 3x LoD95.")

    # 3. Matched-WBC CHIP triage + global TiN buffy-coat carryover control
    if variants_df is not None and len(variants_df) > 0:
        req_var = {"sample_id", "gene", "plasma_alt", "plasma_depth", "is_mrd_contributing"}
        if not req_var.issubset(variants_df.columns):
            failures.append(f"CRITICAL variant_schema: missing {sorted(req_var - set(variants_df.columns))}.")
        else:
            active = variants_df[variants_df["is_mrd_contributing"].astype(bool)]
            if has_matched_wbc:
                if not {"wbc_alt", "wbc_depth"}.issubset(variants_df.columns):
                    failures.append("CRITICAL wbc_schema: has_matched_wbc=True requires 'wbc_alt' and 'wbc_depth'.")
                else:
                    # Estimate per-sample Tumor-in-Normal (TiN) plasma carryover slope across confirmed clonal tumor SNVs
                    tin_by_sample: Dict[str, float] = {}
                    if "confirmed_tumor_clonal" in variants_df.columns:
                        for sid, grp in variants_df[variants_df["confirmed_tumor_clonal"].astype(bool)].groupby("sample_id"):
                            p_vafs = grp["plasma_alt"].values / np.maximum(grp["plasma_depth"].values, 1)
                            w_vafs = grp["wbc_alt"].values / np.maximum(grp["wbc_depth"].values, 1)
                            denom = float(np.sum(p_vafs ** 2))
                            tin_by_sample[sid] = float(np.clip(np.sum(p_vafs * w_vafs) / denom, 0.0, 0.5)) if denom > 1e-6 else 0.0

                    n_chip_leak, n_wbc_underpowered = 0, 0
                    for _, v in active.iterrows():
                        sid = v["sample_id"]
                        w_alt, w_dep = int(v["wbc_alt"]), int(v["wbc_depth"])
                        p_alt, p_dep = int(v["plasma_alt"]), int(v["plasma_depth"])
                        p_vaf = p_alt / max(p_dep, 1)
                        w_vaf = w_alt / max(w_dep, 1)
                        tumor_clonal = bool(v.get("confirmed_tumor_clonal", False))
                        tin_slope = tin_by_sample.get(sid, 0.0)
                        if not tumor_clonal:
                            if w_dep < min(1000, int(0.5 * p_dep)):
                                n_wbc_underpowered += 1
                            else:
                                # Binomial power in WBC to detect CHIP at 0.5 * plasma_VAF
                                wbc_power = 1.0 - float(binom.cdf(0, w_dep, min(max(0.5 * p_vaf, 1e-6), 0.99)))
                                if p_vaf >= 0.002 and wbc_power < 0.80:
                                    n_wbc_underpowered += 1
                            is_wbc_signal = (w_alt >= 2) or (w_alt == 1 and w_vaf >= 0.0005)
                            if is_wbc_signal:
                                expected_tin_wbc_vaf = tin_slope * p_vaf
                                tin_explained = (tin_slope > 0.005) and (w_vaf <= 2.0 * expected_tin_wbc_vaf)
                                if not tin_explained:
                                    _, pval = fisher_exact(
                                        [[p_alt, max(p_dep - p_alt, 0)], [w_alt, max(w_dep - w_alt, 0)]],
                                        alternative="greater",
                                    )
                                    if not (pval < 0.001 and (p_vaf / max(w_vaf, 1e-9)) >= 3.0):
                                        n_chip_leak += 1
                    if n_wbc_underpowered > 0:
                        failures.append(f"CRITICAL wbc_underpowered: {n_wbc_underpowered} plasma call(s) failed WBC depth >=min(1000x, 0.5x plasma) or >=80% CHIP detection power.")
                    if n_chip_leak > 0:
                        failures.append(f"CRITICAL wbc_chip_leak: {n_chip_leak} WBC-matched CHIP variant(s) leaked into MRD/ctDNA calls.")
            else:
                tumor_col = active["confirmed_tumor_clonal"].astype(bool) if "confirmed_tumor_clonal" in active.columns else pd.Series(False, index=active.index)
                leaked_chip = active[active["gene"].isin(CANONICAL_CHIP_GENES) & (~tumor_col)]
                if len(leaked_chip) > 0:
                    failures.append(f"CRITICAL tumor_only_chip: {len(leaked_chip)} unquarantined canonical CHIP gene call(s) without matched WBC.")

    # 4. Fragmentomics / EPIC-Seq / Griffin non-linear GC, SPRI ban, depth-bias & batch confounding audit
    if fragmentomics_df is not None and len(fragmentomics_df) > 0:
        if spri_rescue_used:
            failures.append("CRITICAL spri_fragmentomics_ban: SPRI 0.6x/1.8x HMW rescue is prohibited for fragmentomics (200-600bp leukocyte gDNA passes 0.6x SPRI).")
        req_frag = {
            "sample_id", "batch_id", "is_healthy_control", "post_loess_gc_rho",
            "gc_gam_r2", "gc_decile_max_dev", "sex_chroms_excluded", "unclipped_bam_used",
        }
        if not req_frag.issubset(fragmentomics_df.columns):
            failures.append(f"CRITICAL frag_schema: missing {sorted(req_frag - set(fragmentomics_df.columns))}.")
        else:
            if not fragmentomics_df["unclipped_bam_used"].all():
                failures.append("CRITICAL frag_clipbam_bug: fragmentomics/4-mer end-motifs must branch from unclipped BAM prior to fgbio ClipBam.")
            if (fragmentomics_df["post_loess_gc_rho"].abs() >= 0.05).any():
                failures.append("CRITICAL frag_gc_linear: >=1 sample retains post-LOESS |Spearman rho| >= 0.05.")
            if (fragmentomics_df["gc_gam_r2"] >= 0.01).any() or (fragmentomics_df["gc_decile_max_dev"] >= 0.02).any():
                failures.append("CRITICAL frag_gc_nonlinear: >=1 sample fails non-linear GC gate (GAM R^2 >= 0.01 or max GC-decile deviation >= 2%).")
            if not fragmentomics_df["sex_chroms_excluded"].all():
                failures.append("CRITICAL frag_sex_confound: sex chromosomes (X/Y) must be excluded or stratified.")
            if "healthy_z_score" in fragmentomics_df.columns:
                ctrl_z = fragmentomics_df.loc[fragmentomics_df["is_healthy_control"].astype(bool), "healthy_z_score"].dropna()
                if len(ctrl_z) > 0 and not (-0.3 <= float(ctrl_z.median()) <= 0.3):
                    failures.append(f"CRITICAL frag_ctrl_center: healthy-control median Z-score {ctrl_z.median():.2f} outside [-0.3, 0.3].")
            if "outcome_group" in fragmentomics_df.columns:
                ct_b = pd.crosstab(fragmentomics_df["batch_id"], fragmentomics_df["outcome_group"])
                if ct_b.shape[0] >= 2 and ct_b.shape[1] >= 2:
                    _, p_batch, _, _ = chi2_contingency(ct_b)
                    if p_batch < 0.05 and not batch_stratified_analysis:
                        failures.append(f"CRITICAL frag_batch_confound: batch_id confounded with outcome_group (p={p_batch:.3g} < 0.05) without control-only reference batch adjustment.")
            for bid, grp in fragmentomics_df.groupby("batch_id"):
                n_ctrl = int(grp["is_healthy_control"].sum())
                if n_ctrl < 12:
                    failures.append(f"CRITICAL frag_batch_controls [{bid}]: only {n_ctrl} healthy controls (<12 hard floor; >=20 recommended).")
                elif n_ctrl < 20:
                    warnings.append(f"WARN frag_batch_controls [{bid}]: {n_ctrl} healthy controls (<20 target).")
        if "permanova_batch_p" in benchmark_qc and float(benchmark_qc["permanova_batch_p"]) <= 0.05:
            failures.append(f"CRITICAL frag_permanova: residual batch separation post-correction (PERMANOVA p={benchmark_qc['permanova_batch_p']:.3g} <= 0.05).")
        if "end_motif_jsd" in benchmark_qc and float(benchmark_qc["end_motif_jsd"]) >= 0.005:
            failures.append(f"CRITICAL end_motif_drift: 4-mer batch Jensen-Shannon divergence {benchmark_qc['end_motif_jsd']:.4f} >= 0.005.")
        if "downsample_corr" in benchmark_qc and float(benchmark_qc["downsample_corr"]) < 0.95:
            failures.append(f"CRITICAL depth_stability: in-silico depth-downsampling correlation {benchmark_qc['downsample_corr']:.3f} < 0.95.")
        if assay_mode == "fragmentomics":
            benign_spec = float(benchmark_qc.get("benign_disease_specificity", 0.0))
            if benign_spec < 0.90:
                failures.append(f"CRITICAL benign_specificity: age/comorbidity-matched benign-disease specificity {benign_spec:.2%} < 90% (or unreported).")
            elif benign_spec < 0.95:
                warnings.append(f"WARN benign_specificity: benign-disease specificity {benign_spec:.2%} (90-95%).")
        if "delfi_lrt_p" in benchmark_qc and (float(benchmark_qc["delfi_lrt_p"]) >= 0.05 or float(benchmark_qc.get("delfi_delong_ci_lo", -1.0)) <= 0.0):
            failures.append("CRITICAL delfi_scna_independence: DELFI must pass nested LRT p < 0.05 and paired DeLong delta-AUC 95% CI > 0 over ichorCNA.")
        if "griffin_min_site_frags" in benchmark_qc and (int(benchmark_qc["griffin_min_site_frags"]) < 100 or float(benchmark_qc.get("griffin_fft_190bp_ratio", 0.0)) < 2.0):
            failures.append("CRITICAL griffin_qc: Griffin requires >=100 aggregate fragments/site and ~190bp FFT power ratio >= 2.0.")

    # 5. Dynamic MRD survival, immortal-time bias, Mantel-Byar intervals, competing risks & CV leakage
    if survival_df is not None and len(survival_df) > 0:
        if landmark_time is None and not uses_time_dependent_cox:
            failures.append("CRITICAL immortal_time: longitudinal MRD survival requires explicit landmark_time or uses_time_dependent_cox=True.")
        if landmark_time is not None:
            if not {"draw_time", "event_time"}.issubset(survival_df.columns):
                failures.append("CRITICAL landmark_schema: landmarked survival requires explicit 'draw_time' and 'event_time' columns.")
            else:
                if (survival_df["draw_time"] > float(landmark_time)).any():
                    failures.append(f"CRITICAL post_landmark_exposure: >=1 row uses draw_time > landmark_time ({landmark_time}) -> exposure leakage.")
                if (survival_df["event_time"] <= float(landmark_time)).any():
                    failures.append(f"CRITICAL landmark_leak: >=1 row retains event_time <= landmark_time ({landmark_time}) -> immortal-time bias.")
        if uses_time_dependent_cox:
            req_td = {"patient_id", "t_start", "t_stop", "draw_time"}
            if not req_td.issubset(survival_df.columns):
                failures.append(f"CRITICAL td_cox_schema: time-dependent Cox requires {sorted(req_td)}.")
            else:
                if (survival_df["t_start"] >= survival_df["t_stop"]).any():
                    failures.append("CRITICAL td_cox_interval: invalid counting-process interval with t_start >= t_stop.")
                if (survival_df["draw_time"] > survival_df["t_start"]).any():
                    failures.append("CRITICAL td_cox_future_draw: draw_time > t_start introduces immortal-time lookahead.")
                for pid, grp in survival_df.sort_values(["t_start", "t_stop"]).groupby("patient_id"):
                    if len(grp) > 1 and (grp["t_start"].values[1:] < grp["t_stop"].values[:-1]).any():
                        failures.append(f"CRITICAL td_cox_overlap [{pid}]: overlapping counting-process intervals.")
        if not competing_risks_modeled:
            if competing_event_cif is None or competing_event_frac is None:
                failures.append("CRITICAL competing_risks: must model Fine-Gray/Aalen-Johansen OR explicitly pass competing_event_cif (<0.05) and competing_event_frac (<0.10).")
            elif float(competing_event_cif) >= 0.05 or float(competing_event_frac) >= 0.10:
                failures.append("CRITICAL competing_risks: competing-event CIF >= 5% or >= 10% of events requires Fine-Gray/Aalen-Johansen modeling.")
        if not ph_checked:
            failures.append("CRITICAL ph_diagnostics: Schoenfeld PH test is mandatory.")
        if ph_violated and not rmst_tau_prespecified:
            failures.append("CRITICAL rmst_tau: PH violation requires a priori pre-specified RMST horizon tau (or time-varying effect).")
        if cv_evaluated or ("cv_fold" in survival_df.columns):
            if "cv_fold" not in survival_df.columns or "patient_id" not in survival_df.columns or not patient_blocked_cv:
                failures.append("CRITICAL cv_patient_leakage: CV evaluation requires explicit 'patient_id', 'cv_fold', and patient_blocked_cv=True.")
            else:
                multi_fold = survival_df.groupby("patient_id")["cv_fold"].nunique()
                if (multi_fold > 1).any():
                    failures.append("CRITICAL cv_patient_leakage: repeated draws from the same patient span multiple CV folds.")

    # 6. Exact Benjamini-Hochberg FDR audit (blocking pre-filtered p-hacking)
    if stats_df is not None and len(stats_df) > 0:
        if n_total_hypotheses_tested is None or int(n_total_hypotheses_tested) != len(stats_df):
            failures.append(
                f"CRITICAL multiple_testing_prefilter: stats_df must contain ALL tested hypotheses "
                f"(len={len(stats_df)} != n_total_hypotheses_tested={n_total_hypotheses_tested})."
            )
        fdr_col = "fdr" if "fdr" in stats_df.columns else ("padj" if "padj" in stats_df.columns else None)
        if fdr_col is None or "p_value" not in stats_df.columns:
            failures.append("CRITICAL multiple_testing: stats_df requires 'p_value' and 'fdr'/'padj'.")
        else:
            valid = stats_df[["p_value", fdr_col]].dropna()
            bh_exp = multipletests(valid["p_value"].values, method="fdr_bh")[1]
            if float(np.max(np.abs(valid[fdr_col].values - bh_exp))) >= 1e-4:
                failures.append("CRITICAL multiple_testing: reported FDR diverges from exact BH-FDR (>=1e-4).")

    assert not failures, "LIQUID BIOPSY / ctDNA MRD AUDIT FAILED:\n- " + "\n- ".join(failures)
    return {"verdict": "PASS", "warnings": warnings}
