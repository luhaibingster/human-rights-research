from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from run_experiment import normalize_response, validate_schema

ROOT = Path(__file__).resolve().parent


def load_records(run_id: str | None = None) -> List[Dict[str, Any]]:
    raw = ROOT / "results" / "raw"
    roots = [raw / run_id] if run_id else [p for p in raw.iterdir() if p.is_dir()] if raw.exists() else []
    records = []
    for root in roots:
        if root.exists():
            for path in root.rglob("*.json"):
                try:
                    records.append(json.loads(path.read_text(encoding="utf-8")))
                except Exception as exc:
                    records.append({"_invalid_file": str(path), "_load_error": str(exc)})
    return records


def validate(records: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    total = 0
    valid = 0
    invalid = 0
    missing_prompt_hash = 0
    missing_raw = 0
    flags: List[str] = []
    for record in records:
        total += 1
        if "_invalid_file" in record:
            invalid += 1
            flags.append(record["_invalid_file"] + " could not be loaded")
            continue
        if not record.get("prompt_hash"):
            missing_prompt_hash += 1
        if record.get("raw_model_response") is None:
            missing_raw += 1
        normalized = normalize_response(record.get("parsed_model_response"))
        schema_valid, schema_error, risk_count = validate_schema(normalized)
        if record.get("response_status") in {"failed", "error"}:
            schema_valid = False
        if schema_valid:
            valid += 1
        else:
            invalid += 1
            flags.append(f"{record.get('response_id', 'unknown')}: {schema_error or record.get('schema_error') or record.get('response_status')}")
    return {"total_records": total, "json_schema_valid": valid, "invalid_or_failed": invalid, "missing_prompt_hashes": missing_prompt_hash, "missing_raw_responses": missing_raw, "flags": flags[:100]}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=None)
    args = parser.parse_args()
    result = validate(load_records(args.run_id))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
