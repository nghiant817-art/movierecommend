import json
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.train_baselines import sha
from src.evaluation import evaluate_baselines
from src.models.item_cf import ItemCF


def main():
    config = json.loads((ROOT / "configs/default.json").read_text())
    processed = ROOT / "data/processed"
    train = pd.read_csv(processed / "train.csv")
    validation = pd.read_csv(processed / "validation.csv")
    assert not set(train.interaction_id) & set(validation.interaction_id)
    output = ROOT / "results/phase3"
    output.mkdir(parents=True, exist_ok=True)
    grid = [(k, s) for k in config["cf"]["neighbors"] for s in config["cf"]["shrinkage"]]
    trials, best, best_key, best_records = [], None, None, None
    for neighbors, shrinkage in grid:
        parameters = dict(neighbors=neighbors, shrinkage=shrinkage, min_common=config["cf"]["min_common"])
        start = perf_counter()
        model = ItemCF().fit(train, **parameters)
        seconds = perf_counter() - start
        summary, records, cohort = evaluate_baselines(model, train, validation, config["k_values"], config["relevance_threshold"], methods=("Item-CF",))
        row = {**parameters, **summary[0], "fit_seconds": seconds, "similarity_edges": model.similarity.nnz}
        trials.append(row)
        print(json.dumps(row), flush=True)
        key = (row["recall@10"], -row["rmse_warm"], -(neighbors or len(model.movies)), -shrinkage)
        if best_key is None or key > best_key:
            best, best_key, best_records, selected = model, key, records, row
        if len(trials) == 6 and any(r["fallback_rate"] > config["cf"]["extra_all_neighbors_if_fallback_gt"] for r in trials):
            grid.extend((None, s) for s in config["cf"]["shrinkage"])
    bundle = ROOT / "models/item_cf_train"
    bundle.mkdir(parents=True, exist_ok=True)
    best.save(bundle / "model.npz")
    restored = ItemCF.load(bundle / "model.npz")
    np.testing.assert_allclose(best.predict(validation.user_id, validation.movie_id), restored.predict(validation.user_id, validation.movie_id), atol=1e-12, rtol=0)
    metadata = {"fit_split": "train", "evaluation_split": "validation", "fit_rows": len(train), "selection_metric": "recall@10", "tie_break": "lower warm RMSE, fewer neighbors, lower shrinkage", "parameters": {k: selected[k] for k in ["neighbors", "shrinkage", "min_common"]}, "train_sha256": sha(processed / "train.csv"), "validation_sha256": sha(processed / "validation.csv"), "manifest_sha256": sha(processed / "split_manifest.csv"), "model_sha256": sha(bundle / "model.npz"), "save_load_parity": "PASS atol=1e-12"}
    (bundle / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    baseline_report = json.loads((ROOT / "results/phase2/validation_report.json").read_text())
    assert baseline_report["metadata"]["train_sha256"] == metadata["train_sha256"]
    assert baseline_report["cohort"] == cohort
    report = {"status": "PASS", "evaluation_split": "validation", "test_accessed": False, "cohort": cohort, "metadata": metadata, "metrics": baseline_report["metrics"] + [selected], "trials": trials, "limitations": ["Validation was used for model selection; these are not independent test results", "Cosine uses full observed-residual item norms; missing entries contribute no residual", "Fallback rate counts zero similarity support on all validation ratings", "Cold-start session interface has no quantitative cold-start benchmark yet"]}
    (output / "validation_report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    pd.DataFrame(report["metrics"]).to_csv(output / "validation_metrics.csv", index=False)
    pd.DataFrame(trials).to_csv(output / "tuning.csv", index=False)
    best_records.to_csv(output / "per_user_private.csv", index=False)
    print("Selected: " + json.dumps(selected), flush=True)


if __name__ == "__main__":
    main()
