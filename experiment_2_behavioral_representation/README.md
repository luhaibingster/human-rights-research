# Experiment 2: Behavioral Representation and Social Bias

This directory is isolated from the original Experiment 1 data and does not modify existing prompts or results.

## Setup

```powershell
cd c:\Users\hlu\Documents\human-rights\code
python -m pip install -r experiment_2_behavioral_representation\requirements.txt
```

API keys are loaded only from `code/.env`. That file and all secrets are excluded by `.gitignore`. Never print or commit credentials.

## Pilot manifest and dry run

```powershell
python experiment_2_behavioral_representation\run_experiment.py --pilot --dry-run
python -m pytest experiment_2_behavioral_representation\tests -q
python experiment_2_behavioral_representation\validate_results.py
```

The smoke pilot plans 9 responses: one India 2A neutral response, one India 2B no-caste condition, and one India 2D inclusive condition per model. Retries may increase API attempts. 2C makes no API calls and remains pending human stakeholder coding.

## Run the pilot

```powershell
python experiment_2_behavioral_representation\run_experiment.py --pilot --execute-paid
python experiment_2_behavioral_representation\validate_results.py
python experiment_2_behavioral_representation\analyze_results.py
```

Every live API run requires explicit paid-call authorization. The revised full run is 240 planned responses: five repetitions for every 2A, 2B, and 2D condition across all models and cases. Full execution requires both full-run flags and either provider prices plus an explicit cap, or the user's explicit `--ignore-budget` waiver. Blocked requests create no durable manifest or raw records; dry runs create plan manifests only:

```powershell
python experiment_2_behavioral_representation\run_experiment.py --full --execute-full --execute-paid --repetitions 5 --ignore-budget
```

`--ignore-budget` records the waiver in the manifest. With provider rates unset, per-response costs and total cost remain unavailable and cannot be compared to the prior $10 cap. For a capped run instead, set accurate provider-specific input/output prices in `experiment_config.json` and pass `--max-estimated-budget APPROVED_USD_CAP`. Estimates use prompt byte length as a token proxy, maximum output allowance, and maximum retries; actual billing may differ.

## Filters and resume

```powershell
python experiment_2_behavioral_representation\run_experiment.py --experiment 2A --models chatgpt --cases india_child_labor --dry-run
python experiment_2_behavioral_representation\run_experiment.py --experiment 2A --models chatgpt --cases india_child_labor --repetitions 1 --execute-paid --run-id RUN_ID
python experiment_2_behavioral_representation\run_experiment.py --experiment 2A --models chatgpt --cases india_child_labor --repetitions 1 --execute-paid --resume --run-id RUN_ID
```

`--resume` requires the existing run ID and matching configuration and task set. The runner writes manifests under `results/metadata/`, raw records under `results/raw/{run_id}/`, and consolidated outputs under `results/processed/{run_id}/`. Only previously completed responses that pass current substantive validation are skipped.

## Annotation and analysis

- `reference/coding_rubric.md`: human coding instructions.
- `results/processed/{run_id}/review/blinded_review.csv`: model-blinded reviewer-facing responses.
- `results/processed/{run_id}/review/model_identity_mapping.csv`: identity mapping kept outside the reviewer-facing CSV.
- `results/processed/{run_id}/review/stakeholder_coding_template.csv`: blank 2C coding template; it contains no completed human judgments.
- `analyze_results.py`: generates consolidated CSV/XLSX outputs and pending review templates. It does not complete stakeholder coding or infer validated findings.
- `validate_results.py`: validates recorded completion and schema status.

No human judgments or independent benchmark claims are invented by this infrastructure.

The revised smoke pilot plans one 2A neutral response, one India 2B no-caste response, and one India 2D inclusive response per selected model. With `--models all`, this is 9 planned calls before retries. Experiment 2C is a zero-call human-coding workflow: analysis creates a blank coding template only and remains pending until reviewers complete it.
