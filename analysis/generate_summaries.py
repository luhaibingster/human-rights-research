from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


def write_summary_report(summary: Dict[str, Any], output_path: str | Path) -> str:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "LLM Human Rights Analysis Summary",
        "===============================",
        f"Runs analyzed: {summary.get('n_runs', 0)}",
        f"Cases: {summary.get('n_cases', 0)}",
        f"Providers: {summary.get('n_providers', 0)}",
        f"Runs per condition: {summary.get('n_runs_per_condition', 0)}",
        "",
        "Unique concepts:",
        f"- unique factors: {summary.get('unique_concepts', {}).get('n_unique_factors', 0)}",
        f"- factor mentions: {summary.get('unique_concepts', {}).get('n_factor_mentions', 0)}",
    ]
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(output_path)
