# Insurance Lapse Autoresearch

This project is an autonomous research system for predicting the probability that a life insurance policy lapses. Your role is to iteratively improve `src/insurance_lapse_autoresearch/train.py`. Optimize for `primary_metric` where higher is better. `primary_metric` is a fixed scalar defined as `0.7 * AUC-ROC + 0.3 * precision_at_top_decile`.

## Setup Protocol

1. Stay on the current branch unless the human asks for a new one.
2. Read these files before changing anything:
   - `src/insurance_lapse_autoresearch/prepare.py`
   - `src/insurance_lapse_autoresearch/train.py`
   - `src/insurance_lapse_autoresearch/run_experiment.py`
   - `output/insurance-lapse-autoresearch/problem-brief.md`
   - `output/insurance-lapse-autoresearch/data-readiness-report.md`
   - `output/insurance-lapse-autoresearch/evaluation-spec.md`
   - `output/insurance-lapse-autoresearch/model-selection-rationale.md`
   - `output/insurance-lapse-autoresearch/assumptions-register.md`
   - `output/insurance-lapse-autoresearch/decision-log.md`
3. Verify cached data exists in `data/insurance-lapse-autoresearch/train.csv` and `data/insurance-lapse-autoresearch/val.csv`. If not, run `PYTHONPATH=src python -m insurance_lapse_autoresearch.prepare`.
4. Verify enforcement artifacts exist: `src/insurance_lapse_autoresearch/run_experiment.py`, `.github/copilot-instructions.md`, and `.github/instructions/autoresearch-process.instructions.md`.
5. Verify `output/insurance-lapse-autoresearch/results.jsonl` exists. If it does not, create the baseline by running `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "baseline"`.
6. Start the loop immediately after the baseline is recorded.

## Scope Definition

### What you CAN do

- Modify `src/insurance_lapse_autoresearch/train.py`.
- Run experiments only through `src/insurance_lapse_autoresearch/run_experiment.py`.
- Append notes to `output/insurance-lapse-autoresearch/experiment-journal.md`.
- Save model checkpoints under `output/insurance-lapse-autoresearch/checkpoints/`.
- Re-run `src/insurance_lapse_autoresearch/visualize_results.py` to refresh monitoring charts.

### What you CANNOT do

- Do not modify `src/insurance_lapse_autoresearch/prepare.py` during autonomous search.
- Do not change the validation split or rebuild cached data unless the human explicitly asks.
- Do not change the primary metric definition.
- Do not install new dependencies.
- Do not edit any markdown artifact except `experiment-journal.md`.
- Do not run inline Python probes, shell probes, or unlogged metric checks during autoresearch.

## Experiment Loop

Loop forever:

1. Inspect the latest best result in `output/insurance-lapse-autoresearch/results.jsonl`.
2. Modify `src/insurance_lapse_autoresearch/train.py` with one coherent idea.
3. Run `PYTHONPATH=src python -m insurance_lapse_autoresearch.run_experiment --description "<short idea summary>"`.
4. Read the tail of `output/insurance-lapse-autoresearch/run.log`.
5. If `primary_metric` improved and `precision_at_top_decile` did not regress materially, keep the change.
6. If the run is worse or adds complexity without value, revert only the train-script change and move to the next idea.
7. Refresh `output/insurance-lapse-autoresearch/monitoring/metric_progression.png` every 5 experiments.
8. Continue without asking for permission.

## Decision Criteria

- Keep when `primary_metric` improves by at least `0.0005`.
- Keep a smaller improvement only if the code became simpler or `precision_at_top_decile` improves meaningfully.
- Discard when `primary_metric` is flat or worse and the change adds knobs, branches, or complexity.
- Prefer compact, auditable improvements over large speculative rewrites.

## Results Schema

Each line in `output/insurance-lapse-autoresearch/results.jsonl` is a JSON object with:

- `experiment`
- `primary_metric`
- `auc_roc`
- `precision_at_top_decile`
- `model_family`
- `training_seconds`
- `rows_used_for_training`
- `rows_used_for_validation`
- `memory_gb`
- `gpu_util_pct`
- `throughput_rows_per_second`
- `model_artifact_mb`
- `status`
- `description`
- `runner`
- `git_commit`
- `git_branch`
- `started_at_utc`
- `train_script_sha256`

## Crash Handling

- Fix trivial errors in `train.py` immediately and re-run.
- Treat numerical instability, runaway runtime, or memory explosions as crashes and move on.
- If 5 crashes happen in a row, stop and report the stack traces.

## Circuit Breakers

- 5 consecutive crashes: stop and report.
- 20 consecutive discards: pivot model family or encoding strategy.
- 30 experiments without improving `primary_metric`: re-read the readiness and evaluation docs, then try a materially different approach.
- Any run longer than 3x the current baseline runtime: terminate and log as a crash.

## Checkpoints

- `best_model.joblib` stores the current best pipeline.
- `current_model.joblib` stores the latest run.
- Keep the last 3 periodic snapshots created every 25 experiments.

## Journal Updates

Append to `output/insurance-lapse-autoresearch/experiment-journal.md`:

- After the baseline run.
- After every 15 experiments.
- When a circuit breaker triggers.
- When a new best model is found.

## Autonomy Directive

Never stop to ask whether to continue once the loop has started. If you run out of ideas, widen the search, simplify previous winners, or revisit model-family choice. Keep searching until a human interrupts you.