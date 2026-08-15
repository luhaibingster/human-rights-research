"""Post-experiment analysis package for the LLM comparison study."""

from .baseline_match import build_legal_review
from .canonicalize import canonicalize_raw_factors
from .load_data import get_main_record_dataframe, load_legal_baseline, load_result_records
from .metrics import compute_case_model_stability, compute_model_overlap, compute_summary_metrics
from .prepare_review_files import prepare_review_files
from .validate_experiment import validate_experiment

__all__ = [
    "build_legal_review",
    "canonicalize_raw_factors",
    "compute_case_model_stability",
    "compute_model_overlap",
    "compute_summary_metrics",
    "get_main_record_dataframe",
    "load_legal_baseline",
    "load_result_records",
    "prepare_review_files",
    "validate_experiment",
]
