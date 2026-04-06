# Autoresearch: Life Insurance Lapsation Prediction

## Problem Brief

**Domain:** Life insurance — customer retention / policy persistency  
**Objective:** Predict the probability that a life insurance customer will lapse (allow their policy to terminate due to non-payment) based on observable customer attributes.  
**Problem type:** Binary classification with calibrated probability output  
**Real-world impact:** Accurate lapsation predictions enable proactive retention outreach, better reserve management, and improved customer lifetime value estimation.

### Success Criteria

A model that:
1. Produces well-calibrated probabilities (not just classifications) — a prediction of 0.15 should mean ~15% of those customers actually lapse
2. Achieves strong discrimination (AUC-ROC > 0.80) between lapsers and non-lapsers
3. Is interpretable — feature importance must be extractable for actuarial review and regulatory compliance
4. Runs inference fast enough for batch scoring of the full book of business

### Data Profile

**Source:** Synthetic data generator (realistic distributions based on insurance industry patterns)  
**Size:** 100,000 customers (90K train / 10K validation)  
**Lapsation rate:** ~7% (realistic industry annual lapse rate)  
**Class imbalance:** Yes — handled via metric choice (log loss) and optional class weighting

**Feature groups:**

| Group | Features | Type |
|-------|----------|------|
| Demographics | age, gender, marital_status, income, education_level | Mixed |
| Policy details | product_type, premium_amount, sum_assured, policy_duration_years, payment_frequency | Mixed |
| Payment history | payments_made, policy_age_months, missed_payments_last_12m, late_payments_last_12m, avg_days_late | Numeric |
| Engagement | customer_service_calls_12m, digital_logins_12m, claims_filed, last_interaction_days | Numeric |
| Derived | premium_to_income_ratio, payment_ratio, engagement_score | Numeric |

### Compute Envelope

- **Hardware:** Consumer GPU (RTX 3060–4090)
- **Time budget per experiment:** 3 minutes (tabular data trains fast; more experiments > longer training)
- **Expected experiments/hour:** ~20

### Constraints

- **Interpretability required:** Every model must support feature importance extraction (SHAP, gradient-based, or inherent). This is non-negotiable for actuarial/regulatory review.
- **Calibration required:** Raw probabilities matter more than classification accuracy. Log loss is the primary metric.
- **No external data:** The model uses only the features in the synthetic dataset.

## Primary Metric

**Log Loss (Binary Cross-Entropy)** — lower is better

- Proper scoring rule: incentivizes well-calibrated probabilities
- Architecture-independent: works for any model that outputs P(lapse)
- Automatically computable on the held-out validation set
- Deterministic: same model + same data = same score

## Secondary Metrics (tracked, not optimized)

| Metric | Purpose |
|--------|---------|
| AUC-ROC | Discrimination power |
| Brier Score | Probability calibration quality |
| Expected Calibration Error (ECE) | Calibration binned analysis |
| Top-5 Feature Importance | Interpretability check |
| Parameter Count | Model complexity |
| Peak Memory (MB) | Resource usage |
| Inference Latency (ms/1000 samples) | Deployment readiness |

## File Structure

```
autoresearch-lapsation/
├── pyproject.toml                       ← Packaging/project metadata
├── README.md                            ← This file (problem brief)
├── program.md                           ← Agent instructions
├── requirements.txt                     ← Dependency pin baseline
├── src/
│   └── autoresearch_lapsation/
│       ├── __init__.py
│       ├── prepare.py                   ← Fixed data pipeline + evaluation harness
│       └── train.py                     ← Baseline model + training loop
└── results.tsv                          ← Experiment log (created during run)
```

## Quick Start

```bash
# 1. Install in editable mode (recommended)
pip install -e .

# 2. Generate data and establish baseline
python -m autoresearch_lapsation.prepare

# 3. Run baseline training
python -m autoresearch_lapsation.train

# 4. Launch autonomous research loop
#    Point your AI agent at program.md and let it run
```
