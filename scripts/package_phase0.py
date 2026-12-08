import json
import subprocess
import sys
import zipfile
from pathlib import Path


root = Path(__file__).resolve().parents[1]
environment = json.loads((root / "results/environment_report.json").read_text())
smoke = json.loads((root / "results/phase0/smoke_report.json").read_text())
parity = json.loads((root / "results/phase0/parity_report.json").read_text())
assert environment["profile"] == "train" and environment["import_check"] == "PASS"
assert smoke["status"] == parity["status"] == "PASS"
assert smoke["cpu_only"] and not parity["tensorflow_imported"]
check = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True, check=True)
freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True)
(root / "requirements-windows-py311.lock.txt").write_text(freeze.stdout, encoding="utf-8")
report = {"phase": 0, "status": "PASS", "import_check": "PASS", "pip_check": check.stdout.strip(), "smoke": smoke, "parity": parity, "limitation": "Synthetic test only. No MovieLens data or trained production model. Lock is a snapshot of this Windows environment, not yet a clean-reinstall test."}
(root / "results/phase0/summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
environment.update(training_smoke_test="PASS", export_parity_test="PASS", phase_0_complete=True)
(root / "results/environment_report.json").write_text(json.dumps(environment, indent=2), encoding="utf-8")
config_file = root / "configs/default.json"
config = json.loads(config_file.read_text())
config["status"]["environment_verified"] = True
config_file.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
status = """# Phase 0 — PASS

Hoàn tất ngày 18/11/2026 trên Python 3.11.18, Windows CPU.

- Import core và train: PASS; TensorFlow 2.21.0, tf-keras 2.21.0, TFRS 0.7.7.
- pip check: không có yêu cầu phụ thuộc bị hỏng.
- MF toy: RMSE train giảm từ 0.478459 xuống 0.001199.
- Export NPZ và suy luận trong process chỉ NumPy: max absolute error = 0.0, PASS.
- Chạy CPU, không cần CUDA. Cảnh báo API deprecated không làm bài kiểm tra thất bại.
- requirements-windows-py311.lock.txt ghi các phiên bản đã cài; chưa kiểm tra cài mới từ lock ở máy khác.
- Chưa tải MovieLens, chưa train mô hình dự án, chưa có kết quả benchmark hoặc app.

## Chạy lại trong thư mục dự án

```powershell
.\\.venv\\Scripts\\python.exe scripts/check_environment.py --profile train
.\\.venv\\Scripts\\python.exe scripts/smoke_mf.py
.\\.venv\\Scripts\\python.exe -m pip check
```

Báo cáo JSON nằm ở results/phase0. Model toy chỉ dành cho kiểm tra môi trường.
"""
(root / "docs/PHASE_0_STATUS.md").write_text(status, encoding="utf-8")
archive = root.parent / "movie_recommender_starter_v2.zip"
excluded = {".venv", "__pycache__", ".pytest_cache", ".git"}
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
    for file in root.rglob("*"):
        relative = file.relative_to(root)
        if relative.parts[0] == "data" and file.name != ".gitkeep":
            continue
        if file.is_file() and not excluded.intersection(relative.parts):
            output.write(file, Path(root.name) / relative)
with zipfile.ZipFile(archive) as output:
    assert output.testzip() is None
    assert not any("/.venv/" in name for name in output.namelist())
print(json.dumps({"phase0": "PASS", "archive": str(archive), "bytes": archive.stat().st_size}))
