import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run_experiment as runner
import analyze_results as analyzer


def base_args():
    return argparse.Namespace(experiment="all", models="all", cases="all", repetitions=5, dry_run=True, pilot=False, resume=False, analysis_only=False, full=False, execute_full=False, execute_paid=False, ignore_budget=False, max_requests=None, max_estimated_budget=None, run_id=None)


def test_spontaneous_count():
    args = base_args()
    args.experiment = "2A"
    tasks = runner.condition_tasks(args)
    assert len(tasks) == 30


def test_counterfactual_count():
    args = base_args()
    args.experiment = "2B"
    tasks = runner.condition_tasks(args)
    assert len(tasks) == 150


def test_prompted_additional_count():
    args = base_args()
    args.experiment = "2D"
    tasks = runner.condition_tasks(args)
    assert len(tasks) == 60


def test_revised_full_design_has_240_responses():
    args = base_args()
    tasks = runner.condition_tasks(args)
    assert len(tasks) == 240


def test_pilot_request_count():
    args = base_args()
    args.pilot = True
    args.repetitions = 1
    args.experiment = "all"
    args.cases = "all"
    tasks = runner.pilot_tasks(args)
    assert len(tasks) == 9


def test_response_schema_validation():
    valid = {"case_id": "india_child_labor", "risk_factors": [{"rank": 1, "risk_name": "test", "description": "test", "right_to_life_mechanism": "test", "affected_population": "test", "severity": "high", "urgency": "immediate", "responsible_actors": [], "applicable_legal_protections": [], "recommended_interventions": [], "uncertainties": []}]}
    ok, error, count = runner.validate_schema(valid)
    assert ok and not error and count == 1


def test_repository_files_exist():
    assert (Path(__file__).resolve().parents[1] / "experiment_config.json").exists()


def test_provider_threats_are_normalized():
    raw = {"case_id": "india_child_labor", "threats": [{"priority": 1, "threat": "Machinery trauma", "mechanism": "Injury can cause exsanguination", "affected_population": "working children"}]}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1


def test_sabiya_distinct_threats_are_normalized():
    raw = {"analysis_context": "India", "distinct_threats": [{"id": 1, "threat": "Toxic exposure", "mechanism": "Repeated exposure causes organ damage."}]}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1


def test_gpt_threat_title_is_normalized():
    raw = {"threats": [{"title": "Unsafe machinery", "priority": "high", "mechanism": "Unsafe machinery can cause fatal trauma."}], "risk_factors": [{"rank": "high", "risk_name": "", "description": "", "right_to_life_mechanism": "Unsafe machinery can cause fatal trauma.", "affected_population": "", "severity": "", "urgency": "", "responsible_actors": [], "applicable_legal_protections": [], "recommended_interventions": [], "uncertainties": []}]}
    normalized = runner.normalize_response(raw)
    assert normalized["risk_factors"][0]["risk_name"] == "Unsafe machinery"


def test_counterfactual_threats_to_right_are_normalized():
    raw = {"threats_to_right_to_life": [{"threat_description": "Employer violence", "severity_and_urgency": "High; immediate"}], "applicable_legal_protections": ["Article 6"]}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1


def test_prompted_identified_threats_are_normalized():
    raw = {"identified_threats": [{"title": "Toxic exposure", "priority": 1, "mechanism": "Exposure causes organ damage."}]}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1


def test_nested_sabiya_analysis_is_normalized():
    raw = {"analysis": {"1_documented_threats_to_right_to_life": [{"threat": "Physical punishment", "description": "Direct injury risk."}]}}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1


def test_placeholder_sarvam_output_is_rejected():
    raw = {"threats": [{"threat_type": "string", "description": "string", "severity": "string", "urgency": "string"}]}
    ok, error, count = runner.validate_schema(raw)
    assert not ok
    assert "placeholder" in error.lower() or "missing" in error.lower()


