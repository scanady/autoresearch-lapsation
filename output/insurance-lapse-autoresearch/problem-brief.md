# Problem Brief

## Domain

Life insurance policy retention. The dataset contains policyholder and product attributes plus a current policy-status label.

## Objective

Predict the probability that a policy is in the `Lapse` state given customer and policy attributes. The modeling target is binary:

- Positive: `POLICY STATUS == Lapse`
- Negative: `Inforce`, `Surrender`, `Death`, `Expired`

## Data Profile

- Source file: `data/Kaggle.csv`
- Volume: 185,560 rows and 20 source columns
- Mixed feature types: encoded channel/product IDs, customer age and sex, payment mode, benefit and premium amounts, policy tenure, issue month-year
- Material missingness: `Premium` (~41.56%), `BENEFIT` (~12.75%)
- Target prevalence: `Lapse` is 98,865 rows (~53.28%)

## Compute Envelope

- Target environment: single machine, single-GPU-capable workspace
- Current baseline stack is CPU-friendly scikit-learn, which keeps autoresearch iteration costs low and leaves room for later model-family pivots

## Success Criteria

- Primary success metrics tracked every run: AUC-ROC and precision at top-decile
- Autoresearch optimization scalar: `0.7 * AUC-ROC + 0.3 * precision_at_top_decile`
- Operational goal: produce a ranking model that is strong globally and especially strong in the highest-risk decile used for retention interventions