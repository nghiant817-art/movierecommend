import pytest

pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from web.server import app  # noqa: E402

client = TestClient(app)


def test_info_and_movies():
    info = client.get("/api/info").json()
    assert info["movies"] > 1000 and "MF" in info["methods"]
    data = client.get("/api/movies", params={"limit": 5}).json()
    assert len(data["items"]) == 5 and data["total"] > 1000
    assert client.get("/api/movies", params={"q": "toy story"}).json()["items"][0]["title"] == "Toy Story"


def test_recommend_new_user():
    empty = client.post("/api/recommend", json={"ratings": {}, "k": 5}).json()
    assert empty["method"] == "Popularity" and len(empty["items"]) == 5
    rated = {"1": 5, "50": 5, "181": 4, "172": 4, "174": 5}
    out = client.post("/api/recommend", json={"ratings": rated, "k": 10}).json()
    assert out["method"] == "Item-CF" and len(out["items"]) == 10
    assert not {1, 50, 181, 172, 174} & {i["id"] for i in out["items"]}
    act = client.post("/api/recommend", json={"ratings": {"50": 5, "181": 5, "121": 5, "300": 5, "174": 5}, "k": 10}).json()
    assert sum("Action" in i["genres"] for i in act["items"]) >= 7


def test_validation():
    assert client.post("/api/recommend", json={"ratings": {"1": 9}}).status_code == 400
    assert client.post("/api/recommend", json={"ratings": {}, "k": 0}).status_code == 400
    assert client.get("/api/user-recommend", params={"user": 999999}).status_code == 404


def test_user_methods_and_metrics():
    for method in ["Popularity", "Bias-only", "Item-CF", "MF"]:
        out = client.get("/api/user-recommend", params={"user": 1, "method": method, "k": 5}).json()
        assert len(out["items"]) == 5
    metrics = client.get("/api/metrics").json()["metrics"]
    assert {m["model"] for m in metrics} >= {"Popularity", "Item-CF", "MF"}


def test_enrich_movie_mocked():
    from web import server
    saved = []

    def fake_fetch(path, _stop):
        if path.startswith("/tim-kiem"):
            return {"items": [{"name": "Câu Chuyện Đồ Chơi", "origin_name": "Toy Story", "year": 1995, "slug": "cau-chuyen-do-choi"}]}
        return {"status": True, "movie": {"name": "Câu Chuyện Đồ Chơi", "origin_name": "Toy Story", "year": 1995, "slug": "cau-chuyen-do-choi", "type": "single"}, "episodes": []}

    server._ENRICH_TRIED.discard(1)
    if 1 not in server.catalog_map():
        assert server.enrich_movie(1, fetcher=fake_fetch, saver=saved.append) is True
        assert len(saved) == 1


def test_auth_lifecycle_and_isolation(tmp_path, monkeypatch):
    from src.accounts import Accounts
    from web import server

    monkeypatch.setattr(server, "accounts", Accounts(tmp_path / "acc.sqlite3"))
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)

    c1 = TestClient(app)
    reg = c1.post("/api/auth/register", json={"username": "alice", "email": "alice@example.com", "display_name": "Alice", "password": "correct horse battery staple", "phone": "0912345678"})
    assert reg.status_code == 200 and reg.json()["recovery_code"]
    assert reg.json()["user"]["phone"] == "0912345678"
    assert c1.post("/api/auth/avatar", json={"avatar_url": "data:image/png;base64,AAA"}).json()["user"]["avatar_url"].startswith("data:image/")
    assert c1.get("/login").status_code == 200 and c1.get("/register").status_code == 200 and c1.get("/settings").status_code == 200
    code = reg.json()["recovery_code"]
    assert c1.post("/api/ratings", json={"movie_id": 1, "rating": 5}).json()["ratings"] == {"1": 5}
    assert c1.post("/api/enrich").status_code == 403

    c2 = TestClient(app)
    c2.post("/api/auth/register", json={"username": "bob_user", "email": "bob@example.com", "display_name": "Bob", "password": "another long passphrase"})
    assert c2.get("/api/auth/me").json()["ratings"] == {}

    assert c1.post("/api/auth/password", json={"old_password": "correct horse battery staple", "new_password": "new long secure passphrase"}).status_code == 200
    assert c1.get("/api/auth/me").json()["user"] is None
    assert c1.post("/api/auth/login", json={"identity": "alice", "password": "correct horse battery staple"}).status_code == 401
    assert c1.post("/api/auth/recover", json={"identity": "alice", "recovery_code": code, "new_password": "recovered long passphrase"}).status_code == 200
    assert c1.post("/api/auth/login", json={"identity": "alice", "password": "recovered long passphrase"}).status_code == 200
    assert c1.post("/api/auth/logout").status_code == 200
    assert c1.get("/api/auth/me").json()["user"] is None

    assert c2.post("/api/auth/google", json={"credential": "tok"}).status_code == 503
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(server, "verify_google_token", lambda _cred, _cid: {"email": "guser@gmail.com", "name": "G User", "sub": "sub-123"})
    g = c2.post("/api/auth/google", json={"credential": "tok"})
    assert g.status_code == 200 and g.json()["user"]["email"] == "guser@gmail.com"
