"""CineMatch web API: dung lai cac mo hinh da huan luyen (khong huan luyen lai)."""
from contextlib import asynccontextmanager
import json
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd
from fastapi import Cookie, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.accounts import Accounts
from src.catalog_store import DB, ROOT, load as load_catalog, match_movielens, save as save_catalog
from src.demo_resources import load_demo
from src.vsmov_sync import fetch_json, items_from

STATIC = Path(__file__).resolve().parent / "static"
COOKIE_NAME = "cinematch_session"
accounts = Accounts()
_ENRICH_TRIED = set()
_ENRICH_LOCK = threading.Lock()
_SYNC_STATE = {"running": False, "checked": 0, "total": 0, "saved": 0}


def enrich_movie(movie_id, fetcher=fetch_json, saver=save_catalog):
    if movie_id in catalog_map() or movie_id in _ENRICH_TRIED or movie_id not in movies.index:
        return False
    _ENRICH_TRIED.add(movie_id)
    title = pretty_title(movies.loc[movie_id, "title"])
    stop = threading.Event()
    try:
        payload = fetcher("/tim-kiem?" + urlencode({"keyword": title, "limit": 20}), stop)
        for item in items_from(payload):
            if item.get("type") not in (None, "single"):
                continue
            if match_movielens(dict(item, type="single")) != movie_id:
                continue
            detail = fetcher("/phim/" + quote(item["slug"], safe=""), stop)
            if match_movielens(detail.get("movie", {})) != movie_id:
                continue
            saver(detail)
            _CATALOG["mtime"] = None
            return True
    except Exception:
        return False
    return False


def start_background_enrich(limit=40):
    with _ENRICH_LOCK:
        if _SYNC_STATE["running"]:
            return False
        known = set(catalog_map())
        targets = [int(mid) for mid in popular.sort_values(ascending=False).index if int(mid) not in known and int(mid) not in _ENRICH_TRIED][:limit]
        if not targets:
            return False
        _SYNC_STATE.update({"running": True, "checked": 0, "total": len(targets), "saved": 0})

    def worker():
        try:
            for mid in targets:
                if enrich_movie(mid):
                    _SYNC_STATE["saved"] += 1
                _SYNC_STATE["checked"] += 1
                threading.Event().wait(0.4)
        finally:
            _SYNC_STATE["running"] = False

    threading.Thread(target=worker, daemon=True).start()
    return True


@asynccontextmanager
async def lifespan(_app):
    if not os.environ.get("PYTEST_CURRENT_TEST"):
        start_background_enrich(40)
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


_CATALOG = {"mtime": None, "data": {}}


def catalog_map():
    mtime = DB.stat().st_mtime_ns if DB.exists() else None
    if _CATALOG["mtime"] != mtime or mtime is None:
        _CATALOG["data"] = {r["movielens_id"]: r for r in load_catalog() if r.get("movielens_id") is not None}
        _CATALOG["mtime"] = mtime
    return _CATALOG["data"]


def card(movie_id, score=None, note=None):
    row = movies.loc[int(movie_id)]
    rec = catalog_map().get(int(movie_id))
    out = {
        "id": int(movie_id),
        "title": pretty_title(row.title),
        "year": None if pd.isna(row.release_year) else int(row.release_year),
        "genres": [g for g in str(row.genres).split("|") if g and g != "unknown"],
        "poster": rec["movie"].get("poster_url") if rec else None,
        "watchable": bool(rec and rec["episodes"]),
        "ratings": int(popular.get(int(movie_id), 0)),
    }
    if score is not None:
        out["score"] = round(float(score), 3)
    if note:
        out["note"] = note
    return out


def allowed_for(genre):
    if not genre or genre == "Tất cả":
        return None
    return set(movies.index[movies.genres.fillna("").map(lambda x: genre in x.split("|"))])


@app.get("/api/info")
def info():
    return {"users": len(base.users), "movies": len(base.movies), "ratings": len(train),
            "genres": GENRES, "methods": ["Popularity", "Bias-only"] + (["Item-CF"] if cf else []) + (["MF"] if mf else []),
            "evaluation": report.get("evaluation_split", "validation")}


