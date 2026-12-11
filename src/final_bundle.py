import hashlib
import json

import numpy as np
import pandas as pd

from src.models.baselines import Baselines
from src.models.item_cf import ItemCF
from src.models.mf import MatrixFactorization


def final_files(root):
    return [root / name for name in ["configs/final_locked.json", "models/final/metadata.json", "models/final/baselines.npz", "models/final/item_cf.npz", "models/final/mf.npz", "data/processed/train_validation.csv", "data/processed/movies.csv", "results/phase1/data_audit.json", "results/phase5/test_report.json"]]


def load_final_bundle(root):
    missing = [str(p.relative_to(root)) for p in final_files(root) if not p.exists()]
    if missing:
        raise ValueError("Thiếu file bản cuối: " + ", ".join(missing))
    bundle = root / "models/final"
    metadata = json.loads((bundle / "metadata.json").read_text())
    report = json.loads((root / "results/phase5/test_report.json").read_text())
    audit = json.loads((root / "results/phase1/data_audit.json").read_text(encoding="utf-8"))
    fit_path = root / "data/processed/train_validation.csv"
    movies_path = root / "data/processed/movies.csv"
    expected = {
        root / "configs/final_locked.json": metadata["locked_config_sha256"],
        fit_path: metadata["fit_sha256"],
        movies_path: audit.get("movies_sha256"),
    }
    expected.update({bundle / name: checksum for name, checksum in metadata["model_sha256"].items()})
    for path, checksum in expected.items():
        if not checksum:
            raise ValueError(f"Thiếu checksum bản cuối: {path.name}. Chạy lại bước chuẩn bị dữ liệu.")
        if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Checksum bản cuối không khớp: {path.name}. Không trộn artifact của các lần chạy.")
    if report["metadata"] != metadata or report["evaluation_split"] != "test":
        raise ValueError("Báo cáo và mô hình bản cuối không cùng phiên bản")
    baseline = Baselines.load(bundle / "baselines.npz")
    cf = ItemCF.load(bundle / "item_cf.npz")
    mf = MatrixFactorization.load(bundle / "mf.npz")
    fit = pd.read_csv(fit_path)
    movies = pd.read_csv(movies_path)
    fit_users = np.sort(fit.user_id.unique())
    fit_movies = np.sort(fit.movie_id.unique())
    for model in (baseline, cf, mf):
        if not np.array_equal(model.users, fit_users) or not np.array_equal(model.movies, fit_movies):
            raise ValueError("Mapping người dùng hoặc phim của mô hình không khớp lịch sử huấn luyện.")
    if not movies.movie_id.is_unique or not set(fit_movies).issubset(movies.movie_id):
        raise ValueError("Danh mục phim trùng ID hoặc thiếu phim trong lịch sử huấn luyện.")
    return baseline, cf, mf, fit, movies, metadata, report
