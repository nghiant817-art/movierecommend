import hashlib
import json

import pandas as pd

from src.final_bundle import final_files, load_final_bundle
from src.models.baselines import Baselines
from src.models.item_cf import ItemCF
from src.models.mf import MatrixFactorization


def resource_files(root):
    if (root / "results/phase5/test_report.json").exists():
        return final_files(root)
    files = [root / "data/processed/train.csv", root / "data/processed/movies.csv"]
    for name in ["baselines_train", "item_cf_train", "mf_train"]:
        files.extend(root / "models" / name / file for file in ["model.npz", "metadata.json"])
    files.extend(root / "results" / phase / "validation_report.json" for phase in ["phase2", "phase3", "phase4"])
    return files


def load_demo(root):
    if (root / "results/phase5/test_report.json").exists():
        return (*load_final_bundle(root), True)
    train_path = root / "data/processed/train.csv"
    train_hash = hashlib.sha256(train_path.read_bytes()).hexdigest()
    models = []
    for name, cls in [("baselines_train", Baselines), ("item_cf_train", ItemCF), ("mf_train", MatrixFactorization)]:
        directory = root / "models" / name
        if not (directory / "metadata.json").exists() and name != "baselines_train":
            models.append(None)
            continue
        metadata = json.loads((directory / "metadata.json").read_text())
        if metadata["train_sha256"] != train_hash or metadata["model_sha256"] != hashlib.sha256((directory / "model.npz").read_bytes()).hexdigest():
            raise ValueError(f"Mô hình {name} không khớp dữ liệu. Xem docs/QUICKSTART.md.")
        models.append(cls.load(directory / "model.npz"))
    phase = "phase4" if models[2] is not None else "phase3" if models[1] is not None else "phase2"
    report = json.loads((root / "results" / phase / "validation_report.json").read_text())
    return (*models, pd.read_csv(train_path), pd.read_csv(root / "data/processed/movies.csv"), report["metadata"], report, False)