@app.get("/api/movies")
def list_movies(q: str = "", genre: str = "", limit: int = Query(24, ge=1, le=60), offset: int = Query(0, ge=0)):
    ids = popular.sort_values(ascending=False).index
    allowed = allowed_for(genre)
    out = []
    needle = q.casefold().strip()
    for movie_id in ids:
        if allowed is not None and movie_id not in allowed:
            continue
        item = card(movie_id)
        if needle and needle not in item["title"].casefold():
            continue
        out.append(item)
    return {"total": len(out), "items": out[offset: offset + limit]}


class Req(BaseModel):
    ratings: dict[int, int] = {}
    k: int = 10
    genre: str = ""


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
def recommend(req: Req):
    if not 1 <= req.k <= 30:
        raise HTTPException(400, "k phải từ 1 đến 30")
    if any(not 1 <= r <= 5 for r in req.ratings.values()):
        raise HTTPException(400, "Điểm phải từ 1 đến 5")
    ratings = {m: r for m, r in req.ratings.items() if m in movies.index}
    allowed = allowed_for(req.genre)
    if not ratings or cf is None:
        ids, scores = base.recommend(-1, set(ratings), req.k, "Popularity", allowed)
        method, note = "Popularity", "Phim được nhiều người đánh giá tốt nhất. Hãy chấm điểm vài phim để có gợi ý riêng cho bạn."
        items = [card(i, None, f"{int(s)} lượt thích") for i, s in zip(ids, scores)]
    else:
        ids, scores, source = cf.recommend_profile(ratings, len(cf.movies), allowed)
        if source.startswith("Popularity"):
            ids, scores = ids[:req.k], scores[:req.k]
            method, note = "Popularity", "Phim được nhiều người đánh giá tốt nhất. Hãy chấm điểm vài phim để có gợi ý riêng cho bạn."
            items = [card(i, None, f"{int(s)} lượt thích") for i, s in zip(ids, scores)]
        else:
            weights, top_genres = genre_boost_map(ratings)
            boosted = []
            for i, s in zip(ids, scores):
                gs = [g for g in str(movies.loc[int(i), "genres"]).split("|") if g and g != "unknown"]
                overlap = (sum(weights.get(g, 0.0) for g in gs) / len(gs)) if (weights and gs) else 0.0
                boosted.append((int(i), float(s) + 0.75 * overlap))
            boosted.sort(key=lambda x: (-x[1], x[0]))
            top = boosted[:req.k]
            method = "Item-CF"
            note = "Gợi ý dựa trên phim bạn đã chấm" + (f" (ưu tiên gu {', '.join(top_genres)})." if top_genres else ".")
            items = [card(i, s) for i, s in top]
    return {"method": method, "note": note, "rated": len(ratings), "items": items}


@app.get("/api/users")
def users():
    return {"users": [int(u) for u in base.users]}


@app.get("/api/user-recommend")
def user_recommend(user: int, method: str = "MF", k: int = 10, genre: str = ""):
    if user not in base.user_index:
        raise HTTPException(404, "Không có người dùng này")
    if not 1 <= k <= 30:
        raise HTTPException(400, "k phải từ 1 đến 30")
    seen = set(train.loc[train.user_id == user, "movie_id"])
    allowed = allowed_for(genre)
    if method in ("Popularity", "Bias-only"):
        ids, scores = base.recommend(user, seen, k, method, allowed)
    elif method == "Item-CF" and cf:
        ids, scores = cf.recommend(user, seen, k, "Item-CF", allowed)
    elif method == "MF" and mf:
        ids, scores = mf.recommend(user, seen, k, allowed=allowed)
    else:
        raise HTTPException(400, "Phương pháp không hợp lệ")
    history = train[train.user_id == user]
    return {"method": method, "seen": len(seen), "avg_rating": round(float(history.rating.mean()), 2),
            "items": [card(i, s if method != "Popularity" else None, f"{int(s)} lượt thích" if method == "Popularity" else None) for i, s in zip(ids, scores)]}


@app.get("/api/metrics")
def metrics():
    return {"split": report.get("evaluation_split"), "cohort": report.get("cohort"), "metrics": report["metrics"]}


@app.get("/api/watchable")
def watchable():
    return {"items": [card(mid) for mid in catalog_map() if mid in movies.index]}


