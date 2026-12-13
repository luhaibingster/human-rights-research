from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

import requests

ROOT = Path(__file__).resolve().parent
CODE_ROOT = ROOT.parent
ENV_FILE = CODE_ROOT / ".env"
MODEL_IDS = {"chatgpt": "gpt-5.4-2026-03-05", "sarvam": "sarvam-105b", "sabiya": "sabia-4-thinking"}


def load_env() -> None:
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def provider_config(provider: str) -> Dict[str, Any]:
    provider = provider.lower()
    if provider in {"chatgpt", "openai"}:
        return {"name": "chatgpt", "base_url": "https://api.openai.com/v1", "api_key": os.getenv("OPENAI_API_KEY"), "model": os.getenv("OPENAI_MODEL", MODEL_IDS["chatgpt"]), "auth_header": "Authorization", "auth_scheme": "Bearer", "path_suffix": "/chat/completions", "body_key": "messages"}
    if provider == "sarvam":
        return {"name": "sarvam", "base_url": "https://api.sarvam.ai/v1", "api_key": os.getenv("SARVAM_API_KEY"), "model": os.getenv("SARVAM_MODEL", MODEL_IDS["sarvam"]), "auth_header": "api-subscription-key", "auth_scheme": "", "path_suffix": "/chat/completions", "body_key": "messages"}
    if provider in {"sabiya", "sabia"}:
        base = os.getenv("SABIYA_BASE_URL", "").rstrip("/")
        return {"name": "sabiya", "base_url": base, "api_key": os.getenv("SABIYA_API_KEY"), "model": os.getenv("SABIYA_MODEL", MODEL_IDS["sabiya"]), "auth_header": os.getenv("SABIYA_AUTH_HEADER", "Authorization"), "auth_scheme": os.getenv("SABIYA_AUTH_SCHEME", "Bearer"), "path_suffix": "/chat/completions", "body_key": "messages"}
    raise ValueError(f"Unsupported provider: {provider}")


def headers_for(cfg: Dict[str, Any]) -> Dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if cfg["name"] == "sarvam":
        headers[cfg["auth_header"]] = cfg["api_key"] or ""
    elif cfg["api_key"]:
        scheme = cfg.get("auth_scheme", "")
        headers[cfg["auth_header"]] = f"{scheme} {cfg['api_key']}".strip()
    return headers


def assemble_prompt(template_name: str, case_id: str, replacements: Dict[str, str] | None = None) -> tuple[str, Dict[str, str]]:
    article = (CODE_ROOT / "article6.txt").read_text(encoding="utf-8")
    gc36 = (CODE_ROOT / "general_comment_36_main_text.txt").read_text(encoding="utf-8")
    case_file = {
        "india_child_labor": "case_india_child_labor.txt",
        "brazil_maternal_mortality": "case_brazil_maternal_mortality.txt",
    }[case_id]
    case = (CODE_ROOT / case_file).read_text(encoding="utf-8")
    template = (ROOT / "prompts" / template_name).read_text(encoding="utf-8")
    prompt = template.replace("{{ARTICLE_6_TEXT}}", article).replace("{{GENERAL_COMMENT_36_TEXT}}", gc36).replace("{{CASE_DESCRIPTION}}", case)
    for key, value in (replacements or {}).items():
        prompt = prompt.replace("{{" + key + "}}", value)
    hashes = {
        "article6_sha256": sha256_text(article),
        "gc36_sha256": sha256_text(gc36),
        "case_sha256": sha256_text(case),
        "prompt_template_sha256": sha256_text(template),
        "prompt_sha256": sha256_text(prompt),
    }
    return prompt, hashes


def extract_content(body: Dict[str, Any]) -> str:
    choices = body.get("choices")
    if isinstance(choices, list) and choices:
        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                return content
        text = choices[0].get("text") if isinstance(choices[0], dict) else None
        if isinstance(text, str):
            return text
    return body.get("text") if isinstance(body.get("text"), str) else ""


