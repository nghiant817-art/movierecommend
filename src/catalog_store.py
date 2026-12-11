import csv
import html
import json
import math
import re
import sqlite3
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data/catalog.sqlite3"
MOVIES_CSV = ROOT / "data/processed/movies.csv"


def clean_url(value):
    if not value:
        return ""
    value = str(value).strip()
    match = re.fullmatch(r"\[.*\]\((https?://[^\s]+)\)", value)
    if match:
        value = match.group(1)
    parsed = urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Ảnh và nguồn phát phải là URL http/https hợp lệ.")
    return value


def title_key(title):
    title = re.sub(r"\s*\(\d{4}\)\s*$", "", title).strip().casefold()
    title = re.sub(r",\s*(the|a|an)$", r"", title)
    title = re.sub(r"^(the|a|an)\s+", "", title)
    return re.sub(r"[^\w]+", " ", title).strip()


def title_year(title, fallback=None):
    match = re.search(r"\((\d{4})\)\s*$", title)
    year = match[1] if match else str(fallback).strip()
    return int(year) if year.isascii() and year.isdigit() and len(year) == 4 else None


@lru_cache(maxsize=4)
def movielens_index(path, version):
    index = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            title = row["title"]
            year = title_year(title, row["release_year"])
            index[(title_key(title), year)].append(int(row["movie_id"]))
    return index


def match_movielens(movie, path=None):
    path = path or MOVIES_CSV
    if movie.get("type") != "single" or not path.exists():
        return None
    title = movie.get("origin_name") or movie.get("name", "")
    year = title_year("", movie.get("year")) or title_year(title)
    if not title or year is None:
        return None
    candidates = movielens_index(path, path.stat().st_mtime_ns).get((title_key(title), year), ())
    return candidates[0] if len(candidates) == 1 else None


def normalize(payload):
    if not isinstance(payload, dict) or payload.get("status") is not True:
        raise ValueError("JSON phải có status: true và object movie.")
    movie = payload.get("movie")
    if not isinstance(movie, dict):
        raise ValueError("Thiếu object movie.")
    movie = dict(movie)
    for field in ("origin_name", "type", "status", "content", "time", "quality", "lang", "episode_current", "episode_total", "year", "_id"):
        if movie.get(field) is not None and not isinstance(movie[field], (str, int, float)):
            raise ValueError(f"movie.{field} phải là chuỗi hoặc số.")
    movie["origin_name"] = str(movie.get("origin_name") or "")
    for field in ("name", "slug"):
        if not isinstance(movie.get(field), str) or not movie[field].strip():
            raise ValueError(f"Thiếu trường movie.{field}.")
    for field in ("actor", "director", "category", "country"):
        values = movie.get(field) or []
        if not isinstance(values, list):
            raise ValueError(f"movie.{field} phải là danh sách.")
        if field in ("category", "country"):
            if any(not isinstance(v, dict) or not isinstance(v.get("name"), str) for v in values):
                raise ValueError(f"movie.{field} cần các object có name.")
        elif any(not isinstance(v, str) for v in values):
            raise ValueError(f"movie.{field} cần các chuỗi.")
        movie[field] = values
    for field in ("poster_url", "thumb_url", "trailer_url"):
        movie[field] = clean_url(movie.get(field))
    movie["content"] = html.unescape(re.sub(r"<[^>]*>", "", str(movie.get("content") or "")))
    tmdb = movie.get("tmdb") or {}
    if not isinstance(tmdb, dict):
        raise ValueError("movie.tmdb phải là object.")
    try:
        movie["tmdb"] = dict(tmdb, vote_count=int(tmdb.get("vote_count") or 0), vote_average=float(tmdb.get("vote_average") or 0))
    except (TypeError, ValueError):
        raise ValueError("Điểm và số lượt đánh giá TMDB phải là số.") from None
    if not math.isfinite(movie["tmdb"]["vote_average"]) or not 0 <= movie["tmdb"]["vote_average"] <= 10 or movie["tmdb"]["vote_count"] < 0:
        raise ValueError("Điểm TMDB phải từ 0 đến 10, số lượt đánh giá không được âm.")
    groups = payload.get("episodes") or []
    if not isinstance(groups, list):
        raise ValueError("episodes phải là danh sách.")
    episodes = []
    for group in groups:
        if not isinstance(group, dict) or not isinstance(group.get("server_data", []), list):
            raise ValueError("Máy chủ phải có danh sách server_data.")
        items = []
        for episode in group.get("server_data", []):
            if not isinstance(episode, dict):
                raise ValueError("Mỗi tập phim phải là object.")
            url = clean_url(episode.get("link_embed"))
            if url:
                items.append({"name": str(episode.get("name") or "Full"), "link_embed": url})
        if items:
            episodes.append({"server_name": " ".join(str(group.get("server_name") or "Máy chủ").split()), "server_data": items})
    identity = str(movie.get("_id") or movie["slug"])
    return {"key": identity, "movie": movie, "episodes": episodes, "movielens_id": match_movielens(movie)}


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS catalog (id TEXT PRIMARY KEY, movielens_id INTEGER UNIQUE, payload TEXT NOT NULL)")
    return db


