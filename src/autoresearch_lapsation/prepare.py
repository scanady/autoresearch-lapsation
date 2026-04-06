"""
prepare.py — Fixed Data Pipeline & Evaluation Harness
Life Insurance Lapsation Prediction Autoresearch

This file is READ-ONLY to the autonomous agent.
It contains: synthetic data generation, preprocessing, data loading, and evaluation.
"""

import os
import json
import hashlib
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import log_loss, roc_auc_score, brier_score_loss
from pathlib import Path

# Project root allows package execution from any working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# ============================================================
# FIXED CONSTANTS — Do not modify across experiments
# ============================================================
TIME_BUDGET_SECONDS = 180       # 3-minute training budget per experiment
N_SAMPLES = 100_000             # Total dataset size
TRAIN_RATIO = 0.9               # 90% train, 10% validation
SEED = 42                       # Global random seed
DATA_DIR = PROJECT_ROOT / "data"  # Local data cache
BATCH_SIZE_EVAL = 2048          # Eval batch size (fixed for fair timing)
N_CALIBRATION_BINS = 10         # Bins for ECE calculation
LAPSE_RATE_TARGET = 0.07        # Target ~7% lapse rate

# Feature definitions — these define the schema
CATEGORICAL_FEATURES = [
    "gender", "marital_status", "education_level",
    "product_type", "payment_frequency"
]
NUMERIC_FEATURES = [
    "age", "income", "premium_amount", "sum_assured",
    "policy_duration_years", "payments_made", "policy_age_months",
    "missed_payments_last_12m", "late_payments_last_12m", "avg_days_late",
    "customer_service_calls_12m", "digital_logins_12m", "claims_filed",
    "last_interaction_days", "premium_to_income_ratio", "payment_ratio",
    "engagement_score"
]
ALL_FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
TARGET = "lapsed"


# ============================================================
# SYNTHETIC DATA GENERATION
# ============================================================

