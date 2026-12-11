"""Interpret film conversations and rank playable CineMatch titles."""

import json
import logging
import os
import re
from collections import Counter
from threading import BoundedSemaphore, Lock
from time import monotonic
from typing import Literal
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
from pydantic import BaseModel, Field

from src.watch_catalog import search_key


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"
_GROQ_SLOTS = BoundedSemaphore(3)
_GROQ_PROBE_LOCK = Lock()
_GROQ_PROBE_TTL = 180
_last_groq_check = (float("-inf"), "checking")
_LOG = logging.getLogger(__name__)
_QUESTION = "Hôm nay bạn muốn xem phim theo tâm trạng nào? Bạn thích thể loại nào và có thể loại nào muốn tránh?"
_MOOD_QUESTION = "Mình hiểu. Bạn muốn một phim sâu lắng để đồng cảm hay một phim nhẹ nhàng để đổi tâm trạng?"
_MOOD = r"buon|co don|hut hang|tam trang kho chiu|sad|lonely|feeling down"
_MORE = r"phim khac|them phim|con phim nao|doi danh sach"
_GENRE_ALIASES = {
    "Action": ("hanh dong",), "Adventure": ("phieu luu",), "Animation": ("hoat hinh",),
    "Children's": ("thieu nhi", "tre em"), "Comedy": ("phim hai", "hai huoc", "hai kich"),
    "Crime": ("hinh su", "toi pham"), "Documentary": ("tai lieu",),
    "Drama": ("chinh kich", "tam ly", "phim tam trang", "sau lang", "phim buon"),
    "Fantasy": ("ky ao",), "Film-Noir": ("film noir",), "Horror": ("kinh di", "phim ma"),
    "Musical": ("nhac kich", "phim nhac"), "Mystery": ("bi an", "trinh tham"),
    "Romance": ("lang man", "tinh cam"), "Sci-Fi": ("vien tuong", "khoa hoc vien tuong", "sci fi"),
    "Thriller": ("giat gan", "hoi hop"), "War": ("chien tranh",), "Western": ("cao boi", "mien tay"),
}


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1100)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=800)
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)
    recent_keys: list[str] = Field(default_factory=list, max_length=25)


class ChatPlan(BaseModel):
    action: Literal["ask", "answer", "recommend", "ratings", "synopsis"]
    reply: str = Field(default="", max_length=1100)
    method: Literal["Auto", "Popularity", "Item-CF", "MF"] = "Auto"
    liked: list[str] = Field(default_factory=list, max_length=18)
    excluded: list[str] = Field(default_factory=list, max_length=18)
    title: str = Field(default="", max_length=200)
    different: bool = False


def requested_method(text):
    query = re.sub(r"[^a-z0-9]+", " ", search_key(text))
    for label, words in (
        ("Popularity", r"popularity|popu|do pho bien|phim pho bien"),
        ("Item-CF", r"item cf|item based|collaborative filtering"),
        ("MF", r"mf|matrix factorization|phan ra ma tran"),
    ):
        if re.search(rf"\b(?:{words})\b", query):
            return label
    return "Auto"


def preference_genres(text, genres):
    liked, excluded = set(), set()
    for clause in re.split(r"[,.;!?\n]|\bnhưng\b", text, flags=re.I):
        clause = search_key(clause)
        parts = re.split(r"\b(?:khong thich|khong muon|khong xem|bo qua|ngoai tru|tranh|ghet|tru|khong)\b", clause, maxsplit=1)
        for segment, target in zip(parts, (liked, excluded)):
            for genre in genres:
                names = (search_key(genre), *_GENRE_ALIASES.get(genre, ()))
                if any(re.search(rf"\b{re.escape(name)}\b", segment) for name in names):
                    target.add(genre)
    return liked - excluded, excluded


def synopsis_title(message):
    query = search_key(message).strip(" .!?")
    patterns = (
        r"(?:(?:hay|cho minh|cho toi)\s+)?(?:noi dung(?: tom tat)?|tom tat(?: noi dung)?) phim(?:\s*[:\-]?\s+(.+))?",
        r"phim (.+) (?:noi ve gi|co noi dung gi)",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, query)
        if match:
            return match.group(1) or ""
    return None


