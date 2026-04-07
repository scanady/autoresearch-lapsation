# Results Schema

Each line in `results.jsonl` is a JSON object with the following fields:

- `experiment`: sequential run number
- `primary_metric`: `0.7 * auc_roc + 0.3 * precision_at_top_decile`
- `auc_roc`: full validation AUC-ROC
- `precision_at_top_decile`: precision among the highest-scored 10% of validation rows
- `model_family`: active model family in `train.py`
- `training_seconds`: wall-clock fit plus evaluation time
- `rows_used_for_training`: training rows consumed in the run
- `rows_used_for_validation`: validation rows used in scoring
- `memory_gb`: reserved for future GPU-aware runs, `0.0` for CPU baselines
- `gpu_util_pct`: reserved for future GPU-aware runs, `0.0` for CPU baselines
- `throughput_rows_per_second`: coarse training throughput
- `model_artifact_mb`: serialized model artifact size
- `status`: `keep`, `discard`, or `crash`
- `description`: short free-text summary of the experiment
- `runner`: experiment entrypoint used to launch the run
- `git_commit`: short git commit associated with the run
- `git_branch`: git branch name for the run
- `started_at_utc`: UTC timestamp when the run started
- `train_script_sha256`: content hash of `train.py` at run time
- `error`: crash detail when `status` is `crash`