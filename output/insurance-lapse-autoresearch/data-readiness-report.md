# Data Readiness Report

## Dataset Profile
- Rows: `185560`
- Raw columns: `21`
- Positive class definition: `policy_status == Lapse`
- Positive rate: `0.5328`
- Train / validation split: `148448` / `37112` rows
- Stratified target rates: train `0.5328`, validation `0.5328`

## EDA Findings
- `POLICY STATUS` contains five states; the binary target maps only `Lapse` to positive and retains `Inforce`, `Surrender`, `Death`, and `Expired` as negatives.
- Missingness is concentrated in `Premium` (`41.56%`) and `BENEFIT` (`12.75%`).
- Categorical policy/channel fields are mostly low-to-moderate cardinality and are appropriate for compact encoded tree baselines.
- `issue_date` spans 97 monthly values, which supports coarse recency/seasonality features but not exact calendar-day modeling.

## Cleansing Decisions
- Rename source columns to snake_case once and keep that schema fixed across all experiments.
- Median-impute `benefit` and `premium`, and retain explicit missingness flags so the model can still exploit missingness as signal.
- Fill `substandard_risk` and `initial_benefit` nulls with zero because both fields behave as structural absence indicators.
- Parse `issue_date` using `%y-%b` and expose year / month / quarter as fixed categorical features.
- Remove `policy_status` from model inputs to prevent direct label leakage.

## Domain Features Locked Into Prepare
- `policy_months_in_force`: converts decimal policy year into approximate months in force.
- `premium_per_1k_benefit`: affordability proxy capturing premium intensity relative to insured benefit.
- `benefit_change_ratio`: change in current benefit relative to the initial benefit baseline.
- `advance_premium_flag`, `substandard_flag`, `has_initial_benefit`: domain-informed coverage and risk indicators.
- `channel_signature` and `policy_type_signature`: fixed interaction keys combining multi-column channel and product codes.

## Quality Gates
- Missingness after fixed cleansing for `premium` is `0.00%` in the cached training data; original raw missingness was `41.56%`.
- Missingness after fixed cleansing for `benefit` is `0.00%` in the cached training data; original raw missingness was `12.75%`.
- Class imbalance is acceptable for ranking-style training: positive rate `0.5328` (~`98865` positives).
- Split drift check passed on target rate: absolute delta between train and validation is `0.000000`.
- Leakage scan passed by construction because `policy_status` is removed from the features; strongest numeric single-feature AUCs are listed below for auditability.
- Single-feature AUC proxy: `policy_year_decimal` -> `0.6711`
- Single-feature AUC proxy: `policy_months_in_force` -> `0.6711`
- Single-feature AUC proxy: `policy_year` -> `0.6664`
- Single-feature AUC proxy: `premium` -> `0.5438`
- Single-feature AUC proxy: `benefit` -> `0.5384`

## Artifact Outputs
- Cached train split: `data/insurance-lapse-autoresearch/train.csv`
- Cached validation split: `data/insurance-lapse-autoresearch/val.csv`
- EDA chart: `output/insurance-lapse-autoresearch/eda/eda_overview.png`
