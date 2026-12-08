import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.final_bundle import load_final_bundle


def main():
    baseline, cf, mf, fit, movies, metadata, report = load_final_bundle(ROOT)
    assert len(fit) == metadata["fit_rows"]
    assert set(baseline.movies) <= set(movies.movie_id)
    np.testing.assert_array_equal(baseline.movies, cf.movies)
    np.testing.assert_array_equal(baseline.movies, mf.movies)
    np.testing.assert_array_equal(baseline.users, cf.users)
    np.testing.assert_array_equal(baseline.users, mf.users)
    assert report["locked_parameters"]["locked_at_utc"] < metadata["refit_completed_at_utc"] <= report["test_opened_at_utc"]
    checks = 0
    for user, rows in fit.groupby("user_id"):
        for model, method in [(baseline, "Popularity"), (baseline, "Bias-only"), (cf, "Item-CF"), (mf, "MF")]:
            ids, scores = model.recommend(int(user), set(rows.movie_id), 20, method)
            assert len(ids) == len(set(ids)) == 20 and not set(ids) & set(rows.movie_id)
            assert np.isfinite(scores).all()
            checks += 1
    assert not any(name == "tensorflow" or name.startswith("tensorflow.") for name in sys.modules)
    result = {"status": "PASS", "models": 4, "users": int(fit.user_id.nunique()), "top20_checks": checks, "fit_rows": len(fit), "tensorflow_imported": False, "bundle_checksums": "PASS", "lock_before_test": "PASS"}
    (ROOT / "results/phase5/inference_check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