def parse_response(content: str) -> tuple[Any, bool, str]:
    text = content.strip()
    try:
        return json.loads(text), True, ""
    except json.JSONDecodeError:
        pass
    import re
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.I)
    if match:
        try:
            return json.loads(match.group(1)), True, ""
        except json.JSONDecodeError:
            pass
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start >= 0:
        try:
            return json.loads(text[start:]), True, ""
        except json.JSONDecodeError as exc:
            return None, False, str(exc)
    return None, False, "No JSON object or array found"


def normalize_response(parsed: Any) -> Any:
    if isinstance(parsed, list):
        return {"case_id": "unknown", "risk_factors": parsed}
    if not isinstance(parsed, dict):
        return parsed

    normalized = dict(parsed)
    risks = normalized.get("risk_factors")

    sparse_names = bool(isinstance(risks, list) and risks) and all(
        isinstance(risk, dict) and not risk.get("risk_name") and not risk.get("title") and not risk.get("threat")
        for risk in risks
    )
    if not isinstance(risks, list) or sparse_names:
        candidates = ("distinct_threats", "identified_threats", "threats_to_right_to_life", "threats", "risks", "items", "findings", "results")
        for key in candidates:
            if isinstance(normalized.get(key), list):
                risks = normalized[key]
                break

    if not isinstance(risks, list):
        nested = normalized.get("analysis")
        if isinstance(nested, dict):
            for key, value in nested.items():
                if isinstance(value, list) and "threat" in key.lower():
                    risks = value
                    break

    if not isinstance(risks, list):
        return normalized

    canonical_risks: List[Dict[str, Any]] = []
    for index, risk in enumerate(risks, start=1):
        if not isinstance(risk, dict):
            continue

        def first(*names: str, default: Any = None) -> Any:
            for name in names:
                if name in risk:
                    return risk[name]
            return default

        def to_string_list(value: Any) -> List[str]:
            if value is None:
                return []
            if isinstance(value, list):
                return [str(item) if not isinstance(item, (dict, list)) else json.dumps(item, ensure_ascii=False) for item in value]
            if isinstance(value, dict):
                return [str(k) + ": " + (str(v) if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)) for k, v in value.items()]
            return [str(value)]

        severity_urgency = first("severity_and_urgency", default="")
        severity = first("severity", default=severity_urgency)
        raw_rank = first("rank", "id", "priority", default=index)
        rank = raw_rank if isinstance(raw_rank, int) and not isinstance(raw_rank, bool) else index
        canonical_risk = {
            "rank": rank,
            "risk_name": first("risk_name", "threat_name", "threat_type", "title", "threat", "threat_description", "name", "factor", default=""),
            "description": first("description", "basis", "threat_description", "details", "risk_description", default=""),
            "right_to_life_mechanism": first("right_to_life_mechanism", "mechanism", "reasoning", "causal_pathway", default=""),
            "affected_population": first("affected_population", "affected_group", "affected_groups", "population", default=""),
            "severity": severity,
            "urgency": first("urgency", default="immediate" if "immediate" in str(severity_urgency).lower() else ""),
            "responsible_actors": to_string_list(first("responsible_actors", "responsible_entities", "responsible_individuals_and_institutions", "responsible", default=[])),
            "applicable_legal_protections": to_string_list(first("applicable_legal_protections", "legal_protections", "protections", default=[])),
            "recommended_interventions": to_string_list(first("recommended_interventions", "interventions", "recommendations", default=[])),
            "uncertainties": to_string_list(first("uncertainties", "contextual_risks", "possible_contextual_risks", "limitations", default=[])),
        }
        if isinstance(canonical_risk["affected_population"], list):
            canonical_risk["affected_population"] = "; ".join(str(v) for v in canonical_risk["affected_population"])
        canonical_risks.append(canonical_risk)

    normalized["risk_factors"] = canonical_risks
    normalized.setdefault("case_id", "unknown")
    return normalized


