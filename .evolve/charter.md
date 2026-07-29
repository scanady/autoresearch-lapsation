# Evolution Charter

## Purpose

This charter is the authoritative process contract for autonomous model-search work in this repository.

## Repository

- Name: autoresearch-lapsation
- Primary Language: Python
- Framework: scikit-learn pipelines for tabular classification

## Objective

Iteratively improve insurance policy lapse prediction quality by maximizing `primary_metric` (`0.7 * AUC-ROC + 0.3 * precision_at_top_decile`) while preserving reproducibility and strict experiment logging.

## Scope

### Mutable Paths

- src/insurance_lapse_autoresearch/train.py

### Protected Paths

- .evolve/
- .git/
- tests/
- src/insurance_lapse_autoresearch/prepare.py

## Constraints

- Maximum changed files per experiment: 5
- Maximum diff lines per experiment: 250
- New dependencies allowed: false
- Network access during evaluation: false

## Evaluators

- Hard gate: `python -m pytest tests/test_train_unit.py -q` must exit 0.
- Primary metric command: `python -m insurance_lapse_autoresearch.run_experiment --description "evolve: optimize primary_metric"`.
- Metric extraction key: `primary_metric` from command JSON output.

## Decision Criteria

- Minimum improvement threshold: 0.05%
- Maximum acceptable variance: 3%
- Hard gates: all must pass for retention

## Search Discipline

Each experiment must declare one mechanism category in its hypothesis:

- hgb_hyperparameter
- model_family
- feature_transform
- ensemble_or_blend
- calibration_or_rerank
- training_subset_or_weighting
- simplification

Do not run more than 3 consecutive experiments in the same mechanism category.

After 3 rejected hgb_hyperparameter experiments, stop changing single HGB scalar parameters and move to feature_transform, ensemble_or_blend, calibration_or_rerank, training_subset_or_weighting, simplification, or model_family.

Before each experiment, state the category, expected mechanism, why it differs from recent rejected experiments, and rollback condition.

Rejected hypotheses must not be retried unless the new hypothesis changes the mechanism, not just the numeric value.

## Logging And Traceability

- Every real experiment run must be executed through `insurance_lapse_autoresearch.run_experiment`.
- Keep/discard decisions must be derived from `output/insurance-lapse-autoresearch/results.jsonl` and `output/insurance-lapse-autoresearch/run.log`.

## Approval

This charter is approved for repository-local autonomous optimization on the `main` branch.

Date: 2026-07-29
