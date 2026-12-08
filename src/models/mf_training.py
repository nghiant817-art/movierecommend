import os

os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
os.environ["TF_USE_LEGACY_KERAS"] = "1"
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import tensorflow as tf
import tensorflow_recommenders as tfrs

from src.models.mf import MatrixFactorization


class TFRSMatrixFactorization(tfrs.Model):
    def __init__(self, n_users, n_movies, dimension, mean, l2):
        super().__init__()
        self.user_embedding = tf.keras.layers.Embedding(n_users, dimension)
        self.movie_embedding = tf.keras.layers.Embedding(n_movies, dimension)
        self.user_bias = tf.keras.layers.Embedding(n_users, 1, embeddings_initializer="zeros")
        self.movie_bias = tf.keras.layers.Embedding(n_movies, 1, embeddings_initializer="zeros")
        self.mean = tf.constant(mean, tf.float32)
        self.l2 = l2
        self.task = tfrs.tasks.Ranking(loss=tf.keras.losses.MeanSquaredError(), metrics=[tf.keras.metrics.RootMeanSquaredError(name="rmse")])

    def call(self, inputs):
        user, movie = inputs["user"], inputs["movie"]
        return self.mean + tf.squeeze(self.user_bias(user), -1) + tf.squeeze(self.movie_bias(movie), -1) + tf.reduce_sum(self.user_embedding(user) * self.movie_embedding(movie), axis=-1)

    def compute_loss(self, inputs, training=False):
        predictions = self(inputs)
        parameters = [self.user_embedding.embeddings, self.movie_embedding.embeddings, self.user_bias.embeddings, self.movie_bias.embeddings]
        penalty = tf.add_n([tf.reduce_sum(tf.square(p)) for p in parameters]) / tf.add_n([tf.cast(tf.size(p), tf.float32) for p in parameters])
        return self.task(labels=inputs["rating"], predictions=predictions, training=training) + self.l2 * penalty

    def export(self, baseline):
        return MatrixFactorization(baseline, self.user_embedding.get_weights()[0], self.movie_embedding.get_weights()[0], self.user_bias.get_weights()[0].ravel(), self.movie_bias.get_weights()[0].ravel(), self.mean.numpy())
