"""
train.py — Baseline Model & Training Loop
Life Insurance Lapsation Prediction Autoresearch

This is the SINGLE FILE the autonomous agent modifies.
Everything here is fair game: model architecture, optimizer, hyperparameters,
training loop, regularization, feature engineering within the model.

The agent MUST NOT modify prepare.py or the evaluation function.
"""

import time
import torch
import torch.nn as nn
import torch.nn.functional as F

# Import fixed infrastructure from prepare.py
from .prepare import (
    get_dataloaders,
    evaluate,
    print_results,
    TIME_BUDGET_SECONDS,
    SEED,
)

# ============================================================
# CONFIGURATION — Agent can modify all of these
# ============================================================
BATCH_SIZE_TRAIN = 512
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-4
DROPOUT = 0.3
HIDDEN_DIMS = [256, 128, 64]       # MLP layer sizes
USE_BATCH_NORM = True
USE_RESIDUAL = True
LR_SCHEDULE = "cosine"              # "cosine" | "step" | "none"
POS_WEIGHT = 1.0                    # Weight for positive class (lapse) in loss
GRAD_CLIP = 1.0                     # Max gradient norm


# ============================================================
# MODEL — Agent can modify architecture entirely
# ============================================================

class ResidualBlock(nn.Module):
    """Residual MLP block with optional batch norm and dropout."""

    def __init__(self, dim_in, dim_out, dropout=0.3, use_bn=True):
        super().__init__()
        self.fc = nn.Linear(dim_in, dim_out)
        self.bn = nn.BatchNorm1d(dim_out) if use_bn else nn.Identity()
        self.dropout = nn.Dropout(dropout)
        self.residual = nn.Linear(dim_in, dim_out) if dim_in != dim_out else nn.Identity()

    def forward(self, x):
        residual = self.residual(x)
        out = self.fc(x)
        out = self.bn(out)
        out = F.relu(out)
        out = self.dropout(out)
        return out + residual


class LapsationModel(nn.Module):
    """
    Baseline: MLP with residual connections.

    - Interpretable (gradient-based feature importance works directly)
    - Strong tabular baseline
    - Residual connections smooth gradient flow
    - Batch norm stabilizes training

    The agent is free to replace this with any architecture:
    FT-Transformer, TabNet, wider/deeper MLP, attention-based, etc.
    The only requirement is:
    - Input: (batch, n_features) float tensor
    - Output: (batch,) float tensor of probabilities in [0, 1]
    """

    def __init__(self, n_features: int):
        super().__init__()
        layers = []
        prev_dim = n_features

        for hidden_dim in HIDDEN_DIMS:
            if USE_RESIDUAL:
                layers.append(ResidualBlock(prev_dim, hidden_dim, DROPOUT, USE_BATCH_NORM))
            else:
                layers.append(nn.Linear(prev_dim, hidden_dim))
                if USE_BATCH_NORM:
                    layers.append(nn.BatchNorm1d(hidden_dim))
                layers.append(nn.ReLU())
                layers.append(nn.Dropout(DROPOUT))
            prev_dim = hidden_dim

        self.backbone = nn.Sequential(*layers)
        self.head = nn.Linear(prev_dim, 1)

    def forward(self, x):
        h = self.backbone(x)
        return torch.sigmoid(self.head(h)).squeeze(-1)


# ============================================================
# TRAINING LOOP — Agent can modify optimizer, schedule, etc.
# ============================================================

def train():
    """
    Train the model within the fixed time budget.
    Outputs the primary metric for the experiment log.
    """
    # Reproducibility
    torch.manual_seed(SEED)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(SEED)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")

    # Data
    train_loader, val_loader, n_features, feature_names = get_dataloaders(
        batch_size_train=BATCH_SIZE_TRAIN
    )
    print(f"Features: {n_features} | Train batches: {len(train_loader)} | Val batches: {len(val_loader)}")

    # Model
    model = LapsationModel(n_features).to(device)
    param_count = sum(p.numel() for p in model.parameters())
    print(f"Model parameters: {param_count:,}")

    # Optimizer
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY,
    )

    # Learning rate schedule
    total_steps = len(train_loader) * 100  # upper bound on steps
    if LR_SCHEDULE == "cosine":
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=total_steps, eta_min=LEARNING_RATE * 0.01
        )
    elif LR_SCHEDULE == "step":
        scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=10, gamma=0.5)
    else:
        scheduler = None

    # Loss
    pos_weight = torch.tensor([POS_WEIGHT], device=device)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    # Training
    start_time = time.time()
    epoch = 0
    best_metric = float("inf")

    print(f"\nTraining (budget: {TIME_BUDGET_SECONDS}s)...")
    print("-" * 50)

    while True:
        elapsed = time.time() - start_time
        if elapsed >= TIME_BUDGET_SECONDS:
            break

        epoch += 1
        model.train()
        epoch_loss = 0.0
        n_batches = 0

        for features, labels in train_loader:
            # Check time budget mid-epoch
            if time.time() - start_time >= TIME_BUDGET_SECONDS:
                break

            features = features.to(device)
            labels = labels.to(device)

            optimizer.zero_grad()

            # Forward — use raw logits for BCEWithLogitsLoss
            h = model.backbone(features)
            logits = model.head(h).squeeze(-1)
            loss = criterion(logits, labels)

            # Backward
            loss.backward()
            if GRAD_CLIP > 0:
                nn.utils.clip_grad_norm_(model.parameters(), GRAD_CLIP)
            optimizer.step()

            if scheduler and LR_SCHEDULE == "cosine":
                scheduler.step()

            epoch_loss += loss.item()
            n_batches += 1

        if scheduler and LR_SCHEDULE == "step":
            scheduler.step()

        avg_loss = epoch_loss / max(n_batches, 1)
        elapsed = time.time() - start_time

        # Quick eval every 5 epochs
        if epoch % 5 == 0 or elapsed >= TIME_BUDGET_SECONDS:
            results = evaluate(model, val_loader, device)
            metric = results["primary_metric"]
            marker = " *" if metric < best_metric else ""
            if metric < best_metric:
                best_metric = metric
            print(
                f"  Epoch {epoch:3d} | loss={avg_loss:.6f} | "
                f"log_loss={metric:.6f} | auc={results['auc_roc']:.4f} | "
                f"time={elapsed:.0f}s{marker}"
            )
        else:
            print(f"  Epoch {epoch:3d} | loss={avg_loss:.6f} | time={elapsed:.0f}s")

    # Final evaluation
    print("\n" + "=" * 50)
    print("FINAL EVALUATION")
    results = evaluate(model, val_loader, device)
    print_results(results)

    # Track peak memory
    if torch.cuda.is_available():
        peak_mem_mb = torch.cuda.max_memory_allocated() / 1024 / 1024
    else:
        import resource
        peak_mem_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024

    # Print machine-readable output for the agent
    print(f"primary_metric: {results['primary_metric']:.6f}")
    print(f"auc_roc: {results['auc_roc']:.6f}")
    print(f"brier_score: {results['brier_score']:.6f}")
    print(f"ece: {results['ece']:.6f}")
    print(f"peak_memory_mb: {peak_mem_mb:.1f}")
    print(f"param_count: {results['param_count']}")
    print(f"latency_ms_per_1k: {results['latency_ms_per_1k']}")
    print(f"top_features: {results['top_features']}")
    print(f"epochs: {epoch}")
    print(f"wall_time: {time.time() - start_time:.1f}")

    return results


if __name__ == "__main__":
    train()
