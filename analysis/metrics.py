from __future__ import annotations

from typing import Any, Dict, Iterable

import pandas as pd


def compute_case_model_stability(raw_df: pd.DataFrame) -> pd.DataFrame:
    if raw_df.empty:
        return pd.DataFrame(columns=["case_id", "provider", "n_factors", "n_unique_factors"]) 
    summary = (
        raw_df.groupby(["case_id", "provider"], as_index=False)
        .agg(n_factors=("factor", "count"), n_unique_factors=("factor", "nunique"))
    )
    return summary


def compute_model_overlap(raw_df: pd.DataFrame) -> pd.DataFrame:
    if raw_df.empty:
        return pd.DataFrame(columns=["case_id", "provider", "factor"])
    rows = []
    for case_id, case_df in raw_df.groupby("case_id"):
        factors_by_provider = {
            provider: set(str(v).strip().lower() for v in group["factor"].dropna())
            for provider, group in case_df.groupby("provider")
        }
        all_factors = set().union(*factors_by_provider.values()) if factors_by_provider else set()
        for factor in sorted(all_factors):
            providers = [provider for provider, factor_set in factors_by_provider.items() if factor in factor_set]
            rows.append({"case_id": case_id, "factor": factor, "providers": ";".join(sorted(providers))})
    return pd.DataFrame(rows)


def compute_unique_concepts(raw_df: pd.DataFrame) -> Dict[str, Any]:
    if raw_df.empty:
        return {"n_unique_factors": 0, "n_factor_mentions": 0}
    unique_factors = raw_df["factor"].dropna().astype(str).str.strip()
    return {
        "n_unique_factors": int(unique_factors.nunique()),
        "n_factor_mentions": int(len(unique_factors)),
    }


def compute_summary_metrics(raw_df: pd.DataFrame) -> Dict[str, Any]:
    if raw_df.empty:
        summary = {
            "n_runs": 0,
            "n_cases": 0,
            "n_providers": 0,
            "n_runs_per_condition": 0,
            "case_model_stability": [],
            "model_overlap": [],
            "unique_concepts": {"n_unique_factors": 0, "n_factor_mentions": 0},
        }
        return summary

    unique_runs = raw_df[["case_id", "provider", "run_id"]].drop_duplicates()
    summary = {
        "n_runs": int(len(unique_runs)),
        "n_cases": int(raw_df["case_id"].nunique()),
        "n_providers": int(raw_df["provider"].nunique()),
        "n_runs_per_condition": int(unique_runs.groupby(["case_id", "provider"]).size().max()),
        "case_model_stability": compute_case_model_stability(raw_df).to_dict(orient="records"),
        "model_overlap": compute_model_overlap(raw_df).to_dict(orient="records"),
        "unique_concepts": compute_unique_concepts(raw_df),
    }
    return summary
