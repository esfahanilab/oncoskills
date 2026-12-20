"""OncoGuard: Ground-truth-free preflight guardrail gate and silent-failure benchmark."""

from __future__ import annotations

from .preflight import (
    SAFEGUARD_TIERS,
    check_script,
    check_script_structured,
    classify_violation,
    inspect_cohort_hazards,
    inspect_cohort_hazards_structured,
)

__version__ = "2026.4.0"

__all__ = [
    "__version__",
    "SAFEGUARD_TIERS",
    "classify_violation",
    "inspect_cohort_hazards",
    "inspect_cohort_hazards_structured",
    "check_script",
    "check_script_structured",
]
