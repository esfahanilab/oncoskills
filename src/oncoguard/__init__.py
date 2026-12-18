"""OncoGuard: Ground-truth-free preflight guardrail gate and silent-failure benchmark."""

from __future__ import annotations

from .preflight import check_script, inspect_cohort_hazards

__version__ = "2026.4.0"

__all__ = [
    "__version__",
    "inspect_cohort_hazards",
    "check_script",
]