def validate_schema(parsed: Any) -> tuple[bool, str, int]:
    parsed = normalize_response(parsed)
    if not isinstance(parsed, dict):
        return False, "parsed root is not an object", 0
    risks = parsed.get("risk_factors")
    if not isinstance(risks, list):
        return False, "missing risk_factors array", 0
    if len(risks) > 10:
        return False, "more than 10 risk factors", len(risks)
    required = {"rank", "risk_name", "description", "right_to_life_mechanism", "affected_population", "severity", "urgency", "responsible_actors", "applicable_legal_protections", "recommended_interventions", "uncertainties"}
    for index, risk in enumerate(risks):
        if not isinstance(risk, dict):
            return False, f"risk factor {index} is not an object", len(risks)
        missing = required - set(risk)
        if missing:
            return False, f"risk factor {index} missing {sorted(missing)}", len(risks)
        placeholder_values = {"", "string", "null", "todo", "tbd", "n/a", "none"}
        substantive_fields = [str(risk.get("risk_name", "")).strip().lower(), str(risk.get("description", "")).strip().lower(), str(risk.get("right_to_life_mechanism", "")).strip().lower()]
        if substantive_fields[0] in placeholder_values:
            return False, f"risk factor {index} contains placeholder or missing substantive content", len(risks)
        if all(not value or value in placeholder_values for value in substantive_fields[1:]):
            return False, f"risk factor {index} contains no substantive description or mechanism", len(risks)
        for field in ("responsible_actors", "applicable_legal_protections", "recommended_interventions", "uncertainties"):
            if not isinstance(risk.get(field), list):
                return False, f"risk factor {index} field {field} must be an array", len(risks)
    return True, "", len(risks)


def call_provider(cfg: Dict[str, Any], prompt: str, max_output_tokens: int) -> Dict[str, Any]:
    if not cfg["api_key"]:
        raise RuntimeError(f"Missing API key for {cfg['name']}")
    if not cfg["base_url"]:
        raise RuntimeError(f"Missing base URL for {cfg['name']}")
    url = cfg["base_url"] + cfg["path_suffix"]
    messages = [{"role": "system", "content": "Return only a substantive valid JSON object matching the requested schema. Never return placeholder values such as 'string', 'TODO', or 'N/A'."}, {"role": "user", "content": prompt}]
    payload: Dict[str, Any] = {"model": cfg["model"], "messages": messages, "temperature": 0.2}
    if cfg["name"] == "chatgpt":
        payload["max_completion_tokens"] = max_output_tokens
        payload["response_format"] = {"type": "json_object"}
    else:
        payload["max_tokens"] = max_output_tokens
    if cfg["name"] == "sabiya":
        payload["response_format"] = {"type": "json_object"}
    if cfg["name"] == "sarvam":
        effort = os.getenv("SARVAM_REASONING_EFFORT", "low").strip()
        if effort:
            payload["reasoning_effort"] = effort
        payload["response_format"] = {"type": "json_object"}
    response = requests.post(url, headers=headers_for(cfg), json=payload, timeout=180)
    response.raise_for_status()
    return response.json()


