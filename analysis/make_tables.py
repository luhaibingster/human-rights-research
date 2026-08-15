from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pandas as pd


def export_tables(raw_df: pd.DataFrame, summary: Dict[str, Any], output_dir: str | Path) -> Dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path = output_dir / "experiment_summary.csv"
    raw_df.to_csv(output_dir / "raw_factors.csv", index=False)
    pd.DataFrame(summary["case_model_stability"]).to_csv(output_dir / "case_model_stability.csv", index=False)
    pd.DataFrame(summary["model_overlap"]).to_csv(output_dir / "model_overlap.csv", index=False)
    pd.DataFrame([summary["unique_concepts"]]).to_csv(summary_path, index=False)
    return {
        "raw_factors": str(output_dir / "raw_factors.csv"),
        "case_model_stability": str(output_dir / "case_model_stability.csv"),
        "model_overlap": str(output_dir / "model_overlap.csv"),
        "summary": str(summary_path),
    }
