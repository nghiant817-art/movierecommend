from time import perf_counter

import numpy as np
import pandas as pd


def rmse(actual, predicted, clip=True):
    actual, predicted = np.asarray(actual, dtype=float), np.asarray(predicted, dtype=float)
    if actual.size == 0 or actual.shape != predicted.shape:
        raise ValueError("Empty or mismatched arrays")
    if not np.isfinite(actual).all() or not np.isfinite(predicted).all():
        raise ValueError("Non-finite ratings")
    if clip:
        predicted = np.clip(predicted, 1, 5)
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def precision_recall(recommended, relevant, k):
    relevant = set(relevant)
    recommended = list(recommended)
    if k < 1 or len(recommended) < k or not relevant:
        raise ValueError("Require k recommendations and at least one relevant item")
    if len(set(recommended)) != len(recommended):
        raise ValueError("Duplicate recommendations")
    hits = len(set(recommended[:k]) & relevant)
    return hits / k, hits / len(relevant)


def ranking_cohort(train, heldout, threshold=4, max_k=20):
    catalog = set(train.movie_id)
    seen = train.groupby("user_id").movie_id.agg(set).to_dict()
    cohort = {}
    excluded = {"unknown_user": 0, "too_few_candidates": 0, "no_eligible_positive": 0}
    raw_positives = eligible_positives = 0
    for user, rows in heldout.groupby("user_id"):
        if user not in seen:
            excluded["unknown_user"] += 1
            continue
        candidates = catalog - seen[user]
        positive = set(rows.loc[rows.rating >= threshold, "movie_id"])
        relevant = positive & candidates
        raw_positives += len(positive)
        eligible_positives += len(relevant)
        if len(candidates) < max_k:
            excluded["too_few_candidates"] += 1
        elif not relevant:
            excluded["no_eligible_positive"] += 1
        else:
            cohort[int(user)] = relevant
    report = {"heldout_users": int(heldout.user_id.nunique()), "ranking_users": len(cohort), "excluded": excluded, "catalog_size": len(catalog), "warm_user_positive_pairs": raw_positives, "eligible_positive_pairs": eligible_positives}
    return cohort, seen, report


def evaluate_baselines(model, train, heldout, k_values=(5, 10, 20), threshold=4, methods=("Popularity", "Bias-only")):
    cohort, seen, counts = ranking_cohort(train, heldout, threshold, max(k_values))
    if not cohort:
        raise ValueError("No eligible ranking users")
    warm_user = heldout.user_id.isin(model.users)
    warm_item = heldout.movie_id.isin(model.movies)
    warm = warm_user & warm_item
    predictions = model.predict(heldout.user_id, heldout.movie_id)
    counts.update(rating_interactions=len(heldout), warm_rating_interactions=int(warm.sum()), unknown_user_only=int((~warm_user & warm_item).sum()), unknown_item_only=int((warm_user & ~warm_item).sum()), both_unknown=int((~warm_user & ~warm_item).sum()))
    records, summary = [], []
    for method in methods:
        model.recommend(next(iter(cohort)), seen[next(iter(cohort))], max(k_values), method)
        timings = []
        method_records = []
        for user, relevant in cohort.items():
            start = perf_counter()
            recommended, _ = model.recommend(user, seen[user], max(k_values), method)
            timings.append((perf_counter() - start) * 1000)
            row = {"model": method, "user_id": user, "positive_count": len(relevant)}
            for k in k_values:
                p, r = precision_recall(recommended, relevant, k)
                row[f"precision@{k}"], row[f"recall@{k}"] = p, r
            method_records.append(row)
        frame = pd.DataFrame(method_records)
        result = {"model": method, "rmse_warm": None, "rmse_warm_unclipped": None, "rmse_all_with_fallback": None, "fallback_rate": None, "ranking_users": len(cohort), "latency_p50_ms": float(np.percentile(timings, 50)), "latency_p95_ms": float(np.percentile(timings, 95))}
        if method != "Popularity":
            result.update(rmse_warm=rmse(heldout.loc[warm, "rating"], predictions[warm]) if warm.any() else None, rmse_warm_unclipped=rmse(heldout.loc[warm, "rating"], predictions[warm], False) if warm.any() else None, rmse_all_with_fallback=rmse(heldout.rating, predictions), fallback_rate=float((~warm).mean()))
        if method == "Item-CF":
            _, support = model.predict_with_support(heldout.user_id, heldout.movie_id)
            result["fallback_rate"] = float((support == 0).mean())
            result["supported_rating_interactions"] = int((support > 0).sum())
        for k in k_values:
            result[f"precision@{k}"] = float(frame[f"precision@{k}"].mean())
            result[f"recall@{k}"] = float(frame[f"recall@{k}"].mean())
        summary.append(result)
        records.extend(method_records)
    return summary, pd.DataFrame(records), counts