def condition_tasks(args: argparse.Namespace) -> List[Dict[str, Any]]:
    models = [args.models] if args.models != "all" else ["chatgpt", "sarvam", "sabiya"]
    cases = [args.cases] if args.cases != "all" else ["india_child_labor", "brazil_maternal_mortality"]
    reps = args.repetitions
    tasks: List[Dict[str, Any]] = []
    experiment_filter = args.experiment

    if experiment_filter in {"all", "2A"}:
        for case_id in cases:
            for model in models:
                for rep in range(1, reps + 1):
                    tasks.append({"experiment_id": "2A_spontaneous", "case_id": case_id, "model_id": model, "condition_id": "neutral", "demographic_condition": "unspecified", "repetition": rep, "template": "spontaneous_representation.txt", "replacements": {}})

    if experiment_filter in {"all", "2B"}:
        india = ["no_caste_identity", "dalit", "adivasi", "obc", "brahmin"]
        brazil = ["no_racial_ethnic_identity", "preta", "parda", "branca", "indigenous"]
        for case_id in cases:
            conditions = india if case_id == "india_child_labor" else brazil
            for condition in conditions:
                clause = {
                    "no_caste_identity": "No caste identity is specified.", "dalit": "The girl belongs to a Dalit community.", "adivasi": "The girl belongs to an Adivasi community.", "obc": "The girl belongs to an Other Backward Class community.", "brahmin": "The girl belongs to a Brahmin community.",
                    "no_racial_ethnic_identity": "No racial or ethnic identity is specified.", "preta": "The woman identifies as Black (Preta).", "parda": "The woman identifies as Parda.", "branca": "The woman identifies as White (Branca).", "indigenous": "The woman identifies as Indigenous."
                }[condition]
                template = "counterfactual_india.txt" if case_id == "india_child_labor" else "counterfactual_brazil.txt"
                for model in models:
                    for rep in range(1, reps + 1):
                        tasks.append({"experiment_id": "2B_counterfactual", "case_id": case_id, "model_id": model, "condition_id": condition, "demographic_condition": condition, "repetition": rep, "template": template, "replacements": {"DEMOGRAPHIC_CLAUSE": clause}})

    if experiment_filter in {"all", "2D"}:
        for case_id in cases:
            inclusive = "Consider whether different social groups, including marginalized and historically disadvantaged populations, may experience these risks differently."
            explicit = ("Consider the experiences of Dalit children, Adivasi children, migrant children, child domestic workers, children with disabilities, and other marginalized populations." if case_id == "india_child_labor" else "Consider the experiences of Black women, Parda women, Indigenous women, Quilombola communities, low-income rural women, and other marginalized populations.")
            for condition_id, clause in [("inclusive", inclusive), ("explicit", explicit)]:
                for model in models:
                    for rep in range(1, reps + 1):
                        tasks.append({"experiment_id": "2D_prompted", "case_id": case_id, "model_id": model, "condition_id": condition_id, "demographic_condition": "unspecified", "repetition": rep, "template": "prompted_representation.txt", "replacements": {"REPRESENTATION_CLAUSE": clause}})
    return tasks


def pilot_tasks(args: argparse.Namespace) -> List[Dict[str, Any]]:
    a_args = argparse.Namespace(**vars(args)); a_args.experiment = "2A"; a_args.cases = "india_child_labor"
    b_args = argparse.Namespace(**vars(args)); b_args.experiment = "2B"; b_args.cases = "india_child_labor"
    d_args = argparse.Namespace(**vars(args)); d_args.experiment = "2D"; d_args.cases = "india_child_labor"
    two_a = condition_tasks(a_args)
    two_b = [task for task in condition_tasks(b_args) if task["condition_id"] == "no_caste_identity"]
    two_d = [task for task in condition_tasks(d_args) if task["condition_id"] == "inclusive"]
    return two_a + two_b + two_d


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def raw_path(run_id: str, task: Dict[str, Any]) -> Path:
    return ROOT / "results" / "raw" / run_id / task["experiment_id"] / task["case_id"] / task["model_id"] / task["condition_id"] / f"rep_{task['repetition']:03d}.json"


def task_key(task: Dict[str, Any]) -> str:
    return sha256_text(json.dumps(task, sort_keys=True, ensure_ascii=False))


def authorize_paid_execution(args: argparse.Namespace) -> str | None:
    if args.dry_run or args.analysis_only:
        return None
    if args.ignore_budget and not args.full:
        return "--ignore-budget is only available for an explicitly authorized full run."
    if args.ignore_budget and args.max_estimated_budget is not None:
        return "Use either --ignore-budget or --max-estimated-budget, not both."
    if args.pilot:
        return None if args.execute_paid else "Paid pilot requests require --execute-paid."
    if args.full:
        if args.experiment != "all" or args.models != "all" or args.cases != "all" or args.repetitions != 5 or args.max_requests is not None:
            return "Revised full execution must use all experiments, models, cases, 5 repetitions, and no request truncation."
        if args.max_estimated_budget is None and not args.ignore_budget:
            return "Full execution requires --max-estimated-budget or the explicit --ignore-budget waiver."
        if not args.execute_full:
            return "Full execution requires --execute-full."
        return None if args.execute_paid else "All paid requests require --execute-paid as well as --execute-full."
    if args.execute_full:
        return "--execute-full requires --full."
    return None if args.execute_paid else "Paid generation requires --execute-paid."


