"""Rebuild the MovieLens inputs from GroupLens without publishing the dataset."""

import hashlib
import json
import sys
from pathlib import Path
from urllib.request import urlopen

import pandas as pd

from prepare_data import ROOT, main as prepare_data

sys.path.insert(0, str(ROOT))
from src.final_bundle import load_final_bundle


def write_verified_csv(path, frame, expected):
    for newline in ("\n", "\r\n"):
        content = frame.to_csv(index=False, lineterminator=newline).encode("utf-8")
        if hashlib.sha256(content).hexdigest() == expected:
            path.write_bytes(content)
            return
    raise ValueError(f"Không khớp dữ liệu của mô hình đã lưu: {path.name}")


def main():
    audit_path = ROOT / "results/phase1/data_audit.json"
    audit_bytes = audit_path.read_bytes()
    audit = json.loads(audit_bytes)
    metadata = json.loads((ROOT / "models/final/metadata.json").read_bytes())
    archive = ROOT / "data/raw/ml-100k.zip"
    if not archive.exists():
        with urlopen("https://files.grouplens.org/datasets/movielens/ml-100k.zip", timeout=45) as response:
            content = response.read(6_000_001)
        if hashlib.sha256(content).hexdigest() != audit["archive_sha256"]:
            raise ValueError("Tệp tải từ GroupLens không khớp checksum.")
        archive.parent.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(content)
    elif hashlib.sha256(archive.read_bytes()).hexdigest() != audit["archive_sha256"]:
        raise ValueError("Tệp MovieLens hiện có không khớp checksum.")

    try:
        prepare_data()
        processed = ROOT / "data/processed"
        movies_path = processed / "movies.csv"
        movies = pd.read_csv(movies_path, dtype={"release_year": "Int64"}, keep_default_na=False, na_values={"release_year": [""]})
        write_verified_csv(movies_path, movies, audit["movies_sha256"])
        fit = pd.concat([pd.read_csv(processed / f"{part}.csv") for part in ("train", "validation")], ignore_index=True)
        fit = fit.sort_values(["user_id", "timestamp", "movie_id", "interaction_id"])
        write_verified_csv(processed / "train_validation.csv", fit, metadata["fit_sha256"])
    finally:
        audit_path.write_bytes(audit_bytes)
    load_final_bundle(ROOT)
    print("CineMatch data and model checksums verified.")


if __name__ == "__main__":
    main()
