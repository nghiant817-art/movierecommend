import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import importlib.metadata
import json
import platform
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import tensorflow as tf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.train_baselines import sha
from src.evaluation import evaluate_baselines, rmse
from src.models.baselines import Baselines
from src.models.mf import MatrixFactorization
from src.models.mf_training import TFRSMatrixFactorization


def main():
    tf.config.set_visible_devices([], "GPU")
    tf.config.threading.set_intra_op_parallelism_threads(2)
    tf.config.threading.set_inter_op_parallelism_threads(2)
    tf.config.experimental.enable_op_determinism()
    config = json.loads((ROOT / "configs/default.json").read_text())
    settings = config["mf"]
    processed = ROOT / "data/processed"
    train = pd.read_csv(processed / "train.csv")
    validation = pd.read_csv(processed / "validation.csv")
    assert not set(train.interaction_id) & set(validation.interaction_id)
    baseline = Baselines().fit(train)
    warm = validation.user_id.isin(baseline.users) & validation.movie_id.isin(baseline.movies)
    validation_warm = validation.loc[warm]

    def features(frame):
        return {"user": frame.user_id.map(baseline.user_index).to_numpy(np.int32), "movie": frame.movie_id.map(baseline.movie_index).to_numpy(np.int32), "rating": frame.rating.to_numpy(np.float32)}

    training_features, validation_features = features(train), features(validation_warm)
    output, bundle = ROOT / "results/phase4", ROOT / "models/mf_train"
    output.mkdir(parents=True, exist_ok=True)
    bundle.mkdir(parents=True, exist_ok=True)
    grid = [(32, 0.0001)] + [(d, l2) for d in settings["dimensions"] for l2 in settings["l2"] if (d, l2) != (32, 0.0001)]
    trials, histories, best_key = [], {}, None
    for dimension, l2 in grid:
        tf.keras.backend.clear_session()
        tf.keras.utils.set_random_seed(config["seed"])
        model = TFRSMatrixFactorization(len(baseline.users), len(baseline.movies), dimension, baseline.mean, l2)
        model.compile(optimizer=tf.keras.optimizers.Adam(settings["learning_rate"]))
        model({key: value[:1] for key, value in training_features.items()})
        options = tf.data.Options()
        options.threading.private_threadpool_size = 2
        dataset = tf.data.Dataset.from_tensor_slices(training_features).shuffle(len(train), seed=config["seed"], reshuffle_each_iteration=True).batch(settings["batch_size"]).with_options(options)
        history = []

        class ValidationStop(tf.keras.callbacks.Callback):
            def __init__(self):
                super().__init__()
                self.best = float("inf")
                self.wait = 0
                self.weights = None
                self.epoch = 0

            def on_epoch_end(self, epoch, logs=None):
                predictions = self.model(validation_features).numpy()
                value = rmse(validation_features["rating"], predictions, clip=False)
                row = {"epoch": epoch + 1, "train_rmse": float(logs["rmse"]), "warm_validation_rmse_unclipped": value, "warm_validation_rmse_clipped": rmse(validation_features["rating"], predictions)}
                history.append(row)
                if value < self.best:
                    self.best, self.wait, self.epoch = value, 0, epoch + 1
                    self.weights = self.model.get_weights()
                else:
                    self.wait += 1
                if (epoch + 1) % 10 == 0:
                    print(f"dim={dimension} l2={l2} epoch={epoch + 1} val_rmse={value:.6f}", flush=True)
                if self.wait >= settings["patience"]:
                    self.model.stop_training = True

        stopper = ValidationStop()
        start = perf_counter()
        model.fit(dataset, epochs=settings["max_epochs"], callbacks=[stopper], verbose=0)
        seconds = perf_counter() - start
        model.set_weights(stopper.weights)
        exported = model.export(baseline)
        tf_prediction = model(validation_features).numpy()
        np_prediction = exported.predict(validation_warm.user_id, validation_warm.movie_id)
        np.testing.assert_allclose(np_prediction, tf_prediction, atol=1e-5, rtol=0)
        summary, records, cohort = evaluate_baselines(exported, train, validation, config["k_values"], config["relevance_threshold"], methods=("MF",))
        row = {**summary[0], "dimension": dimension, "l2": l2, "epochs_run": len(history), "best_epoch": stopper.epoch, "fit_seconds": seconds, "tf_numpy_max_abs_error": float(np.max(np.abs(np_prediction - tf_prediction)))}
        trials.append(row)
        histories[f"dim{dimension}_l2{l2}"] = history
        (output / "learning_curves.json").write_text(json.dumps(histories, indent=2), encoding="utf-8")
        pd.DataFrame(trials).to_csv(output / "tuning.csv", index=False)
        print("TRIAL " + json.dumps(row), flush=True)
        key = (row["recall@10"], -row["rmse_warm"], -dimension, -l2)
        if best_key is None or key > best_key:
            best_key, selected, best_records = key, row, records
            exported.save(bundle / "model.npz")
            loaded = MatrixFactorization.load(bundle / "model.npz")
            np.testing.assert_allclose(loaded.predict(validation.user_id, validation.movie_id), exported.predict(validation.user_id, validation.movie_id), atol=1e-12, rtol=0)
    metadata = {"fit_split": "train", "evaluation_split": "validation", "fit_rows": len(train), "parameters": {k: selected[k] for k in ["dimension", "l2", "best_epoch"]}, "optimizer": "Adam", "learning_rate": settings["learning_rate"], "batch_size": settings["batch_size"], "seed": config["seed"], "early_stopping": "unclipped warm validation RMSE; patience=5; restore best epoch", "selection_metric": "recall@10", "tie_break": "lower warm RMSE, smaller dimension, smaller l2", "regularization": settings["regularization"], "global_mean": "fixed train mean", "cold_start": "regularized Bias-only for unknown user or item", "cpu_only": not tf.config.get_visible_devices("GPU"), "threads_intra_inter": [2, 2], "train_sha256": sha(processed / "train.csv"), "validation_sha256": sha(processed / "validation.csv"), "manifest_sha256": sha(processed / "split_manifest.csv"), "model_sha256": sha(bundle / "model.npz"), "save_load_parity": "PASS atol=1e-12", "tf_numpy_parity": "PASS all trials atol=1e-5", "versions": {n: importlib.metadata.version(n) for n in ["tensorflow", "tensorflow-recommenders", "numpy"]}}
    previous = json.loads((ROOT / "results/phase3/validation_report.json").read_text())
    assert previous["metadata"]["train_sha256"] == metadata["train_sha256"]
    assert previous["metadata"]["validation_sha256"] == metadata["validation_sha256"]
    assert previous["cohort"] == cohort
    report = {"status": "PASS", "test_accessed": False, "evaluation_split": "validation", "metadata": metadata, "cohort": cohort, "metrics": previous["metrics"] + [selected], "trials": trials, "hardware": platform.platform(), "limitations": ["One fixed seed; no multi-seed uncertainty estimate", "Validation used for early stopping and hyperparameter selection; no independent test metrics yet", "MF cannot recommend for new users; UI uses Item-CF/Popularity for them"]}
    (bundle / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (output / "validation_report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    pd.DataFrame(report["metrics"]).to_csv(output / "validation_metrics.csv", index=False)
    best_records.to_csv(output / "per_user_private.csv", index=False)
    print("SELECTED " + json.dumps(selected), flush=True)


if __name__ == "__main__":
    main()
