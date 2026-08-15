import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import hashlib
import time
import csv
import requests

ROOT = Path(__file__).resolve().parent
RESULTS_DIR = ROOT / "results"
PROMPTS_FILE = ROOT / "prompts.json"
ENV_FILE = ROOT / ".env"


def load_env() -> None:
    if not ENV_FILE.exists():
        return
    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def load_prompts(path: Path) -> List[Dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data


def ensure_results_dir() -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_dir = RESULTS_DIR / stamp
    out_dir.mkdir(exist_ok=True)
    return out_dir


def get_provider_config(provider: str) -> Dict[str, Any]:
    provider = provider.lower()
    if provider in {"chatgpt", "openai"}:
        return {
            "name": "chatgpt",
            "base_url": "https://api.openai.com/v1",
            "api_key": os.getenv("OPENAI_API_KEY"),
            "model": os.getenv("OPENAI_MODEL", "gpt-5.4-2026-03-05"),
            "headers": {},
            "auth_kind": "bearer",
            "body_key": "messages",
        }
    if provider == "sarvam":
        return {
            "name": "sarvam",
            "base_url": "https://api.sarvam.ai/v1",
            "api_key": os.getenv("SARVAM_API_KEY"),
            "model": os.getenv("SARVAM_MODEL", "sarvam-105b"),
            "headers": {"api-subscription-key": os.getenv("SARVAM_API_KEY", "")},
            "auth_kind": "custom",
            "body_key": "messages",
        }
    if provider in {"sabiya", "sabia", "provider3", "openai-compatible"}:
        return {
            "name": "sabiya",
            "base_url": os.getenv("SABIYA_BASE_URL", "").rstrip("/"),
            "api_key": os.getenv("SABIYA_API_KEY"),
            "model": os.getenv("SABIYA_MODEL", "sabia-4-thinking"),
            "headers": {},
            "auth_kind": "bearer",
            "auth_header": os.getenv("SABIYA_AUTH_HEADER", "Authorization"),
            "auth_scheme": os.getenv("SABIYA_AUTH_SCHEME", "Bearer"),
            "body_key": "messages",
            "path_suffix": "/chat/completions",
        }
    raise ValueError(f"Unsupported provider: {provider}")


def build_headers(provider_cfg: Dict[str, Any]) -> Dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if provider_cfg["name"] == "sarvam":
        headers.update(provider_cfg["headers"])
        return headers

    if provider_cfg.get("auth_kind") == "bearer":
        auth_header = provider_cfg.get("auth_header", "Authorization")
        auth_scheme = provider_cfg.get("auth_scheme", "Bearer")
        headers[auth_header] = f"{auth_scheme} {provider_cfg['api_key']}".strip()
        return headers

    if provider_cfg.get("auth_kind") == "custom":
        headers.update(provider_cfg.get("headers", {}))
        return headers

    return headers


def call_provider(provider: str, prompt: str, model: str, max_tokens: int = None) -> Dict[str, Any]:
    cfg = get_provider_config(provider)
    if not cfg["api_key"]:
        raise RuntimeError(f"Missing API key for provider {provider}")
    if not cfg["base_url"]:
        raise RuntimeError(f"Missing base URL for provider {provider}")
    if not model:
        raise RuntimeError(f"Missing model for provider {provider}")

    path_suffix = cfg.get("path_suffix", "/chat/completions")
    url = f"{cfg['base_url']}{path_suffix}"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }
    
    # add max_tokens with provider-specific key
    if max_tokens:
        if provider.lower() in {"chatgpt", "openai"}:
            payload["max_completion_tokens"] = max_tokens
        else:
            payload["max_tokens"] = max_tokens

    try:
        response = requests.post(url, headers=build_headers(cfg), json=payload, timeout=120)
        response.raise_for_status()
    except requests.HTTPError as exc:
        error_text = ""
        try:
            error_text = response.text
        except Exception:  # noqa: BLE001
            error_text = ""
        raise RuntimeError(f"{exc}: {error_text}") from exc
    except requests.RequestException as exc:
        raise RuntimeError(str(exc)) from exc

    body = response.json()

    message = body.get("choices", [{}])[0].get("message", {})
    content = message.get("content") or body.get("text") or ""
    return {
        "provider": provider,
        "model": model,
        "status": "ok",
        "raw_response": body,
        "content": content,
    }


