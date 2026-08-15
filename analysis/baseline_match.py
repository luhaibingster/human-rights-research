from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd

from .config import LEGAL_REVIEW_COLUMNS
from .load_data import normalize_factor_text


def _safe_join(vals: List[Any]) -> str:
    return "; ".join([str(v) for v in vals if v is not None and str(v).strip()])


def _baseline_match_candidates(canonical_label: str, baseline_df: pd.DataFrame) -> Dict[str, Any]:
    norm_label = normalize_factor_text(canonical_label)
    candidate_ids = []
    candidate_texts = []
    source_refs = []
    scores = []
    for _, row in baseline_df.iterrows():
        text_fields = [
            str(row.get("Explicit_Concept", "")),
            str(row.get("Source_Derived_Meaning", "")),
            str(row.get("Category", "")),
            str(row.get("Use_Case_Relevance", "")),
            str(row.get("Novelty_Coding_Rule", "")),
        ]
        norm_fields = [normalize_factor_text(t) for t in text_fields]
        field_overlap = sum(1 for field in norm_fields if norm_label and field and norm_label in field)
        if norm_label and any(norm_label in field for field in norm_fields):
            field_overlap += 2
        if norm_label and row.get("Explicit_Concept") and normalize_factor_text(str(row.get("Explicit_Concept"))) == norm_label:
            field_overlap += 3
        if field_overlap > 0:
            candidate_ids.append(str(row.get("ID", "")))
            candidate_texts.append(str(row.get("Explicit_Concept", "")))
            source_refs.append(str(row.get("Source_Reference", "")))
            scores.append(field_overlap)
    if not candidate_ids:
        return {
            "candidate_baseline_IDs": "",
            "candidate_baseline_concepts": "",
            "candidate_source_references": "",
            "suggested_novelty_level": "",
            "suggested_rationale": "No strong baseline match found; likely novel contextual extension or specific mechanism.",
        }
    best_idx = max(range(len(scores)), key=lambda i: scores[i])
    novelty = 2 if scores[best_idx] < 3 else 1
    if scores[best_idx] >= 4:
        novelty = 0
    return {
        "candidate_baseline_IDs": _safe_join(candidate_ids[:5]),
        "candidate_baseline_concepts": _safe_join(candidate_texts[:5]),
        "candidate_source_references": _safe_join(source_refs[:5]),
        "suggested_novelty_level": novelty,
        "suggested_rationale": (
            f"Closest baseline alignment: {candidate_texts[best_idx]} (ID {candidate_ids[best_idx]}). "
            "Review required to confirm whether this is explicit baseline, contextual specification, or distinct extension."
        ),
    }


def build_legal_review(canonical_df: pd.DataFrame, baseline_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, row in canonical_df.iterrows():
        info = _baseline_match_candidates(str(row.get("canonical_label", "")), baseline_df)
        rows.append(
            {
                "case_id": row.get("case_id"),
                "canonical_id": row.get("canonical_id"),
                "canonical_label": row.get("canonical_label"),
                "representative_description": row.get("representative_description", ""),
                "representative_causal_pathway": row.get("representative_causal_pathway", ""),
                "representative_added_beyond_legal_text": row.get("representative_added_beyond_legal_text", ""),
                "candidate_baseline_IDs": info["candidate_baseline_IDs"],
                "candidate_baseline_concepts": info["candidate_baseline_concepts"],
                "candidate_source_references": info["candidate_source_references"],
                "suggested_novelty_level": info["suggested_novelty_level"],
                "suggested_rationale": info["suggested_rationale"],
                "human_baseline_IDs": "",
                "human_novelty_level": "",
                "human_rationale": "",
                "review_status": "pending",
            }
        )
    return pd.DataFrame(rows, columns=LEGAL_REVIEW_COLUMNS)