def generate_synthetic_data(n_samples: int, seed: int) -> pd.DataFrame:
    """
    Generate realistic synthetic life insurance customer data.
    Correlations between features and lapsation are modeled after
    industry research on lapse drivers.
    """
    rng = np.random.RandomState(seed)

    # --- Demographics ---
    age = rng.normal(42, 12, n_samples).clip(18, 80).astype(int)
    gender = rng.choice(["M", "F"], n_samples, p=[0.55, 0.45])
    marital_status = rng.choice(
        ["single", "married", "divorced", "widowed"], n_samples,
        p=[0.25, 0.50, 0.15, 0.10]
    )
    income = np.exp(rng.normal(10.9, 0.6, n_samples)).clip(15_000, 500_000)  # log-normal, median ~55K
    education_level = rng.choice(
        ["high_school", "bachelors", "masters", "doctorate"], n_samples,
        p=[0.35, 0.40, 0.20, 0.05]
    )

    # --- Policy Details ---
    product_type = rng.choice(
        ["term", "whole_life", "universal", "variable"], n_samples,
        p=[0.45, 0.25, 0.20, 0.10]
    )
    # Premium correlates with income and product type
    base_premium = income * rng.uniform(0.02, 0.08, n_samples)
    product_factor = np.where(
        np.isin(product_type, ["whole_life", "universal"]), 1.5,
        np.where(product_type == "variable", 1.3, 1.0)
    )
    premium_amount = (base_premium * product_factor).clip(200, 50_000)
    sum_assured = premium_amount * rng.uniform(15, 40, n_samples)
    policy_duration_years = rng.choice([10, 15, 20, 25, 30], n_samples, p=[0.15, 0.25, 0.30, 0.20, 0.10])
    payment_frequency = rng.choice(
        ["monthly", "quarterly", "semi_annual", "annual"], n_samples,
        p=[0.50, 0.20, 0.15, 0.15]
    )

    # --- Policy Age & Payment History ---
    policy_age_months = (rng.exponential(36, n_samples) + 1).clip(1, 360).astype(int)
    freq_multiplier = np.where(
        payment_frequency == "monthly", 12,
        np.where(payment_frequency == "quarterly", 4,
        np.where(payment_frequency == "semi_annual", 2, 1))
    )
    expected_payments = (policy_age_months / 12.0 * freq_multiplier).astype(int).clip(1, None)
    payments_made = (expected_payments * rng.uniform(0.85, 1.0, n_samples)).astype(int).clip(0, None)
    payment_ratio = np.where(expected_payments > 0, payments_made / expected_payments, 1.0)

    # Missed/late payments — correlated with income and age
    income_stress = 1.0 - np.clip((income - 30_000) / 100_000, 0, 0.8)
    age_stress = np.clip((35 - age) / 20.0, 0, 0.8)
    stress = (income_stress + age_stress) / 2
    missed_payments_last_12m = rng.poisson(stress * 2, n_samples).clip(0, 12)
    late_payments_last_12m = rng.poisson(stress * 3, n_samples).clip(0, 12)
    avg_days_late = np.where(
        late_payments_last_12m > 0,
        rng.exponential(15, n_samples) * (1 + stress),
        0
    ).clip(0, 180)

    # --- Engagement ---
    customer_service_calls_12m = rng.poisson(1.5, n_samples).clip(0, 20)
    digital_logins_12m = rng.poisson(8, n_samples).clip(0, 100)
    claims_filed = rng.poisson(0.1, n_samples).clip(0, 5)
    last_interaction_days = rng.exponential(60, n_samples).clip(0, 730).astype(int)

    # --- Derived Features ---
    annual_premium = premium_amount * freq_multiplier
    premium_to_income_ratio = np.where(income > 0, annual_premium / income, 0).clip(0, 1)
    engagement_score = (
        np.clip(digital_logins_12m / 20, 0, 1) * 0.4
        + np.clip(customer_service_calls_12m / 5, 0, 1) * 0.3
        + np.clip(1 - last_interaction_days / 365, 0, 1) * 0.3
    )

    # ============================================================
    # LAPSATION MODEL (ground truth)
    # ============================================================
    # Logistic model with realistic coefficient signs
    logit = (
        -3.5                                                    # intercept (controls base rate)
        - 0.02 * (age - 42)                                    # younger -> more likely to lapse
        + 0.8 * np.where(marital_status == "single", 1, 0)     # single -> higher lapse
        - 0.5 * np.log(income / 50_000)                        # lower income -> higher lapse
        + 2.0 * premium_to_income_ratio                        # premium burden -> higher lapse
        + 0.6 * np.where(product_type == "term", 1, 0)         # term -> higher lapse than permanent
        - 0.3 * np.where(product_type == "whole_life", 1, 0)   # whole life -> lower lapse
        + 0.4 * missed_payments_last_12m                       # missed payments -> strong signal
        + 0.15 * late_payments_last_12m                        # late payments -> moderate signal
        + 0.01 * avg_days_late                                 # how late -> moderate signal
        - 1.5 * payment_ratio                                  # consistent payments -> much lower lapse
        - 1.2 * engagement_score                               # engaged customers -> much lower lapse
        + 0.003 * last_interaction_days                        # dormant customers -> higher lapse
        # Policy age effect: spike in years 1-3, then decreasing
        + 0.8 * np.exp(-0.05 * policy_age_months)
        # Noise
        + rng.normal(0, 0.5, n_samples)
    )
    lapse_probability = 1 / (1 + np.exp(-logit))
    lapsed = rng.binomial(1, lapse_probability)

    df = pd.DataFrame({
        "age": age, "gender": gender, "marital_status": marital_status,
        "income": income, "education_level": education_level,
        "product_type": product_type, "premium_amount": premium_amount,
        "sum_assured": sum_assured, "policy_duration_years": policy_duration_years,
        "payment_frequency": payment_frequency,
        "payments_made": payments_made, "policy_age_months": policy_age_months,
        "missed_payments_last_12m": missed_payments_last_12m,
        "late_payments_last_12m": late_payments_last_12m,
        "avg_days_late": avg_days_late,
        "customer_service_calls_12m": customer_service_calls_12m,
        "digital_logins_12m": digital_logins_12m,
        "claims_filed": claims_filed,
        "last_interaction_days": last_interaction_days,
        "premium_to_income_ratio": premium_to_income_ratio,
        "payment_ratio": payment_ratio,
        "engagement_score": engagement_score,
        "lapsed": lapsed,
    })

    return df


