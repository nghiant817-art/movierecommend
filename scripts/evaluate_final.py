import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.train_baselines import sha
from src.evaluation import evaluate_baselines, ranking_cohort
from src.models.baselines import Baselines
from src.models.item_cf import ItemCF
from src.models.mf import MatrixFactorization


def freeze():
    path = ROOT / "configs/final_locked.json"
    if path.exists():
        locked = json.loads(path.read_text())
        for name, expected in locked["sources_sha256"].items():
            if sha(ROOT / name) != expected:
                raise ValueError(f"Locked source changed: {name}; do not retune using test")
        return locked
    defaults = json.loads((ROOT / "configs/default.json").read_text())
    cf = json.loads((ROOT / "models/item_cf_train/metadata.json").read_text())
    mf = json.loads((ROOT / "models/mf_train/metadata.json").read_text())
    baseline = json.loads((ROOT / "models/baselines_train/metadata.json").read_text())
    sources = ["configs/default.json", "data/processed/train.csv", "data/processed/validation.csv", "data/processed/split_manifest.csv", "models/baselines_train/metadata.json", "models/item_cf_train/metadata.json", "models/mf_train/metadata.json", "src/models/baselines.py", "src/models/item_cf.py", "src/models/mf.py", "src/models/mf_training.py", "src/evaluation.py", "scripts/evaluate_final.py"]
    locked = {"locked_at_utc": datetime.now(timezone.utc).isoformat(), "test_metrics_seen_before_lock": False, "seed": defaults["seed"], "relevance_threshold": defaults["relevance_threshold"], "k_values": defaults["k_values"], "catalog": "all refit items minus train+validation history", "baseline": baseline["parameters"], "cf": cf["parameters"], "mf": {**mf["parameters"], "learning_rate": mf["learning_rate"], "batch_size": mf["batch_size"], "optimizer": mf["optimizer"], "regularization": mf["regularization"]}, "selection": "validation recall@10; tie-break warm RMSE", "refit": "from scratch on train+validation; MF fixed best_epoch, no early stopping", "sources_sha256": {name: sha(ROOT / name) for name in sources}}
    path.write_text(json.dumps(locked, indent=2), encoding="utf-8")
    return locked


