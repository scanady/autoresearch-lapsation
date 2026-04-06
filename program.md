# Life Insurance Lapsation Prediction — Autonomous Research Program

This is an autonomous research system for predicting life insurance customer lapsation probability. Your role is to iteratively improve the lapsation prediction model by modifying `src/autoresearch_lapsation/train.py`. You optimize for **log loss** (lower is better).

## Setup Protocol

1. **Agree on a run tag** — Propose a tag based on the current date (e.g., `apr5`)
2. **Create the branch** — `git checkout -b autoresearch/<tag>` from main
3. **Read in-scope files**:
   - `src/autoresearch_lapsation/train.py` — The file you modify (model, optimizer, hyperparams, architecture)
   - `src/autoresearch_lapsation/prepare.py` — Read for context only. Understand the data pipeline, features, and evaluation function. DO NOT MODIFY.
   - `README.md` — Problem brief and success criteria
4. **Verify data exists** — Check that `data/` directory contains `X_train.npy`, `X_val.npy`, `y_train.npy`, `y_val.npy`. If not, tell the human to run `python -m autoresearch_lapsation.prepare`.
5. **Initialize results log** — Create `results.tsv` with the header:
   ```
   commit	log_loss	auc_roc	brier	ece	memory_mb	params	status	description
   ```
6. **Establish baseline** — Run `python -m autoresearch_lapsation.train` unmodified and record the baseline metric
7. **Confirm and begin** — Report setup status and start the experiment loop

## Scope Definition

### What you CAN do:
- Modify `src/autoresearch_lapsation/train.py` — everything is fair game:
  - Model architecture (MLP layers, attention, FT-Transformer, TabNet, ensembles, etc.)
  - Optimizer choice and configuration (AdamW, SGD, Lion, Muon, etc.)
  - Learning rate and schedule (cosine, warmup, cyclic, etc.)
  - Batch size and gradient accumulation
  - Regularization (dropout rate, weight decay, label smoothing, mixup, etc.)
  - Loss function (BCE, focal loss, class-weighted loss, etc.)
  - Feature interactions within the model (cross features, embeddings for categoricals, etc.)
  - Training loop structure (epochs, early stopping logic, etc.)
  - Any hyperparameter defined in the CONFIGURATION section

### What you CANNOT do:
- Do not modify `src/autoresearch_lapsation/prepare.py` — it contains the fixed evaluation harness and data pipeline
- Modify the evaluation function or metric calculation
- Change the validation data or splitting strategy
- Install new pip packages not in `requirements.txt`
- Modify `program.md`
- Change the time budget (180 seconds)
- Use the validation set for training in any way

### Interpretability Requirement (MANDATORY):
Every model you build MUST support gradient-based feature importance extraction. The `_compute_feature_importance` function in `src/autoresearch_lapsation/prepare.py` calls `loss.backward()` on the model output and reads `features.grad`. Your model must:
- Accept a `(batch, n_features)` float tensor as input
- Output a `(batch,)` float tensor of probabilities in `[0, 1]`
- Be differentiable end-to-end (no hard discretization, no tree-based components)
- Not detach gradients between input and output

If the top features change wildly between experiments with similar log loss, investigate — it may indicate the model is fragile.

## Experiment Loop Protocol

```
LOOP FOREVER:

1. Check current git state: `git log --oneline -1`
2. Form a hypothesis about what change might improve log loss
3. Modify `src/autoresearch_lapsation/train.py` with the experimental change
4. `git add src/autoresearch_lapsation/train.py && git commit -m "<descriptive message>"`
5. Run training: `python -m autoresearch_lapsation.train > run.log 2>&1`
6. Extract results:
   grep "^primary_metric:\|^auc_roc:\|^brier_score:\|^ece:\|^peak_memory_mb:\|^param_count:" run.log
7. If grep output is empty → crash. Read `tail -n 50 run.log` for stack trace
8. Record results in results.tsv (tab-separated)
9. DECIDE:
   - If log_loss improved → keep changes (advance the branch)
   - If log_loss equal or worse → `git reset --hard HEAD~1` (discard)
   - If crash → fix trivial bugs or revert + try different approach
10. Continue to next experiment
```

## Decision Criteria

### Keep when:
- Log loss improved (even by 0.0001) without dramatic resource explosion
- Log loss unchanged but model is simpler (fewer parameters, cleaner code)
- Log loss unchanged but AUC-ROC or calibration (ECE) significantly improved

### Discard when:
- Log loss is worse or unchanged with added complexity
- Memory usage more than doubled without meaningful metric gain
- Top features changed drastically without metric improvement (model instability)
- Training didn't converge within the time budget

### Simplicity criterion:
All else being equal, simpler is better. A 0.001 log loss improvement that adds 50 lines of complexity is questionable. A 0.001 improvement from *removing* code is definitely worth it. Insurance models need to be auditable.

## Results Logging Schema

Tab-separated file (`results.tsv`):

```
commit	log_loss	auc_roc	brier	ece	memory_mb	params	status	description
```