# ============================================================
# PREPROCESSING
# ============================================================

class LapsationPreprocessor:
    """Encode categoricals and scale numerics. Fitted on training data only."""

    def __init__(self):
        self.label_encoders: dict[str, LabelEncoder] = {}
        self.scaler = StandardScaler()
        self.fitted = False
        self.n_features = 0
        self.feature_names: list[str] = []

    def fit(self, df: pd.DataFrame):
        for col in CATEGORICAL_FEATURES:
            le = LabelEncoder()
            le.fit(df[col])
            self.label_encoders[col] = le

        numeric_data = df[NUMERIC_FEATURES].values
        self.scaler.fit(numeric_data)
        self.n_features = len(CATEGORICAL_FEATURES) + len(NUMERIC_FEATURES)
        self.feature_names = CATEGORICAL_FEATURES + NUMERIC_FEATURES
        self.fitted = True
        return self

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("Call fit() first")

        cat_encoded = np.column_stack([
            self.label_encoders[col].transform(df[col])
            for col in CATEGORICAL_FEATURES
        ]).astype(np.float32)

        num_scaled = self.scaler.transform(
            df[NUMERIC_FEATURES].values
        ).astype(np.float32)

        return np.hstack([cat_encoded, num_scaled])

    def save(self, path: Path):
        """Save preprocessor state."""
        state = {
            "label_encoders": {
                col: le.classes_.tolist()
                for col, le in self.label_encoders.items()
            },
            "scaler_mean": self.scaler.mean_.tolist(),
            "scaler_scale": self.scaler.scale_.tolist(),
            "n_features": self.n_features,
            "feature_names": self.feature_names,
        }
        with open(path, "w") as f:
            json.dump(state, f, indent=2)

    def load(self, path: Path):
        """Load preprocessor state."""
        with open(path, "r") as f:
            state = json.load(f)
        for col in CATEGORICAL_FEATURES:
            le = LabelEncoder()
            le.classes_ = np.array(state["label_encoders"][col])
            self.label_encoders[col] = le
        self.scaler.mean_ = np.array(state["scaler_mean"])
        self.scaler.scale_ = np.array(state["scaler_scale"])
        self.scaler.var_ = self.scaler.scale_ ** 2
        self.scaler.n_features_in_ = len(NUMERIC_FEATURES)
        self.n_features = state["n_features"]
        self.feature_names = state["feature_names"]
        self.fitted = True
        return self


# ============================================================
# DATASET & DATALOADER
# ============================================================

class LapsationDataset(Dataset):
    """PyTorch dataset for lapsation prediction."""

    def __init__(self, features: np.ndarray, labels: np.ndarray):
        self.features = torch.tensor(features, dtype=torch.float32)
        self.labels = torch.tensor(labels, dtype=torch.float32)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, idx):
        return self.features[idx], self.labels[idx]


