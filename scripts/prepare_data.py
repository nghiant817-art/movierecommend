import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.split import select_split


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    config = json.loads((ROOT / "configs/default.json").read_text())
    archive = ROOT / "data/raw/ml-100k.zip"
    raw = ROOT / "data/raw/ml-100k"
    raw.mkdir(parents=True, exist_ok=True)
    required = ["README", "u.data", "u.item", "u.genre", "u.info"]
    with zipfile.ZipFile(archive) as source:
        if source.testzip() is not None:
            raise ValueError("Corrupted ZIP")
        for name in required:
            content = source.read("ml-100k/" + name)
            destination = raw / name
            if destination.exists() and destination.read_bytes() != content:
                raise ValueError(f"Existing raw file differs: {name}")
            destination.write_bytes(content)
    ratings = pd.read_csv(raw / "u.data", sep="\t", header=None, names=["user_id", "movie_id", "rating", "timestamp"], dtype="int64")
    ratings.insert(0, "interaction_id", range(len(ratings)))
    assert not ratings.isna().any().any()
    assert ratings.rating.between(1, 5).all()
    assert (ratings.timestamp > 0).all()
    assert not ratings.duplicated(["user_id", "movie_id"]).any(), "Repeated pair requires an explicit policy"
    assert (len(ratings), ratings.user_id.nunique(), ratings.movie_id.nunique()) == (100000, 943, 1682)
    genre_table = pd.read_csv(raw / "u.genre", sep="|", header=None, names=["genre", "code"], encoding="latin-1")
    genres = genre_table.sort_values("code").genre.tolist()
    columns = ["movie_id", "title", "release_date", "video_release_date", "imdb_url"] + genres
    movies_raw = pd.read_csv(raw / "u.item", sep="|", header=None, names=columns, encoding="latin-1")
    assert len(movies_raw) == 1682 and movies_raw.movie_id.is_unique
    assert not movies_raw[["movie_id", "title"]].isna().any().any()
    assert set(ratings.movie_id) <= set(movies_raw.movie_id)
    assert movies_raw[genres].isin([0, 1]).all().all()
    movies = movies_raw[["movie_id", "title"]].copy()
    movies["release_year"] = pd.to_datetime(movies_raw.release_date, format="%d-%b-%Y", errors="coerce").dt.year.astype("Int64")
    movies["genres"] = movies_raw[genres].apply(lambda row: "|".join(name for name in genres if row[name] == 1), axis=1)
    split, decision = select_split(ratings, config["split"])
    assert split.interaction_id.is_unique and len(split) == len(ratings)
    assert set(split.split) == {"train", "validation", "test"}
    manifest = split[["interaction_id", "user_id", "movie_id", "timestamp", "split"]].sort_values("interaction_id")
    processed = ROOT / "data/processed"
    processed.mkdir(parents=True, exist_ok=True)
    manifest_path = processed / "split_manifest.csv"
    manifest_text = manifest.to_csv(index=False, lineterminator="\n")
    if manifest_path.exists() and manifest_path.read_text(encoding="utf-8") != manifest_text:
        raise ValueError("Split is already locked and differs; review before replacing it")
    ratings.to_csv(processed / "ratings.csv", index=False)
    movies.to_csv(processed / "movies.csv", index=False)
    manifest_path.write_text(manifest_text, encoding="utf-8")
    for name in ["train", "validation", "test"]:
        split[split.split == name].drop(columns="split").to_csv(processed / f"{name}.csv", index=False)
    train = split[split.split == "train"]
    for column in ["user_id", "movie_id"]:
        ids = sorted(train[column].unique())
        pd.DataFrame({column: ids, "internal_index": range(len(ids))}).to_csv(processed / f"{column}_mapping_train.csv", index=False)
    counts = ratings.groupby("user_id").size()
    decision["split_counts"] = {str(k): int(v) for k, v in split.split.value_counts().items()}
    decision["manifest_sha256"] = hashlib.sha256(manifest_text.encode()).hexdigest()
    report = {
        "status": "PASS", "ratings": len(ratings), "users": int(ratings.user_id.nunique()), "movies": len(movies),
        "duplicate_user_movie_pairs": 0, "missing_rating_fields": 0,
        "minimum_ratings_per_user": int(counts.min()), "median_ratings_per_user": float(counts.median()),
        "density": len(ratings) / (ratings.user_id.nunique() * ratings.movie_id.nunique()),
        "rating_distribution_eda_only": {str(k): int(v) for k, v in ratings.rating.value_counts().sort_index().items()},
        "timestamp_start_utc": str(pd.to_datetime(ratings.timestamp.min(), unit="s", utc=True)),
        "timestamp_end_utc": str(pd.to_datetime(ratings.timestamp.max(), unit="s", utc=True)),
        "missing_release_year": int(movies.release_year.isna().sum()),
        "movies_sha256": hashlib.sha256((processed / "movies.csv").read_bytes()).hexdigest(),
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "source_url": "https://files.grouplens.org/datasets/movielens/ml-100k.zip",
        "redistribution": "README requires separate permission. Do not include raw or processed data in deliverable ZIP.",
        "test_metrics_computed": False, "decision": decision,
    }
    output = ROOT / "results/phase1"
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "data_audit.json", report)
    write_json(output / "split_decision.json", decision)
    config["status"]["split_locked"] = True
    write_json(ROOT / "configs/default.json", config)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
