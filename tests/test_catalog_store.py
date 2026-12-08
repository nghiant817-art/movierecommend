import copy
import json

import pytest

from src.catalog_store import ROOT, load, match_movielens, normalize, save


def sample():
    return json.loads((ROOT / "examples/english_patient.json").read_text(encoding="utf-8"))


def test_match_title_year_and_ambiguity(tmp_path):
    path = tmp_path / "movies.csv"
    path.write_text('movie_id,title,release_year,genres\n286,"English Patient, The (1996)",1996,Drama\n', encoding="utf-8")
    movie = sample()["movie"]
    assert match_movielens(movie, path) == 286
    assert match_movielens(dict(movie, year=2000), path) is None
    assert match_movielens(dict(movie, type="series"), path) is None
    with path.open("a", encoding="utf-8") as handle:
        handle.write('999,"English Patient, The (1996)",1996,Drama\n')
    assert match_movielens(movie, path) is None


def test_import_update_persists_without_duplicate(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    payload = sample()
    save(payload, path)
    payload["movie"]["quality"] = "Full HD"
    save(payload, path)
    records = load(path)
    assert len(records) == 1
    assert records[0]["movie"]["quality"] == "Full HD"
    assert records[0]["movie"]["name"] == "Bệnh Nhân Người Anh"
    assert len(records[0]["episodes"][0]["server_data"]) == 1


def test_invalid_input_leaves_database_unchanged(tmp_path):
    path = tmp_path / "catalog.sqlite3"
    payload = sample()
    save(payload, path)
    before = load(path)
    for replacement in ("javascript:alert(1)", "file:///etc/passwd"):
        broken = copy.deepcopy(payload)
        broken["movie"]["poster_url"] = replacement
        with pytest.raises(ValueError):
            save(broken, path)
    assert load(path) == before


def test_optional_fields_server_cleanup_and_bad_shapes():
    record = normalize({"status": True, "movie": {"name": "Test", "slug": "test"}})
    assert record["episodes"] == []
    assert record["movie"]["tmdb"]["vote_count"] == 0
    payload = sample()
    payload["episodes"][0]["server_name"] = "Vietsub\r\n    #1"
    assert normalize(payload)["episodes"][0]["server_name"] == "Vietsub #1"
    for field in ("actor", "category", "origin_name"):
        bad = sample()
        bad["movie"][field] = {"bad": True}
        with pytest.raises(ValueError):
            normalize(bad)