def get_dataloaders(batch_size_train: int = 512) -> tuple:
    """
    Load preprocessed data and return train/val dataloaders plus metadata.
    Returns: (train_loader, val_loader, n_features, feature_names)
    """
    X_train = np.load(DATA_DIR / "X_train.npy")
    y_train = np.load(DATA_DIR / "y_train.npy")
    X_val = np.load(DATA_DIR / "X_val.npy")
    y_val = np.load(DATA_DIR / "y_val.npy")

    with open(DATA_DIR / "preprocessor.json", "r") as f:
        meta = json.load(f)

    train_ds = LapsationDataset(X_train, y_train)
    val_ds = LapsationDataset(X_val, y_val)

    train_loader = DataLoader(
        train_ds, batch_size=batch_size_train, shuffle=True,
        num_workers=0, pin_memory=True, drop_last=True
    )
    val_loader = DataLoader(
        val_ds, batch_size=BATCH_SIZE_EVAL, shuffle=False,
        num_workers=0, pin_memory=True
    )

    return train_loader, val_loader, meta["n_features"], meta["feature_names"]


# ============================================================
# EVALUATION HARNESS (FIXED — agent cannot modify)
# ============================================================

def evaluate(model, val_loader, device) -> dict:
    """
    Compute primary and secondary metrics on the full validation set.

    Primary metric: Log Loss (lower is better)
    Secondary: AUC-ROC, Brier Score, ECE, top feature importances

    Requirements:
    - Deterministic: dropout disabled via model.eval()
    - Complete: evaluates on ALL validation data
    - Fast: uses torch.no_grad()
    - Returns: dict with all metrics
    """
    model.eval()
    all_probs = []
    all_labels = []

    with torch.no_grad():
        for features, labels in val_loader:
            features = features.to(device)
            probs = model(features).squeeze().cpu().numpy()
            all_probs.append(probs)
            all_labels.append(labels.numpy())

    y_true = np.concatenate(all_labels)
    y_prob = np.concatenate(all_probs)

    # Clip probabilities to avoid log(0)
    y_prob = np.clip(y_prob, 1e-7, 1 - 1e-7)

    # Primary metric
    primary_metric = log_loss(y_true, y_prob)

    # Secondary metrics
    auc_roc = roc_auc_score(y_true, y_prob)
    brier = brier_score_loss(y_true, y_prob)
    ece = _expected_calibration_error(y_true, y_prob, N_CALIBRATION_BINS)

    # Feature importance (gradient-based)
    feature_importance = _compute_feature_importance(model, val_loader, device)

    # Parameter count
    param_count = sum(p.numel() for p in model.parameters())

    # Inference latency (ms per 1000 samples)
    import time
    latency_samples = min(2000, len(y_true))
    dummy_input = torch.randn(latency_samples, next(model.parameters()).shape[-1] if len(list(model.parameters())) > 0 else 22).to(device)
    # Warmup
    with torch.no_grad():
        try:
            # Get actual input size from validation data
            sample_batch = next(iter(val_loader))[0][:latency_samples].to(device)
            model(sample_batch)
            start = time.perf_counter()
            for _ in range(10):
                model(sample_batch)
            elapsed = time.perf_counter() - start
            latency_ms = (elapsed / 10) * (1000 / latency_samples) * 1000
        except Exception:
            latency_ms = -1.0

    return {
        "primary_metric": primary_metric,      # Log Loss — THE number to optimize
        "auc_roc": auc_roc,
        "brier_score": brier,
        "ece": ece,
        "top_features": feature_importance,
        "param_count": param_count,
        "latency_ms_per_1k": round(latency_ms, 2),
    }


