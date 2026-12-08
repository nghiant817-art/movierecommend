import numpy as np
import pandas as pd
import pytest

from src.models.baselines import Baselines
from src.models.mf import MatrixFactorization


def model():
    ratings = pd.DataFrame([(1, 10, 4), (1, 20, 2), (2, 30, 5)], columns=["user_id", "movie_id", "rating"])
    baseline = Baselines().fit(ratings)
    return MatrixFactorization(baseline, [[1., 2.], [0., 1.]], [[2., 0.], [0., 2.], [1., 1.]], [0.1, -0.1], [0.2, 0.3, 0.4], 3.)


def test_mf_dot_bias_and_unknown_fallback():
    mf = model()
    np.testing.assert_allclose(mf.predict([1, 1, 2], [10, 20, 30]), [5.3, 7.4, 4.3])
    np.testing.assert_allclose(mf.predict([999, 1, 999], [10, 999, 999]), mf.baseline.predict([999, 1, 999], [10, 999, 999]))
    with pytest.raises(ValueError):
        mf.predict([1, 2], [10])


def test_mf_ranking_mask_and_save(tmp_path):
    mf = model()
    ids, scores = mf.recommend(1, {20}, 20)
    assert ids.tolist() == [30, 10]
    np.testing.assert_allclose(scores, [6.5, 5.3])
    assert mf.recommend(1, {20}, 20, allowed={20})[0].size == 0
    with pytest.raises(ValueError):
        mf.recommend(999, set(), 10)
    mf.save(tmp_path / "mf.npz")
    restored = MatrixFactorization.load(tmp_path / "mf.npz")
    np.testing.assert_array_equal(mf.predict([1, 2, 999], [30, 10, 999]), restored.predict([1, 2, 999], [30, 10, 999]))
