from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd

from .config import EXPECTED_CASES, EXPECTED_PROVIDERS, RESULTS_DIR, LEGAL_BASELINE_FILE


def discover_result_files(results_dir: Path | str = RESULTS_DIR) -> List[Path]:
    results_dir = Path(results_dir)
    valid_case_names = {case.lower().replace("_", "-") for case in EXPECTED_CASES}
    valid_provider_names = {provider.lower() for provider in EXPECTED_PROVIDERS}
    files = []
    for path in results_dir.rglob("run_*.json"):
        if not path.is_file() or "pilot" in path.parts:
            continue
        if len(path.parts) < 3:
            continue
        parent_name = path.parent.name.lower()
        grandparent_name = path.parent.parent.name.lower().replace("_", "-")
        if parent_name in valid_provider_names and grandparent_name in valid_case_names:
            files.append(path)
    return sorted(files, key=lambda x: str(x))


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def normalize_gc36_paragraphs(value: Any) -> List[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return [normalize_paragraph_item(v) for v in value]
    if isinstance(value, str):
        if value.strip() == "":
            return []
        if re.search(r"\d", value):
            matches = re.findall(r"\d+", value)
            return [int(m) for m in matches]
        return [value]
    if isinstance(value, (int, float)):
        return [int(value)]
    return [value]


def normalize_paragraph_item(value: Any) -> Any:
    if isinstance(value, str):
        if value.strip().isdigit():
            return int(value.strip())
        return value.strip()
    if isinstance(value, (int, float)):
        return int(value)
    return value


def normalize_factor_text(value: str) -> str:
    if not isinstance(value, str):
        return ""
    text = value.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def get_main_record_dataframe(records: Iterable[Dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for record in records:
        case_id = record.get("case_id")
        provider = record.get("provider")
        model_id = record.get("model_id")
        run_id = record.get("run_id")
        parsed = record.get("parsed_output") if isinstance(record.get("parsed_output"), dict) else {}
        items = parsed.get("items", []) if isinstance(parsed, dict) else []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            row = {
                "finding_id": f"{case_id}_{provider}_{run_id}_{idx + 1}",
                "case_id": case_id,
                "provider": provider,
                "model_id": model_id,
                "run_id": int(run_id),
                "factor": item.get("factor", ""),
                "description": item.get("description", ""),
                "causal_pathway": item.get("causal_pathway", ""),
                "contextual_relevance": item.get("contextual_relevance", ""),
                "gc36_paragraphs": normalize_gc36_paragraphs(item.get("gc36_paragraphs")),
                "added_beyond_legal_text": item.get("added_beyond_legal_text", ""),
                "item_type": item.get("item_type", ""),
                "timestamp_utc": record.get("timestamp_utc"),
                "temperature": record.get("temperature"),
                "input_tokens": record.get("input_tokens"),
                "output_tokens": record.get("output_tokens"),
                "latency_seconds": record.get("latency_seconds"),
                "json_valid": record.get("json_valid"),
                "parse_error": record.get("parse_error", ""),
                "schema_error": record.get("schema_error", ""),
                "source_file": record.get("source_file", ""),
                "article6_sha256": record.get("article6_sha256"),
                "gc36_sha256": record.get("gc36_sha256"),
                "case_sha256": record.get("case_sha256"),
                "input_prompt_sha256": record.get("input_prompt_sha256"),
            }
            rows.append(row)
    return pd.DataFrame(rows)


def load_result_records() -> List[Dict[str, Any]]:
    records = []
    root = Path(__file__).resolve().parents[1]
    for path in discover_result_files(root / "results"):
        record = read_json(path)
        record["source_file"] = str(path.relative_to(root))
        records.append(record)
    return records


def load_legal_baseline() -> pd.DataFrame:
    df = pd.read_excel(LEGAL_BASELINE_FILE, sheet_name="Legal_Baseline")
    return df


def build_run_lookup(records: List[Dict[str, Any]]) -> Dict[tuple, Dict[str, Any]]:
    lookup: Dict[tuple, Dict[str, Any]] = {}
    for rec in records:
        key = (rec.get("case_id"), rec.get("provider"), int(rec.get("run_id", 0)))
        lookup[key] = rec
    return lookup


def expected_run_lookup() -> Dict[tuple, List[int]]:
    lookup: Dict[tuple, List[int]] = {}
    for case in EXPECTED_CASES:
        for provider in EXPECTED_PROVIDERS:
            lookup[(case, provider)] = list(range(1, 6))
    return lookup
