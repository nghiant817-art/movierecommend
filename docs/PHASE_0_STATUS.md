# Phase 0 — PASS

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
.\.venv\Scripts\python.exe scripts/check_environment.py --profile train
.\.venv\Scripts\python.exe scripts/smoke_mf.py
.\.venv\Scripts\python.exe -m pip check
```

Báo cáo JSON nằm ở results/phase0. Model toy chỉ dành cho kiểm tra môi trường.