def local_plan(message, history, genres):
    query = search_key(message)
    if re.search(r"\b(?:toi|minh) da cham (?:gi|nhung phim nao|bao nhieu)|\blich su cham diem\b|\bxem diem (?:cua toi|toi da cham)\b", query):
        return ChatPlan(action="ratings")
    title = synopsis_title(message)
    if title is not None:
        return ChatPlan(action="synopsis", title=title)
    liked, excluded = preference_genres(message, genres)
    method = requested_method(message)
    different = bool(re.search(rf"\b(?:{_MORE})\b", query))
    mood = bool(re.search(rf"\b(?:{_MOOD})\b", query))
    last_reply = history[-1].content if history and history[-1].role == "assistant" else ""
    in_selection = bool(
        last_reply in (_QUESTION, _MOOD_QUESTION) or "\nPhim vừa gợi ý: " in last_reply
    )
    wants_movies = different or bool(
        re.search(r"\b(?:goi y|chon phim|lua phim|xem gi|muon xem|tim phim|phim nao|de xuat)\b", query)
    )
    if mood and not (liked or excluded) and method == "Auto":
        return ChatPlan(action="ask", reply=_MOOD_QUESTION)
    previous = next((turn.content for turn in reversed(history) if turn.role == "user"), "")
    if different or method != "Auto":
        for turn in reversed(history):
            if turn.role == "user":
                previous_liked, previous_excluded = preference_genres(turn.content, genres)
                if previous_liked or previous_excluded:
                    liked = liked or previous_liked
                    excluded |= previous_excluded - liked
                    break
    unrestricted = bool(re.search(r"\b(?:bat ky|gi cung duoc|the nao cung duoc|khong ken|duoc het)\b", query))
    if (wants_movies or in_selection) and not liked:
        for words, suggestions in (
            (r"thu gian|nhe nhang|hai huoc|vui ve", {"Comedy", "Animation"}),
            (r"romantic|lang man|chua lanh", {"Romance", "Drama"}),
            (r"kich tinh|cang thang|hoi hop", {"Thriller", "Action"}),
        ):
            if re.search(rf"\b(?:{words})\b", query):
                liked |= suggestions & set(genres)
    if method != "Auto" or different or ((wants_movies or in_selection) and (liked or excluded or unrestricted or "cham diem" in query)):
        return ChatPlan(action="recommend", method=method, liked=sorted(liked - excluded), excluded=sorted(excluded),
                        different=different)
    if wants_movies or (in_selection and last_reply != _QUESTION):
        reply = _MOOD_QUESTION if re.search(rf"\b(?:{_MOOD})\b", search_key(previous)) else _QUESTION
        return ChatPlan(action="ask", reply=reply)
    return ChatPlan(action="answer", reply="Mình chưa hiểu ý câu này. Bạn có thể nói tên phim đang nghĩ tới hoặc gõ “gợi ý phim” để mình giúp chọn.")


def _groq_completion(messages, max_tokens):
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        return None, "unconfigured"
    if not _GROQ_SLOTS.acquire(blocking=False):
        return None, "busy"
    try:
        model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
        request_body = {
            "model": model, "response_format": {"type": "json_object"}, "max_completion_tokens": max_tokens, "messages": messages,
        }
        if model.startswith("openai/gpt-oss-"):
            request_body["reasoning_effort"] = "low"
            request_body["reasoning_format"] = "hidden"
        request = Request(
            GROQ_URL, data=json.dumps(request_body).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "User-Agent": "CineMatch/1.0"},
        )
        with urlopen(request, timeout=12) as response:
            result = json.loads(response.read(128_001))
        return ChatPlan.model_validate_json(result["choices"][0]["message"]["content"]), "ready"
    except HTTPError as error:
        _LOG.warning("Groq movie chat unavailable (HTTP %s)", error.code)
        reason = {401: "credentials", 403: "permissions", 429: "rate_limit"}.get(error.code, "unavailable")
        return None, reason
    except OSError as error:
        _LOG.warning("Groq movie chat unavailable (%s)", type(error).__name__)
        return None, "unavailable"
    except (KeyError, IndexError, TypeError, ValueError) as error:
        _LOG.warning("Groq movie chat returned an invalid response (%s)", type(error).__name__)
        return None, "invalid_response"
    finally:
        _GROQ_SLOTS.release()