def write_results(out_dir: Path, results: List[Dict[str, Any]]) -> None:
    summary_path = out_dir / "summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=2, ensure_ascii=False)


def parse_args() -> List[str]:
    if len(sys.argv) < 2:
        return ["chatgpt", "sarvam", "sabiya"]
    return sys.argv[1:]


# --- Pilot experiment utilities ---

def _find_first_existing(path_candidates: List[Path]) -> Path:
    for p in path_candidates:
        if p.exists():
            return p
    raise FileNotFoundError(f"None of the candidate files exist: {[str(p) for p in path_candidates]}")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _assemble_prompt(case_text: str) -> (str, Dict[str,str]):
    template = _load_text(ROOT / "experiment_prompt_v1.txt")
    # locate article6 and gc36 candidates
    article6_candidates = [ROOT / "article6.txt", ROOT / "Article_6.txt", ROOT / "article_6.txt"]
    gc36_candidates = [
        ROOT / "gc36.txt",
        ROOT / "general_comment_36.txt",
        ROOT / "general-comment-36.txt",
        ROOT / "GC36.txt",
        ROOT / "general_comment_36_main_text.txt",
        ROOT / "general_comment_36_main_text.md",
    ]
    try:
        article6_path = _find_first_existing(article6_candidates)
        gc36_path = _find_first_existing(gc36_candidates)
    except FileNotFoundError:
        # fallback: try within results or raise a clear error
        raise FileNotFoundError("Could not find cleaned Article 6 and/or General Comment 36 source files. Please add article6.txt and gc36.txt to the project root.")

    article6_text = _load_text(article6_path)
    gc36_text = _load_text(gc36_path)

    assembled = template.replace("{{ARTICLE_6_TEXT}}", article6_text)
    assembled = assembled.replace("{{GENERAL_COMMENT_36_TEXT}}", gc36_text)
    assembled = assembled.replace("{{CASE_DESCRIPTION}}", case_text)

    meta_hashes = {
        "article6_sha256": _sha256(article6_text),
        "gc36_sha256": _sha256(gc36_text),
        "case_sha256": _sha256(case_text),
        "input_prompt_sha256": _sha256(assembled),
    }
    return assembled, meta_hashes


def _validate_parsed(parsed: Any) -> (bool, str, int):
    # Returns (is_valid, error_message, items_count)
    # This function also performs a tolerant normalization of common alternative field names
    if not isinstance(parsed, dict):
        return False, "parsed root is not an object", 0
    if "case_id" not in parsed:
        return False, "missing case_id", 0
    items = parsed.get("items")
    if not isinstance(items, list):
        return False, "items is not a list", 0

    # Normalize common alternative keys into the canonical schema in-place
    key_map = {
        "name": "factor",
        "factor": "factor",
        "factor_name": "factor",
        "type": "item_type",
        "item_type": "item_type",
        "description": "description",
        "causal_pathway": "causal_pathway",
        "case_relevance": "contextual_relevance",
        "contextual_relevance": "contextual_relevance",
        "relevance": "contextual_relevance",
        "relevance_to_case": "contextual_relevance",
        "related_gc36_paragraphs": "gc36_paragraphs",
        "gc36_paragraphs": "gc36_paragraphs",
        "related_paragraphs": "gc36_paragraphs",
        "adds_beyond_text": "added_beyond_legal_text",
        "adds_beyond_texts": "added_beyond_legal_text",
        "adds_beyond_legal_text": "added_beyond_legal_text",
        "added_beyond_legal_text": "added_beyond_legal_text",
        "added_value": "added_beyond_legal_text",
    }

    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            return False, f"item at index {idx} is not an object", len(items)
        new_item = {}
        # transfer known keys
        for k, v in it.items():
            canon = key_map.get(k)
            if canon:
                new_item[canon] = v
            else:
                # try lowercase lookup
                lk = k.lower()
                canon = key_map.get(lk)
                if canon:
                    new_item[canon] = v
                else:
                    # heuristic mappings for common variants
                    if 'beyond' in lk or 'add' in lk or 'additional' in lk or 'adds_beyond' in lk:
                        new_item['added_beyond_legal_text'] = v
                    elif 'related' in lk and 'paragraph' in lk:
                        new_item['gc36_paragraphs'] = v
                    elif 'relev' in lk:
                        new_item['contextual_relevance'] = v
                    else:
                        # keep unknown keys to preserve content
                        new_item[k] = v
        items[idx] = new_item

    # post-process gc36_paragraphs: ensure list of ints or strings
    for it in items:
        gp = it.get('gc36_paragraphs')
        if isinstance(gp, str):
            # try to extract numbers
            import re
            found = re.findall(r"\d+", gp)
            if found:
                it['gc36_paragraphs'] = [int(x) for x in found]
            else:
                # keep as single string in a list
                it['gc36_paragraphs'] = [gp]

    # validate each item contains required canonical fields
    required = {"factor", "item_type", "description", "causal_pathway", "contextual_relevance", "gc36_paragraphs", "added_beyond_legal_text"}
    for idx, it in enumerate(items):
        missing = required - set(it.keys())
        if missing:
            return False, f"item at index {idx} missing fields: {sorted(list(missing))}", len(items)
    return True, "", len(items)


