import pandas as pd

from src.split import global_temporal, per_user_temporal, select_split, structural_audit


def sample():
    rows = [(user, item + 1, 5, user * 100 + item // 2) for user in range(1, 7) for item in range(20)]
    frame = pd.DataFrame(rows, columns=["user_id", "movie_id", "rating", "timestamp"])
    frame.insert(0, "interaction_id", range(len(frame)))
    return frame


def test_global_ties_and_order():
    split, _ = global_temporal(sample())
    assert split.groupby("timestamp").split.nunique().max() == 1
    assert split[split.split == "train"].timestamp.max() < split[split.split == "validation"].timestamp.min()
    assert split[split.split == "validation"].timestamp.max() < split[split.split == "test"].timestamp.min()


def test_per_user_counts_and_determinism():
    frame = sample()
    split, details = per_user_temporal(frame)
    other, _ = per_user_temporal(frame.sample(frac=1, random_state=1))
    pd.testing.assert_frame_equal(split, other)
    counts = split.groupby(["user_id", "split"]).size().unstack()
    assert (counts.train == 10).all()
    assert (counts.validation == 5).all()
    assert (counts.test == 5).all()
    assert details["boundary_tie_users"] == 6
    assert split.interaction_id.is_unique


def test_selection_independent_of_labels():
    config = {"ratios": [0.7, 0.15, 0.15], "gate": {"min_warm_validation_users": 2, "min_warm_user_fraction": 0.7, "min_warm_interaction_fraction": 0.7}, "min_train_per_user": 10}
    frame = sample()
    first, decision = select_split(frame, config)
    changed = frame.copy()
    changed["rating"] = 1
    second, other = select_split(changed, config)
    assert first.split.equals(second.split)
    assert decision == other
    assert decision["protocol"] == "per_user_last_5_validation_5_test"
    assert structural_audit(first)["warm_user_fraction"] == 1