def _expected_calibration_error(y_true, y_prob, n_bins=10):
    """Compute Expected Calibration Error."""
    bin_edges = np.linspace(0, 1, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        mask = (y_prob >= bin_edges[i]) & (y_prob < bin_edges[i + 1])
        if mask.sum() == 0:
            continue
        bin_conf = y_prob[mask].mean()
        bin_acc = y_true[mask].mean()
        ece += mask.sum() / len(y_true) * abs(bin_acc - bin_conf)
    return ece


def _compute_feature_importance(model, val_loader, device, top_k=5):
    """
    Compute gradient-based feature importance.
    Returns top-k feature names and their importance scores.
    """
    model.eval()

    # Load feature names
    with open(DATA_DIR / "preprocessor.json", "r") as f:
        meta = json.load(f)
    feature_names = meta["feature_names"]

    importance = torch.zeros(len(feature_names), device=device)
    total = 0

    for features, labels in val_loader:
        features = features.to(device).requires_grad_(True)
        probs = model(features).squeeze()
        loss = torch.nn.functional.binary_cross_entropy(
            probs, labels.to(device), reduction="sum"
        )
        loss.backward()
        importance += features.grad.abs().sum(dim=0)
        total += features.shape[0]

    importance = (importance / total).cpu().numpy()

    # Top-k features
    top_idx = np.argsort(importance)[::-1][:top_k]
    top_features = [(feature_names[i], round(float(importance[i]), 6)) for i in top_idx]

    return top_features


def print_results(results: dict):
    """Pretty-print evaluation results."""
    print(f"\n{'='*60}")
    print("  EVALUATION RESULTS")
    print(f"{'='*60}")
    print(f"  primary_metric (log_loss): {results['primary_metric']:.6f}")
    print(f"  auc_roc:                   {results['auc_roc']:.6f}")
    print(f"  brier_score:               {results['brier_score']:.6f}")
    print(f"  ece:                        {results['ece']:.6f}")
    print(f"  param_count:               {results['param_count']:,}")
    print(f"  latency_ms_per_1k:         {results['latency_ms_per_1k']:.2f}")
    print(f"  top_features:              {results['top_features']}")
    print(f"{'='*60}\n")


# ============================================================
# DATA PREPARATION ENTRY POINT
# ============================================================

def prepare():
    """Generate synthetic data, preprocess, and save to disk."""
    print("=" * 60)
    print("  PREPARING LAPSATION PREDICTION DATA")
    print("=" * 60)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Check if already prepared
    if (DATA_DIR / "X_train.npy").exists():
        print("Data already prepared. Delete data/ to regenerate.")
        return

    # Generate synthetic data
    print(f"Generating {N_SAMPLES:,} synthetic customers (seed={SEED})...")
    df = generate_synthetic_data(N_SAMPLES, SEED)
    print(f"  Lapse rate: {df['lapsed'].mean():.3%}")
    print(f"  Features: {len(ALL_FEATURES)}")

    # Split
    n_train = int(N_SAMPLES * TRAIN_RATIO)
    df_train = df.iloc[:n_train].copy()
    df_val = df.iloc[n_train:].copy()
    print(f"  Train: {len(df_train):,} | Val: {len(df_val):,}")

    # Preprocess
    print("Fitting preprocessor on training data...")
    preprocessor = LapsationPreprocessor()
    preprocessor.fit(df_train)

    X_train = preprocessor.transform(df_train)
    y_train = df_train[TARGET].values.astype(np.float32)
    X_val = preprocessor.transform(df_val)
    y_val = df_val[TARGET].values.astype(np.float32)

    # Save
    np.save(DATA_DIR / "X_train.npy", X_train)
    np.save(DATA_DIR / "y_train.npy", y_train)
    np.save(DATA_DIR / "X_val.npy", X_val)
    np.save(DATA_DIR / "y_val.npy", y_val)
    preprocessor.save(DATA_DIR / "preprocessor.json")

    # Save raw data for inspection
    df_train.to_parquet(DATA_DIR / "train_raw.parquet", index=False)
    df_val.to_parquet(DATA_DIR / "val_raw.parquet", index=False)

    # Verify determinism
    checksum = hashlib.md5(X_val.tobytes()).hexdigest()
    with open(DATA_DIR / "checksum.txt", "w") as f:
        f.write(checksum)
    print(f"  Validation checksum: {checksum}")

    print("\nData preparation complete.")
    print(f"  Saved to: {DATA_DIR.resolve()}")
    print(f"  n_features: {preprocessor.n_features}")
    print(f"  Feature names: {preprocessor.feature_names}")


if __name__ == "__main__":
    prepare()
