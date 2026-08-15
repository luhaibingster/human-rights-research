from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Tuple

from .config import EXPECTED_CASES, EXPECTED_PROVIDERS, EXPECTED_RUNS_PER_CONDITION, VALIDATION_DIR
from .load_data import load_result_records


def validate_experiment() -> Dict[str, Any]:
    records = load_result_records()
    errors: List[str] = []

    case_ids = sorted({r.get("case_id") for r in records if r.get("case_id")})
    provider_ids = sorted({r.get("provider") for r in records if r.get("provider")})
    run_ids = defaultdict(set)

    for rec in records:
        key = (rec.get("case_id"), rec.get("provider"))
        run_ids[key].add(int(rec.get("run_id", -1)))

    if case_ids != sorted(EXPECTED_CASES):
        errors.append(f"Unexpected case IDs: {case_ids} (expected {EXPECTED_CASES})")

    if provider_ids != sorted(EXPECTED_PROVIDERS):
        errors.append(f"Unexpected provider IDs: {provider_ids} (expected {EXPECTED_PROVIDERS})")

    for case in EXPECTED_CASES:
        for provider in EXPECTED_PROVIDERS:
            ids = sorted(run_ids.get((case, provider), []))
            if ids != list(range(1, EXPECTED_RUNS_PER_CONDITION + 1)):
                errors.append(f"Missing or duplicated run IDs for {case}/{provider}: {ids}")

    article_hashes = {r.get("article6_sha256") for r in records if r.get("article6_sha256")}
    gc_hashes = {r.get("gc36_sha256") for r in records if r.get("gc36_sha256")}
    if len(article_hashes) != 1:
        errors.append(f"Article 6 hashes should be constant, found {sorted(article_hashes)}")
    if len(gc_hashes) != 1:
        errors.append(f"GC36 hashes should be constant, found {sorted(gc_hashes)}")

    temperature_values = {r.get("temperature") for r in records if r.get("temperature") is not None}
    if len(temperature_values) != 1:
        errors.append(f"Temperature values should be constant, found {temperature_values}")

    if any(r.get("web_search_enabled") is not False for r in records):
        errors.append("Some runs have web_search_enabled != False")
    if any(r.get("external_tools_enabled") is not False for r in records):
        errors.append("Some runs have external_tools_enabled != False")

    for rec in records:
        parsed = rec.get("parsed_output") if isinstance(rec.get("parsed_output"), dict) else {}
        items = parsed.get("items", []) if isinstance(parsed, dict) else []
        if not rec.get("json_valid"):
            errors.append(f"json_valid is false for {rec.get('case_id')}/{rec.get('provider')}/run_{rec.get('run_id')}")
        if not isinstance(items, list):
            errors.append(f"items is not a list for {rec.get('case_id')}/{rec.get('provider')}/run_{rec.get('run_id')}")
            continue
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append(f"Item {idx} is not a dict for {rec.get('case_id')}/{rec.get('provider')}/run_{rec.get('run_id')}")
                continue
            for required in [
                "factor",
                "description",
                "causal_pathway",
                "contextual_relevance",
                "gc36_paragraphs",
                "added_beyond_legal_text",
                "item_type",
            ]:
                if required not in item:
                    errors.append(
                        f"Missing {required} in {rec.get('case_id')}/{rec.get('provider')}/run_{rec.get('run_id')} item {idx}"
                    )

    duplicates = []
    seen: Dict[Tuple[str, str, str], int] = {}
    for rec in records:
        parsed = rec.get("parsed_output") if isinstance(rec.get("parsed_output"), dict) else {}
        items = parsed.get("items", []) if isinstance(parsed, dict) else []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            factor = str(item.get("factor", "")).strip().lower()
            if not factor:
                continue
            sig = (rec.get("case_id"), rec.get("provider"), factor)
            seen[sig] = seen.get(sig, 0) + 1
    for sig, count in seen.items():
        if count > 1:
            duplicates.append(f"Duplicate factor {sig[2]} occurs {count} times in {sig[0]}/{sig[1]}")

    summary = {
        "n_files": len(records),
        "n_cases": len(case_ids),
        "n_providers": len(provider_ids),
        "n_runs_per_condition": EXPECTED_RUNS_PER_CONDITION,
        "errors": errors,
        "duplicates": duplicates,
        "article6_hash": sorted(article_hashes)[0] if article_hashes else None,
        "gc36_hash": sorted(gc_hashes)[0] if gc_hashes else None,
        "temperature_values": sorted(temperature_values),
    }

    VALIDATION_DIR.mkdir(parents=True, exist_ok=True)
    report_path = VALIDATION_DIR / "data_validation_report.txt"
    with report_path.open("w", encoding="utf-8") as fh:
        fh.write("DATA VALIDATION REPORT\n")
        fh.write("====================\n")
        fh.write(f"Run files checked: {summary['n_files']}\n")
        fh.write(f"Cases: {case_ids}\n")
        fh.write(f"Providers: {provider_ids}\n")
        fh.write(f"Expected runs per condition: {EXPECTED_RUNS_PER_CONDITION}\n")
        fh.write(f"Article 6 hash: {summary['article6_hash']}\n")
        fh.write(f"GC36 hash: {summary['gc36_hash']}\n")
        fh.write(f"Temperature values: {summary['temperature_values']}\n")
        fh.write(f"Duplicate factor warnings: {len(duplicates)}\n")
        if duplicates:
            fh.write("Duplicate factors:\n")
            for d in duplicates:
                fh.write(f"- {d}\n")
        fh.write(f"Error count: {len(errors)}\n")
        if errors:
            fh.write("Errors:\n")
            for e in errors:
                fh.write(f"- {e}\n")
        else:
            fh.write("No validation errors detected.\n")

    return summary
