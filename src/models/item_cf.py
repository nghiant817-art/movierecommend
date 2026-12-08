import numpy as np
from scipy import sparse

from src.models.baselines import Baselines


class ItemCF:
    def fit(self, ratings, neighbors=100, shrinkage=10, min_common=3):
        if (neighbors is not None and neighbors < 1) or shrinkage < 0 or min_common < 1:
            raise ValueError("Invalid similarity parameters")
        self.baseline = Baselines().fit(ratings)
        self.users, self.movies = self.baseline.users, self.baseline.movies
        self.parameters = dict(neighbors=neighbors, shrinkage=shrinkage, min_common=min_common)
        u = ratings.user_id.map(self.baseline.user_index).to_numpy()
        i = ratings.movie_id.map(self.baseline.movie_index).to_numpy()
        shape = (len(self.users), len(self.movies))
        self.ratings = sparse.csr_matrix((ratings.rating.to_numpy(float), (u, i)), shape=shape)
        observed = sparse.csr_matrix((np.ones(len(ratings)), (u, i)), shape=shape)
        residual = sparse.csr_matrix((ratings.rating.to_numpy(float) - self.baseline.predict(ratings.user_id, ratings.movie_id), (u, i)), shape=shape)
        norms = np.sqrt(np.asarray(residual.power(2).sum(axis=0)).ravel())
        denominator = np.outer(norms, norms)
        product = (residual.T @ residual).toarray()
        similarity = np.divide(product, denominator, out=np.zeros_like(product), where=denominator > 0)
        common = (observed.T @ observed).toarray()
        similarity *= common / (common + shrinkage + 1e-30)
        similarity[(common < min_common) | (similarity <= 0)] = 0
        np.fill_diagonal(similarity, 0)
        if neighbors is not None:
            for row in similarity:
                order = np.lexsort((self.movies, -row))
                row[order[neighbors:]] = 0
        self.similarity = sparse.csr_matrix(similarity)
        return self

    def score_profile(self, profile, user=None):
        if any(not np.isfinite(r) or not 1 <= r <= 5 for r in profile.values()):
            raise ValueError("Ratings must be finite and within [1,5]")
        known = [(self.baseline.movie_index[int(m)], float(r)) for m, r in profile.items() if int(m) in self.baseline.movie_index]
        indices = np.array([i for i, _ in known], dtype=int)
        values = np.array([r for _, r in known])
        if user in self.baseline.user_index:
            ub = self.baseline.ub[self.baseline.user_index[user]]
        else:
            ub = float((values - self.baseline.mean - self.baseline.ib[indices]).sum() / (len(indices) + 10))
        base = self.baseline.mean + ub + self.baseline.ib
        residual = values - base[indices]
        weights = self.similarity[:, indices]
        support = np.asarray(weights.sum(axis=1)).ravel()
        adjustment = np.divide(np.asarray(weights @ residual).ravel(), support, out=np.zeros(len(self.movies)), where=support > 0)
        return base + adjustment, support

    def profile(self, user):
        if user not in self.baseline.user_index:
            return {}
        row = self.ratings.getrow(self.baseline.user_index[user])
        return dict(zip(self.movies[row.indices].tolist(), row.data.tolist()))

    def predict_with_support(self, users, movies):
        users, movies = np.asarray(list(users)), np.asarray(list(movies))
        if len(users) != len(movies):
            raise ValueError("Mismatched user/movie lengths")
        output = self.baseline.predict(users, movies)
        support = np.zeros(len(users))
        for user in np.unique(users):
            scores, counts = self.score_profile(self.profile(int(user)), int(user))
            positions = np.flatnonzero(users == user)
            for position in positions:
                index = self.baseline.movie_index.get(int(movies[position]))
                if index is not None:
                    output[position], support[position] = scores[index], counts[index]
        return output, support

    def predict(self, users, movies):
        return self.predict_with_support(users, movies)[0]

    def recommend_profile(self, profile, k, allowed=None, user=None):
        if not isinstance(k, int) or k < 1:
            raise ValueError("k must be a positive integer")
        known = set(profile) & set(self.movies)
        if not known:
            ids, scores = self.baseline.recommend(-1, set(profile), k, "Popularity", allowed)
            return ids, scores, "Popularity (chưa có rating cho phim trong catalog)"
        scores, support = self.score_profile(profile, user)
        mask = ~np.isin(self.movies, list(profile))
        if allowed is not None:
            mask &= np.isin(self.movies, list(allowed))
        ids, values = self.movies[mask], scores[mask]
        order = np.lexsort((ids, -values))[:k]
        fallback = int((support[mask][order] == 0).sum())
        return ids[order], values[order], f"Item-CF · {fallback}/{len(order)} phim dùng baseline do thiếu láng giềng"

    def recommend(self, user, seen, k, method="Item-CF", allowed=None):
        if method != "Item-CF":
            raise ValueError("Unknown method")
        scores, _ = self.score_profile(self.profile(user), user)
        mask = ~np.isin(self.movies, list(seen))
        if allowed is not None:
            mask &= np.isin(self.movies, list(allowed))
        ids, values = self.movies[mask], scores[mask]
        order = np.lexsort((ids, -values))[:k]
        return ids[order], values[order]

    def save(self, path):
        values = {key: getattr(self.baseline, key) for key in ["users", "movies", "mean", "ub", "ib", "count", "positive"]}
        for prefix, matrix in [("ratings", self.ratings), ("sim", self.similarity)]:
            values.update({prefix + "_data": matrix.data, prefix + "_indices": matrix.indices, prefix + "_indptr": matrix.indptr, prefix + "_shape": matrix.shape})
        np.savez_compressed(path, **values)

    @classmethod
    def load(cls, path):
        model = cls()
        model.baseline = Baselines.load(path)
        model.users, model.movies = model.baseline.users, model.baseline.movies
        with np.load(path, allow_pickle=False) as data:
            for prefix, attribute in [("ratings", "ratings"), ("sim", "similarity")]:
                setattr(model, attribute, sparse.csr_matrix((data[prefix + "_data"], data[prefix + "_indices"], data[prefix + "_indptr"]), shape=tuple(data[prefix + "_shape"])))
        return model
