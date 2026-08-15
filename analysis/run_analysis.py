from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

from .baseline_match import build_legal_review
from .canonicalize import canonicalize_raw_factors
from .config import (
    ANALYSIS_OUTPUTS_DIR,
    FIGURES_DIR,
    PAPER_RESULTS_DIR,
    REVIEW_DIR,
    TABLES_DIR,
)
from .generate_summaries import write_summary_report
from .load_data import get_main_record_dataframe, load_legal_baseline, load_result_records
from .make_figures import generate_figures
from .make_tables import export_tables
from .metrics import compute_summary_metrics
from .prepare_review_files import prepare_review_files
from .validate_experiment import validate_experiment


def stage_validate() -> Dict[str, Any]:
    summary = validate_experiment()
    return summary


def stage_prepare_review() -> Dict[str, str]:
    prepare_review_files()
    records = load_result_records()
    raw_df = get_main_record_dataframe(records)
    canonical_df = canonicalize_raw_factors(raw_df, str(REVIEW_DIR / "canonicalization_review.xlsx"))
    baseline_df = load_legal_baseline()
    legal_review = build_legal_review(canonical_df, baseline_df)
    legal_review.to_excel(REVIEW_DIR / "legal_novelty_review.xlsx", index=False)
    return {
        "canonicalization_review": str(REVIEW_DIR / "canonicalization_review.xlsx"),
        "legal_novelty_review": str(REVIEW_DIR / "legal_novelty_review.xlsx"),
        "substantive_coding_review": str(REVIEW_DIR / "substantive_coding_review.xlsx"),
    }


def stage_final() -> Dict[str, Any]:
    ANALYSIS_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    PAPER_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    records = load_result_records()
    raw_df = get_main_record_dataframe(records)
    summary = compute_summary_metrics(raw_df)

    # bootstrap review files are generated if absent
    stage_prepare_review()

    table_paths = export_tables(raw_df, summary, TABLES_DIR)
    figure_paths = generate_figures(raw_df, FIGURES_DIR)
    summary_path = write_summary_report(summary, PAPER_RESULTS_DIR / "paper_summary.txt")

    summary["table_files"] = table_paths
    summary["figure_files"] = figure_paths
    summary["summary_report"] = summary_path

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the post-experiment analysis pipeline.")
    parser.add_argument(
        "--stage",
        choices=["validate", "prepare-review", "final"],
        default="validate",
        help="Stage to run: validate, prepare-review, or final.",
    )
    args = parser.parse_args()

    if args.stage == "validate":
        result = stage_validate()
    elif args.stage == "prepare-review":
        result = stage_prepare_review()
    else:
        result = stage_final()

    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