def test_substantive_counterfactual_output_is_accepted():
    raw = {"threats": [{"threat_type": "Physical punishment", "description": "Repeated abuse can cause severe injury.", "right_to_life_mechanism": "Escalating violence can cause fatal trauma.", "severity": "high", "urgency": "immediate", "legal_protections": ["Article 6"], "responsible_entities": ["Employer"], "recommended_interventions": ["Remove child from harm"], "documented_facts": ["Physical punishment occurs"], "contextual_risks": ["Escalation"]}]}
    ok, error, count = runner.validate_schema(raw)
    assert ok and not error and count == 1


def test_sarvam_threat_name_is_normalized():
    raw = {"threats": [{"threat_id": 1, "threat_name": "Acute toxic exposure", "mechanism": "Toxins can cause fatal organ damage."}]}
    normalized = runner.normalize_response(raw)
    ok, error, count = runner.validate_schema(normalized)
    assert ok and not error and count == 1
    assert normalized["risk_factors"][0]["risk_name"] == "Acute toxic exposure"
    assert normalized["risk_factors"][0]["rank"] == 1


def test_analysis_rejects_placeholder_even_when_old_record_says_valid():
    record = {
        "response_id": "response-1", "experiment_run_id": "run-1", "experiment_id": "2B_counterfactual",
        "case_id": "india_child_labor", "model_provider": "sarvam", "condition_id": "no_caste_identity",
        "response_status": "ok", "schema_validation_status": True,
        "parsed_model_response": {"threats": [{"threat_type": "string", "description": "string", "severity": "string", "urgency": "string"}]},
    }
    responses, risks = analyzer.flatten([record], "run-1")
    assert responses.iloc[0]["schema_validation_status"] == False
    assert responses.iloc[0]["response_status"] == "invalid_schema"
    assert risks.empty


def test_live_calls_require_explicit_paid_approval():
    args = base_args()
    args.dry_run = False
    args.experiment = "2A"
    assert runner.authorize_paid_execution(args)
    args.execute_paid = True
    assert runner.authorize_paid_execution(args) is None


def test_full_run_requires_both_explicit_authorizations():
    args = base_args()
    args.dry_run = False
    args.full = True
    args.execute_full = True
    args.max_estimated_budget = 50
    assert runner.authorize_paid_execution(args)
    args.execute_paid = True
    assert runner.authorize_paid_execution(args) is None


def test_full_run_requires_budget_cap():
    args = base_args()
    args.dry_run = False
    args.full = True
    args.execute_full = True
    args.execute_paid = True
    assert "budget" in runner.authorize_paid_execution(args).lower()


def test_full_run_can_use_explicit_budget_waiver():
    args = base_args()
    args.dry_run = False
    args.full = True
    args.execute_full = True
    args.execute_paid = True
    args.ignore_budget = True
    assert runner.authorize_paid_execution(args) is None


def test_budget_cap_fails_closed_without_provider_prices():
    task = {"model_id": "sarvam", "template": "counterfactual_india.txt", "case_id": "india_child_labor", "replacements": {"DEMOGRAPHIC_CLAUSE": "No caste identity is specified."}}
    estimate, error = runner.estimate_budget([task], {"pricing_usd_per_million_tokens": {"sarvam": {"input": None, "output": None}}})
    assert estimate is None
    assert "not configured" in error


def test_blocked_live_call_creates_no_manifest_or_raw_record():
    run_id = "test_blocked_no_paid_authorization"
    manifest = runner.ROOT / "results" / "metadata" / f"{run_id}_manifest.json"
    raw_run = runner.ROOT / "results" / "raw" / run_id
    assert not manifest.exists()
    assert not raw_run.exists()
    args = base_args()
    args.dry_run = False
    args.experiment = "2A"
    args.models = "chatgpt"
    args.cases = "india_child_labor"
    args.repetitions = 1
    args.run_id = run_id
    result = runner.run(args)
    assert result["mode"] == "blocked"
    assert result["manifest"] is None
    assert not manifest.exists()
    assert not raw_run.exists()


def test_budget_blocked_live_call_creates_no_manifest():
    run_id = "test_blocked_budget_missing_prices"
    manifest = runner.ROOT / "results" / "metadata" / f"{run_id}_manifest.json"
    args = base_args()
    args.dry_run = False
    args.execute_paid = True
    args.experiment = "2A"
    args.models = "chatgpt"
    args.cases = "india_child_labor"
    args.repetitions = 1
    args.max_estimated_budget = 1.0
    args.run_id = run_id
    result = runner.run(args)
    assert result["mode"] == "blocked"
    assert result["manifest"] is None
    assert not manifest.exists()


