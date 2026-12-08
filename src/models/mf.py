import numpy as np

from src.models.baselines import Baselines


class MatrixFactorization:
    def __init__(self, baseline, user_embeddings, movie_embeddings, user_bias, movie_bias, mean):
        self.baseline = baseline
        self.users, self.movies = baseline.users, baseline.movies
        self.user_embeddings = np.asarray(user_embeddings)
        self.movie_embeddings = np.asarray(movie_embeddings)
        self.user_bias = np.asarray(user_bias)
        self.movie_bias = np.asarray(movie_bias)
        self.mean = float(mean)

    def predict(self, users, movies):
        users, movies = list(users), list(movies)
        output = self.baseline.predict(users, movies)
        positions, ui, mi = [], [], []
        for position, (user, movie) in enumerate(zip(users, movies)):
            u = self.baseline.user_index.get(int(user))
            i = self.baseline.movie_index.get(int(movie))
            if u is not None and i is not None:
                positions.append(position)
                ui.append(u)
                mi.append(i)
        if positions:
            output[positions] = self.mean + self.user_bias[ui] + self.movie_bias[mi] + np.sum(self.user_embeddings[ui] * self.movie_embeddings[mi], axis=1)
        return output

    def recommend(self, user, seen, k, method="MF", allowed=None):
        if method != "MF" or not isinstance(k, int) or k < 1:
            raise ValueError("Invalid recommendation method or k")
        if user not in self.baseline.user_index:
            raise ValueError("MF has no embedding for this user; use Item-CF or Popularity")
        u = self.baseline.user_index[user]
        scores = self.mean + self.user_bias[u] + self.movie_bias + self.movie_embeddings @ self.user_embeddings[u]
        mask = ~np.isin(self.movies, list(seen))
        if allowed is not None:
            mask &= np.isin(self.movies, list(allowed))
        ids, scores = self.movies[mask], scores[mask]
        order = np.lexsort((ids, -scores))[:k]
        return ids[order], scores[order]

    def save(self, path):
        values = {key: getattr(self.baseline, key) for key in ["users", "movies", "mean", "ub", "ib", "count", "positive"]}
        values.update(user_embeddings=self.user_embeddings, movie_embeddings=self.movie_embeddings, user_bias=self.user_bias, movie_bias=self.movie_bias, global_mean=self.mean)
        np.savez_compressed(path, **values)

    @classmethod
    def load(cls, path):
        baseline = Baselines.load(path)
        with np.load(path, allow_pickle=False) as values:
            return cls(baseline, *(values[k].copy() for k in ["user_embeddings", "movie_embeddings", "user_bias", "movie_bias", "global_mean"]))
