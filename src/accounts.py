import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


DB = Path(__file__).resolve().parents[1] / "data/accounts.sqlite3"
ITERATIONS = 600_000


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password):
    salt = secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return f"{ITERATIONS}${salt}${value}"


def matches(password, encoded):
    rounds, salt, expected = encoded.split("$")
    value = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
    return hmac.compare_digest(value, expected)


def validate_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise ValueError("Mật khẩu cần từ 12 đến 128 ký tự. Nên dùng một cụm từ dài, khó đoán.")


class Accounts:
    def __init__(self, path=DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL, recovery_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'member', created REAL NOT NULL,
                    google_sub TEXT, phone TEXT DEFAULT '', avatar_url TEXT DEFAULT '');
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS attempts (
                    identity TEXT PRIMARY KEY, count INTEGER NOT NULL, until_time REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS ratings (
                    user_id INTEGER NOT NULL REFERENCES users(id), movie_id INTEGER NOT NULL,
                    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), PRIMARY KEY(user_id,movie_id));
                CREATE TABLE IF NOT EXISTS watchlist (
                    user_id INTEGER NOT NULL REFERENCES users(id), movie_key TEXT NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY(user_id,movie_key));
                CREATE TABLE IF NOT EXISTS watch_history (
                    user_id INTEGER NOT NULL REFERENCES users(id), movie_key TEXT NOT NULL,
                    server TEXT NOT NULL, episode TEXT NOT NULL, watched_at REAL NOT NULL,
                    PRIMARY KEY(user_id,movie_key));
                CREATE TABLE IF NOT EXISTS movie_reports (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                    movie_title TEXT NOT NULL, category TEXT NOT NULL, details TEXT NOT NULL,
                    created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS movie_requests (
                    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                    title TEXT NOT NULL, year INTEGER, details TEXT NOT NULL, created REAL NOT NULL);
            ''')
            cols = {r[1] for r in db.execute("PRAGMA table_info(users)")}
            if "google_sub" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN google_sub TEXT")
            if "phone" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
            if "avatar_url" not in cols:
                db.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT DEFAULT ''")

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def register(self, username, email, display_name, password, phone=""):
        username = username.strip().casefold()
        email = email.strip().casefold()
        display_name = display_name.strip()
        phone = (phone or "").strip()
        if not re.fullmatch(r"[a-z0-9_]{3,32}", username):
            raise ValueError("Tên đăng nhập gồm 3–32 chữ thường, số hoặc dấu gạch dưới.")
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise ValueError("Email chưa đúng định dạng.")
        if phone and not re.fullmatch(r"[0-9+\-\s]{8,20}", phone):
            raise ValueError("Số điện thoại chưa đúng định dạng.")
        if not 1 <= len(display_name) <= 60:
            raise ValueError("Tên hiển thị cần từ 1 đến 60 ký tự.")
        validate_password(password)
        recovery = secrets.token_urlsafe(24)
        encoded = password_hash(password)
        try:
            with self.connection() as db:
                db.execute("INSERT INTO users(username,email,display_name,password_hash,recovery_hash,created,phone) VALUES(?,?,?,?,?,?,?)",
                           (username, email, display_name, encoded, digest(recovery), time.time(), phone))
        except sqlite3.IntegrityError:
            raise ValueError("Không thể đăng ký với tên đăng nhập hoặc email này. Hãy dùng thông tin khác hoặc đăng nhập.") from None
        return recovery

    def _blocked(self, db, identity):
        row = db.execute("SELECT * FROM attempts WHERE identity=?", (identity,)).fetchone()
        return row and row["count"] >= 5 and row["until_time"] > time.time()

    def _failure(self, db, identity):
        now = time.time()
        db.execute("INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(identity) DO UPDATE SET count=CASE WHEN until_time<? THEN 1 ELSE count+1 END,until_time=?", (identity, now + 900, now, now + 900))

    def login(self, identity, password):
        identity = identity.strip().casefold()[:254]
        key = digest("login:" + identity)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._blocked(db, key):
                raise ValueError("Đã thử quá nhiều lần. Vui lòng thử lại sau 15 phút.")
            row = db.execute("SELECT * FROM users WHERE username=? OR email=?", (identity, identity)).fetchone()
            encoded = row["password_hash"] if row else f"{ITERATIONS}$" + "00" * 16 + "$" + "00" * 32
            valid = matches(password[:129], encoded)
            if not row or not valid or len(password) > 128:
                self._failure(db, key)
                error = True
            else:
                db.execute("DELETE FROM attempts WHERE identity=?", (key,))
                token = secrets.token_urlsafe(32)
                db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
                db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), row["id"], time.time() + 43200))
                error = False
        if error:
            raise ValueError("Tên đăng nhập/email hoặc mật khẩu không đúng.")
        return token

    def _user(self, db, token):
        row = db.execute("SELECT u.id,u.username,u.email,u.display_name,u.role,COALESCE(u.phone,'') AS phone,COALESCE(u.avatar_url,'') AS avatar_url FROM users u JOIN sessions s ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?", (digest(token or ""), time.time())).fetchone()
        if row is None:
            raise ValueError("Vui lòng đăng nhập lại để tiếp tục.")
        return dict(row)

    def current(self, token):
        with self.connection() as db:
            try:
                return self._user(db, token)
            except ValueError:
                return None

    def logout(self, token):
        with self.connection() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (digest(token or ""),))

    def change_password(self, token, old, new):
        validate_password(new)
        with self.connection() as db:
            user = self._user(db, token)
            key = digest(f"change:{user['id']}")
            if self._blocked(db, key):
                raise ValueError("Đã thử quá nhiều lần. Vui lòng thử lại sau 15 phút.")
            row = db.execute("SELECT password_hash FROM users WHERE id=?", (user["id"],)).fetchone()
            valid = matches(old[:129], row[0]) and len(old) <= 128
            if not valid:
                self._failure(db, key)
            else:
                db.execute("UPDATE users SET password_hash=? WHERE id=?", (password_hash(new), user["id"]))
                db.execute("DELETE FROM sessions WHERE user_id=?", (user["id"],))
                db.execute("DELETE FROM attempts WHERE identity=?", (key,))
        if not valid:
            raise ValueError("Mật khẩu hiện tại không đúng.")

    def recover(self, identity, code, new):
        validate_password(new)
        identity = identity.strip().casefold()[:254]
        key = digest("recover:" + identity)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._blocked(db, key):
                raise ValueError("Đã thử quá nhiều lần. Vui lòng thử lại sau 15 phút.")
            row = db.execute("SELECT * FROM users WHERE username=? OR email=?", (identity, identity)).fetchone()
            valid = bool(row and hmac.compare_digest(digest(code.strip()), row["recovery_hash"]))
            if not valid:
                self._failure(db, key)
            else:
                recovery = secrets.token_urlsafe(24)
                db.execute("UPDATE users SET password_hash=?,recovery_hash=? WHERE id=?", (password_hash(new), digest(recovery), row["id"]))
                db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
                for name in (row["username"], row["email"]):
                    db.execute("DELETE FROM attempts WHERE identity=?", (digest("login:" + name),))
                db.execute("DELETE FROM attempts WHERE identity=?", (key,))
        if not valid:
            raise ValueError("Thông tin tài khoản hoặc mã khôi phục không đúng.")
        return recovery

    def update_name(self, token, name):
        if not 1 <= len(name.strip()) <= 60:
            raise ValueError("Tên hiển thị cần từ 1 đến 60 ký tự.")
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("UPDATE users SET display_name=? WHERE id=?", (name.strip(), user["id"]))

    def update_avatar(self, token, avatar_url):
        avatar_url = (avatar_url or "").strip()
        if avatar_url and not (avatar_url.startswith("data:image/") or re.match(r"^https?://", avatar_url, re.I)):
            raise ValueError("Ảnh đại diện phải là URL http/https hoặc ảnh tải lên hợp lệ.")
        if len(avatar_url) > 400_000:
            raise ValueError("Ảnh đại diện quá lớn (tối đa ~300 KB).")
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("UPDATE users SET avatar_url=? WHERE id=?", (avatar_url, user["id"]))

    def ratings(self, token):
        with self.connection() as db:
            user = self._user(db, token)
            return {row[0]: row[1] for row in db.execute("SELECT movie_id,rating FROM ratings WHERE user_id=?", (user["id"],))}

    def rate(self, token, movie_id, rating):
        if type(movie_id) is not int or movie_id <= 0 or type(rating) is not int or not 1 <= rating <= 5:
            raise ValueError("Phim hoặc điểm đánh giá không hợp lệ.")
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("INSERT INTO ratings VALUES(?,?,?) ON CONFLICT(user_id,movie_id) DO UPDATE SET rating=excluded.rating", (user["id"], movie_id, rating))

    def delete_rating(self, token, movie_id):
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("DELETE FROM ratings WHERE user_id=? AND movie_id=?", (user["id"], int(movie_id)))

    def clear_ratings(self, token):
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("DELETE FROM ratings WHERE user_id=?", (user["id"],))

    def login_google(self, email, display_name, google_sub):
        email = email.strip().casefold()
        display_name = (display_name or email.split("@")[0]).strip()[:60] or "Google User"
        if not google_sub or len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise ValueError("Thông tin tài khoản Google không hợp lệ.")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM users WHERE google_sub=? OR email=?", (google_sub, email)).fetchone()
            if row is None:
                base_name = re.sub(r"[^a-z0-9_]", "_", email.split("@")[0])[:24] or "user"
                if len(base_name) < 3:
                    base_name = (base_name + "_user")[:24]
                username = base_name
                while db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                    username = f"{base_name[:20]}_{secrets.token_hex(3)}"
                db.execute(
                    "INSERT INTO users(username,email,display_name,password_hash,recovery_hash,created,google_sub) VALUES(?,?,?,?,?,?,?)",
                    (username, email, display_name, password_hash(secrets.token_urlsafe(32)), digest(secrets.token_urlsafe(24)), time.time(), google_sub),
                )
                user_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            else:
                user_id = row["id"]
                if not row["google_sub"]:
                    db.execute("UPDATE users SET google_sub=? WHERE id=?", (google_sub, user_id))
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), user_id, time.time() + 43200))
        return token

    def watchlist(self, token):
        with self.connection() as db:
            user = self._user(db, token)
            return {row[0]: json.loads(row[1]) for row in db.execute(
                "SELECT movie_key,payload FROM watchlist WHERE user_id=? ORDER BY rowid DESC", (user["id"],))}

    def toggle_watch(self, token, key, record):
        with self.connection() as db:
            user = self._user(db, token)
            row = db.execute("SELECT 1 FROM watchlist WHERE user_id=? AND movie_key=?", (user["id"], key)).fetchone()
            if row:
                db.execute("DELETE FROM watchlist WHERE user_id=? AND movie_key=?", (user["id"], key))
            else:
                db.execute("INSERT INTO watchlist VALUES(?,?,?)", (user["id"], key, json.dumps(record, ensure_ascii=False)))

    def require_admin(self, token):
        with self.connection() as db:
            if self._user(db, token)["role"] != "admin":
                raise ValueError("Chức năng này chỉ dành cho quản trị viên.")

    def set_watch(self, token, key, saved, legacy_key=None):
        with self.connection() as db:
            user = self._user(db, token)
            if saved:
                db.execute("INSERT OR IGNORE INTO watchlist VALUES(?,?,?)", (user["id"], key, "{}"))
            else:
                db.execute("DELETE FROM watchlist WHERE user_id=? AND movie_key IN (?, ?)",
                           (user["id"], key, legacy_key))

    def add_movie_report(self, user_id, movie_title, category, details):
        with self.connection() as db:
            db.execute("INSERT INTO movie_reports (user_id, movie_title, category, details, created) VALUES (?, ?, ?, ?, ?)",
                       (user_id, movie_title, category, details, time.time()))

    def movie_reports(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT movie_title, category, details, created FROM movie_reports ORDER BY id DESC LIMIT 50")]

    def add_movie_request(self, user_id, title, year, details):
        with self.connection() as db:
            db.execute("INSERT INTO movie_requests (user_id, title, year, details, created) VALUES (?, ?, ?, ?, ?)",
                       (user_id, title, year, details, time.time()))

    def movie_requests(self):
        with self.connection() as db:
            return [dict(row) for row in db.execute(
                "SELECT title, year, details, created FROM movie_requests ORDER BY id DESC LIMIT 50")]

    def watch_history(self, token):
        with self.connection() as db:
            user = self._user(db, token)
            return [dict(row) for row in db.execute(
                """SELECT movie_key, server, episode FROM watch_history
                   WHERE user_id=? ORDER BY watched_at DESC LIMIT 30""", (user["id"],))]

    def record_watch(self, token, key, server, episode):
        with self.connection() as db:
            user = self._user(db, token)
            db.execute("""INSERT INTO watch_history VALUES (?,?,?,?,?)
                          ON CONFLICT(user_id,movie_key) DO UPDATE SET server=excluded.server,
                          episode=excluded.episode, watched_at=excluded.watched_at""",
                       (user["id"], key, server, episode, time.time()))

    def set_role(self, username, role):
        if role not in ("member", "admin"):
            raise ValueError("Vai trò không hợp lệ.")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT id, role FROM users WHERE username=?", (username.strip().casefold(),)).fetchone()
            if not row:
                raise ValueError("Không tìm thấy tên đăng nhập.")
            if row["role"] == role:
                return
            if row["role"] == "admin" and db.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0] == 1:
                raise ValueError("Cần giữ ít nhất một tài khoản quản trị.")
            db.execute("UPDATE users SET role=? WHERE id=?", (role, row["id"]))
            db.execute("DELETE FROM sessions WHERE user_id=?", (row["id"],))
