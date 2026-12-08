import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.models.mf import MatrixFactorization


def main():
    model = MatrixFactorization.load(ROOT / "models/mf_train/model.npz")
    validation = pd.read_csv(ROOT / "data/processed/validation.csv")
    train = pd.read_csv(ROOT / "data/processed/train.csv")
    predictions = model.predict(validation.user_id, validation.movie_id)
    assert np.isfinite(predictions).all()
    for user, rows in train.groupby("user_id"):
        ids, scores = model.recommend(int(user), set(rows.movie_id), 20)
        assert len(ids) == len(set(ids)) == 20
        assert not set(ids) & set(rows.movie_id)
        assert np.isfinite(scores).all()
        np.testing.assert_allclose(scores, model.predict([user] * len(ids), ids), atol=1e-5, rtol=0)
    assert not any(name == "tensorflow" or name.startswith("tensorflow.") for name in sys.modules)
    report = {"status": "PASS", "tensorflow_imported": False, "validation_predictions_checked": len(predictions), "users_checked_top20": int(train.user_id.nunique()), "recommend_predict_parity_atol": 1e-5}
    (ROOT / "results/phase4/inference_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
