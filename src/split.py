import numpy as np


def global_temporal(ratings, ratios=(0.7, 0.15, 0.15)):
    ordered = ratings.sort_values(["timestamp", "movie_id", "interaction_id"]).copy()
    n = len(ordered)
    first = int(ordered.iloc[int(n * ratios[0])]["timestamp"])
    second = int(ordered.iloc[int(n * (ratios[0] + ratios[1]))]["timestamp"])
    ordered["split"] = np.where(ordered.timestamp < first, "train", np.where(ordered.timestamp < second, "validation", "test"))
    return ordered, {"train_end_exclusive": first, "validation_end_exclusive": second}


def per_user_temporal(ratings, minimum_train=10):
    ordered = ratings.sort_values(["user_id", "timestamp", "movie_id", "interaction_id"]).copy()
    counts = ordered.groupby("user_id").user_id.transform("size")
    if (counts < minimum_train + 10).any():
        raise ValueError("Users with fewer than minimum_train + 10 ratings require explicit exclusion policy")
    position = ordered.groupby("user_id").cumcount()
    ordered["split"] = np.where(position < counts - 10, "train", np.where(position < counts - 5, "validation", "test"))
    ties = ordered.groupby(["user_id", "timestamp"])["split"].nunique()
    affected = ties[ties > 1].index.get_level_values("user_id").nunique()
    return ordered, {"validation_per_user": 5, "test_per_user": 5, "boundary_tie_users": int(affected)}


def structural_audit(split):
    train = split[split.split == "train"]
    validation = split[split.split == "validation"]
    users = set(train.user_id)
    movies = set(train.movie_id)
    val_users = set(validation.user_id)
    warm = validation.user_id.isin(users) & validation.movie_id.isin(movies)
    return {
        "validation_users": len(val_users),
        "warm_validation_users": len(val_users & users),
        "warm_user_fraction": len(val_users & users) / len(val_users) if val_users else 0.0,
        "validation_interactions": len(validation),
        "warm_interaction_fraction": float(warm.mean()) if len(validation) else 0.0,
    }


def select_split(ratings, config):
    candidate, cutoffs = global_temporal(ratings, config["ratios"])
    audit = structural_audit(candidate)
    gate = config["gate"]
    accepted = (
        audit["warm_validation_users"] >= gate["min_warm_validation_users"]
        and audit["warm_user_fraction"] >= gate["min_warm_user_fraction"]
        and audit["warm_interaction_fraction"] >= gate["min_warm_interaction_fraction"]
    )
    decision = {"global_audit": audit, "global_cutoffs": cutoffs, "gate": gate, "selection_uses": "validation IDs and timestamps only; no model metrics or test labels"}
    if accepted:
        decision.update(protocol="global_temporal", reason="All predeclared validation structural gates passed", selected_details=cutoffs)
        return candidate, decision
    selected, details = per_user_temporal(ratings, config["min_train_per_user"])
    selected_audit = structural_audit(selected)
    if selected_audit["warm_validation_users"] < gate["min_warm_validation_users"]:
        raise ValueError("Fallback cohort too small; inspect parser and cohort")
    decision.update(protocol="per_user_last_5_validation_5_test", reason="Global split failed predeclared structural gate", selected_details=details, selected_audit=selected_audit)
    return selected, decision
