from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import (
    ANALYSIS_OUTPUTS_DIR,
    LEGAL_REVIEW_COLUMNS,
    REVIEW_COLUMNS,
    REVIEW_DIR,
    SUBSTANTIVE_REVIEW_COLUMNS,
)


def ensure_dirs() -> None:
    ANALYSIS_OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def prepare_review_files() -> None:
    ensure_dirs()
    canonical_path = REVIEW_DIR / "canonicalization_review.xlsx"
    legal_path = REVIEW_DIR / "legal_novelty_review.xlsx"
    substantive_path = REVIEW_DIR / "substantive_coding_review.xlsx"

    if not canonical_path.exists():
        pd.DataFrame(columns=REVIEW_COLUMNS).to_excel(canonical_path, index=False)
    if not legal_path.exists():
        pd.DataFrame(columns=LEGAL_REVIEW_COLUMNS).to_excel(legal_path, index=False)
    if not substantive_path.exists():
        pd.DataFrame(columns=SUBSTANTIVE_REVIEW_COLUMNS).to_excel(substantive_path, index=False)

    return {
        "canonicalization_review": canonical_path,
        "legal_novelty_review": legal_path,
        "substantive_coding_review": substantive_path,
    }
