from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def generate_figures(raw_df: pd.DataFrame, output_dir: str | Path) -> Dict[str, str]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if raw_df.empty:
        return {"n_factors_by_provider": str(output_dir / "n_factors_by_provider.png")}

    counts = raw_df.groupby(["case_id", "provider"]).size().reset_index(name="n_factors")
    fig, ax = plt.subplots(figsize=(8, 4))
    for case_id, case_df in counts.groupby("case_id"):
        labels = case_df["provider"].tolist()
        heights = case_df["n_factors"].tolist()
        ax.bar(labels, heights, label=case_id)
    ax.set_title("Factor counts by case and provider")
    ax.set_ylabel("Count")
    ax.legend()
    fig.tight_layout()
    path = output_dir / "n_factors_by_provider.png"
    fig.savefig(path)
    plt.close(fig)
    return {"n_factors_by_provider": str(path)}