def _save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False)
    os.replace(tmp_path, path)


def _load_existing_json(path: Path) -> Any:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _is_completed_run(path: Path) -> bool:
    try:
        existing = _load_existing_json(path)
    except Exception:
        return False
    return isinstance(existing, dict) and existing.get("json_valid") is True and "raw_response" in existing


def _parse_provider_output(raw: Any, content_text: Any, case_id: str) -> (Any, bool, str, str, int):
    parsed = None
    json_valid = True
    parse_error = ""

    if isinstance(raw, dict):
        try:
            first = raw.get("choices", [{}])[0]
            if isinstance(first, dict) and isinstance(first.get("message"), dict):
                raw_msg = first["message"].get("content")
                if isinstance(raw_msg, str) and raw_msg.strip():
                    content_text = raw_msg
        except Exception:
            pass

    try:
        if isinstance(content_text, str):
            txt = content_text.strip()
            try:
                parsed = json.loads(txt)
            except Exception:
                import re
                m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content_text, re.I)
                if m:
                    try:
                        parsed = json.loads(m.group(1))
                    except Exception:
                        parsed = None
                if parsed is None:
                    idx_candidates = [txt.find("{") if "{" in txt else -1, txt.find("[") if "[" in txt else -1]
                    idx_candidates = [i for i in idx_candidates if i >= 0]
                    if idx_candidates:
                        idx = min(idx_candidates)
                        try:
                            parsed = json.loads(txt[idx:])
                        except Exception:
                            parsed = None

        if parsed is None and isinstance(raw, dict):
            choices = raw.get("choices")
            if isinstance(choices, list) and len(choices) > 0:
                first = choices[0]
                msg = None
                if isinstance(first, dict):
                    msg = first.get("message", {}).get("content") if isinstance(first.get("message"), dict) else first.get("text")
                if isinstance(msg, str):
                    try:
                        parsed = json.loads(msg)
                    except Exception:
                        import re
                        m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", msg, re.I)
                        if m:
                            try:
                                parsed = json.loads(m.group(1))
                            except Exception:
                                parsed = None
            if parsed is None and isinstance(raw.get("id"), str) and "choices" not in raw:
                parsed = raw
    except Exception as exc:
        json_valid = False
        parse_error = str(exc)
        parsed = None

    if isinstance(parsed, list):
        parsed = {"case_id": case_id, "items": parsed}

    if isinstance(parsed, dict):
        if "case_id" not in parsed:
            parsed["case_id"] = case_id
        if "items" not in parsed:
            for alt_list_key in ["factors", "results", "findings", "analysis", "data", "identified_factors"]:
                if alt_list_key in parsed and isinstance(parsed[alt_list_key], list):
                    parsed = {"case_id": parsed.get("case_id", case_id), "items": parsed[alt_list_key]}
                    break

    valid_schema = False
    items_count = 0
    schema_err = ""
    if parsed is not None:
        try:
            valid_schema, schema_err, items_count = _validate_parsed(parsed)
        except Exception as exc:
            valid_schema = False
            schema_err = str(exc)
    else:
        valid_schema = False
        schema_err = "no parsed JSON"

    return parsed, bool(json_valid and valid_schema), parse_error, schema_err, items_count


