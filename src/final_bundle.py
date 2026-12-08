import hashlib
import json

import pandas as pd

from src.models.baselines import Baselines
from src.models.item_cf import ItemCF
from src.models.mf import MatrixFactorization


def final_files(root):
    return [root / name for name in ["configs/final_locked.json", "models/final/metadata.json", "models/final/baselines.npz", "models/final/item_cf.npz", "models/final/mf.npz", "data/processed/train_validation.csv", "data/processed/movies.csv", "results/phase5/test_report.json"]]


def load_final_bundle(root):
    missing = [str(p.relative_to(root)) for p in final_files(root) if not p.exists()]
    if missing:
        raise ValueError("Thiếu file bản cuối: " + ", ".join(missing))
    bundle = root / "models/final"
    metadata = json.loads((bundle / "metadata.json").read_text())
    report = json.loads((root / "results/phase5/test_report.json").read_text())
    expected = {root / "configs/final_locked.json": metadata["locked_config_sha256"], root / "data/processed/train_validation.csv": metadata["fit_sha256"]}
    expected.update({bundle / name: checksum for name, checksum in metadata["model_sha256"].items()})
    for path, checksum in expected.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum bản cuối không khớp: {path.name}. Không trộn artifact của các lần chạy.")
    if report["metadata"] != metadata or report["evaluation_split"] != "test":
        raise ValueError("Báo cáo và mô hình bản cuối không cùng phiên bản")
    baseline = Baselines.load(bundle / "baselines.npz")
    cf = ItemCF.load(bundle / "item_cf.npz")
    mf = MatrixFactorization.load(bundle / "mf.npz")
    fit = pd.read_csv(root / "data/processed/train_validation.csv")
    movies = pd.read_csv(root / "data/processed/movies.csv")
    return baseline, cf, mf, fit, movies, metadata, report
