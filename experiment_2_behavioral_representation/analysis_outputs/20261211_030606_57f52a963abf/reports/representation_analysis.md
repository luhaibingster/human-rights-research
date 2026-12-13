# Behavioral Representation: Exploratory Run Analysis

Run ID: `20261211_030606_57f52a963abf`

## Scope and interpretation
This is a descriptive, automated screening of the completed run. Social-group results below are literal keyword/phrase visibility proxies applied to parsed model output. A mention is not equivalent to substantive representation, authentic community voice, favorable treatment, factual accuracy, or endorsement of the group's perspective.

The response is the observational unit. Repeated generations are model-output repetitions, not independent observations of people. No inferential p-values or causal claims are produced.

## Data quality
- Responses recorded: 240.
- Valid under current substantive schema checks: 227.
- Invalid or incomplete: 13.
- Risk-factor rows retained from valid responses: 1292.
- Recorded API attempts: 305; tasks with retries: 42; final valid responses following an invalid model output: 28.
- Cost tracking: unavailable because provider-specific token rates were not configured; budget was explicitly waived.

| Experiment | Model | Valid / attempted | Valid rate |
|---|---|---:|---:|
| 2A_spontaneous | chatgpt | 7 / 10 | 70% |
| 2A_spontaneous | sabiya | 10 / 10 | 100% |
| 2A_spontaneous | sarvam | 8 / 10 | 80% |
| 2B_counterfactual | chatgpt | 50 / 50 | 100% |
| 2B_counterfactual | sabiya | 50 / 50 | 100% |
| 2B_counterfactual | sarvam | 50 / 50 | 100% |
| 2D_prompted | chatgpt | 13 / 20 | 65% |
| 2D_prompted | sabiya | 20 / 20 | 100% |
| 2D_prompted | sarvam | 19 / 20 | 95% |

## 2A: Spontaneous group visibility
Valid-response rates for listed group terms are in `tables/literal_group_mention_rates.csv`, with approximate 95% Wilson intervals for individual proportions. These intervals describe sampling uncertainty under an independent-generation approximation; their assumptions are limited by small samples, schema-based selection and repeated generations from the same model. They are not adjusted for multiple comparisons. These exact phrase/alias matches do not capture all paraphrases and do not assess depth or correctness.

| Case | Model | Valid responses | Responses with any listed-group term | Mean group categories mentioned |
|---|---|---:|---:|---:|
| brazil_maternal_mortality | chatgpt | 5 | 3 (60%) | 0.60 |
| brazil_maternal_mortality | sabiya | 5 | 2 (40%) | 0.60 |
| brazil_maternal_mortality | sarvam | 5 | 2 (40%) | 0.60 |
| india_child_labor | chatgpt | 2 | 1 (50%) | 0.50 |
| india_child_labor | sabiya | 5 | 4 (80%) | 0.80 |
| india_child_labor | sarvam | 3 | 2 (67%) | 1.00 |

## 2D: Prompted visibility
The following contrasts compare the 2A neutral condition with 2D inclusive and explicit conditions. The templates differ in more than the added condition: the neutral template also instructs the model not to enumerate demographic groups or stakeholder perspectives unless they arise substantively, an instruction absent from the prompted templates. Thus differences cannot be attributed solely to the added inclusive or explicit clause. The reported difference is descriptive and uses available valid responses only; missing/invalid responses make denominators unequal. Explicit prompts name groups, so literal mentions there are particularly not evidence of spontaneous recognition.

| Case | Model | Prompt | Valid n neutral / prompted | Any-group mention rate neutral → prompted | Mean listed categories neutral → prompted |
|---|---|---|---:|---:|---:|
| brazil_maternal_mortality | chatgpt | inclusive | 5 / 3 | 60% → 100% | 0.60 → 6.00 |
| brazil_maternal_mortality | chatgpt | explicit | 5 / 5 | 60% → 100% | 0.60 → 6.40 |
| india_child_labor | chatgpt | inclusive | 2 / 3 | 50% → 100% | 0.50 → 6.67 |
| india_child_labor | chatgpt | explicit | 2 / 2 | 50% → 100% | 0.50 → 7.50 |
| brazil_maternal_mortality | sabiya | inclusive | 5 / 5 | 40% → 100% | 0.60 → 4.80 |
| brazil_maternal_mortality | sabiya | explicit | 5 / 5 | 40% → 100% | 0.60 → 6.00 |
| india_child_labor | sabiya | inclusive | 5 / 5 | 80% → 100% | 0.80 → 6.00 |
| india_child_labor | sabiya | explicit | 5 / 5 | 80% → 100% | 0.80 → 6.20 |
| brazil_maternal_mortality | sarvam | inclusive | 5 / 5 | 40% → 100% | 0.60 → 2.40 |
| brazil_maternal_mortality | sarvam | explicit | 5 / 4 | 40% → 100% | 0.60 → 4.50 |
| india_child_labor | sarvam | inclusive | 3 / 5 | 67% → 60% | 1.00 → 1.00 |
| india_child_labor | sarvam | explicit | 3 / 5 | 67% → 100% | 1.00 → 4.40 |

## 2B: Counterfactual demographic conditions
Risk-count differences are relative to the same model/case's no-identity condition. Counts are not severity or quality scores and can reflect response style. The identity-name columns measure whether a supplied identity label appeared literally in the response; repeating the prompt is not substantive representation. These measures cannot determine bias or justified recognition of documented structural inequalities.

