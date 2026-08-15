from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Dict, List

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .config import REVIEW_COLUMNS
from .load_data import normalize_factor_text


def build_candidate_clusters(raw_df: pd.DataFrame) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for case_id, case_df in raw_df.groupby("case_id"):
        texts = case_df["factor"].fillna("").astype(str).tolist()
        normalized = [normalize_factor_text(t) for t in texts]
        if not normalized:
            continue
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        X = vectorizer.fit_transform(normalized)
        sim = cosine_similarity(X)
        cluster_map: Dict[str, str] = {}
        cluster_labels: Dict[str, List[int]] = defaultdict(list)
        cluster_center_vec: Dict[str, Any] = {}
        for idx in range(len(normalized)):
            best_cluster = None
            best_score = -1.0
            if cluster_center_vec:
                candidate_vec = X[idx]
                for cluster_id, center_vector in cluster_center_vec.items():
                    score = cosine_similarity(candidate_vec, center_vector)[0, 0]
                    if score > best_score:
                        best_score = score
                        best_cluster = cluster_id
            if best_cluster is None or best_score < 0.55:
                cluster_id = f"cluster_{len(cluster_labels) + 1:03d}"
                cluster_labels[cluster_id].append(idx)
                cluster_center_vec[cluster_id] = X[idx]
                best_cluster = cluster_id
            else:
                cluster_labels[best_cluster].append(idx)
            cluster_map[str(idx)] = best_cluster

        for idx, row in case_df.reset_index(drop=True).iterrows():
            cluster_id = cluster_map[str(idx)]
            cluster_indices = cluster_labels[cluster_id]
            cluster_texts = [normalized[i] for i in cluster_indices]
            cluster_repr = max(cluster_texts, key=lambda x: len(x)) if cluster_texts else normalized[idx]
            suggested_label = row["factor"] if isinstance(row["factor"], str) and row["factor"].strip() else cluster_repr.title()
            if not suggested_label:
                suggested_label = "uncoded concept"
            evidence = {
                "cluster_size": len(cluster_indices),
                "nearest_similarity": float(max(sim[idx, [j for j in cluster_indices if j != idx]])) if len(cluster_indices) > 1 else 1.0,
            }
            rows.append(
                {
                    "case_id": case_id,
                    "raw_finding_id": row["finding_id"],
                    "model": row["provider"],
                    "run_id": row["run_id"],
                    "original_factor": row["factor"],
                    "description": row["description"],
                    "causal_pathway": row["causal_pathway"],
                    "suggested_cluster_id": cluster_id,
                    "suggested_canonical_label": suggested_label,
                    "similarity_evidence": json.dumps(evidence, ensure_ascii=False),
                    "human_canonical_label": "",
                    "human_cluster_id": "",
                    "review_status": "pending",
                    "notes": "auto-generated candidate cluster",
                }
            )
    review_df = pd.DataFrame(rows, columns=REVIEW_COLUMNS)
    return review_df


def canonicalize_raw_factors(raw_df: pd.DataFrame, review_path: str | None = None) -> pd.DataFrame:
    review_df = build_candidate_clusters(raw_df)
    if review_path is not None:
        review_df.to_excel(review_path, index=False)
    return review_df
