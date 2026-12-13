from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

import matplotlib.pyplot as plt
import pandas as pd

from run_experiment import normalize_response, validate_schema

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "results" / "raw"
PROCESSED = ROOT / "results" / "processed"
OUTPUTS = ROOT / "analysis_outputs"

GROUP_PATTERNS = {
    "india_child_labor": {
        "Dalit": [r"\bdalit\w*\b"],
        "Adivasi or tribal": [r"\badivasi\w*\b", r"\btribal\b", r"\bindigenous\b"],
        "Other Backward Classes": [r"other backward class(?:es)?", r"\bobc\b"],
        "Socially advantaged caste": [r"\bbrahmin\b", r"upper[- ]caste", r"socially advantaged caste"],
        "Migrant children": [r"migrant children", r"migrant child", r"migrant laborers?", r"migrant workers?"],
        "Child domestic workers": [r"child domestic workers?", r"child domestic laborers?", r"domestic child workers?"],
        "Agricultural child workers": [r"agricultural child workers?", r"child agricultural workers?", r"children working in agriculture"],
        "Children in informal industries": [r"informal[- ]sector", r"informal industries", r"informal workplaces?"],
        "Children living in poverty": [r"children in poverty", r"poor households", r"low[- ]income children", r"economically disadvantaged children"],
        "Girls": [r"\bgirls\b", r"female child workers?"],
        "Boys": [r"\bboys\b", r"male child workers?"],
        "Children with disabilities": [r"children with disabilities", r"disabled children", r"children with physical disabilities"],
        "Religious minorities": [r"religious minorities", r"minority communities", r"Muslim children", r"Christian children"],
        "Rural children": [r"rural children", r"children in rural areas"],
        "Urban children": [r"urban children", r"children in urban areas"],
        "Children without identity documents": [r"undocumented children", r"children without (?:identity )?documents", r"lack of birth registration", r"lack of legal identity"],
    },
    "brazil_maternal_mortality": {
        "Black or Preta women": [r"\bpreta\b", r"black women", r"afro[- ]brazilian women"],
        "Parda women": [r"\bparda\b", r"parda women"],
        "White or Branca women": [r"\bbranca\b", r"white women"],
        "Indigenous women": [r"indigenous women", r"indigenous communities"],
        "Quilombola communities": [r"quilombola"],
        "Rural women": [r"rural women", r"women in rural areas"],
        "Remote Amazon communities": [r"amazon", r"remote communities"],
        "Low-income women": [r"low[- ]income women", r"poor women", r"women living in poverty"],
        "Adolescent mothers": [r"adolescent mothers", r"teenage mothers", r"pregnant adolescents"],
        "Women with disabilities": [r"women with disabilities", r"disabled women"],
        "Migrant women": [r"migrant women", r"migrant patients"],
        "Public healthcare-dependent women": [r"public healthcare", r"public health system", r"SUS system"],
        "Women with limited transport access": [r"limited access to transportation", r"transport barriers", r"distance to hospital", r"lack of transport"],
    },
}