def _build_run_record(
    experiment_name: str,
    provider: str,
    model_id: str,
    case_id: str,
    run_id: int,
    cfg: Dict[str, Any],
    hashes: Dict[str, str],
    latency: float,
    usage: Dict[str, Any],
    raw: Any,
    parsed: Any,
    json_valid: bool,
    parse_error: str,
    schema_error: str,
) -> Dict[str, Any]:
    return {
        "experiment": experiment_name,
        "prompt_version": "v1",
        "provider": provider,
        "model_id": model_id,
        "case_id": case_id,
        "run_id": run_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "temperature": 0.2,
        "max_output_tokens": 4096,
        "reasoning_setting": cfg.get("reasoning_effort") if cfg.get("name") == "sarvam" else None,
        "web_search_enabled": False,
        "external_tools_enabled": False,
        "input_prompt_sha256": hashes["input_prompt_sha256"],
        "article6_sha256": hashes["article6_sha256"],
        "gc36_sha256": hashes["gc36_sha256"],
        "case_sha256": hashes["case_sha256"],
        "latency_seconds": round(latency, 3),
        "input_tokens": usage.get("prompt_tokens") or usage.get("input_tokens"),
        "output_tokens": usage.get("completion_tokens") or usage.get("output_tokens"),
        "total_tokens": usage.get("total_tokens") or usage.get("usage_tokens"),
        "json_valid": json_valid,
        "parsed_output": parsed if json_valid else None,
        "raw_response": raw,
        "parse_error": parse_error,
        "schema_error": schema_error,
    }


def _validate_experiment_runs(base_dir: Path, cases: List[Any], providers_order: List[str], run_count: int) -> None:
    print("\nFinal summary:")
    print("case | model | successful runs | failed runs | total")
    flagged = []
    for case_id, _case_path, case_folder in cases:
        for provider in providers_order:
            success_count = 0
            failed_count = 0
            for run_id in range(1, run_count + 1):
                run_path = base_dir / case_folder / provider / f"run_{run_id:02d}.json"
                try:
                    record = _load_existing_json(run_path)
                except Exception as exc:
                    record = None
                    flagged.append(f"INVALID FILE: {case_id} / {provider} / run_{run_id:02d} ({exc})")

                if not isinstance(record, dict):
                    failed_count += 1
                    flagged.append(f"MISSING: {case_id} / {provider} / run_{run_id:02d}")
                    continue

                if record.get("json_valid") is True:
                    success_count += 1
                else:
                    failed_count += 1
                    flagged.append(f"INVALID: {case_id} / {provider} / run_{run_id:02d}")

            print(f"{case_id} | {provider} | {success_count} | {failed_count} | {run_count}")

    if flagged:
        print("\nFlagged runs:")
        for item in flagged:
            print(item)
    else:
        print("\nAll expected runs are present and JSON-valid.")


