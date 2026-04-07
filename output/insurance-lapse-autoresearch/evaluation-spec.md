# Evaluation Specification

## Metric Design

The autoresearch loop needs one scalar for keep/discard decisions, but the business objective requires two success metrics.

- Primary optimization scalar: `primary_metric = 0.7 * auc_roc + 0.3 * precision_at_top_decile`
- Secondary tracked metrics:
  - `auc_roc`
  - `precision_at_top_decile`
  - `training_seconds`
  - `throughput_rows_per_second`

This weighting keeps broad ranking quality dominant while still rewarding the top-of-list performance that matters for a top-decile retention campaign.

## Deterministic Evaluation Harness

- Validation set is fixed once in `src/insurance_lapse_autoresearch/prepare.py`
- Split is stratified on the binary lapse target with random seed `42`
- Evaluation always runs on the full cached validation split
- Metric computation is architecture-independent and fast

## Metric Definitions

- `auc_roc`: area under the ROC curve on the fixed validation split
- `precision_at_top_decile`: proportion of true lapse cases among the highest-scored 10% of validation records
- `primary_metric`: weighted combination used by the autonomous loop

## Validation Strategy

- Train/validation split: 80/20 stratified holdout
- Positive class: `policy_status == Lapse`
- Negative class: every other observed status
- No sampling in evaluation; optional training subsampling is allowed only in `train.py`

## Keep / Discard Rule

- Keep when `primary_metric` improves by at least `0.0005`
- Use `precision_at_top_decile` as a guardrail: avoid keeping a run that slightly improves AUC while sharply degrading top-decile capture