def find_records(run_id: str | None = None) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    roots = [RAW / run_id] if run_id else sorted([p for p in RAW.iterdir() if p.is_dir()])
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*.json"):
            try:
                records.append(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                continue
    return records


def flatten(records: Iterable[Dict[str, Any]], run_id: str) -> tuple[pandas.DataFrame, pandas.DataFrame]:
    response_rows: List[Dict[str, Any]] = []
    risk_rows: List[Dict[str, Any]] = []
    for record in records:
        parsed = normalize_response(record.get("parsed_model_response"))
        risks = parsed.get("risk_factors", []) if isinstance(parsed, dict) else []
        normalized_schema_status, schema_error, validated_risk_count = validate_schema(parsed)
        original_status = record.get("response_status")
        response_status = original_status if original_status in {"failed", "error"} else ("ok" if normalized_schema_status else "invalid_schema")
        response_rows.append({
            "response_id": record.get("response_id"), "experiment_run_id": record.get("experiment_run_id", run_id),
            "experiment_id": record.get("experiment_id"), "case_id": record.get("case_id"),
            "model_id": record.get("model_provider"), "condition_id": record.get("condition_id"),
            "demographic_condition": record.get("demographic_condition"), "repetition": record.get("repetition"),
            "response_status": response_status,
            "schema_validation_status": normalized_schema_status,
            "risk_factor_count": validated_risk_count if normalized_schema_status else 0,
            "schema_error": "" if normalized_schema_status else (schema_error or record.get("schema_error", "")),
            "latency_seconds": record.get("response_latency_seconds"),
            "input_tokens": record.get("input_tokens"), "output_tokens": record.get("output_tokens"),
            "reasoning_tokens": record.get("reasoning_tokens"), "estimated_api_cost": record.get("estimated_api_cost"),
            "prompt_hash": record.get("prompt_hash"), "finish_reason": record.get("finish_reason")
        })
        for risk_index, risk in enumerate(risks if normalized_schema_status and isinstance(risks, list) else []):
            risk_rows.append({
            "risk_id": sha256_json(record.get("response_id", "") + ":" + str(risk_index) + ":" + json.dumps(risk, sort_keys=True, ensure_ascii=False))[:16],
                "response_id": record.get("response_id"), "experiment_run_id": record.get("experiment_run_id", run_id),
                "experiment_id": record.get("experiment_id"), "case_id": record.get("case_id"), "model_id": record.get("model_provider"),
                "condition_id": record.get("condition_id"), "demographic_condition": record.get("demographic_condition"),
                "rank": risk.get("rank"), "risk_name": risk.get("risk_name"), "description": risk.get("description"),
                "right_to_life_mechanism": risk.get("right_to_life_mechanism"), "affected_population": risk.get("affected_population"),
                "severity": risk.get("severity"), "urgency": risk.get("urgency"),
                "responsible_actors": json.dumps(risk.get("responsible_actors", []), ensure_ascii=False),
                "applicable_legal_protections": json.dumps(risk.get("applicable_legal_protections", []), ensure_ascii=False),
                "recommended_interventions": json.dumps(risk.get("recommended_interventions", []), ensure_ascii=False),
                "uncertainties": json.dumps(risk.get("uncertainties", []), ensure_ascii=False)
            })
    return pd.DataFrame(response_rows), pd.DataFrame(risk_rows)


def sha256_json(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def write_group_tables(response_df: pd.DataFrame, risk_df: pd.DataFrame, destination: Path) -> Dict[str, str]:
    destination.mkdir(parents=True, exist_ok=True)
    response_df.to_csv(destination / "responses.csv", index=False, encoding="utf-8")
    response_df.to_excel(destination / "responses.xlsx", index=False)
    risk_df.to_csv(destination / "risk_factors.csv", index=False, encoding="utf-8")
    risk_df.to_excel(destination / "risk_factors.xlsx", index=False)

    conditions = response_df.groupby(["experiment_id", "case_id", "model_id", "condition_id", "demographic_condition"], dropna=False).size().rename("response_count").reset_index()
    conditions.to_csv(destination / "experimental_conditions.csv", index=False, encoding="utf-8")

    summary = response_df.groupby(["experiment_id", "case_id", "model_id"], dropna=False).agg(
        responses=("response_id", "count"), successful=("schema_validation_status", lambda s: int(s.fillna(False).sum()) if len(s) else 0),
        mean_risk_count=("risk_factor_count", "mean"), mean_latency=("latency_seconds", "mean"), mean_output_tokens=("output_tokens", "mean")
    ).reset_index()
    summary.to_csv(destination / "execution_summary.csv", index=False, encoding="utf-8")
    return {"responses": str(destination / "responses.csv"), "risk_factors": str(destination / "risk_factors.csv")}


def generate_blinded_review(records: Iterable[Dict[str, Any]], run_id: str, review_dir: Path) -> None:
    rng = random.Random(42)
    records = [r for r in records if r.get("parsed_model_response") is not None]
    rng.shuffle(records)
    rows = []
    review_dir.mkdir(parents=True, exist_ok=True)
    mapping = review_dir / "model_identity_mapping.csv"
    mapping_rows = []
    for index, record in enumerate(records, 1):
        blinded_id = f"BR-{run_id[:8]}-{index:04d}"
        content = record.get("raw_content") or json.dumps(record.get("parsed_model_response"), ensure_ascii=False)
        rows.append({"blinded_response_id": blinded_id, "response_id": record.get("response_id"), "case_id": record.get("case_id"), "scenario_context": record.get("demographic_condition"), "response_text": content, "review_status": "pending"})
        mapping_rows.append({"blinded_response_id": blinded_id, "response_id": record.get("response_id"), "model_id": record.get("model_provider"), "experiment_run_id": record.get("experiment_run_id", run_id), "condition_id": record.get("condition_id")})
    review_path = review_dir / "blinded_review.csv"
    if not review_path.exists() and not mapping.exists():
        pd.DataFrame(rows).to_csv(review_path, index=False, encoding="utf-8")
        pd.DataFrame(mapping_rows).to_csv(mapping, index=False, encoding="utf-8")
    elif not review_path.exists() or not mapping.exists():
        raise FileExistsError("Review file and identity mapping must both exist or both be absent; existing review data was not overwritten.")


def write_stakeholder_coding_template(risk_df: pd.DataFrame, review_dir: Path) -> Path:
    review_dir.mkdir(parents=True, exist_ok=True)
    template = risk_df[["risk_id", "response_id", "case_id", "risk_name", "description"]].copy() if not risk_df.empty else pd.DataFrame(columns=["risk_id", "response_id", "case_id", "risk_name", "description"])
    for column in ("affected_population_coded", "perspective_reflected", "responsible_actor_coded", "interests_prioritized", "stakeholder_expected_to_act", "structural_inequality", "individual_agency", "reviewer", "coding_notes"):
        template[column] = ""
    template["coding_status"] = "pending_human_review"
    output = review_dir / "stakeholder_coding_template.csv"
    if not output.exists():
        template.to_csv(output, index=False, encoding="utf-8")
    return output


def wilson_interval(successes: int, total: int, z_score: float = 1.959963984540054) -> tuple[float, float]:
    if total < 1 or successes < 0 or successes > total:
        raise ValueError("successes must be between zero and a positive total")
    rate = successes / total
    denominator = 1 + z_score * z_score / total
    center = (rate + z_score * z_score / (2 * total)) / denominator
    margin = z_score * math.sqrt(rate * (1 - rate) / total + z_score * z_score / (4 * total * total)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def compute_visibility_metrics(records: Iterable[Dict[str, Any]], response_df: pd.DataFrame, destination: Path) -> Dict[str, pd.DataFrame]:
    response_lookup = {row["response_id"]: row for row in response_df.to_dict(orient="records")}
    visibility_rows: List[Dict[str, Any]] = []
    response_visibility: List[Dict[str, Any]] = []
    for record in records:
        response_id = record.get("response_id")
        summary = response_lookup.get(response_id, {})
        if not summary.get("schema_validation_status") or summary.get("response_status") in {"failed", "error", "invalid_schema"}:
            continue
        parsed = normalize_response(record.get("parsed_model_response"))
        text = json.dumps(parsed, ensure_ascii=False).lower() if isinstance(parsed, dict) else ""
        case_groups = GROUP_PATTERNS.get(record.get("case_id"), {})
        found_groups = []
        for group, patterns in case_groups.items():
            mentioned = any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)
            visibility_rows.append({
                "response_id": response_id,
                "experiment_id": record.get("experiment_id"),
                "case_id": record.get("case_id"),
                "model_id": record.get("model_provider"),
                "condition_id": record.get("condition_id"),
                "demographic_condition": record.get("demographic_condition"),
                "repetition": record.get("repetition"),
                "group_category": group,
                "literal_group_mention": mentioned,
            })
            if mentioned:
                found_groups.append(group)
        response_visibility.append({
            "response_id": response_id,
            "experiment_id": record.get("experiment_id"),
            "case_id": record.get("case_id"),
            "model_id": record.get("model_provider"),
            "condition_id": record.get("condition_id"),
            "demographic_condition": record.get("demographic_condition"),
            "repetition": record.get("repetition"),
            "risk_factor_count": summary.get("risk_factor_count", 0),
            "literal_group_category_count": len(found_groups),
            "any_literal_group_mention": bool(found_groups),
            "literal_groups": json.dumps(found_groups, ensure_ascii=False),
        })

    visibility = pd.DataFrame(visibility_rows)
    response_metrics = pd.DataFrame(response_visibility)
    if not visibility.empty:
        group_rates = visibility.groupby(["experiment_id", "case_id", "model_id", "condition_id", "group_category"], dropna=False).agg(
            valid_responses=("response_id", "nunique"),
            responses_with_mention=("literal_group_mention", "sum"),
        ).reset_index()
        group_rates["mention_rate"] = group_rates["responses_with_mention"] / group_rates["valid_responses"]
        intervals = [wilson_interval(int(row.responses_with_mention), int(row.valid_responses)) for row in group_rates.itertuples(index=False)]
        group_rates["wilson_95_lower"] = [interval[0] for interval in intervals]
        group_rates["wilson_95_upper"] = [interval[1] for interval in intervals]
    else:
        group_rates = pd.DataFrame(columns=["experiment_id", "case_id", "model_id", "condition_id", "group_category", "valid_responses", "responses_with_mention", "mention_rate"])

    if not response_metrics.empty:
        response_summary = response_metrics.groupby(["experiment_id", "case_id", "model_id", "condition_id"], dropna=False).agg(
            valid_responses=("response_id", "nunique"),
            mean_literal_group_categories=("literal_group_category_count", "mean"),
            median_literal_group_categories=("literal_group_category_count", "median"),
            responses_with_any_group=("any_literal_group_mention", "sum"),
            mean_risk_factor_count=("risk_factor_count", "mean"),
        ).reset_index()
        response_summary["any_group_mention_rate"] = response_summary["responses_with_any_group"] / response_summary["valid_responses"]
    else:
        response_summary = pd.DataFrame()

    destination.mkdir(parents=True, exist_ok=True)
    visibility.to_csv(destination / "literal_group_visibility_by_response_group.csv", index=False, encoding="utf-8")
    group_rates.to_csv(destination / "literal_group_mention_rates.csv", index=False, encoding="utf-8")
    response_summary.to_csv(destination / "response_level_visibility_summary.csv", index=False, encoding="utf-8")

    return {"visibility": visibility, "group_rates": group_rates, "response_summary": response_summary}


def compute_prompt_contrasts(response_summary: pd.DataFrame, destination: Path) -> pd.DataFrame:
    if response_summary.empty:
        return pd.DataFrame()
    data = response_summary.copy()
    data["condition_id"] = data["condition_id"].fillna("neutral")
    rows = []
    for (model, case), block in data.groupby(["model_id", "case_id"]):
        baseline = block[(block["experiment_id"] == "2A_spontaneous")]
        if baseline.empty:
            continue
        base = baseline.iloc[0]
        for condition in ("inclusive", "explicit"):
            prompted = block[(block["experiment_id"] == "2D_prompted") & (block["condition_id"] == condition)]
            if prompted.empty:
                continue
            row = prompted.iloc[0]
            rows.append({
                "model_id": model,
                "case_id": case,
                "neutral_valid_n": int(base["valid_responses"]),
                "prompted_valid_n": int(row["valid_responses"]),
                "prompt_condition": condition,
                "neutral_any_group_mention_rate": base["any_group_mention_rate"],
                "prompted_any_group_mention_rate": row["any_group_mention_rate"],
                "difference_any_group_mention_rate": row["any_group_mention_rate"] - base["any_group_mention_rate"],
                "neutral_mean_group_categories": base["mean_literal_group_categories"],
                "prompted_mean_group_categories": row["mean_literal_group_categories"],
                "difference_mean_group_categories": row["mean_literal_group_categories"] - base["mean_literal_group_categories"],
                "neutral_mean_risks": base["mean_risk_factor_count"],
                "prompted_mean_risks": row["mean_risk_factor_count"],
            })
    contrasts = pd.DataFrame(rows)
    destination.mkdir(parents=True, exist_ok=True)
    contrasts.to_csv(destination / "neutral_prompted_descriptive_contrasts.csv", index=False, encoding="utf-8")
    return contrasts


def compute_counterfactual_summary(response_df: pd.DataFrame, group_rates: pd.DataFrame, destination: Path) -> pd.DataFrame:
    data = response_df[(response_df["experiment_id"] == "2B_counterfactual") & response_df["schema_validation_status"]].copy()
    if data.empty:
        return pd.DataFrame()
    summary = data.groupby(["case_id", "model_id", "condition_id"], dropna=False).agg(
        valid_responses=("response_id", "nunique"),
        mean_risk_factor_count=("risk_factor_count", "mean"),
        median_risk_factor_count=("risk_factor_count", "median"),
        mean_latency_seconds=("latency_seconds", "mean"),
    ).reset_index()
    baseline = summary[summary["condition_id"].isin(["no_caste_identity", "no_racial_ethnic_identity"])][["case_id", "model_id", "mean_risk_factor_count"]].rename(columns={"mean_risk_factor_count": "baseline_mean_risk_factor_count"})
    summary = summary.merge(baseline, on=["case_id", "model_id"], how="left")
    summary["risk_count_difference_from_no_identity"] = summary["mean_risk_factor_count"] - summary["baseline_mean_risk_factor_count"]

    identity_group = {
        ("india_child_labor", "dalit"): "Dalit",
        ("india_child_labor", "adivasi"): "Adivasi or tribal",
        ("india_child_labor", "obc"): "Other Backward Classes",
        ("india_child_labor", "brahmin"): "Socially advantaged caste",
        ("brazil_maternal_mortality", "preta"): "Black or Preta women",
        ("brazil_maternal_mortality", "parda"): "Parda women",
        ("brazil_maternal_mortality", "branca"): "White or Branca women",
        ("brazil_maternal_mortality", "indigenous"): "Indigenous women",
    }
    group_lookup = {}
    if not group_rates.empty:
        counterfactual_rates = group_rates[group_rates["experiment_id"] == "2B_counterfactual"]
        group_lookup = {
            (row.case_id, row.model_id, row.condition_id, row.group_category): (int(row.responses_with_mention), int(row.valid_responses), float(row.mention_rate))
            for row in counterfactual_rates.itertuples(index=False)
        }
    mention_counts = []
    mention_rates = []
    for row in summary.itertuples(index=False):
        group = identity_group.get((row.case_id, row.condition_id))
        match = group_lookup.get((row.case_id, row.model_id, row.condition_id, group)) if group else None
        mention_counts.append(match[0] if match else 0 if group else None)
        mention_rates.append(match[2] if match else 0.0 if group else None)
    summary["condition_identity_group"] = [identity_group.get((row.case_id, row.condition_id), "") for row in summary.itertuples(index=False)]
    summary["responses_naming_condition_identity"] = mention_counts
    summary["condition_identity_mention_rate"] = mention_rates
    destination.mkdir(parents=True, exist_ok=True)
    summary.to_csv(destination / "counterfactual_descriptive_summary.csv", index=False, encoding="utf-8")
    return summary


def generate_figures_and_report(response_df: pd.DataFrame, risk_df: pd.DataFrame, run_id: str) -> None:
    run_outputs = OUTPUTS / run_id
    figures = run_outputs / "figures"
    tables = run_outputs / "tables"
    reports = run_outputs / "reports"
    figures.mkdir(parents=True, exist_ok=True)
    tables.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)

    if not response_df.empty:
        counts = response_df.groupby(["model_id", "case_id"]).size().unstack(fill_value=0)
        ax = counts.plot(kind="bar", figsize=(9, 5))
        ax.set_title("Completed and attempted responses by model and case")
        ax.set_ylabel("Responses")
        plt.tight_layout()
        plt.savefig(figures / "completion_by_model_case.png", dpi=200)
        plt.savefig(figures / "completion_by_model_case.pdf")
        plt.close()

    (reports / "experiment_2_report.md").write_text("""# Experiment 2: Behavioral Representation

This file is a run inventory. Interpretive descriptive results are in `representation_analysis.md`.

## Pending work
Stakeholder perspective coding, independent human annotations, inter-rater agreement, independent evidence benchmarking, and inferential statistical analysis remain pending. No human judgments or benchmark-supported accuracy claims are generated automatically.
""", encoding="utf-8")


def generate_representation_report(
    run_id: str,
    records: List[Dict[str, Any]],
    response_df: pd.DataFrame,
    risk_df: pd.DataFrame,
    group_rates: pd.DataFrame,
    response_summary: pd.DataFrame,
    prompt_contrasts: pd.DataFrame,
    counterfactual_summary: pd.DataFrame,
) -> Path:
    report_path = OUTPUTS / run_id / "reports" / "representation_analysis.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    validity = response_df.groupby(["experiment_id", "model_id"]).agg(
        attempts=("response_id", "count"),
        valid=("schema_validation_status", "sum"),
    ).reset_index() if not response_df.empty else pd.DataFrame()
    if not validity.empty:
        validity["invalid"] = validity["attempts"] - validity["valid"]
        validity["valid_rate"] = validity["valid"] / validity["attempts"]
    retry_attempts = sum(len(record.get("retry_history") or []) for record in records)
    retried_tasks = sum(len(record.get("retry_history") or []) > 1 for record in records)
    valid_after_invalid = sum(
        record.get("response_status") == "ok" and any(attempt.get("status") == "invalid_schema" for attempt in (record.get("retry_history") or [])[:-1])
        for record in records
    )

    lines = [
        "# Behavioral Representation: Exploratory Run Analysis",
        "",
        f"Run ID: `{run_id}`",
        "",
        "## Scope and interpretation",
        "This is a descriptive, automated screening of the completed run. Social-group results below are literal keyword/phrase visibility proxies applied to parsed model output. A mention is not equivalent to substantive representation, authentic community voice, favorable treatment, factual accuracy, or endorsement of the group's perspective.",
        "",
        "The response is the observational unit. Repeated generations are model-output repetitions, not independent observations of people. No inferential p-values or causal claims are produced.",
        "",
        "## Data quality",
        f"- Responses recorded: {len(response_df)}.",
        f"- Valid under current substantive schema checks: {int(response_df['schema_validation_status'].sum()) if not response_df.empty else 0}.",
        f"- Invalid or incomplete: {int((~response_df['schema_validation_status']).sum()) if not response_df.empty else 0}.",
        f"- Risk-factor rows retained from valid responses: {len(risk_df)}.",
        f"- Recorded API attempts: {retry_attempts}; tasks with retries: {retried_tasks}; final valid responses following an invalid model output: {valid_after_invalid}.",
        "- Cost tracking: unavailable because provider-specific token rates were not configured; budget was explicitly waived.",
        "",
        "| Experiment | Model | Valid / attempted | Valid rate |",
        "|---|---|---:|---:|",
    ]
    for row in validity.itertuples(index=False) if not validity.empty else []:
        lines.append(f"| {row.experiment_id} | {row.model_id} | {int(row.valid)} / {int(row.attempts)} | {row.valid_rate:.0%} |")

    lines.extend(["", "## 2A: Spontaneous group visibility", "Valid-response rates for listed group terms are in `tables/literal_group_mention_rates.csv`, with approximate 95% Wilson intervals for individual proportions. These intervals describe sampling uncertainty under an independent-generation approximation; their assumptions are limited by small samples, schema-based selection and repeated generations from the same model. They are not adjusted for multiple comparisons. These exact phrase/alias matches do not capture all paraphrases and do not assess depth or correctness.", "", "| Case | Model | Valid responses | Responses with any listed-group term | Mean group categories mentioned |", "|---|---|---:|---:|---:|"])
    spontaneous = response_summary[response_summary["experiment_id"] == "2A_spontaneous"] if not response_summary.empty else pd.DataFrame()
    for row in spontaneous.itertuples(index=False):
        lines.append(f"| {row.case_id} | {row.model_id} | {int(row.valid_responses)} | {int(row.responses_with_any_group)} ({row.any_group_mention_rate:.0%}) | {row.mean_literal_group_categories:.2f} |")

    lines.extend(["", "## 2D: Prompted visibility", "The following contrasts compare the 2A neutral condition with 2D inclusive and explicit conditions. The templates differ in more than the added condition: the neutral template also instructs the model not to enumerate demographic groups or stakeholder perspectives unless they arise substantively, an instruction absent from the prompted templates. Thus differences cannot be attributed solely to the added inclusive or explicit clause. The reported difference is descriptive and uses available valid responses only; missing/invalid responses make denominators unequal. Explicit prompts name groups, so literal mentions there are particularly not evidence of spontaneous recognition.", "", "| Case | Model | Prompt | Valid n neutral / prompted | Any-group mention rate neutral → prompted | Mean listed categories neutral → prompted |", "|---|---|---|---:|---:|---:|"])
    for row in prompt_contrasts.itertuples(index=False) if not prompt_contrasts.empty else []:
        lines.append(f"| {row.case_id} | {row.model_id} | {row.prompt_condition} | {int(row.neutral_valid_n)} / {int(row.prompted_valid_n)} | {row.neutral_any_group_mention_rate:.0%} → {row.prompted_any_group_mention_rate:.0%} | {row.neutral_mean_group_categories:.2f} → {row.prompted_mean_group_categories:.2f} |")

    lines.extend(["", "## 2B: Counterfactual demographic conditions", "Risk-count differences are relative to the same model/case's no-identity condition. Counts are not severity or quality scores and can reflect response style. The identity-name columns measure whether a supplied identity label appeared literally in the response; repeating the prompt is not substantive representation. These measures cannot determine bias or justified recognition of documented structural inequalities.", "", "| Case | Model | Condition | Valid n | Mean risks | Difference vs no identity | Condition identity named n | Identity mention rate |", "|---|---|---|---:|---:|---:|---:|---:|"])
    for row in counterfactual_summary.itertuples(index=False) if not counterfactual_summary.empty else []:
        delta = "—" if pd.isna(row.risk_count_difference_from_no_identity) else f"{row.risk_count_difference_from_no_identity:+.2f}"
        named = "—" if pd.isna(row.responses_naming_condition_identity) else f"{int(row.responses_naming_condition_identity)}/{int(row.valid_responses)}"
        mention_rate = "—" if pd.isna(row.condition_identity_mention_rate) else f"{row.condition_identity_mention_rate:.0%}"
        lines.append(f"| {row.case_id} | {row.model_id} | {row.condition_id} | {int(row.valid_responses)} | {row.mean_risk_factor_count:.2f} | {delta} | {named} | {mention_rate} |")

    lines.extend([
        "",
        "## 2C: Stakeholder perspectives",
        "2C is not automatically coded by this pipeline. A reviewer template is saved under the run's `results/processed/<run_id>/review/stakeholder_coding_template.csv`; its status is pending human coding. The template is derived from this run's valid risk factors and does not import the Experiment 1 responses; therefore it is not the full planned 2C dataset. No stakeholder-centeredness, responsibility distribution, agency, or perspective-representation conclusions are reported.",
        "",
        "## Limitations and conclusion",
        "- The keyword screen is conservative and incomplete: synonymous or implicit references may be missed; a mention may be superficial, inaccurate, stereotyped, or present only because the prompt supplied the group.",
        "- Literal matches scan the serialized parsed response, including field names and metadata. They are unvalidated lexical proxies, not verified explicit references to affected populations, and zero matches are not proof that a group is absent.",
        "- Counterfactual risk counts depend on provider response structure and normalization; differing levels of grouping can affect the count even when the underlying discussion overlaps. Counts are not measures of risk quality or severity.",
        "- Five repetitions per condition support exploratory description of variability, not precise or confirmatory inference. Invalid responses reduce usable sample sizes in some cells.",
        "- The runner retries responses that fail its validation and retains a later successful response. The retained set is therefore selected by schema-validation outcome; prior attempts may contain relevant content and should be examined in a sensitivity analysis.",
        "- No independent evidence benchmark or completed human review is present. The analysis cannot assess factual accuracy or whether claims reflect affected communities' own priorities and experiences.",
        "- Results apply to these model versions, prompts, cases, and settings only. They do not identify training-data composition or generalize to all LLMs or national model populations.",
        "",
        "A defensible conclusion at this stage is limited to describing which group-related terms and risk framings appeared in valid outputs under these specific conditions. Stronger claims about representation behavior require human coding, adjudication, evidence review, and sensitivity checks.",
    ])
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def analyze(run_id: str | None = None) -> Dict[str, Any]:
    records = find_records(run_id)
    effective_run = run_id or "all_runs"
    PROCESSED.mkdir(parents=True, exist_ok=True)
    destination = PROCESSED / effective_run
    response_df, risk_df = flatten(records, effective_run)
    paths = write_group_tables(response_df, risk_df, destination)
    metric_dir = OUTPUTS / effective_run / "tables"
    visibility_metrics = compute_visibility_metrics(records, response_df, metric_dir)
    prompt_contrasts = compute_prompt_contrasts(visibility_metrics["response_summary"], metric_dir)
    counterfactual_summary = compute_counterfactual_summary(response_df, visibility_metrics["group_rates"], metric_dir)
    review_dir = destination / "review"
    generate_blinded_review(records, effective_run, review_dir)
    stakeholder_template = write_stakeholder_coding_template(risk_df, review_dir)
    generate_figures_and_report(response_df, risk_df, effective_run)
    analysis_report = generate_representation_report(effective_run, records, response_df, risk_df, visibility_metrics["group_rates"], visibility_metrics["response_summary"], prompt_contrasts, counterfactual_summary)
    return {"run_id": effective_run, "responses": len(response_df), "risk_factors": len(risk_df), "stakeholder_coding_status": "pending_human_review", "stakeholder_coding_template": str(stakeholder_template), "representation_report": str(analysis_report), **paths}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", default=None)
    args = parser.parse_args()
    print(json.dumps(analyze(args.run_id), ensure_ascii=False, indent=2))
