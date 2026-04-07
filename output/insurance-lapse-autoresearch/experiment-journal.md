# Experiment Journal

## Initialization

- Prepared the project structure and fixed the data pipeline around binary lapse prediction.
- Baseline recorded with `HistGradientBoostingClassifier`: primary metric `0.805703`, AUC-ROC `0.773579`, precision@top-decile `0.880657`, runtime `4.181s`.
- Next autoresearch step is to test whether tree-family pivots or lighter subsampling can improve top-decile precision without degrading AUC.

## 2026-04-07 New Best

- Experiment 2 kept a deeper regularized `HistGradientBoostingClassifier`: primary metric `0.809736`, AUC-ROC `0.776916`, precision@top-decile `0.886315`, runtime `6.547s`.
- Experiment 3 improved again with slightly faster learning and smaller leaves: primary metric `0.810718`, AUC-ROC `0.778204`, precision@top-decile `0.886584`, runtime `6.699s`.
- Current best remains within the 3x baseline runtime circuit breaker, so the next search step should stay in the fast-HGB neighborhood before considering broader model-family pivots.

## 2026-04-07 New Best

- Experiment 5 widened `HistGradientBoostingClassifier` trees via `max_leaf_nodes=63`: primary metric `0.812250`, AUC-ROC `0.781316`, precision@top-decile `0.884429`, runtime `8.011s`.
- The gain came from better global ranking while staying comfortably under the `12.543s` runtime circuit breaker, despite a small precision@top-decile dip versus experiment 3.
- Next local search should test whether the wider-tree win combines well with regularization or full-data boosting tweaks without giving back the AUC gain.

## 2026-04-07 New Best

- Experiment 6 kept the wider-tree `HistGradientBoostingClassifier` and increased `l2_regularization` to `0.2`: primary metric `0.813440`, AUC-ROC `0.781169`, precision@top-decile `0.888739`, runtime `7.771s`.
- This run improved on experiment 5 by materially lifting top-decile precision while holding the AUC gain, so it is the new preferred operating point inside the fast-HGB family.
- Next search should probe whether using all training rows per boosting round or slightly slower learning can add AUC without breaking the precision gain.

## 2026-04-07 New Best

- Experiment 11 removed the explicit depth cap while keeping `max_leaf_nodes=63` and `l2_regularization=0.2`: primary metric `0.814408`, AUC-ROC `0.783129`, precision@top-decile `0.887392`, runtime `8.109s`.
- I also corrected the train-loop comparison so new runs benchmark against prior kept experiments instead of discarded probes; this restores the runbook's intended keep/discard behavior and checkpoint updates.
- The no-depth-cap variant is still safely below the `12.543s` runtime breaker, so the remaining local search should stay near this configuration and probe regularization around it.

## 2026-04-07 New Best

- Experiment 12 strengthened the no-depth-cap `HistGradientBoostingClassifier` to `l2_regularization=0.25`: primary metric `0.816912`, AUC-ROC `0.784166`, precision@top-decile `0.893319`, runtime `8.590s`.
- This is the strongest result so far on both primary metric and top-decile precision while remaining well inside the runtime budget.
- Remaining local search should stay conservative around this point, mainly testing whether a little more regularization or leaf flexibility can add signal without undoing the precision jump.

## 2026-04-07 New Best / 15-Experiment Checkpoint

- Experiment 14 improved the no-depth-cap HGB again by raising `max_leaf_nodes` to `79`: primary metric `0.817810`, AUC-ROC `0.784988`, precision@top-decile `0.894397`, runtime `9.059s`.
- Experiment 15 pushed further to `max_leaf_nodes=95` and is the new best overall: primary metric `0.820170`, AUC-ROC `0.787320`, precision@top-decile `0.896821`, runtime `10.500s`.
- Through 15 experiments, the winning pattern is consistent: stay in `HistGradientBoostingClassifier`, remove the depth cap, regularize with `l2_regularization=0.25`, and then widen the per-tree leaf budget while staying under the `12.543s` runtime breaker.
- Next move, if continuing, is to test one more leaf-budget increase carefully because the family is still improving but the runtime headroom is now much smaller.

## 2026-04-07 Runtime Breaker + New Bests

- Experiment 19 tried a blended `HistGradientBoostingClassifier` + logistic ranker, but it ran to `24.449s`, so it was discarded under the `12.543s` runtime circuit breaker despite decent metrics.
- Experiment 21 improved the global ranking focus by shrinking the HGB early-stopping holdout to `5%`: primary metric `0.820845`, AUC-ROC `0.787937`, precision@top-decile `0.897629`, runtime `10.133s`.
- Experiment 22 pushed the early-stopping holdout down to `3%` and became the new best overall: primary metric `0.821956`, AUC-ROC `0.787792`, precision@top-decile `0.901670`, runtime `11.036s`.
- Experiment 23 added more early-stopping patience on top of experiment 22, but it only matched the same metrics with slower runtime, so the simpler experiment-22 setting remains the preferred state.

## 2026-04-07 Local HGB Follow-Up

- Experiment 25 reduced `min_samples_leaf` from `30` to `24`, but the primary metric fell to `0.820613`, mostly because top-decile precision dropped back below `0.898`.
- Experiment 26 shrank the early-stopping holdout further to `2%`; that lifted AUC slightly to `0.788450` but lost too much top-decile precision (`0.891703`) and was discarded.
- Experiment 27 raised the learning rate to `0.045`, which improved runtime to `9.453s` but still failed to beat experiment 22 on either primary metric or top-decile precision.
- The search space around the current best now looks locally exhausted, so the next move should be a more structural pivot rather than another small HGB micro-tweak.

## 2026-04-07 Structural Pivot Check

- Experiment 28 pivoted to `ExtraTreesClassifier` with 320 moderately deep trees. It ran in `8.838s`, but the primary metric dropped sharply to `0.801110` and the model artifact ballooned to `251.274 MB`.
- Experiment 29 pivoted to `RandomForestClassifier` with 220 trees and `sqrt` feature sampling. It was faster at `6.450s`, but still only reached a primary metric of `0.811389`, well below the current HGB best.
- Both bagged-tree families underperformed on AUC and top-decile precision, so the best known operating point remains experiment 22's HGB configuration.

## 2026-04-07 Best Path Decision

- Experiment 30 enabled native categorical handling inside `HistGradientBoostingClassifier`, but the primary metric slipped to `0.818564`, so that path is not worth pursuing further.
- Experiment 31 added a compact logistic reranker on top of the best HGB and produced the strongest raw metric so far (`0.822336`), but it violated the runtime breaker at `43.635s`.
- Experiment 32 kept the same reranker idea but trained the second stage on a `10%` stratified subset. That preserved the metric gain (`0.822339`) and brought runtime back under budget at `11.208s`, making it the most promising structural direction even though it did not clear the current hard keep threshold.
- Experiment 33 increased the reranker blend weight to `0.20`, which lost part of the gain (`0.822090`), so the compressed reranker should stay near the lighter blend if we revisit it.
- Decision: leave `train.py` on the experiment-22 HGB baseline for now, and treat the compact reranker as the next search direction if we continue structural exploration.
