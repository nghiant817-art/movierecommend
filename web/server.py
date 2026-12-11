"""CineMatch web API: dung lai cac mo hinh da huan luyen (khong huan luyen lai)."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from html import unescape
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlencode
from urllib.request import urlopen

import pandas as pd
from fastapi import Cookie, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.accounts import Accounts
from src.catalog_store import DB, ROOT, load_library, match_movielens, refresh_catalog_links, save, set_visibility, title_year
from src.demo_resources import load_demo
from src.movie_chat import (
    ChatRequest, groq_health, groq_plan, local_plan, low_rated_genres, rank_movies,
)
from src.vsmov_sync import fetch_json, items_from
from src.watch_catalog import catalog_poster, matches, search_key, summary

STATIC = Path(__file__).resolve().parent / "static"
COOKIE_NAME = "cinematch_session"
SECURE_COOKIE = os.environ.get("CINEMATCH_SECURE_COOKIE") == "1"
accounts = Accounts(os.environ["CINEMATCH_ACCOUNTS_DB"]) if "CINEMATCH_ACCOUNTS_DB" in os.environ else Accounts()
CATALOG_DB = Path(os.environ.get("CINEMATCH_CATALOG_DB", DB))
_ENRICH_TRIED = set()
_ENRICH_LOCK = threading.Lock()
_ENRICH_ACTIVE = set()
_ENRICH_PENDING = set()
_ENRICH_FAILURES = {}
_DETAIL_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="movie-detail")
_SYNC_STATE = {"running": False, "requested": 0, "checked": 0, "total": 0, "saved": 0,
               "failed": 0, "unmatched": 0, "skipped": 0, "current": "", "stop_reason": ""}
_LOG = logging.getLogger("uvicorn.error")


def save_catalog(payload, *, movielens_id=None, skip_linked=False):
    record = save(payload, CATALOG_DB, movielens_id=movielens_id, skip_linked=skip_linked)
    if record is not None:
        with _CATALOG_LOCK:
            _CATALOG["mtime"] = None
    return record


def enrichment_enabled():
    return os.environ.get("CINEMATCH_OFFLINE") != "1" and not os.environ.get("PYTEST_CURRENT_TEST")


def can_enrich(movie_id):
    failures, retry_at = _ENRICH_FAILURES.get(movie_id, (0, 0))
    return movie_id not in _ENRICH_TRIED and movie_id not in _ENRICH_ACTIVE and failures < 3 and time.monotonic() >= retry_at


def synced_movie_ids():
    return {record["movielens_id"] for record in catalog_snapshot()[0].values() if record["movielens_id"] is not None}


def enrich_movie(movie_id, fetcher=fetch_json, saver=None):
    if movie_id not in movies.index or movie_id in synced_movie_ids():
        return False
    with _ENRICH_LOCK:
        if not can_enrich(movie_id):
            return False
        _ENRICH_ACTIVE.add(movie_id)
    try:
        title = pretty_title(movies.loc[movie_id, "title"])
        stop = threading.Event()
        saved = False
        payload = fetcher("/tim-kiem?" + urlencode({"keyword": title, "limit": 20}), stop)
        for item in items_from(payload):
            if item.get("type") not in (None, "single"):
                continue
            if match_movielens(dict(item, type="single")) != movie_id:
                continue
            detail = fetcher("/phim/" + quote(item["slug"], safe=""), stop)
            if match_movielens(detail.get("movie", {})) != movie_id:
                continue
            if saver is None:
                record = save_catalog(detail, skip_linked=True)
                saved = record is not None and record["movielens_id"] == movie_id
            else:
                saver(detail)
                saved = True
            break
        with _ENRICH_LOCK:
            _ENRICH_TRIED.add(movie_id)
            _ENRICH_FAILURES.pop(movie_id, None)
        return saved
    except Exception as error:
        with _ENRICH_LOCK:
            failures = _ENRICH_FAILURES.get(movie_id, (0, 0))[0] + 1
            _ENRICH_FAILURES[movie_id] = (failures, time.monotonic() + 30 * 2 ** (failures - 1))
        _LOG.warning("Bổ sung phim %s thất bại (lần %s): %s", movie_id, failures, error)
        return False
    finally:
        with _ENRICH_LOCK:
            _ENRICH_ACTIVE.discard(movie_id)


def schedule_movie_enrichment(movie_id):
    def worker():
        try:
            enrich_movie(movie_id)
        finally:
            with _ENRICH_LOCK:
                _ENRICH_PENDING.discard(movie_id)

    with _ENRICH_LOCK:
        if movie_id in _ENRICH_PENDING or movie_id in _ENRICH_ACTIVE:
            return True
        if not can_enrich(movie_id) or len(_ENRICH_PENDING) >= 8:
            return False
        _ENRICH_PENDING.add(movie_id)
    _DETAIL_POOL.submit(worker)
    return True


def run_background_enrich(targets, goal):
    consecutive_errors = 0
    reason = "exhausted"
    try:
        for mid in targets:
            known = mid in synced_movie_ids()
            with _ENRICH_LOCK:
                if known or not can_enrich(mid):
                    _SYNC_STATE["skipped"] += 1
                    continue
                _SYNC_STATE["current"] = pretty_title(movies.at[mid, "title"])
                failures_before = _ENRICH_FAILURES.get(mid, (0, 0))[0]
            saved = enrich_movie(mid)
            linked_elsewhere = not saved and mid in synced_movie_ids()
            with _ENRICH_LOCK:
                _SYNC_STATE["checked"] += 1
                failed = _ENRICH_FAILURES.get(mid, (0, 0))[0] > failures_before
                _SYNC_STATE["saved"] += int(saved)
                _SYNC_STATE["failed"] += int(failed)
                _SYNC_STATE["skipped"] += int(linked_elsewhere)
                _SYNC_STATE["unmatched"] += int(not (saved or failed or linked_elsewhere))
                reached_goal = _SYNC_STATE["saved"] >= goal
            if reached_goal:
                reason = "completed"
                break
            consecutive_errors = consecutive_errors + 1 if failed else 0
            if consecutive_errors >= 5:
                reason = "errors"
                break
            time.sleep(0.4)
    except Exception:
        reason = "errors"
        _LOG.exception("Không thể tiếp tục đồng bộ MovieLens.")
    finally:
        with _ENRICH_LOCK:
            _SYNC_STATE.update(running=False, current="", stop_reason=reason)


def start_background_enrich(limit=40):
    with _ENRICH_LOCK:
        if _SYNC_STATE["running"]:
            return False
        known = synced_movie_ids()
        targets = [int(mid) for mid in popular.sort_values(ascending=False, kind="stable").index
                   if mid not in known and can_enrich(mid)]
        _SYNC_STATE.update(running=bool(targets), requested=limit, total=len(targets), skipped=len(known),
                           checked=0, saved=0, failed=0, unmatched=0, current="",
                           stop_reason="" if targets else "exhausted")
    if targets:
        threading.Thread(target=run_background_enrich, args=(targets, limit), daemon=True).start()
    return bool(targets)


@asynccontextmanager
async def lifespan(_app):
    refresh_catalog_links(CATALOG_DB)
    yield


app = FastAPI(title="CineMatch API", lifespan=lifespan)

(base, cf, mf, train, movies, metadata, report, final_mode) = load_demo(ROOT)
movies = movies.set_index("movie_id", drop=False)
popular = pd.Series(base.count, index=base.movies)
positive = pd.Series(base.positive, index=base.movies)
GENRES = sorted({g for v in movies.genres.dropna() for g in v.split("|") if g != "unknown"})


def pretty_title(raw):
    match = re.match(r"^(.*?), (The|A|An)( \(.*?\))?( \(\d{4}\))?$", raw)
    if match:
        raw = f"{match.group(2)} {match.group(1)}{match.group(3) or ''}{match.group(4) or ''}"
    return re.sub(r"\s*\(\d{4}\)$", "", raw).strip()


_CATALOG = {"mtime": None, "records": {}, "data": {}}
_CATALOG_LOCK = threading.Lock()


def catalog_snapshot():
    with _CATALOG_LOCK:
        version = (CATALOG_DB, CATALOG_DB.stat().st_mtime_ns) if CATALOG_DB.exists() else (CATALOG_DB, None)
        if _CATALOG["mtime"] != version:
            records = {record["key"]: record for record in load_library(CATALOG_DB)}
            linked = {r["movielens_id"]: r for r in records.values() if r["movielens_id"] is not None and not r["hidden"]}
            _CATALOG.update(mtime=version, records=records, data=linked)
        return _CATALOG["records"], _CATALOG["data"]


def catalog_map():
    return catalog_snapshot()[1]


def card(movie_id, score=None, note=None):
    row = movies.loc[int(movie_id)]
    rec = catalog_map().get(int(movie_id))
    out = {
        "id": int(movie_id),
        "title": pretty_title(row.title),
        "year": title_year(row.title, None if pd.isna(row.release_year) else int(row.release_year)),
        "genres": [g for g in str(row.genres).split("|") if g and g != "unknown"],
        "poster": catalog_poster(rec) if rec else None,
        "watchable": bool(rec and rec["episodes"]),
        "ratings": int(popular.get(int(movie_id), 0)),
    }
    if score is not None:
        out["score"] = round(float(score), 3)
    if note:
        out["note"] = note
    return out


def allowed_for(genre, with_poster=False):
    allowed = None
    if genre and genre != "Tất cả":
        allowed = set(movies.index[movies.genres.fillna("").map(lambda x: genre in x.split("|"))])
    if with_poster:
        posters = {mid for mid, record in catalog_map().items() if catalog_poster(record)}
        return posters if allowed is None else allowed & posters
    return allowed


@app.get("/api/info")
def info():
    return {"users": len(base.users), "movies": len(base.movies), "ratings": len(train),
            "genres": GENRES, "methods": ["Popularity", "Bias-only"] + (["Item-CF"] if cf else []) + (["MF"] if mf else []),
            "evaluation": report.get("evaluation_split", "validation")}


@app.get("/api/movies")
def list_movies(q: str = "", genre: str = "", limit: int = Query(24, ge=1, le=60), offset: int = Query(0, ge=0),
                with_poster: bool = False):
    ids = popular.sort_values(ascending=False, kind="stable").index
    allowed = allowed_for(genre, with_poster)
    out = []
    needle = q.casefold().strip()
    for movie_id in ids:
        if allowed is not None and movie_id not in allowed:
            continue
        if needle and needle not in pretty_title(movies.at[movie_id, "title"]).casefold():
            continue
        out.append(movie_id)
    return {"total": len(out), "items": [card(mid) for mid in out[offset: offset + limit]]}


class Req(BaseModel):
    ratings: dict[int, int] = {}
    k: int = 10
    genre: str = ""
    with_poster: bool = False


def genre_boost_map(ratings):
    scores = {}
    for mid, r in ratings.items():
        w = r - 3.0
        if w == 0:
            continue
        for g in str(movies.loc[mid, "genres"]).split("|"):
            if g and g != "unknown":
                scores[g] = scores.get(g, 0.0) + w
    pos = [v for v in scores.values() if v > 0]
    if not pos:
        return {}, []
    norm = max(pos)
    weights = {g: max(0.0, v) / norm for g, v in scores.items() if v > 0}
    top_genres = [g for g, _ in sorted(weights.items(), key=lambda x: -x[1])[:2]]
    return weights, top_genres


@app.post("/api/recommend")
def recommend(req: Req, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    if not 1 <= req.k <= 30:
        raise HTTPException(400, "k phải từ 1 đến 30")
    if any(not 1 <= r <= 5 for r in req.ratings.values()):
        raise HTTPException(400, "Điểm phải từ 1 đến 5")
    ratings = req.ratings
    if any(movie_id not in movies.index for movie_id in ratings):
        raise HTTPException(400, "Danh sách đánh giá chứa ID phim không có trong danh mục.")
    allowed = allowed_for(req.genre, req.with_poster)
    known_ratings = {mid: rating for mid, rating in ratings.items() if cf is not None and mid in cf.baseline.movie_index}
    if not known_ratings:
        ids, scores = base.recommend(-1, set(ratings), req.k, "Popularity", allowed)
        method = "Popularity"
        note = "Chấm vài phim để nhận gợi ý riêng." if not ratings else "Chưa đủ dữ liệu để dùng Item-CF. Đang gợi ý phim phổ biến."
        items = [card(i, None, f"{int(s)} lượt thích") for i, s in zip(ids, scores)]
    else:
        scores, support = cf.score_profile(known_ratings)
        weights, top_genres = genre_boost_map(ratings)
        ranked = []
        for index, mid in enumerate(cf.movies):
            if mid in ratings or (allowed is not None and mid not in allowed):
                continue
            genres = [g for g in str(movies.loc[int(mid), "genres"]).split("|") if g and g != "unknown"] if weights else []
            boost = 0.75 * sum(weights.get(g, 0.0) for g in genres) / len(genres) if genres else 0.0
            ranked.append((int(mid), float(scores[index]) + boost, bool(support[index] == 0), boost))
        ranked.sort(key=lambda row: (-row[1], row[0]))
        top = ranked[:req.k]
        if any(row[3] > 0 for row in ranked):
            method = "Item-CF + ưu tiên thể loại"
            note = f"Ưu tiên {', '.join(top_genres)} bên cạnh độ tương đồng giữa các phim."
        else:
            method, note = "Item-CF", "Xếp hạng theo lịch sử chấm điểm."
        items = [dict(card(mid, score), fallback=fallback) for mid, score, fallback, _ in top]
    return {"method": method, "note": note, "rated": len(ratings),
            "fallback_count": sum(item.get("fallback", False) for item in items), "items": items}


def chat_film_card(record):
    film = summary(record)
    return {field: film[field] for field in ("key", "title", "original_title", "year", "poster")}


def chat_synopsis(title, ai_reply=""):
    result = {"kind": "synopsis", "source": "CineMatch", "items": [], "grounded": False}
    if not title:
        return {**result, "reply": "Bạn muốn mình tóm tắt phim nào?"}

    def title_key(value):
        return " ".join(re.findall(r"[^\W_]+", search_key(value)))

    query = title_key(title)
    found = []
    for record in catalog_snapshot()[0].values():
        if record["hidden"]:
            continue
        movie = record["movie"]
        for name in (movie["name"], movie.get("origin_name")):
            key = title_key(name)
            if key and query in (key, f"{key} {movie.get('year', '')}"):
                found.append(record)
                break
    if not found:
        if ai_reply:
            return {**result, "source": "Groq", "reply": ai_reply}
        return {**result, "reply": "Mình chưa tìm thấy phim này trong thư viện. Bạn thử nhập tên tiếng Việt hoặc tên gốc nhé."}
    if len(found) > 1:
        return {**result, "reply": "Có nhiều phim trùng tên. Bạn cho mình thêm năm phát hành nhé."}

    record = found[0]
    film = chat_film_card(record)
    raw = record["movie"].get("content") or ""
    content = " ".join(unescape(re.sub(r"<[^>]+>", " ", raw)).split())
    if len(content) > 600:
        content = content[:600].rsplit(" ", 1)[0] + "…"
    label = f"{film['title']} ({film['year']})" if film["year"] else film["title"]
    reply = content or ai_reply or "Thư viện chưa có tóm tắt cho phim này."
    return {**result, "source": "Groq" if ai_reply and not content else "CineMatch", "grounded": bool(content),
            "reply": f"{label}\n{reply}", "items": [film]}


@app.get("/api/movie-chat/status")
def movie_chat_status(response: Response, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    response.headers["Cache-Control"] = "no-store"
    return {"groq_status": groq_health()}


@app.post("/api/movie-chat")
def movie_chat(req: ChatRequest, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    message = req.message.strip()
    if not message:
        raise HTTPException(400, "Hãy nhập nội dung bạn muốn hỏi.")
    local = local_plan(message, req.history, GENRES)
    ai, groq_status = (None, None) if local.action == "ratings" else groq_plan(message, req.history, GENRES)
    plan = ai or local
    if plan.action == "synopsis":
        return {**chat_synopsis(plan.title or local.title, plan.reply.strip() if ai else ""), "groq_status": groq_status}
    result = {"kind": plan.action, "source": "Groq" if ai else "CineMatch", "items": [], "groq_status": groq_status}
    if plan.action not in ("ratings", "recommend"):
        return {**result, "reply": plan.reply.strip() or local.reply or "Bạn muốn xem thể loại phim nào?"}
    ratings = {mid: rating for mid, rating in accounts.ratings(cinematch_session).items() if mid in movies.index}
    if plan.action == "ratings":
        if not ratings:
            return {**result, "reply": "Bạn chưa chấm phim nào. Hãy chấm sao trong tab Gợi ý cho tôi để mình hiểu gu của bạn."}
        highest = sorted(ratings, key=lambda mid: (-ratings[mid], mid))[:4]
        examples = ", ".join(f"{pretty_title(movies.at[mid, 'title'])} ({ratings[mid]} sao)" for mid in highest)
        return {**result, "reply": f"Bạn đã chấm {len(ratings)} phim. Một số phim có điểm cao nhất: {examples}."}
    liked = set(plan.liked) & set(GENRES)
    excluded = set(plan.excluded) & set(GENRES)
    liked -= excluded
    catalog = catalog_map()
    previous_keys = set(req.recent_keys) if plan.different else set()
    candidates = {}

    def genres_for(mid):
        return set(str(movies.at[mid, "genres"]).split("|"))

    for mid, record in catalog.items():
        if mid not in movies.index or mid in ratings or record["key"] in previous_keys or not record["episodes"]:
            continue
        movie_genres = genres_for(mid)
        if not movie_genres & excluded and (not liked or liked & movie_genres):
            candidates[mid] = movie_genres
    avoid_from_ratings = low_rated_genres(ratings, genres_for) - liked
    preferred = {mid for mid, genres in candidates.items() if not genres & avoid_from_ratings}
    allowed = preferred or set(candidates)
    chosen = plan.method
    ids, actual = rank_movies(chosen, ratings, allowed, base, cf, mf)
    items = [chat_film_card(catalog[mid]) for mid in ids]
    if not items:
        reply = "Mình chưa tìm thêm được phim có nguồn phát phù hợp." if previous_keys else (
            "Mình chưa tìm thấy phim có nguồn phát khớp với lựa chọn này."
        )
        reply += " Bạn muốn mình mở rộng sang thể loại nào?"
    else:
        reply = plan.reply.strip() or "Mình chọn vài phim trong thư viện hợp với hướng bạn vừa nói."
        if chosen not in ("Auto", actual):
            reply += f" Mình dùng {actual} vì chưa đủ dữ liệu để chạy {chosen} cho lựa chọn này."
    return {**result, "kind": "recommend", "method": actual, "reply": reply, "items": items}


@app.get("/api/users")
def users(cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    return {"users": [int(u) for u in base.users]}


@app.get("/api/user-recommend")
def user_recommend(user: int, method: str = "MF", k: int = 10, genre: str = "",
                   cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    if user not in base.user_index:
        raise HTTPException(404, "Không có người dùng này")
    if not 1 <= k <= 30:
        raise HTTPException(400, "k phải từ 1 đến 30")
    history = train[train.user_id == user]
    seen = set(history.movie_id)
    allowed = allowed_for(genre)
    if method in ("Popularity", "Bias-only"):
        ids, scores = base.recommend(user, seen, k, method, allowed)
    elif method == "Item-CF" and cf:
        ids, scores = cf.recommend(user, seen, k, "Item-CF", allowed)
    elif method == "MF" and mf:
        ids, scores = mf.recommend(user, seen, k, allowed=allowed)
    else:
        raise HTTPException(400, "Phương pháp không hợp lệ")
    history_rows = [
        {"id": int(mid), "title": pretty_title(movies.at[mid, "title"]), "rating": int(rating)}
        for mid, rating in history.sort_values(["timestamp", "movie_id"], ascending=[False, True])[
            ["movie_id", "rating"]
        ].itertuples(index=False, name=None)
    ]
    return {"method": method, "seen": len(seen), "avg_rating": round(float(history.rating.mean()), 2),
            "history": history_rows, "history_split": "train+validation" if final_mode else "train",
            "items": [card(i, s if method != "Popularity" else None, f"{int(s)} lượt thích" if method == "Popularity" else None) for i, s in zip(ids, scores)]}


@app.get("/api/metrics")
def metrics(cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    return {"split": report.get("evaluation_split"), "cohort": report.get("cohort"), "metrics": report["metrics"]}


@app.get("/api/watchable")
def watchable(q: str = Query("", max_length=100), kind: str = "", genre: str = "", country: str = "",
              year: int | None = None, available: bool = False, sort: str = "latest",
              limit: int = Query(24, ge=1, le=60), offset: int = Query(0, ge=0), with_poster: bool = False):
    library = [summary(r) for r in catalog_snapshot()[0].values()
               if not r["hidden"] and (not with_poster or catalog_poster(r))]
    popular = sorted((m for m in library if m["tmdb_votes"] > 0), key=lambda m: -m["tmdb_votes"])
    featured = [m for m in library if m["featured"]]
    if not featured:
        featured = sorted(library, key=lambda m: (not m["watchable"], not m["poster"], -m["tmdb_votes"]))[:8]
    filtered = [m for m in library if matches(m, q, kind, genre, country, year, available)]
    if sort == "popular":
        filtered.sort(key=lambda m: -m["tmdb_votes"])
    elif sort == "title":
        filtered.sort(key=lambda m: search_key(m["title"]))
    return {
        "items": filtered[offset:offset + limit], "total": len(filtered), "library_count": len(library),
        "featured": featured[:8], "popular": popular[:6],
        "series": [m for m in library if m["type"] == "series"][:6],
        "singles": [m for m in library if m["type"] == "single"][:6],
        "genres": sorted({g for m in library for g in m["genres"]}),
        "countries": sorted({c for m in library for c in m["countries"]}),
        "years": sorted({m["year"] for m in library if m["year"]}, reverse=True),
    }


def public_record(key):
    record = catalog_snapshot()[0].get(key)
    if not record or record["hidden"]:
        raise HTTPException(404, "Không tìm thấy phim trong thư viện.")
    return record


@app.get("/api/library/{key}")
def library_detail(key: str, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    record = public_record(key)
    movie = record["movie"]
    return {
        **summary(record), "content": movie.get("content"), "duration": movie.get("time"),
        "cast": movie.get("actor", []), "directors": movie.get("director", []),
        "trailer": movie.get("trailer_url"), "servers": record["episodes"],
    }


class WatchlistReq(BaseModel):
    saved: bool


class WatchHistoryReq(BaseModel):
    server: str
    episode: str


def movielens_watch_key(movie_id):
    return f"movielens:{movie_id}"


@app.get("/api/my-library")
def my_library(cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    records, linked = catalog_snapshot()
    public = {key: r for key, r in records.items() if not r["hidden"]}
    saved = {}
    for key in accounts.watchlist(cinematch_session):
        if key in public:
            film = summary(public[key])
        elif key not in records and (match := re.fullmatch(r"movielens:([0-9]{1,10})", key)):
            movie_id = int(match[1])
            if movie_id not in movies.index:
                continue
            film = (summary(linked[movie_id]) if movie_id in linked else
                    {**card(movie_id), "key": key, "movielens_id": movie_id})
        else:
            continue
        movie_id = film["movielens_id"]
        saved.setdefault(movielens_watch_key(movie_id) if movie_id is not None else key, film)
    recent = [
        dict(summary(public[item["movie_key"]]), last_server=item["server"], last_episode=item["episode"])
        for item in accounts.watch_history(cinematch_session) if item["movie_key"] in public
    ]
    return {"saved": list(saved.values()), "recent": recent}


@app.put("/api/my-library/{key}/saved")
def save_watchlist(key: str, req: WatchlistReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    record = public_record(key) if req.saved else catalog_snapshot()[0].get(key)
    movie_id = record["movielens_id"] if record else None
    if movie_id is None:
        accounts.set_watch(cinematch_session, key, req.saved)
    else:
        accounts.set_watch(cinematch_session, movielens_watch_key(movie_id), req.saved, legacy_key=key)
    return {"saved": req.saved}


@app.put("/api/my-library/movies/{movie_id}/saved")
def save_movielens_watchlist(movie_id: int, req: WatchlistReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    if movie_id not in movies.index:
        raise HTTPException(404, "Không tìm thấy phim.")
    records, linked = catalog_snapshot()
    record = linked.get(movie_id)
    if not req.saved and record is None:
        record = next((item for item in records.values() if item["movielens_id"] == movie_id), None)
    accounts.set_watch(cinematch_session, movielens_watch_key(movie_id), req.saved,
                       legacy_key=record["key"] if record else None)
    return {"saved": req.saved}


@app.put("/api/my-library/{key}/episode")
def save_watch_history(key: str, req: WatchHistoryReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    record = public_record(key)
    if not any(g["server_name"] == req.server and any(e["name"] == req.episode for e in g["server_data"])
               for g in record["episodes"]):
        raise HTTPException(400, "Nguồn phát hoặc tập phim không còn trong thư viện.")
    accounts.record_watch(cinematch_session, key, req.server, req.episode)
    return {"ok": True}


class CatalogVisibilityReq(BaseModel):
    featured: bool
    hidden: bool


def require_admin(token):
    user = _require_user(token)
    if user["role"] != "admin":
        raise HTTPException(403, "Chức năng này chỉ dành cho quản trị viên.")


@app.get("/api/admin/catalog")
def admin_catalog(cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    return {"items": [summary(record) for record in catalog_snapshot()[0].values()]}


@app.post("/api/admin/catalog", status_code=201)
def admin_import(payload: dict, cinematch_session: str | None = Cookie(default=None),
                 movielens_id: int | None = Query(default=None, ge=1)):
    require_admin(cinematch_session)
    movie = payload.get("movie")
    key = str(movie.get("_id") or movie.get("slug") or "") if isinstance(movie, dict) else ""
    if not re.fullmatch(r"[\w.-]{1,160}", key) or key in (".", ".."):
        raise HTTPException(400, "ID phim hoặc slug không hợp lệ.")
    if movielens_id is not None and (movie.get("type") != "single" or movielens_id not in movies.index):
        raise HTTPException(400, "ID MovieLens phải tồn tại và chỉ dùng để ghép phim lẻ.")
    try:
        record = save_catalog(payload, movielens_id=movielens_id)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    return summary(catalog_snapshot()[0][record["key"]])


@app.put("/api/admin/catalog/{key}")
def admin_visibility(key: str, req: CatalogVisibilityReq, cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    try:
        set_visibility(key, req.featured, req.hidden, CATALOG_DB)
    except KeyError:
        raise HTTPException(404, "Không tìm thấy phim trong thư viện.") from None
    with _CATALOG_LOCK:
        _CATALOG["mtime"] = None
    return {"ok": True}


@app.post("/api/enrich")
def trigger_enrich(cinematch_session: str | None = Cookie(default=None), limit: int = Query(40, ge=1, le=100)):
    try:
        accounts.require_admin(cinematch_session)
    except ValueError as err:
        raise HTTPException(403, str(err))
    if not enrichment_enabled():
        raise HTTPException(503, "Đồng bộ nguồn phim đang tắt.")
    started = start_background_enrich(limit)
    return {"started": started, **enrich_status()}


def _set_session(response: Response, token: str):
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax", max_age=43200, path="/", secure=SECURE_COOKIE)


def _require_user(token: str | None):
    user = accounts.current(token) if token else None
    if not user:
        raise HTTPException(401, "Vui lòng đăng nhập để tiếp tục.")
    return user


class MovieReportReq(BaseModel):
    movie_id: int | None = None
    catalog_key: str | None = Field(default=None, max_length=160)
    category: Literal["Nguồn phát", "Ảnh hoặc poster", "Thông tin phim", "Lỗi khác"]
    details: str = Field(default="", max_length=1000)


@app.post("/api/movie-reports", status_code=201)
def submit_movie_report(req: MovieReportReq, cinematch_session: str | None = Cookie(default=None)):
    user = _require_user(cinematch_session)
    details = req.details.strip()
    title = ""
    if req.catalog_key:
        title = public_record(req.catalog_key)["movie"]["name"]
    elif req.movie_id is not None:
        if req.movie_id not in movies.index:
            raise HTTPException(404, "Không tìm thấy phim.")
        catalog = catalog_map().get(req.movie_id)
        title = catalog["movie"]["name"] if catalog else pretty_title(movies.at[req.movie_id, "title"])
    if not details and (not title or req.category == "Lỗi khác"):
        raise HTTPException(400, "Hãy mô tả lỗi để quản trị viên kiểm tra.")
    accounts.add_movie_report(user["id"], title, req.category, details)
    return {"ok": True}


@app.get("/api/admin/movie-reports")
def admin_movie_reports(cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    return {"items": accounts.movie_reports()}


class MovieRequestReq(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    year: int | None = Field(default=None, ge=1888, le=2100)
    details: str = Field(default="", max_length=1000)


@app.post("/api/movie-requests", status_code=201)
def submit_movie_request(req: MovieRequestReq, cinematch_session: str | None = Cookie(default=None)):
    user = _require_user(cinematch_session)
    title = req.title.strip()
    if not title:
        raise HTTPException(400, "Hãy nhập tên phim bạn muốn yêu cầu.")
    accounts.add_movie_request(user["id"], title, req.year, req.details.strip())
    return {"ok": True}


@app.get("/api/admin/movie-requests")
def admin_movie_requests(cinematch_session: str | None = Cookie(default=None)):
    require_admin(cinematch_session)
    return {"items": accounts.movie_requests()}


def _mask_contact(value: str, edge: int) -> str:
    if len(value) <= 2 * edge:
        return "****"
    return f"{value[:edge]}****{value[-edge:]}"


def _account_payload(user: dict | None) -> dict | None:
    if user is None:
        return None
    local, separator, domain = user["email"].partition("@")
    phone = re.sub(r"\D", "", user["phone"])
    return {
        **user,
        "email": _mask_contact(local, 1) + separator + domain,
        "phone": _mask_contact(phone, 2) if user["phone"] else "",
    }


class RegisterReq(BaseModel):
    username: str
    email: str
    display_name: str
    password: str
    phone: str = ""


class LoginReq(BaseModel):
    identity: str
    password: str


class GoogleReq(BaseModel):
    credential: str


class ProfileReq(BaseModel):
    display_name: str


class AvatarReq(BaseModel):
    avatar_url: str


class PasswordReq(BaseModel):
    old_password: str
    new_password: str


class RecoverReq(BaseModel):
    identity: str
    recovery_code: str
    new_password: str


class RatingReq(BaseModel):
    movie_id: int | None = None
    rating: int | None = None
    clear: bool = False


def verify_google_token(credential: str, client_id: str):
    url = "https://oauth2.googleapis.com/tokeninfo?" + urlencode({"id_token": credential})
    with urlopen(url, timeout=10) as resp:
        data = json.loads(resp.read(65_536))
    if data.get("aud") != client_id:
        raise ValueError("Token Google không khớp ứng dụng.")
    if data.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise ValueError("Nguồn phát hành token Google không hợp lệ.")
    if str(data.get("email_verified")).lower() != "true":
        raise ValueError("Email Google chưa được xác minh.")
    if float(data.get("exp", 0)) <= time.time():
        raise ValueError("Phiên đăng nhập Google đã hết hạn.")
    return data


@app.get("/api/auth/config")
def auth_config():
    cid = "" if os.environ.get("CINEMATCH_OFFLINE") == "1" else os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    return {"google_enabled": bool(cid), "google_client_id": cid}


@app.get("/api/auth/me")
def auth_me(cinematch_session: str | None = Cookie(default=None)):
    user = accounts.current(cinematch_session) if cinematch_session else None
    if not user:
        return {"user": None, "ratings": {}, "watchlist": []}
    return {"user": _account_payload(user), "ratings": accounts.ratings(cinematch_session), "watchlist": list(accounts.watchlist(cinematch_session))}


@app.post("/api/auth/register")
def auth_register(req: RegisterReq, response: Response):
    try:
        recovery = accounts.register(req.username, req.email, req.display_name, req.password, req.phone)
        token = accounts.login(req.username, req.password)
    except ValueError as err:
        raise HTTPException(400, str(err))
    _set_session(response, token)
    return {"user": _account_payload(accounts.current(token)), "recovery_code": recovery}


@app.post("/api/auth/login")
def auth_login(req: LoginReq, response: Response):
    try:
        token = accounts.login(req.identity, req.password)
    except ValueError as err:
        raise HTTPException(401, str(err))
    _set_session(response, token)
    return {"user": _account_payload(accounts.current(token)), "ratings": accounts.ratings(token)}


@app.post("/api/auth/google")
def auth_google(req: GoogleReq, response: Response):
    if os.environ.get("CINEMATCH_OFFLINE") == "1":
        raise HTTPException(503, "Đăng nhập Google đang tắt trong chế độ offline.")
    cid = auth_config()["google_client_id"]
    if not cid:
        raise HTTPException(503, "Máy chủ chưa cấu hình GOOGLE_CLIENT_ID để đăng nhập Google.")
    try:
        info = verify_google_token(req.credential, cid)
        token = accounts.login_google(info["email"], info.get("name", ""), info["sub"])
    except Exception as err:
        raise HTTPException(401, str(err))
    _set_session(response, token)
    return {"user": _account_payload(accounts.current(token)), "ratings": accounts.ratings(token)}


@app.post("/api/auth/logout")
def auth_logout(response: Response, cinematch_session: str | None = Cookie(default=None)):
    if cinematch_session:
        accounts.logout(cinematch_session)
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@app.post("/api/auth/profile")
def auth_profile(req: ProfileReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    try:
        accounts.update_name(cinematch_session, req.display_name)
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"user": _account_payload(accounts.current(cinematch_session))}


@app.post("/api/auth/avatar")
def auth_avatar(req: AvatarReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    try:
        accounts.update_avatar(cinematch_session, req.avatar_url)
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"user": _account_payload(accounts.current(cinematch_session))}


@app.post("/api/auth/password")
def auth_password(req: PasswordReq, response: Response, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    try:
        accounts.change_password(cinematch_session, req.old_password, req.new_password)
    except ValueError as err:
        raise HTTPException(400, str(err))
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@app.post("/api/auth/recover")
def auth_recover(req: RecoverReq):
    try:
        recovery = accounts.recover(req.identity, req.recovery_code, req.new_password)
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"recovery_code": recovery}


@app.post("/api/ratings")
def save_rating(req: RatingReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    try:
        if req.clear:
            accounts.clear_ratings(cinematch_session)
        elif req.movie_id is None:
            raise ValueError("Cần cung cấp movie_id khi thêm hoặc xóa đánh giá.")
        elif req.rating is None:
            accounts.delete_rating(cinematch_session, req.movie_id)
        else:
            if req.movie_id not in movies.index:
                raise ValueError("ID phim không có trong danh mục.")
            accounts.rate(cinematch_session, req.movie_id, req.rating)
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"ratings": accounts.ratings(cinematch_session)}


@app.get("/api/enrich/status")
def enrich_status():
    with _ENRICH_LOCK:
        return {**_SYNC_STATE, "enabled": enrichment_enabled()}


@app.get("/api/movie/{movie_id}")
def movie_detail(movie_id: int, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    if movie_id not in movies.index:
        raise HTTPException(404, "Không tìm thấy phim")
    item = card(movie_id)
    rec = catalog_map().get(movie_id)
    if rec:
        m = rec["movie"]
        item["detail"] = {"name": m.get("name"), "origin_name": m.get("origin_name"), "content": m.get("content"),
                          "director": m.get("director"), "actor": m.get("actor"), "time": m.get("time"),
                          "country": [c["name"] for c in m.get("country", [])], "trailer": m.get("trailer_url"),
                          "episodes": [{"server": g["server_name"], "items": [{"name": e["name"], "embed": e["link_embed"]} for e in g["server_data"]]} for g in rec["episodes"]]}
    elif enrichment_enabled():
        item["enrichment_pending"] = schedule_movie_enrichment(movie_id)
    return item


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/")
@app.get("/watch")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/login")
def login_page():
    return FileResponse(STATIC / "login.html")


@app.get("/register")
def register_page():
    return FileResponse(STATIC / "register.html")


@app.get("/settings")
def settings_page():
    return FileResponse(STATIC / "settings.html")


@app.get("/admin")
def admin_page(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if not accounts.current(token):
        return RedirectResponse("/login", status_code=303)
    require_admin(token)
    return FileResponse(STATIC.parent / "admin.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
