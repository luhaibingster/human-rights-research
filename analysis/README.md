# Analysis package

This package performs the post-experiment analysis for the multi-provider LLM study.

## Full procedure

See [ANALYSIS_PROCEDURE.md](ANALYSIS_PROCEDURE.md) for the complete reproducible workflow, validation steps, and review requirements.

## Stages

- `python -m analysis.run_analysis --stage validate`
  Verifies the raw result files, their completeness, and schema validity.

- `python -m analysis.run_analysis --stage prepare-review`
  Generates the bootstrap human-review workbooks for canonicalization and legal novelty coding.

- `python -m analysis.run_analysis --stage final`
  Builds the summary exports, tables, and figures from the validated result files.

## Notes

The pipeline intentionally treats canonicalization and legal novelty coding as review-driven stages. It can create provisional bootstrap suggestions, but final coding should be done in the review workbooks before publication results are finalized.
