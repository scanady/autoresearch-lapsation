# Model Selection Rationale

## Why Start With Tree Ensembles

The dataset is structured tabular data with 185k+ rows, mixed numeric and categorical fields, and no unstructured modalities. That profile strongly favors gradient-boosted trees or other classical ensemble methods over a neural baseline.

## Baseline Choice

- Baseline model family: `HistGradientBoostingClassifier`
- Input encoding: median-imputed numeric features plus ordinal-encoded categoricals
- Reasoning:
  - strong tabular baseline without adding external heavy dependencies
  - compact preprocessing that avoids the slow one-hot expansion seen in initial probing
  - fast enough to support iterative autoresearch on a single machine

## Search Space For Autoresearch

The train script is intentionally structured so the agent can pivot among:

- `hist_gradient_boosting`
- `random_forest`
- `extra_trees`

Within those families, the main knobs are tree depth, leaf size, number of estimators/iterations, regularization, and optional training-data subsampling.

## Deferred Alternatives

- CatBoost or LightGBM would be strong candidates if the project later allows more dependencies.
- Neural tabular models such as FT-Transformer should be considered only after the classical ensemble baseline plateaus.