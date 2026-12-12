"""Copy a CineMatch SQLite account backup to an empty PostgreSQL database."""
import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.accounts import Accounts


TABLES = {
    "users": "id username email display_name password_hash recovery_hash role created google_sub phone avatar_url",
    "ratings": "user_id movie_id rating",
    "watchlist": "user_id movie_key payload",
    "watch_history": "user_id movie_key server episode watched_at",
    "movie_reports": "id user_id movie_title category details created",
    "movie_requests": "id user_id title year details created",
}
USER_DEFAULTS = {"role": "'member'", "google_sub": "NULL", "phone": "''", "avatar_url": "''"}


def migrate(source, database_url):
    source = Path(source).resolve(strict=True)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old:
        old.execute("BEGIN")
        available = {row[0] for row in old.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "users" not in available:
            raise ValueError("Tệp SQLite không chứa bảng tài khoản CineMatch.")
        accounts = Accounts(database_url=database_url)
        with accounts.connection() as new:
            accounts._lock(new, "users")
            if new.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                raise ValueError("Cơ sở dữ liệu đích đã có tài khoản.")
            count = 0
            for table, fields in TABLES.items():
                if table not in available:
                    continue
                columns = fields.split()
                source_columns = {row[1] for row in old.execute(f"PRAGMA table_info({table})")}
                defaults = USER_DEFAULTS if table == "users" else {}
                selected = ", ".join(defaults[column] if column not in source_columns and column in defaults else column
                                     for column in columns)
                names = ", ".join(columns)
                marks = ", ".join("?" for _ in columns)
                order = " ORDER BY rowid" if table == "watchlist" else ""
                for row in old.execute(f"SELECT {selected} FROM {table}{order}"):
                    new.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", row)
                    if table == "users":
                        count += 1
                if "id" in columns:
                    next_id = new.execute(f"SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM {table}").fetchone()["next_id"]
                    new.execute(f"ALTER TABLE {table} ALTER COLUMN id RESTART WITH {next_id:d}")
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_backup", type=Path)
    args = parser.parse_args()
    database_url = os.environ.get("CINEMATCH_DATABASE_URL", "").strip()
    if not database_url:
        parser.error("Cần đặt biến môi trường CINEMATCH_DATABASE_URL.")
    try:
        count = migrate(args.sqlite_backup, database_url)
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Đã chuyển {count} tài khoản. Người dùng đăng nhập lại bằng mật khẩu cũ.")


if __name__ == "__main__":
    main()
