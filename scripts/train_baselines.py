import hashlib
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import evaluate_baselines
from src.models.baselines import Baselines


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    config = json.loads((ROOT / "configs/default.json").read_text())
    processed = ROOT / "data/processed"
    train = pd.read_csv(processed / "train.csv")
    validation = pd.read_csv(processed / "validation.csv")
    assert not set(train.interaction_id) & set(validation.interaction_id)
    parameters = {"regularization": 10.0, "iterations": 20, "threshold": config["relevance_threshold"]}
    start = perf_counter()
    model = Baselines().fit(train, **parameters)
    elapsed = perf_counter() - start
    directory = ROOT / "models/baselines_train"
    directory.mkdir(parents=True, exist_ok=True)
    model.save(directory / "model.npz")
    metadata = {"schema_version": 1, "fit_split": "train", "evaluation_split": "validation", "fit_rows": len(train), "parameters": parameters, "fit_seconds_combined": elapsed, "seed": config["seed"], "train_sha256": sha(processed / "train.csv"), "manifest_sha256": sha(processed / "split_manifest.csv"), "model_sha256": sha(directory / "model.npz")}
    (directory / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    loaded = Baselines.load(directory / "model.npz")
    summary, per_user, cohort = evaluate_baselines(loaded, train, validation, config["k_values"], config["relevance_threshold"])
    output = ROOT / "results/phase2"
    output.mkdir(parents=True, exist_ok=True)
    report = {"status": "PASS", "evaluation_split": "validation", "test_accessed": False, "catalog": "all train movies minus user's train history", "cohort": cohort, "metadata": metadata, "hardware": {"platform": platform.platform(), "cpu": platform.processor()}, "metrics": summary, "limitations": ["Bias-only adds a constant user bias to every candidate; its ranking is not personalized except seen-item exclusion", "Observed positive labels are incomplete; unobserved movies are not necessarily disliked", "Latency includes candidate masking and sorting; excludes model loading"]}
    (output / "validation_report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    pd.DataFrame(summary).to_csv(output / "validation_metrics.csv", index=False)
    per_user.to_csv(output / "per_user_private.csv", index=False)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