def main():
    output = ROOT / "results/phase5"
    output.mkdir(parents=True, exist_ok=True)
    locked = freeze()
    lock_path = ROOT / "configs/final_locked.json"
    if (output / "test_report.json").exists():
        report = json.loads((output / "test_report.json").read_text())
        if report["metadata"]["locked_config_sha256"] != sha(lock_path):
            raise ValueError("Final lock differs from completed evaluation")
        print("Final evaluation already exists; no retraining or test re-evaluation performed.")
        return
    print("Configuration locked before refitting and reading test.csv", flush=True)
    processed = ROOT / "data/processed"
    train = pd.read_csv(processed / "train.csv")
    validation = pd.read_csv(processed / "validation.csv")
    assert not set(train.interaction_id) & set(validation.interaction_id)
    fit = pd.concat([train, validation], ignore_index=True).sort_values(["user_id", "timestamp", "movie_id", "interaction_id"]).reset_index(drop=True)
    assert not fit.duplicated(["user_id", "movie_id"]).any()
    fit.to_csv(processed / "train_validation.csv", index=False)
    bundle = ROOT / "models/final"
    bundle.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    baseline = Baselines().fit(fit, **locked["baseline"])
    baseline_seconds = perf_counter() - start
    baseline.save(bundle / "baselines.npz")
    start = perf_counter()
    cf = ItemCF().fit(fit, **locked["cf"])
    cf_seconds = perf_counter() - start
    cf.save(bundle / "item_cf.npz")
    print(f"Refit baseline/CF complete on {len(fit)} ratings. Training MF for fixed {locked['mf']['best_epoch']} epochs.", flush=True)
    import tensorflow as tf
    from src.models.mf_training import TFRSMatrixFactorization

    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_intra_op_parallelism_threads(2)
    tf.config.threading.set_inter_op_parallelism_threads(2)
    tf.config.experimental.enable_op_determinism()
    tf.keras.utils.set_random_seed(locked["seed"])
    parameters = locked["mf"]
    features = {"user": fit.user_id.map(baseline.user_index).to_numpy(np.int32), "movie": fit.movie_id.map(baseline.movie_index).to_numpy(np.int32), "rating": fit.rating.to_numpy(np.float32)}
    tf_model = TFRSMatrixFactorization(len(baseline.users), len(baseline.movies), parameters["dimension"], baseline.mean, parameters["l2"])
    tf_model.compile(optimizer=tf.keras.optimizers.Adam(parameters["learning_rate"]))
    options = tf.data.Options()
    options.threading.private_threadpool_size = 2
    dataset = tf.data.Dataset.from_tensor_slices(features).shuffle(len(fit), seed=locked["seed"], reshuffle_each_iteration=True).batch(parameters["batch_size"]).with_options(options)
    start = perf_counter()
    history = tf_model.fit(dataset, epochs=parameters["best_epoch"], verbose=0)
    mf_seconds = perf_counter() - start
    mf = tf_model.export(baseline)
    tf_predictions = tf_model(features).numpy()
    np_predictions = mf.predict(fit.user_id, fit.movie_id)
    np.testing.assert_allclose(np_predictions, tf_predictions, atol=1e-5, rtol=0)
    mf.save(bundle / "mf.npz")
    (output / "refit_learning_curve.json").write_text(json.dumps(history.history, indent=2), encoding="utf-8")
    loaded_baseline = Baselines.load(bundle / "baselines.npz")
    loaded_cf = ItemCF.load(bundle / "item_cf.npz")
    loaded_mf = MatrixFactorization.load(bundle / "mf.npz")
    for before, after in [(baseline, loaded_baseline), (cf, loaded_cf), (mf, loaded_mf)]:
        np.testing.assert_allclose(before.predict(fit.user_id, fit.movie_id), after.predict(fit.user_id, fit.movie_id), atol=1e-12, rtol=0)
    refit_completed = datetime.now(timezone.utc).isoformat()
    metadata = {"fit_split": "train+validation", "fit_rows": len(fit), "evaluation_split": "test", "locked_config_sha256": sha(lock_path), "fit_sha256": sha(processed / "train_validation.csv"), "model_sha256": {name: sha(bundle / name) for name in ["baselines.npz", "item_cf.npz", "mf.npz"]}, "refit_completed_at_utc": refit_completed, "fit_seconds": {"baseline_combined": baseline_seconds, "Item-CF": cf_seconds, "MF": mf_seconds}, "tf_numpy_max_abs_error": float(np.max(np.abs(np_predictions - tf_predictions))), "save_load_parity": "PASS all models atol=1e-12", "cpu_only": not tf.config.get_visible_devices("GPU"), "threads_intra_inter": [2, 2], "platform": platform.platform(), "tensorflow_version": tf.__version__}
    (bundle / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print("All refits and export checks passed. Reading held-out test for final evaluation.", flush=True)
    opened = datetime.now(timezone.utc).isoformat()
    test = pd.read_csv(processed / "test.csv")
    assert not set(fit.interaction_id) & set(test.interaction_id)
    assert len(fit) + len(test) == 100000
    metrics, records = [], []
    common_cohort = None
    for model, methods in [(loaded_baseline, ("Popularity", "Bias-only")), (loaded_cf, ("Item-CF",)), (loaded_mf, ("MF",))]:
        summary, per_user, cohort = evaluate_baselines(model, fit, test, locked["k_values"], locked["relevance_threshold"], methods=methods)
        if common_cohort is not None:
            assert common_cohort == cohort
        common_cohort = cohort
        metrics.extend(summary)
        records.append(per_user)
    ranking_users, seen, _ = ranking_cohort(fit, test, locked["relevance_threshold"], max(locked["k_values"]))
    diagnostics = []
    for model, method in [(loaded_baseline, "Popularity"), (loaded_baseline, "Bias-only"), (loaded_cf, "Item-CF"), (loaded_mf, "MF")]:
        counts, support_counts = [], []
        supported_users = 0
        for user in ranking_users:
            ids, scores = model.recommend(user, seen[user], 20, method)
            assert len(ids) == len(set(ids)) == 20 and not set(ids) & seen[user]
            assert np.isfinite(scores).all()
            indices = [baseline.movie_index[int(i)] for i in ids]
            counts.extend(baseline.count[indices].tolist())
            if method == "Item-CF":
                history_indices = [baseline.movie_index[int(i)] for i in seen[user]]
                neighbors = np.asarray((cf.similarity[indices][:, history_indices] > 0).sum(axis=1)).ravel()
                support_counts.extend(neighbors.tolist())
                supported_users += int(np.any(neighbors > 0))
        diagnostics.append({"model": method, "median_fit_ratings_top20": float(np.median(counts)), "fraction_top20_under_5_fit_ratings": float(np.mean(np.asarray(counts) < 5)), "median_supporting_neighbors": float(np.median(support_counts)) if support_counts else None, "fraction_top20_baseline_fallback": float(np.mean(np.asarray(support_counts) == 0)) if support_counts else None, "users_with_supported_top20": supported_users if support_counts else None})
    report = {"status": "PASS", "evaluation_split": "test", "test_opened_at_utc": opened, "test_sha256": sha(processed / "test.csv"), "test_used_for_tuning": False, "metadata": metadata, "locked_parameters": locked, "cohort": common_cohort, "metrics": metrics, "diagnostics": diagnostics, "limitations": ["Single seed 42; no uncertainty estimate", "Per-user temporal split with timestamp ties; not a strict global future simulation", "Ranking uses observed positives only; unobserved items are not necessarily disliked", "New-user demo has no separate cold-start benchmark", "MF predicts unknown IDs via regularized Bias-only; CF fallback includes lack of neighbor support", "Validation and test metrics are on different data/catalogs and are not directly interchangeable"]}
    pd.DataFrame(metrics).to_csv(output / "test_metrics.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(output / "diagnostics.csv", index=False)
    pd.concat(records, ignore_index=True).to_csv(output / "per_user_private.csv", index=False)
    (output / "test_report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps({"cohort": common_cohort, "metrics": metrics, "diagnostics": diagnostics}, indent=2), flush=True)


if __name__ == "__main__":
    main()
