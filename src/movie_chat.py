"""Interpret film conversations and rank playable CineMatch titles."""

import json
import logging
import os
import re
from collections import Counter
from threading import BoundedSemaphore
from typing import Literal
from urllib.request import Request, urlopen

import numpy as np
from pydantic import BaseModel, Field

from src.watch_catalog import search_key


GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-20b"
_GROQ_SLOTS = BoundedSemaphore(3)
_LOG = logging.getLogger(__name__)
_QUESTION = "Hôm nay bạn muốn xem phim theo tâm trạng nào? Bạn thích thể loại nào và có thể loại nào muốn tránh?"
_GENRE_ALIASES = {
    "Action": ("hanh dong",), "Adventure": ("phieu luu",), "Animation": ("hoat hinh",),
    "Children's": ("thieu nhi", "tre em"), "Comedy": ("hai", "hai huoc", "hai kich"),
    "Crime": ("hinh su", "toi pham"), "Documentary": ("tai lieu",),
    "Drama": ("chinh kich", "tam ly", "tam trang", "sau lang", "phim buon"),
    "Fantasy": ("ky ao",), "Film-Noir": ("film noir",), "Horror": ("kinh di", "ma"),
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


class ChatPlan(BaseModel):
    action: Literal["ask", "answer", "recommend", "ratings"]
    reply: str = Field(default="", max_length=1100)
    method: Literal["Auto", "Popularity", "Item-CF", "MF"] = "Auto"
    liked: list[str] = Field(default_factory=list, max_length=18)
    excluded: list[str] = Field(default_factory=list, max_length=18)


def requested_method(text):
    query = re.sub(r"[^a-z0-9]+", " ", search_key(text))
    for label, words in (
        ("Popularity", r"popu\w*|do pho bien|phim pho bien"),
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
    liked, excluded = preference_genres(message, genres)
    method = requested_method(message)
    in_selection = any(
        turn.role == "assistant" and (turn.content == _QUESTION or "Bạn muốn xem" in turn.content)
        for turn in history[-4:]
    )
    wants_movies = bool(re.search(r"\b(?:goi y|chon phim|lua phim|xem gi|muon xem|tim phim|phim nao|de xuat)\b", query))
    if method != "Auto" and not (liked or excluded):
        for turn in reversed(history):
            if turn.role == "user":
                liked, excluded = preference_genres(turn.content, genres)
                if liked or excluded:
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
    if method != "Auto" or ((wants_movies or in_selection) and (liked or excluded or unrestricted or "cham diem" in query)):
        return ChatPlan(action="recommend", method=method, liked=sorted(liked - excluded), excluded=sorted(excluded))
    if (wants_movies or in_selection) and re.search(r"\bbuon\b", query):
        return ChatPlan(action="ask", reply="Bạn muốn xem phim sâu lắng để đồng cảm hay phim nhẹ nhàng để đổi tâm trạng?")
    if wants_movies or in_selection:
        return ChatPlan(action="ask", reply=_QUESTION)
    return ChatPlan(action="answer", reply="Bạn có thể nhờ mình chọn phim theo gu, dùng Popularity, Item-CF hoặc MF, hay hỏi “Tôi đã chấm gì?”.")


def groq_plan(message, history, genres):
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key or not _GROQ_SLOTS.acquire(blocking=False):
        return None
    try:
        model = os.environ.get("GROQ_MODEL", "").strip() or DEFAULT_MODEL
        guide = (
            "Bạn là trợ lý điện ảnh CineMatch, trả lời bằng tiếng Việt, ngắn gọn, không dùng Markdown. "
            "Chỉ hỗ trợ về phim, diễn viên, đạo diễn, thể loại và gợi ý xem. Đừng giả vờ biết tài khoản hoặc điểm đã chấm. "
            "Trả về đúng một JSON với action ('ask', 'answer', 'recommend', 'ratings'), reply (chuỗi), "
            "method ('Auto', 'Popularity', 'Item-CF', 'MF'), liked (mảng thể loại ưu tiên), excluded (mảng thể loại tránh). "
            f"Chỉ dùng thể loại từ danh sách: {', '.join(genres)}. "
            "Nếu người dùng hỏi kiến thức phim, dùng answer và ghi câu trả lời trong reply. "
            "Nếu họ muốn xem điểm đã chấm thì dùng ratings. Khi muốn chọn phim nhưng chưa nêu sở thích, "
            "dùng ask và hỏi ngắn về tâm trạng, thể loại thích hoặc muốn tránh. "
            "Khi đã có đủ gợi ý về tâm trạng hoặc thể loại, hoặc người dùng yêu cầu thuật toán cụ thể hoặc bảo chọn ngay, "
            "dùng recommend, hiểu các sở thích và phương pháp đã nói trong hội thoại, để máy chủ xếp hạng. "
            "Nếu chỉ loại trừ thể loại thì để liked rỗng. Với recommend giữ reply rỗng và không bịa tên phim. "
        )
        request_body = {
            "model": model, "response_format": {"type": "json_object"}, "max_completion_tokens": 850,
            "messages": [{"role": "system", "content": guide},
                         *(turn.model_dump() for turn in history), {"role": "user", "content": message}],
        }
        if model.startswith("openai/gpt-oss-"):
            request_body["reasoning_effort"] = "low"
        request = Request(GROQ_URL, data=json.dumps(request_body).encode("utf-8"),
                          headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with urlopen(request, timeout=12) as response:
            result = json.loads(response.read(128_001))
        return ChatPlan.model_validate_json(result["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, ValueError, OSError) as error:
        _LOG.warning("Groq movie chat unavailable (%s)", type(error).__name__)
        return None
    finally:
        _GROQ_SLOTS.release()


def rank_movies(method, ratings, allowed, base, cf, mf, limit=5):
    positive = any(rating >= 4 for rating in ratings.values())
    if method == "Auto":
        method = "Item-CF" if positive and cf is not None else "Popularity"
    model = cf if method == "Item-CF" else mf if method == "MF" else None
    known = {mid: value for mid, value in ratings.items() if model is not None and mid in model.baseline.movie_index}
    if not known:
        ids, _ = base.recommend(-1, set(ratings), limit, "Popularity", allowed)
        return ids.tolist(), "Popularity"
    if method == "Item-CF":
        scores, _ = cf.score_profile(known)
    else:
        indices = [mf.baseline.movie_index[mid] for mid in known]
        # Fit only the new user's bias and embedding against the existing movie factors.
        design = np.column_stack((np.ones(len(indices)), mf.movie_embeddings[indices]))
        residual = np.asarray(list(known.values())) - mf.mean - mf.movie_bias[indices]
        fitted = np.linalg.solve(design.T @ design + np.eye(design.shape[1]), design.T @ residual)
        scores = mf.mean + mf.movie_bias + fitted[0] + mf.movie_embeddings @ fitted[1:]
    ranked = [(float(score), int(mid)) for mid, score in zip(model.movies, scores)
              if mid in allowed and mid not in ratings]
    ranked.sort(key=lambda item: (-item[0], item[1]))
    return [mid for _, mid in ranked[:limit]], method


def low_rated_genres(ratings, genres_for):
    low, high = Counter(), Counter()
    for mid, rating in ratings.items():
        if rating <= 2:
            low.update(genres_for(mid))
        elif rating >= 4:
            high.update(genres_for(mid))
    return {genre for genre, count in low.items() if genre != "unknown" and count >= 2 and high[genre] == 0}