def save(payload, path=DB, *, movielens_id=None, skip_linked=False):
    record = normalize(payload)
    db = connect(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            if skip_linked and db.execute("SELECT 1 FROM catalog WHERE movielens_id=?",
                                          (record["movielens_id"],)).fetchone():
                return None
            if movielens_id is not None:
                record.update(movielens_id=movielens_id, movielens_manual=True)
            else:
                old = db.execute("SELECT payload FROM catalog WHERE id=?", (record["key"],)).fetchone()
                if old and (existing := json.loads(old[0])).get("movielens_manual"):
                    if skip_linked:
                        return None
                    record.update(movielens_id=existing["movielens_id"], movielens_manual=True)
            db.execute("INSERT INTO catalog VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET movielens_id=excluded.movielens_id, payload=excluded.payload",
                       (record["key"], record["movielens_id"], json.dumps(record, ensure_ascii=False)))
    except sqlite3.IntegrityError:
        raise ValueError("Phim MovieLens này đã được liên kết với một bản ghi khác.") from None
    finally:
        db.close()
    return record


def refresh_catalog_links(path=DB):
    if not path.exists() or not MOVIES_CSV.exists():
        return
    db = connect(path)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            records = [json.loads(payload) for (payload,) in db.execute("SELECT payload FROM catalog")]
            manual = {record["movielens_id"] for record in records if record.get("movielens_manual")}
            automatic = [(record, match_movielens(record["movie"])) for record in records
                         if not record.get("movielens_manual")]
            counts = Counter(movie_id for _, movie_id in automatic)
            updates = []
            for record, movie_id in automatic:
                if movie_id in manual or counts[movie_id] > 1:
                    movie_id = None
                if record["movielens_id"] != movie_id:
                    record["movielens_id"] = movie_id
                    updates.append((movie_id, json.dumps(record, ensure_ascii=False), record["key"]))
            db.executemany("UPDATE catalog SET movielens_id=NULL WHERE id=?", ((key,) for _, _, key in updates))
            db.executemany("UPDATE catalog SET movielens_id=?, payload=? WHERE id=?", updates)
    finally:
        db.close()


def load(path=DB):
    db = connect(path)
    try:
        return [json.loads(row[0]) for row in db.execute("SELECT payload FROM catalog ORDER BY rowid DESC")]
    finally:
        db.close()


def load_library(path=DB):
    if not path.exists():
        return []
    db = sqlite3.connect(path, timeout=10)
    try:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "catalog" not in tables:
            return []
        query = "SELECT payload, 0, 0 FROM catalog ORDER BY rowid DESC"
        if "catalog_visibility" in tables:
            query = """SELECT c.payload, COALESCE(v.featured, 0), COALESCE(v.hidden, 0)
                       FROM catalog c LEFT JOIN catalog_visibility v ON c.id=v.id ORDER BY c.rowid DESC"""
        return [dict(json.loads(payload), featured=bool(featured), hidden=bool(hidden))
                for payload, featured, hidden in db.execute(query)]
    finally:
        db.close()


def set_visibility(key, featured, hidden, path=DB):
    db = connect(path)
    try:
        with db:
            if not db.execute("SELECT 1 FROM catalog WHERE id=?", (key,)).fetchone():
                raise KeyError(key)
            db.execute("""CREATE TABLE IF NOT EXISTS catalog_visibility (
                id TEXT PRIMARY KEY, featured INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""INSERT INTO catalog_visibility VALUES (?, ?, ?)
                          ON CONFLICT(id) DO UPDATE SET featured=excluded.featured, hidden=excluded.hidden""",
                       (key, featured, hidden))
    finally:
        db.close()