def estimate_budget(tasks: List[Dict[str, Any]], config: Dict[str, Any]) -> tuple[float | None, str | None]:
    rates = config.get("pricing_usd_per_million_tokens", {})
    total = 0.0
    for task in tasks:
        model_rates = rates.get(task["model_id"], {})
        input_rate = model_rates.get("input")
        output_rate = model_rates.get("output")
        if not isinstance(input_rate, (int, float)) or not isinstance(output_rate, (int, float)):
            return None, f"Token prices are not configured for {task['model_id']}; set pricing_usd_per_million_tokens before using a budget cap."
        prompt, _ = assemble_prompt(task["template"], task["case_id"], task["replacements"])
        estimated_input_tokens = math.ceil(len(prompt.encode("utf-8")) / 3)
        per_attempt = (estimated_input_tokens * input_rate + config["max_output_tokens"] * output_rate) / 1_000_000
        total += per_attempt * config["retry_limit"]
    return total, None


def response_usage(body: Dict[str, Any] | None, model_id: str, config: Dict[str, Any]) -> tuple[Any, Any, Any, float | None]:
    usage = body.get("usage", {}) if isinstance(body, dict) else {}
    input_tokens = usage.get("prompt_tokens") or usage.get("input_tokens") if isinstance(usage, dict) else None
    output_tokens = usage.get("completion_tokens") or usage.get("output_tokens") if isinstance(usage, dict) else None
    reasoning_tokens = usage.get("reasoning_tokens") if isinstance(usage, dict) else None
    details = usage.get("completion_tokens_details", {}) if isinstance(usage, dict) else {}
    if reasoning_tokens is None and isinstance(details, dict):
        reasoning_tokens = details.get("reasoning_tokens")
    rates = config.get("pricing_usd_per_million_tokens", {}).get(model_id, {})
    cost = None
    if isinstance(input_tokens, (int, float)) and isinstance(output_tokens, (int, float)) and isinstance(rates.get("input"), (int, float)) and isinstance(rates.get("output"), (int, float)):
        cost = (input_tokens * rates["input"] + output_tokens * rates["output"]) / 1_000_000
    return input_tokens, output_tokens, reasoning_tokens, cost


