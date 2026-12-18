"""OncoSkills: Executable statistical guardrails and domain skills for computational oncology."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List

__version__ = "2026.4.0"

SKILLS_ROOT = Path(__file__).resolve().parent / "skills"

CANONICAL_METADATA = {
    "bulk-rnaseq-deg-batch-rigor": ("Core", "Bulk RNA-seq differential expression & batch-confounding control"),
    "survival-competing-risks-radonc": ("Core", "Survival, proportional hazards, RMST & Aalen-Johansen / Fine-Gray competing risks"),
    "small-n-biomarker-automl-validation": ("Core", "Small-n biomarker AutoML with patient-grouped nested cross-validation"),
    "somatic-cnv-clonal-evolution": ("Core", "Somatic variant, FFPE C>T / strand-bias QC, purity & clonal evolution"),
    "scrna-integration-annotation": ("Core", "Single-cell RNA-seq donor-level pseudobulk DE & integration"),
    "tme-deconvolution-cellchat": ("Core", "Tumor microenvironment deconvolution with log-ratio simplex transforms"),
    "spatial-transcriptomics-niche": ("Core", "Spatial transcriptomics slide-level mixed/pseudobulk & CNV decoupling"),
    "crispr-functional-screens": ("Core", "CRISPR screen library-depth normalization & multi-sgRNA concordance"),
    "epigenetics-chromatin-methylation": ("Core", "Methylation & chromatin profiling with sex/SNP probe filtering"),
    "liquid-biopsy-ctdna-mrd": ("Core", "ctDNA minimal residual disease with matched-WBC CHIP & germline filtering"),
    "multi-omic-integration": ("Core", "Multi-omic integration strictly inside CV folds (zero pre-CV leakage)"),
    "pathology-radiomics-ai": ("Core", "Whole-slide pathology & radiomics with patient/slide-grouped splits"),
    "proteomics-mass-spec": ("Core", "Quantitative LC-MS/MS proteomics & phosphoproteomics with MNAR & TMT plex control"),
    "flow-cytometry-cytof": ("Core", "Multiparameter flow cytometry & CyTOF with donor-level DA/DS & arcsinh QC"),
    "patient-level-mil-scrna-biomarker": ("Transfer", "Pathology Attention-MIL transferred to patient-level scRNA-seq outcomes"),
    "cfdna-tf-footprinting-gc-matched": ("Transfer", "ATAC-seq 2D GC+length-matched TF footprinting transferred to plasma cfDNA"),
    "sc-spatial-competing-risks-landmark": ("Transfer", "Clinical Fine-Gray competing risks & landmarking transferred to sc/spatial"),
}


@dataclass(frozen=True)
class SkillInfo:
    slug: str
    tier: str
    summary: str
    path: Path
    has_protocol: bool
    has_verifier: bool
    has_trap_suite: bool


def list_skills() -> List[SkillInfo]:
    """Return metadata for all bundled canonical OncoSkills."""
    items: List[SkillInfo] = []
    ordered = list(CANONICAL_METADATA.keys())
    discovered = sorted(p.name for p in SKILLS_ROOT.iterdir() if p.is_dir())
    for slug in ordered + [d for d in discovered if d not in ordered]:
        sdir = SKILLS_ROOT / slug
        if not sdir.is_dir():
            continue
        tier, summary = CANONICAL_METADATA.get(slug, ("Custom", "Computational oncology skill"))
        items.append(
            SkillInfo(
                slug=slug,
                tier=tier,
                summary=summary,
                path=sdir,
                has_protocol=(sdir / "SKILL.md").is_file(),
                has_verifier=(sdir / "verify.py").is_file(),
                has_trap_suite=(sdir / "test_planted_traps.py").is_file(),
            )
        )
    return items


def get_skill_path(slug: str) -> Path:
    """Resolve the directory path of a bundled OncoSkill by slug."""
    sdir = SKILLS_ROOT / slug
    if not sdir.is_dir():
        available = ", ".join(s.slug for s in list_skills())
        raise KeyError(f"Unknown skill '{slug}'. Available skills: {available}")
    return sdir


def load_skill_protocol(slug: str) -> str:
    """Read the SKILL.md protocol text for a bundled OncoSkill."""
    return (get_skill_path(slug) / "SKILL.md").read_text(encoding="utf-8")


from .bayes_router import CERTAINTY_PRESETS, EmpiricalBayesRouter, RoutingDecision, SkillPosterior, route_study
from .realizer import RealizationOutputs, realize_posterior_skill

__all__ = [
    "__version__",
    "SKILLS_ROOT",
    "CANONICAL_METADATA",
    "CERTAINTY_PRESETS",
    "SkillInfo",
    "list_skills",
    "get_skill_path",
    "load_skill_protocol",
    "EmpiricalBayesRouter",
    "RoutingDecision",
    "SkillPosterior",
    "route_study",
    "RealizationOutputs",
    "realize_posterior_skill",
]
