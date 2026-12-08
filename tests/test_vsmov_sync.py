from src.vsmov_sync import SyncJob, items_from


def test_pagination_dedup_limit_and_save():
    calls = []
    saved = []
    def fetch(path, stop):
        calls.append(path)
        if path.endswith("page=1"):
            return {"items": [{"slug": "one"}, {"slug": "one"}, {"slug": "two"}]}
        return {"name": path}
    def save(payload):
        saved.append(payload)
        return {"movielens_id": 286, "movie": {"name": "Film"}}
    job = SyncJob([{"kind": "list", "path": "?page=1", "page": 1, "end": 2}], 1, fetch, save)
    job.stop.wait = lambda timeout: False
    job.run()
    state = job.snapshot()
    assert state["saved"] == 1
    assert state["linked"] == 1
    assert state["pending"][0]["path"] == "/phim/two"
    assert calls == ["?page=1", "/phim/one"]


def test_failure_retry_keeps_task_and_existing_success():
    def fetch(path, stop):
        if path == "/phim/bad":
            raise ValueError("network")
        return {}
    job = SyncJob([{"kind": "detail", "path": "/phim/bad"}, {"kind": "detail", "path": "/phim/good"}], 2, fetch, lambda p: {"movielens_id": None, "movie": {"name": "Good"}})
    job.stop.wait = lambda timeout: False
    job.run()
    state = job.snapshot()
    assert state["attempted"] == 2
    assert state["saved"] == 1
    assert state["errors"][0]["task"]["path"] == "/phim/bad"
    assert not state["running"]


def test_stop_preserves_queue_without_save():
    job = SyncJob([{"kind": "detail", "path": "/phim/one"}])
    job.stop.set()
    job.run()
    assert len(job.snapshot()["pending"]) == 1
    assert job.snapshot()["saved"] == 0


def test_nested_list_schema_and_unsafe_slugs():
    assert items_from({"data": {"items": [{"slug": "film"}, {"slug": "../bad"}]}}) == [{"slug": "film"}]