def groq_plan(message, history, genres):
    guide = (
        "Bạn là trợ lý CineMatch. Trả lời tự nhiên, ngắn gọn, không dùng Markdown. "
        "Dùng tiếng Việt mặc định và đổi ngôn ngữ nếu người dùng muốn. Hiểu cả câu ngắn, viết tắt, tiếng Anh "
        "và cách gõ phiên âm nếu bạn nhận ra. Có thể chào hỏi hoặc đáp lại cảm xúc rồi nối sang việc chọn phim. "
        "Trao đổi thoải mái về lựa phim, tâm trạng, nội dung, diễn viên, đánh giá và so sánh phim. "
        "Theo mạch hội thoại, đặc biệt với câu ngắn như 'tôi buồn cơ mà', 'nhẹ nhàng thôi' hoặc 'còn phim nào'. "
        "Khi người dùng sửa ý, ưu tiên yêu cầu mới. 'Tôi buồn' có thể là muốn đồng cảm hoặc muốn đổi tâm trạng. "
        "Nếu hai hướng đều hợp lý, hỏi đúng một câu hữu ích hoặc đề xuất một hướng và nói rõ giả định. "
        "Tránh hỏi lại thông tin họ đã nêu. Nếu hỏi ý kiến hay kiến thức phim, trả lời trực tiếp bằng action answer. "
        "Nếu hỏi tóm tắt một phim cụ thể, dùng synopsis và điền title (tên phim, kèm năm nếu có), "
        "thêm câu tóm tắt không tiết lộ nút thắt trong reply để dùng nếu thư viện thiếu nội dung. Nếu không chắc, hãy nói vậy. "
        "Dùng ratings khi họ muốn xem các phim mình đã chấm. Điểm tài khoản chỉ được CineMatch xử lý. "
        "Dùng recommend khi họ cần danh sách phim, kể cả khi nhờ chọn giúp mà không nêu thể loại. "
        "Với recommend, dùng reply để phản hồi tự nhiên về yêu cầu và nói bạn chọn theo hướng nào. "
        "CineMatch sẽ thêm các thẻ phim sau khi xếp hạng. Đừng nêu tên phim sắp được gợi ý, số lượng, thuật toán đã chạy "
        "hay cam kết có nguồn phát trong reply. Khi người dùng muốn phim khác, đặt different=true và giữ sở thích còn hiệu lực. "
        "Trả một JSON gồm action (ask, answer, recommend, ratings hoặc synopsis), reply, "
        "method (Auto, Popularity, Item-CF hoặc MF), liked và excluded (mảng thể loại), title (chuỗi), different (boolean). "
        "Để method là Auto trừ khi người dùng yêu cầu rõ một thuật toán (ví dụ 'popu' là Popularity). "
        "Nếu chỉ muốn loại trừ thì để liked rỗng. "
        f"Chỉ dùng thể loại từ danh sách: {', '.join(genres)}."
    )
    messages = [{"role": "system", "content": guide}, *(turn.model_dump() for turn in history),
                {"role": "user", "content": message}]
    result, status = _groq_completion(messages, max_tokens=1200)
    global _last_groq_check
    _last_groq_check = (monotonic(), status)
    return result, status


def groq_health():
    global _last_groq_check
    checked_at, state = _last_groq_check
    if monotonic() - checked_at < _GROQ_PROBE_TTL or not _GROQ_PROBE_LOCK.acquire(blocking=False):
        return state
    try:
        checked_at, state = _last_groq_check
        if monotonic() - checked_at < _GROQ_PROBE_TTL:
            return state
        messages = [{"role": "user", "content": 'Health check. Return only this JSON: {"action":"answer","reply":"OK"}'}]
        _, status = _groq_completion(messages, max_tokens=256)
        if _last_groq_check[0] == checked_at:
            _last_groq_check = (monotonic(), status)
        return _last_groq_check[1]
    finally:
        _GROQ_PROBE_LOCK.release()


def _personal_order(method, model, ratings, allowed):
    if model is None:
        return []
    known = {mid: rating for mid, rating in ratings.items() if mid in model.baseline.movie_index}
    if not known:
        return []
    if method == "Item-CF":
        scores, _ = model.score_profile(known)
    else:
        indices = [model.baseline.movie_index[mid] for mid in known]
        # Fit only the new user's bias and embedding against the existing movie factors.
        design = np.column_stack((np.ones(len(indices)), model.movie_embeddings[indices]))
        residual = np.asarray(list(known.values())) - model.mean - model.movie_bias[indices]
        fitted = np.linalg.solve(design.T @ design + np.eye(design.shape[1]), design.T @ residual)
        scores = model.mean + model.movie_bias + fitted[0] + model.movie_embeddings @ fitted[1:]
    ranked = [(float(score), int(mid)) for mid, score in zip(model.movies, scores)
              if mid in allowed and mid not in ratings]
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [mid for _, mid in ranked]


def rank_movies(method, ratings, allowed, base, cf, mf, limit=5):
    models = {"Item-CF": cf, "MF": mf}
    if method in models:
        ranked = _personal_order(method, models[method], ratings, allowed)
        if ranked:
            return ranked[:limit], method
    cutoff = max(limit, len(allowed)) if method == "Auto" else limit
    popular, _ = base.recommend(-1, set(ratings), cutoff, "Popularity", allowed)
    if method != "Auto" or not ratings:
        return popular[:limit].tolist(), "Popularity"

    orders = {name: _personal_order(name, model, ratings, allowed) for name, model in models.items()}
    active = [name for name, ranking in orders.items() if ranking]
    if not active:
        return popular[:limit].tolist(), "Popularity"
    # Fuse ranks so the popularity counts and the two predicted score scales are comparable.
    combined = Counter()
    for ranking in (popular.tolist(), *(orders[name] for name in active)):
        for position, mid in enumerate(ranking, 1):
            combined[mid] += 1 / (20 + position)
    ranked = sorted(combined, key=lambda mid: (-combined[mid], mid))
    return ranked[:limit], " + ".join(["Popularity", *active])


def low_rated_genres(ratings, genres_for):
    low, high = Counter(), Counter()
    for mid, rating in ratings.items():
        if rating <= 2:
            low.update(genres_for(mid))
        elif rating >= 4:
            high.update(genres_for(mid))
    return {genre for genre, count in low.items() if genre != "unknown" and count >= 2 and high[genre] == 0}
