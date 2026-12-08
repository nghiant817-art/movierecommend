import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ.setdefault("TF_USE_LEGACY_KERAS", "1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import importlib.metadata
import json
import subprocess
import sys
import traceback
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run():
    import numpy as np
    import tensorflow as tf
    import tensorflow_recommenders as tfrs

    tf.config.set_visible_devices([], "GPU")
    tf.keras.utils.set_random_seed(42)
    tf.config.threading.set_intra_op_parallelism_threads(2)
    tf.config.threading.set_inter_op_parallelism_threads(2)
    users = np.repeat(np.arange(4, dtype=np.int32), 6)
    movies = np.tile(np.arange(6, dtype=np.int32), 4)
    ratings = (3 + 0.3 * (users - 1.5) + 0.2 * (movies - 2.5)).astype(np.float32)
    features = {"user": users, "movie": movies, "rating": ratings}

    class MatrixFactorization(tfrs.Model):
        def __init__(self):
            super().__init__()
            self.users = tf.keras.layers.Embedding(4, 4)
            self.movies = tf.keras.layers.Embedding(6, 4)
            self.user_bias = tf.keras.layers.Embedding(4, 1, embeddings_initializer="zeros")
            self.movie_bias = tf.keras.layers.Embedding(6, 1, embeddings_initializer="zeros")
            self.mean = tf.constant(float(ratings.mean()), dtype=tf.float32)
            self.task = tfrs.tasks.Ranking(
                loss=tf.keras.losses.MeanSquaredError(),
                metrics=[tf.keras.metrics.RootMeanSquaredError(name="rmse")],
            )

        def call(self, inputs):
            user, movie = inputs["user"], inputs["movie"]
            return (
                self.mean
                + tf.squeeze(self.user_bias(user), axis=-1)
                + tf.squeeze(self.movie_bias(movie), axis=-1)
                + tf.reduce_sum(self.users(user) * self.movies(movie), axis=-1)
            )

        def compute_loss(self, inputs, training=False):
            predictions = self(inputs)
            parameters = [
                self.users.embeddings,
                self.movies.embeddings,
                self.user_bias.embeddings,
                self.movie_bias.embeddings,
            ]
            regularization = tf.add_n([tf.reduce_sum(tf.square(p)) for p in parameters])
            count = tf.add_n([tf.cast(tf.size(p), tf.float32) for p in parameters])
            return self.task(labels=inputs["rating"], predictions=predictions) + 1e-4 * regularization / count

    model = MatrixFactorization()
    model.compile(optimizer=tf.keras.optimizers.Adam(0.03))
    before = model(features).numpy()
    dataset = tf.data.Dataset.from_tensor_slices(features).batch(24)
    model.fit(dataset, epochs=100, verbose=0)
    after = model(features).numpy()
    initial_rmse = float(np.sqrt(np.mean((before - ratings) ** 2)))
    final_rmse = float(np.sqrt(np.mean((after - ratings) ** 2)))
    assert np.isfinite(after).all(), "Non-finite predictions"
    assert final_rmse < initial_rmse * 0.5, "Toy model did not learn sufficiently"
    destination = ROOT / "results" / "phase0"
    destination.mkdir(parents=True, exist_ok=True)
    bundle = destination / "toy_mf.npz"
    np.savez(
        bundle,
        user_embeddings=model.users.get_weights()[0],
        movie_embeddings=model.movies.get_weights()[0],
        user_bias=model.user_bias.get_weights()[0].reshape(-1),
        movie_bias=model.movie_bias.get_weights()[0].reshape(-1),
        global_mean=np.array(model.mean.numpy()),
    )
    np.save(destination / "tf_predictions.npy", after)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "verify_npz.py"), str(destination)], check=True)
    return {
        "status": "PASS",
        "scope": "synthetic compatibility test only, not MovieLens evaluation",
        "initial_rmse": initial_rmse,
        "final_rmse": final_rmse,
        "cpu_only": not tf.config.get_visible_devices("GPU"),
        "versions": {name: importlib.metadata.version(name) for name in ["numpy", "tensorflow", "tensorflow-recommenders"]},
    }


if __name__ == "__main__":
    try:
        result = run()
    except Exception:
        result = {"status": "FAIL", "error": traceback.format_exc()}
    target = ROOT / "results" / "phase0" / "smoke_report.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 1)
