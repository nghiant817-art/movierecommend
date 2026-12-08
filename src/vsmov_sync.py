import csv
import json
import re
import threading
from collections import deque
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from src.catalog_store import ROOT, load, match_movielens, save


BASE = "https://vsmov.com/api"


def fetch_json(path, stop):
    for attempt in range(3):
        if stop.is_set():
            raise InterruptedError("Đã dừng")
        try:
            request = Request(BASE + path, headers={"Accept": "application/json", "User-Agent": "CineMatch/1.0"})
            with urlopen(request, timeout=15) as response:
                raw = response.read(5_000_001)
                if len(raw) > 5_000_000:
                    raise ValueError("Phản hồi vượt quá 5 MB.")
                payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ValueError("API không trả về object JSON.")
            if payload.get("status") is False or payload.get("status") == "error":
                raise ValueError("Nguồn API báo thất bại.")
            return payload
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise ValueError(f"Nguồn API trả HTTP {error.code}.") from None
            stop.wait(min(30, max(2 ** attempt, int(error.headers.get("Retry-After", "0")) if error.headers.get("Retry-After", "").isdigit() else 0)))
        except (URLError, TimeoutError, OSError) as error:
            if attempt == 2:
                raise ValueError(f"Không kết nối được VSMOV (DNS/mạng hoặc hết thời gian): {error}") from None
            stop.wait(2 ** attempt)
    raise InterruptedError("Đã dừng")


def items_from(payload):
    data = payload.get("data", payload)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Chưa nhận dạng được danh sách API: cần items hoặc data.items.")
    result = []
    for item in data["items"]:
        if not isinstance(item, dict):
            continue
        slug = item.get("slug")
        if isinstance(slug, str) and re.fullmatch(r"[\w-]+", slug):
            result.append(item)
    return result


def make_tasks(mode, start, count):
    if mode == "latest":
        return [{"kind": "list", "path": f"/danh-sach/phim-moi-cap-nhat?page={start}", "page": start, "end": start + 9}]
    path = ROOT / "data/processed/movies.csv"
    known = {row["movielens_id"] for row in load() if row["movielens_id"] is not None}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        movies = [r for r in csv.DictReader(handle) if int(r["movie_id"]) not in known]
    tasks = []
    for row in movies[start - 1:start - 1 + count]:
        title = re.sub(r"\s*\(\d{4}\)$", "", row["title"])
        title = re.sub(r"^(.*), (The|A|An)$", r"\2 \1", title)
        tasks.append({"kind": "search", "path": "/tim-kiem?" + urlencode({"keyword": title, "limit": 20}), "target": int(row["movie_id"]), "title": title})
    return tasks


class SyncJob:
    def __init__(self, tasks, limit=20, fetcher=fetch_json, saver=save):
        self.tasks = deque(tasks)
        self.limit = limit
        self.fetcher = fetcher
        self.saver = saver
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.state = {"running": True, "saved": 0, "linked": 0, "attempted": 0, "skipped": 0, "current": "Chuẩn bị", "errors": [], "pending": [], "logs": []}
        self.seen = set()

    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.state))

    def update(self, **changes):
        with self.lock:
            self.state.update(changes)

    def increment(self, name):
        with self.lock:
            self.state[name] += 1

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def run(self):
        task = None
        try:
            while self.tasks and not self.stop.is_set():
                task = self.tasks.popleft()
                if task["kind"] == "detail" and self.snapshot()["attempted"] >= self.limit:
                    self.tasks.appendleft(task)
                    break
                self.update(current=task.get("title") or task["path"])
                if task["kind"] == "detail":
                    self.increment("attempted")
                try:
                    payload = self.fetcher(task["path"], self.stop)
                    if self.stop.is_set():
                        self.tasks.appendleft(task)
                        break
                    if task["kind"] == "detail":
                        if task.get("target") is not None and match_movielens(payload.get("movie", {})) != task["target"]:
                            self.increment("skipped")
                            continue
                        record = self.saver(payload)
                        self.increment("saved")
                        if record["movielens_id"] is not None:
                            self.increment("linked")
                        with self.lock:
                            self.state["logs"].append(record["movie"]["name"])
                    else:
                        items = items_from(payload)
                        details = []
                        for item in items:
                            slug = item["slug"]
                            if slug in self.seen:
                                continue
                            if task["kind"] == "search":
                                candidate = dict(item, type="single")
                                if item.get("type") not in (None, "single") or match_movielens(candidate) != task["target"]:
                                    continue
                            self.seen.add(slug)
                            details.append({"kind": "detail", "path": "/phim/" + quote(slug, safe=""), "target": task.get("target"), "title": str(item.get("name") or slug)})
                        if task["kind"] == "search" and not details:
                            self.increment("skipped")
                        if task["kind"] == "list" and details and task["page"] < task["end"]:
                            page = task["page"] + 1
                            self.tasks.appendleft(dict(task, page=page, path=f"/danh-sach/phim-moi-cap-nhat?page={page}"))
                        self.tasks.extendleft(reversed(details))
                except InterruptedError:
                    self.tasks.appendleft(task)
                    break
                except Exception as error:
                    with self.lock:
                        self.state["errors"].append({"task": task, "message": str(error)})
                    if task["kind"] != "detail":
                        break
                self.stop.wait(0.6)
        finally:
            self.update(running=False, pending=list(self.tasks), current="Đã dừng" if self.stop.is_set() else "Đã kết thúc lượt đồng bộ")