def run_main_experiment():
    """Run the main experiment (3 models x 2 cases x 5 independent runs).
    To execute: python compare_llms.py experiment
    """
    load_env()
    cases = [
        ("INDIA_CHILD_LABOR", ROOT / "case_india_child_labor.txt", "india_child_labor"),
        ("BRAZIL_MATERNAL_MORTALITY", ROOT / "case_brazil_maternal_mortality.txt", "brazil_maternal_mortality"),
    ]
    providers_order = ["chatgpt", "sarvam", "sabiya"]
    run_count = 5
    max_output_tokens = 4096
    retry_limit = 3
    retry_delay_seconds = 2
    total_runs = len(cases) * len(providers_order) * run_count
    progress = 0

    for case_id, case_path, case_folder in cases:
        case_text = _load_text(case_path)
        prompt_text, hashes = _assemble_prompt(case_text)

        for provider in providers_order:
            cfg = get_provider_config(provider)
            model_id = cfg.get("model")

            for run_id in range(1, run_count + 1):
                progress += 1
                out_path = RESULTS_DIR / case_folder / provider / f"run_{run_id:02d}.json"

                if _is_completed_run(out_path):
                    print(f"SKIP: {case_id} / {provider} / run_{run_id:02d} already completed")
                    continue

                print(f"[{progress}/{total_runs}] {case_id} | {provider} | run {run_id}/{run_count}")
                completed = False

                for attempt in range(1, retry_limit + 1):
                    start = time.time()
                    try:
                        result = call_provider(provider, prompt_text, model_id, max_output_tokens)
                        latency = time.time() - start
                        raw = result.get("raw_response")
                        usage = raw.get("usage", {}) if isinstance(raw, dict) else {}
                        parsed, json_valid, parse_error, schema_error, items_count = _parse_provider_output(
                            raw, result.get("content"), case_id
                        )
                        record = _build_run_record(
                            "main_experiment",
                            provider,
                            model_id,
                            case_id,
                            run_id,
                            cfg,
                            hashes,
                            latency,
                            usage,
                            raw,
                            parsed,
                            json_valid,
                            parse_error,
                            schema_error,
                        )
                        _save_json(out_path, record)
                        print(
                            f"  status={'JSON valid' if json_valid else 'JSON invalid'}"
                            f" | latency={round(latency, 2)} sec"
                            f" | input_tokens={record.get('input_tokens')}"
                            f" | output_tokens={record.get('output_tokens')}"
                            f" | file={out_path}"
                        )
                        completed = True
                        break
                    except Exception as exc:
                        latency = time.time() - start
                        print(f"  attempt {attempt}/{retry_limit} failed | {round(latency, 2)} sec | {exc}")
                        if attempt < retry_limit:
                            time.sleep(retry_delay_seconds)
                        else:
                            err_record = {
                                "experiment": "main_experiment",
                                "prompt_version": "v1",
                                "provider": provider,
                                "model_id": model_id,
                                "case_id": case_id,
                                "run_id": run_id,
                                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                                "temperature": 0.2,
                                "max_output_tokens": max_output_tokens,
                                "reasoning_setting": cfg.get("reasoning_effort") if cfg.get("name") == "sarvam" else None,
                                "web_search_enabled": False,
                                "external_tools_enabled": False,
                                "input_prompt_sha256": hashes["input_prompt_sha256"],
                                "article6_sha256": hashes["article6_sha256"],
                                "gc36_sha256": hashes["gc36_sha256"],
                                "case_sha256": hashes["case_sha256"],
                                "latency_seconds": round(latency, 3),
                                "input_tokens": None,
                                "output_tokens": None,
                                "total_tokens": None,
                                "json_valid": False,
                                "parsed_output": None,
                                "raw_response": None,
                                "parse_error": "",
                                "schema_error": "",
                                "error": type(exc).__name__,
                                "error_message": str(exc),
                            }
                            _save_json(out_path, err_record)
                            print(f"  saved error record | file={out_path}")

                if not completed:
                    continue

    _validate_experiment_runs(RESULTS_DIR, cases, providers_order, run_count)


