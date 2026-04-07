# Decision Log

| Date | Decision | Rationale |
|---|---|---|
| 2026-04-06 | Frame the task as binary lapse-vs-non-lapse classification. | The dataset exposes `POLICY STATUS` directly, and the user's objective is lapse probability. |
| 2026-04-06 | Use a fixed 80/20 stratified holdout split. | It keeps evaluation deterministic and simple for autoresearch. |
| 2026-04-06 | Optimize a weighted scalar of AUC-ROC and precision@top-decile. | The loop requires one number, but the business objective needs both global ranking quality and top-decile targeting quality. |
| 2026-04-06 | Start with compact-encoded tree ensembles instead of one-hot linear models. | Early probing showed that expansive one-hot preprocessing is not a good fast-iteration default for this dataset size. |
| 2026-04-06 | Lock domain features in `prepare.py` and keep all experimental knobs in `train.py`. | This preserves comparability across autonomous experiments. |
| 2026-04-06 | Add a blessed experiment runner and repo-level instructions. | The updated autoresearch skill requires execution and documentation artifacts that make the logged experiment path the default and block side probes. |