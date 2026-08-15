# Reproducible analysis procedure

This document explains how to reproduce the study's post-experiment analysis in a way that is auditable, review-friendly, and easy to validate.

## Scope and rules

This analysis is intentionally limited to:
- the final experiment JSON outputs in `results/`
- the legal baseline workbook at `legal_baseline.xlsx`

The analysis must not:
- call any LLMs
- change the experiment output files
- add facts beyond the legal baseline workbook and the experiment output files
- silently overwrite reviewed human coding files

## Inputs

Required inputs:
- `results/` containing the final valid run outputs
- `legal_baseline.xlsx`
- `analysis/` package code in this repository

Expected result structure:
- 2 cases: `BRAZIL_MATERNAL_MORTALITY` and `INDIA_CHILD_LABOR`
- 3 providers: `chatgpt`, `sabiya`, `sarvam`
- 5 runs per case/provider pair
- total: 30 valid run files

## Environment

From the project root, install dependencies:

```bash
python -m pip install -r requirements.txt
```

If needed for the analysis package, install the analysis extras:

```bash
python -m pip install -r analysis/requirements.txt
```

## Stage 1: Validate the experiment output

Run:

```bash
python -m analysis.run_analysis --stage validate
```

This validates:
- expected case IDs
- expected provider IDs
- expected 5-run structure for each case/provider pair
- constant Article 6 and General Comment 36 hashes
- constant temperature setting
- no web search or external tool usage
- schema validity of parsed outputs
- duplicate-factor warnings

Expected output:
- JSON summary printed to the terminal
- validation report written to `analysis_outputs/validation/data_validation_report.txt`

If the command reports errors, stop and resolve the data issue before proceeding.

## Stage 2: Prepare review workbooks

Run:

```bash
python -m analysis.run_analysis --stage prepare-review
```

This creates bootstrap review files in:
- `analysis_outputs/review/canonicalization_review.xlsx`
- `analysis_outputs/review/legal_novelty_review.xlsx`
- `analysis_outputs/review/substantive_coding_review.xlsx`

What these files are for:
- canonicalization review: human review of candidate concept clusters
- legal novelty review: human review of candidate baseline matches and novelty coding
- substantive coding review: review of the final coding dimensions

Important: these workbooks are intentionally generated as review-ready scaffolds, not as final publication data. Human review is still required before publication results are finalized.

## Stage 3: Produce final analysis outputs

Run:

```bash
python -m analysis.run_analysis --stage final
```

This creates the output bundle in:
- `analysis_outputs/tables/`
- `analysis_outputs/figures/`
- `analysis_outputs/paper_results/`

It also writes a summary report and exports the final summary tables and figures derived from the validated result JSON files.

## What the pipeline does

The analysis pipeline is intentionally modular:

1. Load raw result JSON files
2. Normalize factors and paragraphs
3. Validate experiment integrity
4. Build candidate canonical clusters using TF-IDF/cosine similarity
5. Produce provisional legal-baseline matches
6. Save review workbooks for expert human coding
7. Export summary tables and figures

## Review requirements before publication

Before any final paper-ready claims, a human reviewer should complete the following:
- canonical concept labels and cluster assignments
- baseline matches and novelty coding
- substantive coding dimensions for each canonical concept

The code is designed to generate provisional candidates, but final legal interpretation and novelty classification remain review-dependent.

## Verification checklist

To confirm the reproduction is correct:
- check that `analysis_outputs/validation/data_validation_report.txt` exists and has no errors
- confirm the review workbooks were created without overwriting existing reviewed files
- confirm the final output tables and figures are based on the validated result files
- verify the summary counts match the expected experiment structure: 30 runs, 2 cases, 3 providers, 5 runs per condition

## Expected summary values

The final output should reflect:
- `n_runs`: 30
- `n_cases`: 2
- `n_providers`: 3
- `n_runs_per_condition`: 5

If a run differs from this, the dataset was not reproduced correctly or legacy files were included accidentally.

## Repeatability recommendation

For reproducible research reporting, store the following alongside the outputs:
- the exact command sequence used
- the validation report
- the date/version of the software environment
- the filled review workbooks once human coding is complete

This preserves an auditable trail from raw experiment results to the final reviewed analysis.