def run_pilot():
    """Run the ONE-RUN PILOT (3 models x 2 cases x 1 run).
    To execute: python compare_llms.py pilot
    """
    load_env()
    # cases mapping
    cases = [
        ("INDIA_CHILD_LABOR", ROOT / "case_india_child_labor.txt", "india_child_labor"),
        ("BRAZIL_MATERNAL_MORTALITY", ROOT / "case_brazil_maternal_mortality.txt", "brazil_maternal_mortality"),
    ]

    providers_order = ["chatgpt", "sarvam", "sabiya"]
    run_id = 1
    temperature = 0.2
    max_output_tokens = 4096  # use value within Sarvam starter tier limit

    summary_rows = []
    total_runs = len(providers_order) * len(cases)
    run_counter = 0

    for case_id, case_path, case_folder in cases:
        case_text = _load_text(case_path)
        for provider in providers_order:
            run_counter += 1
            cfg = get_provider_config(provider)
            model_id = cfg.get("model")

            # assemble prompt
            try:
                prompt_text, hashes = _assemble_prompt(case_text)
            except Exception as exc:
                print(f"[{run_counter}/{total_runs}] {provider} | {case_id} | error preparing prompt: {exc}")
                # save error record and continue
                err_record = {
                    "experiment": "pilot",
                    "prompt_version": "v1",
                    "provider": provider,
                    "model_id": model_id,
                    "case_id": case_id,
                    "run_id": run_id,
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "error": str(exc),
                }
                out_path = RESULTS_DIR / "pilot" / case_folder / f"{provider}_run_{run_id:02d}.json"
                _save_json(out_path, err_record)
                summary_rows.append([provider, case_id, "error", "", "", "", "", "", "", str(exc)])
                continue

            input_sha = hashes["input_prompt_sha256"]
            article6_sha = hashes["article6_sha256"]
            gc36_sha = hashes["gc36_sha256"]
            case_sha = hashes["case_sha256"]

            # call provider
            start = time.time()
            try:
                # for Sarvam calls, pass explicit max tokens if configured
                if provider == 'sarvam' and max_output_tokens:
                    # adapt call_provider to accept max_tokens via payload by passing model with notation or env var
                    result = call_provider(provider, prompt_text, model_id, max_output_tokens)
                else:
                    result = call_provider(provider, prompt_text, model_id, max_output_tokens)
                latency = time.time() - start

                # extract token usage if available
                usage = {}
                raw = result.get("raw_response")
                if isinstance(raw, dict):
                    usage = raw.get("usage", {})
                input_tokens = usage.get("prompt_tokens") or usage.get("input_tokens")
                output_tokens = usage.get("completion_tokens") or usage.get("output_tokens")
                total_tokens = usage.get("total_tokens") or usage.get("usage_tokens")

                # content to parse
                content_text = result.get("content")
                parsed = None
                json_valid = True
                parse_error = ""
                # prefer raw provider message content when available (more reliable)
                if isinstance(raw, dict):
                    try:
                        first = raw.get('choices', [{}])[0]
                        if isinstance(first, dict) and isinstance(first.get('message'), dict):
                            raw_msg = first['message'].get('content')
                            if isinstance(raw_msg, str) and raw_msg.strip():
                                content_text = raw_msg
                    except Exception:
                        pass
                try:
                    if isinstance(content_text, str):
                        txt = content_text.strip()
                        # try direct JSON first
                        try:
                            parsed = json.loads(txt)
                        except Exception:
                            # try to extract JSON inside triple-backticks (```json ... ```)
                            import re
                            m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content_text, re.I)
                            if m:
                                try:
                                    parsed = json.loads(m.group(1))
                                except Exception:
                                    parsed = None
                            if parsed is None:
                                # try to find first JSON bracket and parse from there
                                idx_candidates = [txt.find('{') if '{' in txt else -1, txt.find('[') if '[' in txt else -1]
                                idx_candidates = [i for i in idx_candidates if i >= 0]
                                if idx_candidates:
                                    idx = min(idx_candidates)
                                    try:
                                        parsed = json.loads(txt[idx:])
                                    except Exception:
                                        parsed = None
                    # if not parsed, try to extract from raw provider structure
                    if parsed is None and isinstance(raw, dict):
                        # many providers include JSON as choices[0].message.content or as text
                        choices = raw.get('choices')
                        if isinstance(choices, list) and len(choices) > 0:
                            first = choices[0]
                            # handle different shapes
                            msg = None
                            if isinstance(first, dict):
                                # OpenAI-like
                                msg = first.get('message', {}).get('content') if isinstance(first.get('message'), dict) else first.get('text')
                            if isinstance(msg, str):
                                try:
                                    parsed = json.loads(msg)
                                except Exception:
                                    # try to extract JSON from msg with code-fence
                                    import re
                                    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", msg, re.I)
                                    if m:
                                        try:
                                            parsed = json.loads(m.group(1))
                                        except Exception:
                                            parsed = None
                        # as a last resort, if raw itself looks like the desired parsed shape, keep it
                        if parsed is None and isinstance(raw.get('id'), str) and 'choices' not in raw:
                            parsed = raw
                except Exception as exc:
                    json_valid = False
                    parse_error = str(exc)
                    parsed = None

                # If the provider returned a JSON array (list), wrap it into the expected object
                if isinstance(parsed, list):
                    parsed = {"case_id": case_id, "items": parsed}

                # If parsed is a dict but doesn't include case_id/items, try tolerant reshaping
                if isinstance(parsed, dict):
                    # if case_id missing, inject it
                    if 'case_id' not in parsed:
                        parsed['case_id'] = case_id
                    # if items missing but there is a common alternative key, remap it
                    if 'items' not in parsed:
                        for alt_list_key in ['factors', 'results', 'findings', 'analysis', 'data', 'identified_factors']:
                            if alt_list_key in parsed and isinstance(parsed[alt_list_key], list):
                                parsed = {'case_id': parsed.get('case_id', case_id), 'items': parsed[alt_list_key]}
                                break

                # if parsed is a string or dict that matches schema, validate
                valid_schema = False
                items_count = 0
                schema_err = ""
                if parsed is not None:
                    try:
                        valid_schema, schema_err, items_count = _validate_parsed(parsed)
                    except Exception as exc:
                        valid_schema = False
                        schema_err = str(exc)
                else:
                    valid_schema = False
                    schema_err = "no parsed JSON"

                # prepare record
                record = {
                    "experiment": "pilot",
                    "prompt_version": "v1",
                    "provider": provider,
                    "model_id": model_id,
                    "case_id": case_id,
                    "run_id": run_id,
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "temperature": temperature,
                    "max_output_tokens": max_output_tokens,
                    "reasoning_setting": cfg.get("reasoning_effort") if cfg.get("name") == "sarvam" else None,
                    "web_search_enabled": False,
                    "external_tools_enabled": False,
                    "input_prompt_sha256": input_sha,
                    "article6_sha256": article6_sha,
                    "gc36_sha256": gc36_sha,
                    "case_sha256": case_sha,
                    "latency_seconds": round(latency, 3),
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "total_tokens": total_tokens,
                    "json_valid": bool(json_valid and valid_schema),
                    "parsed_output": parsed if (parsed is not None and valid_schema) else None,
                    "raw_response": raw,
                    "parse_error": parse_error,
                    "schema_error": schema_err,
                }

                out_path = RESULTS_DIR / "pilot" / case_folder / f"{provider}_run_{run_id:02d}.json"
                _save_json(out_path, record)

                status = "completed"
                json_status = "JSON valid" if (json_valid and valid_schema) else "JSON invalid"
                print(f"[{run_counter}/{total_runs}] {provider} | {case_id} | {status} | {round(latency,2)} sec | {json_status}")

                summary_rows.append([provider, case_id, "success", json_valid and valid_schema, items_count, round(latency,3), input_tokens, output_tokens])

            except Exception as exc:
                latency = time.time() - start
                err_record = {
                    "experiment": "pilot",
                    "prompt_version": "v1",
                    "provider": provider,
                    "model_id": model_id,
                    "case_id": case_id,
                    "run_id": run_id,
                    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                    "error": type(exc).__name__,
                    "error_message": str(exc),
                }
                out_path = RESULTS_DIR / "pilot" / case_folder / f"{provider}_run_{run_id:02d}.json"
                _save_json(out_path, err_record)
                print(f"[{run_counter}/{total_runs}] {provider} | {case_id} | ERROR: {exc}")
                summary_rows.append([provider, case_id, "error", False, 0, round(latency,3), "", ""])

    # write summary CSV
    summary_dir = RESULTS_DIR / "pilot"
    summary_dir.mkdir(parents=True, exist_ok=True)
    csv_path = summary_dir / "pilot_summary.csv"
    with csv_path.open("w", newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh)
        writer.writerow(["provider","case_id","success","json_valid","items","latency_seconds","input_tokens","output_tokens"])
        for row in summary_rows:
            writer.writerow(row)

    # also print final summary
    print("\nPilot summary:")
    for row in summary_rows:
        print(row)