@app.post("/api/enrich")
def trigger_enrich(cinematch_session: str | None = Cookie(default=None)):
    try:
        accounts.require_admin(cinematch_session)
    except ValueError as err:
        raise HTTPException(403, str(err))
    started = start_background_enrich(40)
    return {"started": started, **_SYNC_STATE}


def _set_session(response: Response, token: str):
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax", max_age=43200, path="/")


def _require_user(token: str | None):
    user = accounts.current(token) if token else None
    if not user:
        raise HTTPException(401, "Vui lòng đăng nhập để tiếp tục.")
    return user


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
    cid = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    return {"google_enabled": bool(cid), "google_client_id": cid}


@app.get("/api/auth/me")
def auth_me(cinematch_session: str | None = Cookie(default=None)):
    user = accounts.current(cinematch_session) if cinematch_session else None
    if not user:
        return {"user": None, "ratings": {}, "watchlist": []}
    return {"user": user, "ratings": accounts.ratings(cinematch_session), "watchlist": list(accounts.watchlist(cinematch_session))}


@app.post("/api/auth/register")
def auth_register(req: RegisterReq, response: Response):
    try:
        recovery = accounts.register(req.username, req.email, req.display_name, req.password, req.phone)
        token = accounts.login(req.username, req.password)
    except ValueError as err:
        raise HTTPException(400, str(err))
    _set_session(response, token)
    return {"user": accounts.current(token), "recovery_code": recovery}


@app.post("/api/auth/login")
def auth_login(req: LoginReq, response: Response):
    try:
        token = accounts.login(req.identity, req.password)
    except ValueError as err:
        raise HTTPException(401, str(err))
    _set_session(response, token)
    return {"user": accounts.current(token), "ratings": accounts.ratings(token)}


@app.post("/api/auth/google")
def auth_google(req: GoogleReq, response: Response):
    cid = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not cid:
        raise HTTPException(503, "Máy chủ chưa cấu hình GOOGLE_CLIENT_ID để đăng nhập Google.")
    try:
        info = verify_google_token(req.credential, cid)
        token = accounts.login_google(info["email"], info.get("name", ""), info["sub"])
    except Exception as err:
        raise HTTPException(401, str(err))
    _set_session(response, token)
    return {"user": accounts.current(token), "ratings": accounts.ratings(token)}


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
    return {"user": accounts.current(cinematch_session)}


@app.post("/api/auth/avatar")
def auth_avatar(req: AvatarReq, cinematch_session: str | None = Cookie(default=None)):
    _require_user(cinematch_session)
    try:
        accounts.update_avatar(cinematch_session, req.avatar_url)
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"user": accounts.current(cinematch_session)}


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
        elif req.rating is None:
            accounts.delete_rating(cinematch_session, req.movie_id)
        else:
            accounts.rate(cinematch_session, int(req.movie_id), int(req.rating))
    except ValueError as err:
        raise HTTPException(400, str(err))
    return {"ratings": accounts.ratings(cinematch_session)}


@app.get("/api/enrich/status")
def enrich_status():
    return dict(_SYNC_STATE)


@app.get("/api/movie/{movie_id}")
def movie_detail(movie_id: int):
    if movie_id not in movies.index:
        raise HTTPException(404, "Không tìm thấy phim")
    if movie_id not in catalog_map() and not os.environ.get("PYTEST_CURRENT_TEST"):
        enrich_movie(movie_id)
    item = card(movie_id)
    rec = catalog_map().get(movie_id)
    if rec:
        m = rec["movie"]
        item["detail"] = {"name": m.get("name"), "origin_name": m.get("origin_name"), "content": m.get("content"),
                          "director": m.get("director"), "actor": m.get("actor"), "time": m.get("time"),
                          "country": [c["name"] for c in m.get("country", [])], "trailer": m.get("trailer_url"),
                          "episodes": [{"server": g["server_name"], "items": [{"name": e["name"], "embed": e["link_embed"]} for e in g["server_data"]]} for g in rec["episodes"]]}
    return item


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/login")
def login_page():
    return FileResponse(STATIC / "login.html")


@app.get("/register")
def register_page():
    return FileResponse(STATIC / "register.html")


@app.get("/settings")
def settings_page():
    return FileResponse(STATIC / "settings.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
