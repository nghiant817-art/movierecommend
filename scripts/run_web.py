"""Start the hosted CineMatch service and seed the persistent catalog once."""

import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parents[1]


def seed_catalog():
    source = ROOT / "data/catalog.sqlite3"
    target = Path(os.environ.get("CINEMATCH_CATALOG_DB", source)).resolve()
    if target == source or target.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".seed.tmp")
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
        with closing(sqlite3.connect(temporary)) as copy:
            original.backup(copy)
    temporary.replace(target)


if __name__ == "__main__":
    seed_catalog()
    sys.path.insert(0, str(ROOT))
    uvicorn.run("web.server:app", host=os.environ.get("CINEMATCH_HOST", "0.0.0.0"),
                port=int(os.environ.get("PORT", "8000")), workers=1)
