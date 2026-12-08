import numpy as np
import pandas as pd
import pytest

from src.evaluation import precision_recall, ranking_cohort, rmse
from src.models.baselines import Baselines


def frame():
    return pd.DataFrame([(1, 10, 5), (1, 20, 1), (2, 10, 4), (2, 30, 5), (3, 30, 4), (3, 40, 5)], columns=["user_id", "movie_id", "rating"])


def test_metrics_by_hand():
    assert precision_recall([1, 2, 3, 4, 5], {1, 3, 7, 8}, 5) == (0.4, 0.5)
    assert rmse([1, 5], [1, 3]) == pytest.approx(np.sqrt(2))
    assert rmse([1, 5], [-2, 8]) == 0
    with pytest.raises(ValueError):
        precision_recall([1, 1], {1}, 2)
    with pytest.raises(ValueError):
        precision_recall([1], set(), 1)


def test_ranking_mask_ties_and_save(tmp_path):
    model = Baselines().fit(frame())
    ids, _ = model.recommend(1, {10, 20}, 20)
    assert ids.tolist() == [30, 40]
    assert model.recommend(1, {10, 20}, 5, allowed={10})[0].size == 0
    model.save(tmp_path / "model.npz")
    loaded = Baselines.load(tmp_path / "model.npz")
    np.testing.assert_array_equal(model.predict([1, 999], [30, 999]), loaded.predict([1, 999], [30, 999]))
    assert loaded.predict([999], [999])[0] == pytest.approx(frame().rating.mean())


def test_cohort_does_not_drop_seen_based_on_future():
    train = frame()
    heldout = pd.DataFrame([(1, 30, 5), (1, 99, 5), (2, 40, 1), (99, 10, 5)], columns=train.columns)
    cohort, seen, report = ranking_cohort(train, heldout, max_k=1)
    assert cohort == {1: {30}}
    assert seen[1] == {10, 20}
    assert report["excluded"]["unknown_user"] == 1
    assert report["excluded"]["no_eligible_positive"] == 1


def test_bias_improves_over_global_mean_and_no_mutation():
    data = frame()
    model = Baselines().fit(data, regularization=0.1, iterations=100)
    assert rmse(data.rating, model.predict(data.user_id, data.movie_id), False) < rmse(data.rating, [model.mean] * len(data), False)
    before = model.ib.copy()
    model.predict([999, 1], [999, 10])
    model.recommend(1, {10, 20}, 2, "Bias-only")
    np.testing.assert_array_equal(before, model.ib)
