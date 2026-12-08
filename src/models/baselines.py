import numpy as np


class Baselines:
    def fit(self, ratings, threshold=4, regularization=10.0, iterations=20):
        if ratings.empty or regularization <= 0 or iterations < 1:
            raise ValueError("Invalid fitting data or parameters")
        if not ratings.rating.between(1, 5).all() or ratings.duplicated(["user_id", "movie_id"]).any():
            raise ValueError("Ratings must be unique pairs within [1,5]")
        self.users, u = np.unique(ratings.user_id.to_numpy(), return_inverse=True)
        self.movies, i = np.unique(ratings.movie_id.to_numpy(), return_inverse=True)
        r = ratings.rating.to_numpy(dtype=float)
        self.mean = float(r.mean())
        self.count = np.bincount(i, minlength=len(self.movies))
        self.positive = np.bincount(i, weights=r >= threshold, minlength=len(self.movies))
        uc = np.bincount(u, minlength=len(self.users))
        self.ub = np.zeros(len(self.users))
        self.ib = np.zeros(len(self.movies))
        for _ in range(iterations):
            self.ub = np.bincount(u, weights=r - self.mean - self.ib[i], minlength=len(self.users)) / (uc + regularization)
            self.ib = np.bincount(i, weights=r - self.mean - self.ub[u], minlength=len(self.movies)) / (self.count + regularization)
        self._index()
        return self

    def _index(self):
        self.user_index = {int(value): index for index, value in enumerate(self.users)}
        self.movie_index = {int(value): index for index, value in enumerate(self.movies)}

    def predict(self, users, movies):
        users, movies = list(users), list(movies)
        if len(users) != len(movies):
            raise ValueError("Mismatched user/movie lengths")
        ub = np.array([self.ub[self.user_index[int(u)]] if int(u) in self.user_index else 0.0 for u in users])
        ib = np.array([self.ib[self.movie_index[int(i)]] if int(i) in self.movie_index else 0.0 for i in movies])
        return self.mean + ub + ib

    def recommend(self, user, seen, k, method="Popularity", allowed=None):
        if not isinstance(k, int) or k < 1:
            raise ValueError("k must be a positive integer")
        mask = ~np.isin(self.movies, list(seen))
        if allowed is not None:
            mask &= np.isin(self.movies, list(allowed))
        ids = self.movies[mask]
        if method == "Popularity":
            scores = self.positive[mask]
            order = np.lexsort((ids, -self.count[mask], -scores))
        elif method == "Bias-only":
            scores = self.predict([user] * len(ids), ids)
            order = np.lexsort((ids, -scores))
        else:
            raise ValueError("Unknown method")
        selected = order[:k]
        return ids[selected], scores[selected]

    def save(self, path):
        np.savez(path, users=self.users, movies=self.movies, mean=self.mean, ub=self.ub, ib=self.ib, count=self.count, positive=self.positive)

    @classmethod
    def load(cls, path):
        model = cls()
        with np.load(path, allow_pickle=False) as data:
            for key in ["users", "movies", "ub", "ib", "count", "positive"]:
                setattr(model, key, data[key].copy())
            model.mean = float(data["mean"])
        model._index()
        return model