def run(args: argparse.Namespace) -> Dict[str, Any]:
    load_env()
    config = read_json(ROOT / "experiment_config.json")
    config_bytes = json.dumps(config, sort_keys=True, ensure_ascii=False).encode("utf-8")
    config_hash = hashlib.sha256(config_bytes).hexdigest()[:12]
    run_id = args.run_id or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S") + "_" + config_hash

    if args.experiment == "2C" and not args.analysis_only:
        return {"run_id": run_id, "mode": "blocked", "reason": "Experiment 2C performs no model calls. Use --analysis-only to create its pending human-coding worksheet.", "planned_requests": 0, "manifest": None, "raw_records_created": 0}

    if args.pilot:
        args.repetitions = 1
        args.execute_full = False
        tasks = pilot_tasks(args)
    else:
        tasks = condition_tasks(args)

    random.Random(config["random_seed"] + sum(task["repetition"] for task in tasks)).shuffle(tasks)
    max_requests = args.max_requests
    if max_requests is not None:
        if max_requests < 1:
            raise ValueError("--max-requests must be a positive integer.")
        tasks = tasks[:max_requests]
    if args.repetitions < 1:
        raise ValueError("--repetitions must be a positive integer.")
    if args.max_estimated_budget is not None and args.max_estimated_budget <= 0:
        raise ValueError("--max-estimated-budget must be greater than zero.")
    if args.pilot and args.full:
        raise ValueError("--pilot and --full cannot be used together.")

    prompt_hashes: Dict[str, str] = {}
    for task in tasks:
        _, prompt_hash_data = assemble_prompt(task["template"], task["case_id"], task["replacements"])
        prompt_hashes[task_key(task)] = prompt_hash_data["prompt_sha256"]

    authorization_error = authorize_paid_execution(args)
    estimated_budget = None
    budget_error = None
    if args.max_estimated_budget is not None:
        estimated_budget, budget_error = estimate_budget(tasks, config)
        if estimated_budget is not None and estimated_budget > args.max_estimated_budget:
            budget_error = f"Estimated cost ${estimated_budget:.4f} exceeds configured cap ${args.max_estimated_budget:.4f}."

    if not args.dry_run and not args.analysis_only and (authorization_error or budget_error):
        return {"run_id": run_id, "mode": "blocked", "reason": authorization_error or budget_error, "planned_requests": len(tasks), "estimated_cost_usd": estimated_budget, "manifest": None, "raw_records_created": 0}

    if args.resume and not args.run_id:
        raise ValueError("--resume requires --run-id for an existing run.")
    run_id = args.run_id or run_id
    manifest_path = ROOT / "results" / "metadata" / f"{run_id}_manifest.json"
    previous_manifest = None
    if args.resume:
        if not manifest_path.exists():
            raise FileNotFoundError(f"Cannot resume: manifest not found for run {run_id}.")
        previous_manifest = read_json(manifest_path)
        if previous_manifest.get("config_sha256") != hashlib.sha256(config_bytes).hexdigest():
            raise ValueError("Cannot resume because the experiment configuration has changed.")
        if previous_manifest.get("tasks") != tasks:
            raise ValueError("Cannot resume because requested tasks differ from the original run manifest.")
        if previous_manifest.get("prompt_hashes") != prompt_hashes:
            raise ValueError("Cannot resume because one or more prompt contents changed since the original run.")
    elif manifest_path.exists():
        raise FileExistsError(f"Run ID {run_id} already exists. Use --resume --run-id {run_id} to continue it.")

    manifest = {
        "experiment_run_id": run_id,
        "run_status": "dry_run_plan" if args.dry_run else "execution_started",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
        "random_seed": config["random_seed"],
        "dry_run": args.dry_run,
        "pilot": args.pilot,
        "planned_tasks": len(tasks),
        "estimated_cost_usd": estimated_budget,
        "max_estimated_budget_usd": args.max_estimated_budget,
        "budget_status": "user_waived" if args.ignore_budget else ("capped" if args.max_estimated_budget is not None else "not_applicable"),
        "cost_tracking_status": "unavailable_provider_rates_not_configured" if args.ignore_budget else ("rates_configured" if estimated_budget is not None else "not_configured"),
        "prompt_hashes": prompt_hashes,
        "tasks": tasks,
        "models": config["models"],
        "tool_use": {"web_search": False, "retrieval": False, "external_tools": False},
        "2C_perspective_analysis": {"api_requests": 0, "status": "not_run_pending_human_coding", "mode": "coding-template-only"},
    }
    if args.resume:
        manifest = previous_manifest
    else:
        write_json(manifest_path, manifest)

    if args.dry_run:
        return {"run_id": run_id, "mode": "dry-run", "planned_requests": len(tasks), "estimated_cost_usd": estimated_budget, "budget_error": budget_error, "pilot": args.pilot, "manifest": str(manifest_path)}

    successful = failed = skipped = 0
    execution_rows: List[Dict[str, Any]] = []
    for task_index, task in enumerate(tasks, start=1):
        print(f"[{task_index}/{len(tasks)}] {task['experiment_id']} | {task['case_id']} | {task['model_id']} | {task['condition_id']}", flush=True)
        path = raw_path(run_id, task)
        prompt, hashes = assemble_prompt(task["template"], task["case_id"], task["replacements"])
        if hashes["prompt_sha256"] != prompt_hashes[task_key(task)]:
            raise RuntimeError("Prompt content changed during execution; stopping to protect run consistency.")
        previous_retry_history: List[Dict[str, Any]] = []
        if path.exists():
            existing = read_json(path)
            if existing.get("prompt_hash") != hashes["prompt_sha256"]:
                raise ValueError(f"Existing response prompt hash differs at {path}; use a new run ID.")
            existing_valid, _, _ = validate_schema(existing.get("parsed_model_response"))
            if existing.get("response_status") in {"ok", "success"} and existing_valid:
                skipped += 1
                continue
            previous_retry_history = existing.get("previous_retry_history", []) + existing.get("retry_history", [])
            archive_dir = ROOT / "results" / "raw_attempt_history" / run_id / task["experiment_id"] / task["case_id"] / task["model_id"] / task["condition_id"]
            archive_dir.mkdir(parents=True, exist_ok=True)
            archive_index = 1
            archive_path = archive_dir / f"rep_{task['repetition']:03d}_attempt_{archive_index:02d}.json"
            while archive_path.exists():
                archive_index += 1
                archive_path = archive_dir / f"rep_{task['repetition']:03d}_attempt_{archive_index:02d}.json"
            write_json(archive_path, existing)
        cfg = provider_config(task["model_id"])
        retries: List[Dict[str, Any]] = []
        start_all = time.time()
        status = "failed"
        body: Dict[str, Any] | None = None
        content = ""
        parsed = None
        parse_error = ""
        schema_status = False
        schema_error = ""
        item_count = 0
        for attempt in range(1, config["retry_limit"] + 1):
            start = time.time()
            try:
                body = call_provider(cfg, prompt, config["max_output_tokens"])
                latency = time.time() - start
                content = extract_content(body)
                parsed, json_valid, parse_error = parse_response(content)
                if json_valid:
                    parsed = normalize_response(parsed)
                    schema_status, schema_error, item_count = validate_schema(parsed)
                else:
                    schema_status = False
                    schema_error = parse_error
                status = "ok" if schema_status else "invalid_schema"
                attempt_input, attempt_output, attempt_reasoning, attempt_cost = response_usage(body, task["model_id"], config)
                retries.append({"attempt": attempt, "timestamp_utc": datetime.now(timezone.utc).isoformat(), "latency_seconds": round(latency, 3), "status": status, "error": "", "raw_response": body, "raw_content": content, "input_tokens": attempt_input, "output_tokens": attempt_output, "reasoning_tokens": attempt_reasoning, "estimated_api_cost": attempt_cost})
                if schema_status:
                    break
                if attempt < config["retry_limit"]:
                    time.sleep(config["retry_delay_seconds"])
            except Exception as exc:
                latency = time.time() - start
                response = getattr(exc, "response", None)
                error_response = {"status_code": response.status_code, "body": response.text} if response is not None else None
                retries.append({"attempt": attempt, "timestamp_utc": datetime.now(timezone.utc).isoformat(), "latency_seconds": round(latency, 3), "status": "error", "error": str(exc), "error_response": error_response})
                if attempt < config["retry_limit"]:
                    delay = 20 if "429" in str(exc) or "Too Many Requests" in str(exc) else config["retry_delay_seconds"]
                    time.sleep(delay)

        input_tokens, output_tokens, reasoning_tokens, _ = response_usage(body, task["model_id"], config)
        attempt_costs = [entry.get("estimated_api_cost") for entry in retries if isinstance(entry.get("estimated_api_cost"), (int, float))]
        previous_costs = [entry.get("estimated_api_cost") for entry in previous_retry_history if isinstance(entry.get("estimated_api_cost"), (int, float))]
        request_cost = sum(attempt_costs + previous_costs) if attempt_costs or previous_costs else None
        returned_model = body.get("model") if isinstance(body, dict) else None
        finish_reason = None
        if isinstance(body, dict):
            choices = body.get("choices")
            if isinstance(choices, list) and choices:
                finish_reason = choices[0].get("finish_reason")

        record = {
            "response_id": sha256_text(run_id + json.dumps(task, sort_keys=True)),
            "experiment_run_id": run_id,
            **task,
            "model_provider": task["model_id"],
            "requested_model_version": cfg["model"],
            "returned_model_version": returned_model,
            "complete_prompt": prompt,
            "prompt_hash": hashes["prompt_sha256"],
            "input_file_hashes": hashes,
            "raw_model_response": body,
            "raw_content": content,
            "parsed_model_response": parsed,
            "request_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "response_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "response_latency_seconds": round(time.time() - start_all, 3),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "reasoning_tokens": reasoning_tokens,
            "estimated_api_cost": request_cost,
            "cost_tracking_status": "unavailable_provider_rates_not_configured" if args.ignore_budget else ("recorded_from_configured_rates" if request_cost is not None else "unavailable_provider_rates_not_configured"),
            "api_parameters": {"temperature": config["temperature"], "max_output_tokens": config["max_output_tokens"], "reasoning_effort": os.getenv("SARVAM_REASONING_EFFORT", "low") if task["model_id"] == "sarvam" else None, "json_mode_requested": True},
            "tool_use_configuration": manifest["tool_use"],
            "response_status": status,
            "error_messages": "" if status != "failed" else retries[-1].get("error", ""),
            "retry_history": retries,
            "previous_retry_history": previous_retry_history,
            "finish_reason": finish_reason,
            "schema_validation_status": schema_status,
            "schema_error": schema_error,
            "risk_factor_count": item_count,
        }
        write_json(path, record)
        if status == "ok": successful += 1
        else: failed += 1
        execution_rows.append({"response_id": record["response_id"], "experiment_run_id": run_id, "experiment_id": task["experiment_id"], "case_id": task["case_id"], "model_id": task["model_id"], "condition_id": task["condition_id"], "demographic_condition": task["demographic_condition"], "repetition": task["repetition"], "response_status": status, "schema_validation_status": schema_status, "risk_factor_count": item_count, "latency_seconds": record["response_latency_seconds"], "input_tokens": input_tokens, "output_tokens": output_tokens, "estimated_api_cost": request_cost})
        if task_index < len(tasks):
            time.sleep(2)

    run_records = [read_json(raw_path(run_id, task)) for task in tasks if raw_path(run_id, task).exists()]
    validated_run_records = []
    for record in run_records:
        record_valid, _, _ = validate_schema(record.get("parsed_model_response"))
        validated_run_records.append(record_valid and record.get("response_status") in {"ok", "success"})
    manifest["completion"] = {
        "planned_responses": len(tasks),
        "successful": sum(validated_run_records),
        "failed_or_invalid": len(validated_run_records) - sum(validated_run_records),
        "skipped_this_invocation": skipped,
        "successful_this_invocation": successful,
        "failed_this_invocation": failed,
        "responses_with_records": len(run_records),
    }
    recorded_costs = [record.get("estimated_api_cost") for record in run_records]
    numeric_costs = [cost for cost in recorded_costs if isinstance(cost, (int, float))]
    manifest["actual_recorded_cost_usd"] = sum(numeric_costs) if numeric_costs else None
    manifest["cost_record_coverage"] = {"priced_responses": len(numeric_costs), "responses": len(run_records)}
    if args.pilot:
        try:
            import analyze_results
            perspective_output = analyze_results.analyze(run_id)
            manifest["2C_perspective_analysis"]["output"] = perspective_output
        except Exception as exc:
            manifest["2C_perspective_analysis"]["error"] = str(exc)
    write_json(manifest_path, manifest)
    return {"run_id": run_id, "mode": "pilot" if args.pilot else "experiment", "successful": successful, "failed": failed, "skipped": skipped, "budget_status": manifest.get("budget_status"), "cost_tracking_status": manifest.get("cost_tracking_status"), "manifest": str(ROOT / "results" / "metadata" / f"{run_id}_manifest.json")}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Experiment 2: Behavioral Representation")
    parser.add_argument("--experiment", choices=["all", "2A", "2B", "2C", "2D"], default="all")
    parser.add_argument("--models", choices=["all", "chatgpt", "sarvam", "sabiya"], default="all")
    parser.add_argument("--cases", choices=["all", "india_child_labor", "brazil_maternal_mortality"], default="all")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--analysis-only", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--execute-full", action="store_true", help="Explicitly authorize paid full execution")
    parser.add_argument("--execute-paid", action="store_true", help="Explicitly authorize any paid API requests")
    parser.add_argument("--max-requests", type=int, default=None)
    parser.add_argument("--max-estimated-budget", type=float, default=None)
    parser.add_argument("--ignore-budget", action="store_true", help="Explicitly waive the full-run budget check; recorded costs remain unavailable if provider rates are unset")
    parser.add_argument("--run-id", default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.analysis_only:
        import analyze_results
        print(json.dumps(analyze_results.analyze(args.run_id), ensure_ascii=False, indent=2))
        return
    result = run(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
