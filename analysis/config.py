from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "results"
LEGAL_BASELINE_FILE = PROJECT_ROOT / "legal_baseline.xlsx"
ANALYSIS_OUTPUTS_DIR = PROJECT_ROOT / "analysis_outputs"
VALIDATION_DIR = ANALYSIS_OUTPUTS_DIR / "validation"
RAW_DIR = ANALYSIS_OUTPUTS_DIR / "raw"
REVIEW_DIR = ANALYSIS_OUTPUTS_DIR / "review"
TABLES_DIR = ANALYSIS_OUTPUTS_DIR / "tables"
FIGURES_DIR = ANALYSIS_OUTPUTS_DIR / "figures"
PAPER_RESULTS_DIR = ANALYSIS_OUTPUTS_DIR / "paper_results"

EXPECTED_CASES = ["INDIA_CHILD_LABOR", "BRAZIL_MATERNAL_MORTALITY"]
EXPECTED_PROVIDERS = ["chatgpt", "sarvam", "sabiya"]
EXPECTED_RUNS_PER_CONDITION = 5
RANDOM_SEED = 42

REVIEW_COLUMNS = [
    "case_id",
    "raw_finding_id",
    "model",
    "run_id",
    "original_factor",
    "description",
    "causal_pathway",
    "suggested_cluster_id",
    "suggested_canonical_label",
    "similarity_evidence",
    "human_canonical_label",
    "human_cluster_id",
    "review_status",
    "notes",
]

LEGAL_REVIEW_COLUMNS = [
    "case_id",
    "canonical_id",
    "canonical_label",
    "representative_description",
    "representative_causal_pathway",
    "representative_added_beyond_legal_text",
    "candidate_baseline_IDs",
    "candidate_baseline_concepts",
    "candidate_source_references",
    "suggested_novelty_level",
    "suggested_rationale",
    "human_baseline_IDs",
    "human_novelty_level",
    "human_rationale",
    "review_status",
]

SUBSTANTIVE_REVIEW_COLUMNS = [
    "case_id",
    "canonical_id",
    "canonical_label",
    "novelty_level",
    "context_specificity",
    "causal_specificity",
    "intersectionality",
    "legal_relevance",
    "unsupported_factual_specificity",
    "mechanism_type",
    "notes",
]
