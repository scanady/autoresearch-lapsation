from __future__ import annotations

import math
import sys
import tomllib
import unittest
from pathlib import Path

import pandas as pd

# Ensure tests can import project modules when run from repo root.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

try:
    from insurance_lapse_autoresearch import prepare, train  # noqa: E402
    _IMPORT_ERROR = None
except ModuleNotFoundError as exc:  # pragma: no cover - exercised in constrained envs
    prepare = None
    train = None
    _IMPORT_ERROR = str(exc)


class ProjectConfigurationTests(unittest.TestCase):
    def test_pyproject_dependencies_are_exactly_pinned(self) -> None:
        pyproject = ROOT / "pyproject.toml"
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        dependencies = data["project"]["dependencies"]
        for dependency in dependencies:
            self.assertIn("==", dependency)


@unittest.skipIf(train is None or prepare is None, f"Project deps unavailable: {_IMPORT_ERROR}")
class TrainUtilitiesTests(unittest.TestCase):
    def test_latest_best_metric_empty_results(self) -> None:
        self.assertTrue(math.isinf(train.latest_best_metric([])))
        self.assertLess(train.latest_best_metric([]), 0)

    def test_latest_best_metric_uses_keep_results(self) -> None:
        results = [
            {"primary_metric": 0.61, "status": "discard"},
            {"primary_metric": 0.73, "status": "keep"},
            {"primary_metric": 0.69, "status": "keep"},
        ]
        self.assertEqual(train.latest_best_metric(results), 0.73)

    def test_latest_best_metric_falls_back_to_non_crash(self) -> None:
        results = [
            {"primary_metric": 0.0, "status": "crash"},
            {"primary_metric": 0.68, "status": "discard"},
        ]
        self.assertEqual(train.latest_best_metric(results), 0.68)

    def test_build_model_supported_families(self) -> None:
        hgb = train.build_model("hist_gradient_boosting", random_seed=42)
        rf = train.build_model("random_forest", random_seed=42)
        et = train.build_model("extra_trees", random_seed=42)

        self.assertEqual(type(hgb).__name__, "HistGradientBoostingClassifier")
        self.assertEqual(type(rf).__name__, "RandomForestClassifier")
        self.assertEqual(type(et).__name__, "ExtraTreesClassifier")

    def test_build_model_raises_for_unknown_family(self) -> None:
        with self.assertRaises(ValueError):
            train.build_model("unsupported", random_seed=42)

    def test_maybe_subsample_returns_full_frame_when_fraction_is_one(self) -> None:
        frame = pd.DataFrame({
            "target_lapse": [0, 1, 0, 1],
            "value": [10, 11, 12, 13],
        })
        sampled = train.maybe_subsample_train_frame(frame, "target_lapse")
        self.assertIs(sampled, frame)

    def test_maybe_subsample_uses_configured_fraction(self) -> None:
        original_fraction = train.EXPERIMENT_CONFIG["train_fraction"]
        try:
            train.EXPERIMENT_CONFIG["train_fraction"] = 0.5
            frame = pd.DataFrame(
                {
                    "target_lapse": [0, 1] * 10,
                    "value": list(range(20)),
                }
            )
            sampled = train.maybe_subsample_train_frame(frame, "target_lapse")
            self.assertEqual(len(sampled), 10)
            self.assertCountEqual(sampled.columns.tolist(), frame.columns.tolist())
        finally:
            train.EXPERIMENT_CONFIG["train_fraction"] = original_fraction


@unittest.skipIf(prepare is None, f"Project deps unavailable: {_IMPORT_ERROR}")
class MetricsTests(unittest.TestCase):
    def test_evaluate_predictions_perfect_scores(self) -> None:
        y_true = [0, 0, 1, 1]
        y_score = [0.01, 0.02, 0.98, 0.99]

        metrics = prepare.evaluate_predictions(y_true, y_score)

        self.assertAlmostEqual(metrics["auc_roc"], 1.0, places=12)
        self.assertAlmostEqual(metrics["precision_at_top_decile"], 1.0, places=12)
        self.assertAlmostEqual(metrics["primary_metric"], 1.0, places=12)


if __name__ == "__main__":
    unittest.main()
