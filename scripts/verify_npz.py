import json
import sys
from pathlib import Path

import numpy as np


def main():
    directory = Path(sys.argv[1])
    users = np.repeat(np.arange(4), 6)
    movies = np.tile(np.arange(6), 4)
    with np.load(directory / "toy_mf.npz", allow_pickle=False) as bundle:
        predictions = (
            bundle["global_mean"]
            + bundle["user_bias"][users]
            + bundle["movie_bias"][movies]
            + np.sum(bundle["user_embeddings"][users] * bundle["movie_embeddings"][movies], axis=1)
        )
    expected = np.load(directory / "tf_predictions.npy", allow_pickle=False)
    np.testing.assert_allclose(predictions, expected, atol=1e-5, rtol=1e-5)
    assert not any(name == "tensorflow" or name.startswith("tensorflow.") for name in sys.modules)
    result = {"status": "PASS", "max_abs_error": float(np.max(np.abs(predictions - expected))), "tensorflow_imported": False}
    (directory / "parity_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
