import os
import zipfile
from pathlib import Path


root = Path(__file__).resolve().parents[1]
target = root.parent / "movie_recommender_starter_v2.zip"
excluded = {".venv", "__pycache__", ".pytest_cache", ".git"}
with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
    files = []
    for directory, folders, names in os.walk(root):
        folders[:] = [name for name in folders if name not in excluded]
        files.extend(Path(directory) / name for name in names)
    for file in files:
        relative = file.relative_to(root)
        if not file.is_file() or excluded.intersection(relative.parts):
            continue
        if relative.parts[0] == "data" and file.name != ".gitkeep":
            continue
        if relative.parts[0] == "models" and file.name != ".gitkeep":
            continue
        if file.name.endswith("_private.csv"):
            continue
        if file.suffix == ".log":
            continue
        archive.write(file, Path(root.name) / relative)
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    assert not any("/.venv/" in name for name in archive.namelist())
    assert not any("/data/" in name and not name.endswith(".gitkeep") for name in archive.namelist())
print(f"Saved {target} ({target.stat().st_size} bytes); raw/processed data excluded")
