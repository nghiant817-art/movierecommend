import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from src.models.item_cf import ItemCF


def data():
    return pd.DataFrame([(1, 10, 5), (1, 20, 1), (2, 10, 4), (2, 20, 2), (2, 30, 5), (3, 10, 1), (3, 20, 5), (3, 30, 2)], columns=["user_id", "movie_id", "rating"])


def test_hand_weighted_residual_and_fallback():
    model = ItemCF().fit(data(), min_common=1)
    model.baseline.mean = 3.0
    model.baseline.ub[:] = 0
    model.baseline.ib[:] = 0
    model.similarity = sparse.csr_matrix([[0, 0, 0], [0, 0, 0], [0.75, 0.25, 0]])
    scores, support = model.score_profile({10: 5, 20: 1}, user=1)
    np.testing.assert_allclose(scores, [3, 3, 4])
    np.testing.assert_allclose(support, [0, 0, 1])
    np.testing.assert_allclose(model.predict([1, 999], [999, 999]), [3, 3])


def test_similarity_pruning_and_round_trip(tmp_path):
    model = ItemCF().fit(data(), neighbors=1, min_common=1)
    assert np.all(model.similarity.diagonal() == 0)
    assert np.all(model.similarity.data > 0)
    assert np.all(np.diff(model.similarity.indptr) <= 1)
    assert ItemCF().fit(data(), min_common=10).similarity.nnz == 0
    model.save(tmp_path / "cf.npz")
    loaded = ItemCF.load(tmp_path / "cf.npz")
    np.testing.assert_allclose(model.predict([1, 2, 999], [30, 10, 30]), loaded.predict([1, 2, 999], [30, 10, 30]))
    assert loaded.profile(1) == {10: 5, 20: 1}


def test_new_user_mask_fallback_and_session_isolation():
    model = ItemCF().fit(data(), min_common=1)
    before = model.baseline.ub.copy()
    ids, _, source = model.recommend_profile({10: 5}, 20, allowed={10, 30})
    assert ids.tolist() == [30] and source.startswith("Item-CF")
    assert model.recommend_profile({}, 2)[2].startswith("Popularity")
    model.recommend_profile({20: 1}, 2)
    np.testing.assert_array_equal(before, model.baseline.ub)
    with pytest.raises(ValueError):
        model.score_profile({10: float("nan")})


def test_new_user_bias_is_regularized_from_session_only():
    model = ItemCF().fit(data(), min_common=10)
    scores, support = model.score_profile({10: 5})
    bias = (5 - model.baseline.mean - model.baseline.ib[0]) / 11
    np.testing.assert_allclose(scores, model.baseline.mean + model.baseline.ib + bias)
    assert not support.any()


def test_cosine_and_shrinkage_known_answer():
    ratings = pd.DataFrame([(u, m, r) for u, r in [(1, 1), (2, 3), (3, 5)] for m in [10, 20]], columns=["user_id", "movie_id", "rating"])
    model = ItemCF().fit(ratings, neighbors=1, shrinkage=10, min_common=3)
    assert model.similarity[0, 1] == pytest.approx(3 / 13)
    assert model.similarity[1, 0] == pytest.approx(3 / 13)
    assert ItemCF().fit(ratings, min_common=4).similarity.nnz == 0
