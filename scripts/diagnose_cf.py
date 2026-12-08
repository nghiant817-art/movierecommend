import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation import ranking_cohort
from src.models.baselines import Baselines
from src.models.item_cf import ItemCF
from src.models.mf import MatrixFactorization


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-mf", action="store_true")
    args = parser.parse_args()
    train = pd.read_csv(ROOT / "data/processed/train.csv")
    validation = pd.read_csv(ROOT / "data/processed/validation.csv")
    baseline = Baselines.load(ROOT / "models/baselines_train/model.npz")
    cf = ItemCF.load(ROOT / "models/item_cf_train/model.npz")
    mf = MatrixFactorization.load(ROOT / "models/mf_train/model.npz") if args.include_mf else None
    cohort, seen, _ = ranking_cohort(train, validation)
    rows = []
    for method in ["Popularity", "Bias-only", "Item-CF"] + (["MF"] if mf is not None else []):
        counts, supports = [], []
        supported_users = 0
        for user in cohort:
            model = mf if method == "MF" else cf if method == "Item-CF" else baseline
            ids, _ = model.recommend(user, seen[user], 20, method)
            indices = [baseline.movie_index[int(i)] for i in ids]
            counts.extend(baseline.count[indices].tolist())
            if method == "Item-CF":
                history_indices = [baseline.movie_index[int(i)] for i in seen[user]]
                neighbor_counts = np.asarray((cf.similarity[indices][:, history_indices] > 0).sum(axis=1)).ravel()
                supports.extend(neighbor_counts.tolist())
                supported_users += int(np.any(neighbor_counts > 0))
        rows.append({"model": method, "ranking_users": len(cohort), "recommendations": len(counts), "median_train_ratings_top20": float(np.median(counts)), "fraction_top20_with_less_than_5_train_ratings": float(np.mean(np.asarray(counts) < 5)), "median_supporting_neighbors_top20": float(np.median(supports)) if supports else None, "fraction_top20_baseline_fallback": float(np.mean(np.asarray(supports) == 0)) if supports else None, "users_with_at_least_one_supported_recommendation": supported_users if supports else None})
    report = {"evaluation_split": "validation", "test_accessed": False, "catalog_changed": False, "diagnostics": rows}
    destination = ROOT / "results" / ("phase4" if args.include_mf else "phase3") / "diagnostics.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