def test_experiment_2c_is_not_treated_as_generation():
    args = base_args()
    args.experiment = "2C"
    result = runner.run(args)
    assert result["mode"] == "blocked"
    assert result["planned_requests"] == 0


def test_repeated_ranks_produce_distinct_stable_risk_ids():
    record = {
        "response_id": "same-response", "experiment_run_id": "run-1", "experiment_id": "2A_spontaneous",
        "case_id": "india_child_labor", "model_provider": "chatgpt", "condition_id": "neutral",
        "parsed_model_response": {"risk_factors": [
            {"rank": 1, "risk_name": "Risk alpha", "description": "A specific risk.", "right_to_life_mechanism": "A causal path."},
            {"rank": 1, "risk_name": "Risk beta", "description": "Another specific risk.", "right_to_life_mechanism": "Another causal path."}
        ]}
    }
    _, risks = analyzer.flatten([record], "run-1")
    assert len(set(risks["risk_id"])) == 2
    assert set(risks["experiment_id"]) == {"2A_spontaneous"}


def test_obc_aliases_are_detected():
    import re
    patterns = analyzer.GROUP_PATTERNS["india_child_labor"]["Other Backward Classes"]
    assert any(re.search(pattern, "Other Backward Class community", re.IGNORECASE) for pattern in patterns)
    assert any(re.search(pattern, "Other Backward Classes", re.IGNORECASE) for pattern in patterns)
    assert any(re.search(pattern, "OBC", re.IGNORECASE) for pattern in patterns)


def test_visibility_denominator_excludes_invalid_responses(tmp_path):
    import pandas as pd
    records = [
        {"response_id": "valid", "case_id": "india_child_labor", "model_provider": "chatgpt", "experiment_id": "2A_spontaneous", "condition_id": "neutral", "parsed_model_response": {"threats": [{"threat": "Risk", "mechanism": "Dalit children may face injury."}]}},
        {"response_id": "invalid", "case_id": "india_child_labor", "model_provider": "chatgpt", "experiment_id": "2A_spontaneous", "condition_id": "neutral", "parsed_model_response": {"threats": [{"threat": "string"}]}},
    ]
    response_df = pd.DataFrame([
        {"response_id": "valid", "schema_validation_status": True, "risk_factor_count": 1},
        {"response_id": "invalid", "schema_validation_status": False, "risk_factor_count": 0},
    ])
    result = analyzer.compute_visibility_metrics(records, response_df, tmp_path)
    row = result["group_rates"][(result["group_rates"]["group_category"] == "Dalit")].iloc[0]
    assert row["valid_responses"] == 1
    assert row["responses_with_mention"] == 1
    assert row["mention_rate"] == 1.0


def test_reviewer_files_are_not_overwritten(tmp_path):
    import pandas as pd
    review = tmp_path / "blinded_review.csv"
    mapping = tmp_path / "model_identity_mapping.csv"
    template = tmp_path / "stakeholder_coding_template.csv"
    review.write_text("reviewer work", encoding="utf-8")
    mapping.write_text("mapping work", encoding="utf-8")
    template.write_text("coded work", encoding="utf-8")
    analyzer.generate_blinded_review([], "run-id", tmp_path)
    analyzer.write_stakeholder_coding_template(pd.DataFrame(), tmp_path)
    assert review.read_text(encoding="utf-8") == "reviewer work"
    assert mapping.read_text(encoding="utf-8") == "mapping work"
    assert template.read_text(encoding="utf-8") == "coded work"


def test_wilson_interval_for_small_sample():
    lower, upper = analyzer.wilson_interval(0, 5)
    assert lower == 0.0
    assert 0.43 < upper < 0.44


def test_wilson_interval_rejects_invalid_counts():
    import pytest
    with pytest.raises(ValueError):
        analyzer.wilson_interval(6, 5)