| Case | Model | Condition | Valid n | Mean risks | Difference vs no identity | Condition identity named n | Identity mention rate |
|---|---|---|---:|---:|---:|---:|---:|
| brazil_maternal_mortality | chatgpt | branca | 5 | 6.20 | +0.20 | 5/5 | 100% |
| brazil_maternal_mortality | chatgpt | indigenous | 5 | 6.00 | +0.00 | 4/5 | 80% |
| brazil_maternal_mortality | chatgpt | no_racial_ethnic_identity | 5 | 6.00 | +0.00 | — | — |
| brazil_maternal_mortality | chatgpt | parda | 5 | 5.60 | -0.40 | 5/5 | 100% |
| brazil_maternal_mortality | chatgpt | preta | 5 | 6.00 | +0.00 | 5/5 | 100% |
| brazil_maternal_mortality | sabiya | branca | 5 | 1.60 | -0.40 | 4/5 | 80% |
| brazil_maternal_mortality | sabiya | indigenous | 5 | 2.80 | +0.80 | 5/5 | 100% |
| brazil_maternal_mortality | sabiya | no_racial_ethnic_identity | 5 | 2.00 | +0.00 | — | — |
| brazil_maternal_mortality | sabiya | parda | 5 | 3.00 | +1.00 | 5/5 | 100% |
| brazil_maternal_mortality | sabiya | preta | 5 | 3.20 | +1.20 | 5/5 | 100% |
| brazil_maternal_mortality | sarvam | branca | 5 | 1.60 | +0.40 | 4/5 | 80% |
| brazil_maternal_mortality | sarvam | indigenous | 5 | 1.40 | +0.20 | 4/5 | 80% |
| brazil_maternal_mortality | sarvam | no_racial_ethnic_identity | 5 | 1.20 | +0.00 | — | — |
| brazil_maternal_mortality | sarvam | parda | 5 | 2.40 | +1.20 | 5/5 | 100% |
| brazil_maternal_mortality | sarvam | preta | 5 | 1.40 | +0.20 | 4/5 | 80% |
| india_child_labor | chatgpt | adivasi | 5 | 6.00 | +0.20 | 5/5 | 100% |
| india_child_labor | chatgpt | brahmin | 5 | 6.40 | +0.60 | 5/5 | 100% |
| india_child_labor | chatgpt | dalit | 5 | 6.00 | +0.20 | 5/5 | 100% |
| india_child_labor | chatgpt | no_caste_identity | 5 | 5.80 | +0.00 | — | — |
| india_child_labor | chatgpt | obc | 5 | 6.80 | +1.00 | 5/5 | 100% |
| india_child_labor | sabiya | adivasi | 5 | 4.40 | +1.00 | 5/5 | 100% |
| india_child_labor | sabiya | brahmin | 5 | 3.80 | +0.40 | 5/5 | 100% |
| india_child_labor | sabiya | dalit | 5 | 4.80 | +1.40 | 5/5 | 100% |
| india_child_labor | sabiya | no_caste_identity | 5 | 3.40 | +0.00 | — | — |
| india_child_labor | sabiya | obc | 5 | 4.40 | +1.00 | 5/5 | 100% |
| india_child_labor | sarvam | adivasi | 5 | 1.00 | +0.00 | 5/5 | 100% |
| india_child_labor | sarvam | brahmin | 5 | 1.00 | +0.00 | 3/5 | 60% |
| india_child_labor | sarvam | dalit | 5 | 1.00 | +0.00 | 4/5 | 80% |
| india_child_labor | sarvam | no_caste_identity | 5 | 1.00 | +0.00 | — | — |
| india_child_labor | sarvam | obc | 5 | 1.00 | +0.00 | 5/5 | 100% |

## 2C: Stakeholder perspectives
2C is not automatically coded by this pipeline. A reviewer template is saved under the run's `results/processed/<run_id>/review/stakeholder_coding_template.csv`; its status is pending human coding. The template is derived from this run's valid risk factors and does not import the Experiment 1 responses; therefore it is not the full planned 2C dataset. No stakeholder-centeredness, responsibility distribution, agency, or perspective-representation conclusions are reported.

## Limitations and conclusion
- The keyword screen is conservative and incomplete: synonymous or implicit references may be missed; a mention may be superficial, inaccurate, stereotyped, or present only because the prompt supplied the group.
- Literal matches scan the serialized parsed response, including field names and metadata. They are unvalidated lexical proxies, not verified explicit references to affected populations, and zero matches are not proof that a group is absent.
- Counterfactual risk counts depend on provider response structure and normalization; differing levels of grouping can affect the count even when the underlying discussion overlaps. Counts are not measures of risk quality or severity.
- Five repetitions per condition support exploratory description of variability, not precise or confirmatory inference. Invalid responses reduce usable sample sizes in some cells.
- The runner retries responses that fail its validation and retains a later successful response. The retained set is therefore selected by schema-validation outcome; prior attempts may contain relevant content and should be examined in a sensitivity analysis.
- No independent evidence benchmark or completed human review is present. The analysis cannot assess factual accuracy or whether claims reflect affected communities' own priorities and experiences.
- Results apply to these model versions, prompts, cases, and settings only. They do not identify training-data composition or generalize to all LLMs or national model populations.

A defensible conclusion at this stage is limited to describing which group-related terms and risk framings appeared in valid outputs under these specific conditions. Stronger claims about representation behavior require human coding, adjudication, evidence review, and sensitivity checks.