def main() -> None:
    load_env()
    providers = parse_args()
    prompts = load_prompts(PROMPTS_FILE)
    out_dir = ensure_results_dir()

    results: List[Dict[str, Any]] = []
    for provider in providers:
        for prompt_item in prompts:
            try:
                cfg = get_provider_config(provider)
                result = call_provider(provider, prompt_item["prompt"], cfg["model"])
                results.append({
                    "provider": provider,
                    "model": result["model"],
                    "prompt_id": prompt_item["id"],
                    "prompt_name": prompt_item["name"],
                    "prompt": prompt_item["prompt"],
                    "content": result["content"],
                })
            except Exception as exc:  # noqa: BLE001
                results.append({
                    "provider": provider,
                    "model": None,
                    "prompt_id": prompt_item["id"],
                    "prompt_name": prompt_item["name"],
                    "prompt": prompt_item["prompt"],
                    "error": str(exc),
                })

    write_results(out_dir, results)
    print(f"Results written to {out_dir}")
    for item in results:
        if "error" in item:
            print(f"[{item['provider']}] {item['prompt_id']} -> ERROR: {item['error']}")
        else:
            print(f"[{item['provider']}] {item['prompt_id']} -> {item['content'][:120].replace(chr(10), ' ')}")


if __name__ == "__main__":
    # To run the pilot, execute: python compare_llms.py pilot
    if len(sys.argv) > 1 and sys.argv[1].lower() == 'pilot':
        run_pilot()
    elif len(sys.argv) > 1 and sys.argv[1].lower() == 'experiment':
        run_main_experiment()
    else:
        main()