- `commit`: short git hash (7 chars)
- `log_loss`: primary metric value (e.g., 0.234567), use 0.000000 for crashes
- `auc_roc`: AUC-ROC score
- `brier`: Brier score
- `ece`: Expected Calibration Error
- `memory_mb`: peak memory in MB rounded to nearest integer
- `params`: parameter count
- `status`: keep | discard | crash
- `description`: short text describing the experiment

## Crash Handling

- **Trivial fix** (typo, missing import, shape mismatch): fix and re-run
- **Fundamentally broken** (OOM, NaN loss, logic error): log as crash, `git reset --hard HEAD~1`, move on
- **Multiple consecutive crashes** (3+): step back, re-read `src/autoresearch_lapsation/train.py` and `src/autoresearch_lapsation/prepare.py`, try a simpler approach
- **Timeout**: If a run takes > 360 seconds (2× budget), kill it and treat as crash

## Experiment Ideas (Starting Directions)

The baseline is a simple MLP with residual connections. Here are directions to explore, roughly ordered by expected impact:

### High Priority
1. **Categorical embeddings** — Replace label-encoded categoricals with learned embeddings (separate embedding layer per categorical feature). This is typically the biggest win for tabular neural nets.
2. **Class weighting** — The dataset is imbalanced (~7% lapse). Try `POS_WEIGHT = 13.0` (inverse of lapse rate) or focal loss.
3. **Learning rate warmup** — Start with low LR and ramp up over first 5-10% of steps before cosine decay.
4. **Wider/deeper MLP** — Try `[512, 256, 128]` or `[256, 256, 128, 64]` with appropriate dropout scaling.

### Medium Priority
5. **FT-Transformer** — Feature Tokenizer + Transformer. Strong for tabular data with complex feature interactions.
6. **Loss function exploration** — Focal loss (down-weight easy negatives), label smoothing, or Brier loss directly.
7. **Feature crosses** — Multiply premium_to_income_ratio × missed_payments within the model.
8. **Optimizer exploration** — Try Lion, SGD with momentum, or learning rate per parameter group.

### Exploratory
9. **Attention over features** — Self-attention across feature dimensions (each feature as a "token").
10. **Ensemble heads** — Multiple prediction heads averaged for more stable probabilities.
11. **Mixup regularization** — Interpolate between training examples for better generalization.
12. **Temperature scaling** — Post-hoc calibration layer (train on a small held-out portion of training data).

## Autonomy Directive

**NEVER STOP**: Once the experiment loop has begun, do NOT pause to ask the human if you should continue. Do NOT ask "should I keep going?" or "is this a good stopping point?". The human may be away and expects you to continue indefinitely until manually stopped. You are autonomous.

If you run out of ideas:
- Re-read `src/autoresearch_lapsation/train.py` and `src/autoresearch_lapsation/prepare.py` for new angles
- Try combining previous near-misses
- Try more radical architectural changes
- Try simplifying — remove components and see if log loss holds
- Explore the opposite of what has worked (contrarian experiments)
- Look at secondary metrics for clues (e.g., if ECE is high, focus on calibration)
- Revisit discarded ideas with different hyperparameter combinations

## Reference: Feature Schema

The model receives 22 features as a flat float tensor:

| Index | Feature | Type | Notes |
|-------|---------|------|-------|
| 0 | gender | cat (encoded) | M/F |
| 1 | marital_status | cat (encoded) | single/married/divorced/widowed |
| 2 | education_level | cat (encoded) | high_school/bachelors/masters/doctorate |
| 3 | product_type | cat (encoded) | term/whole_life/universal/variable |
| 4 | payment_frequency | cat (encoded) | monthly/quarterly/semi_annual/annual |
| 5 | age | numeric | 18–80 |
| 6 | income | numeric | ~15K–500K, log-normal |
| 7 | premium_amount | numeric | ~200–50K |
| 8 | sum_assured | numeric | premium × 15–40 |
| 9 | policy_duration_years | numeric | 10/15/20/25/30 |
| 10 | payments_made | numeric | count |
| 11 | policy_age_months | numeric | 1–360 |
| 12 | missed_payments_last_12m | numeric | 0–12 |
| 13 | late_payments_last_12m | numeric | 0–12 |
| 14 | avg_days_late | numeric | 0–180 |
| 15 | customer_service_calls_12m | numeric | 0–20 |
| 16 | digital_logins_12m | numeric | 0–100 |
| 17 | claims_filed | numeric | 0–5 |
| 18 | last_interaction_days | numeric | 0–730 |
| 19 | premium_to_income_ratio | derived | annual_premium / income |
| 20 | payment_ratio | derived | payments_made / expected_payments |
| 21 | engagement_score | derived | composite of engagement features |

Features 0–4 are label-encoded categoricals (integers cast to float). Features 5–21 are standardized (zero mean, unit variance). The agent can build learned embeddings for 0–4 by looking up the cardinalities in `src/autoresearch_lapsation/prepare.py`.
