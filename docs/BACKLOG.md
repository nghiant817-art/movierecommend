# Backlog bắt đầu triển khai

Ngày: 18/11/2026. Chi tiết protocol và yêu cầu xem PROJECT_PLAN.md v2.

## Đã chuẩn bị

- [x] Đọc review Word và cập nhật plan v2.
- [x] Chốt gate global/per-user trước khi xem kết quả model.
- [x] Chốt Popularity, Bias-only, Item-CF, MF và evaluator chung.
- [x] Chuẩn bị config JSON, dependency inputs và script kiểm tra import.
- [x] Kiểm tra JSON hợp lệ và cấu trúc gói bằng Node/PowerShell.

## Phase 0 — PASS ngày 18/11/2026

- [x] Python 3.11.18 hoạt động bằng đường dẫn uv.
- [x] Tạo virtual environment riêng.
- [x] Kiểm tra core imports bằng script.
- [x] Kiểm tra TensorFlow/tf-keras/TFRS tương thích với smoke test CPU.
- [x] Viết/chạy MF toy có TFRS task ranking.
- [x] Export NPZ, NumPy parity test và ghi dependency versions.

## Phase 1 — PASS ngày 18/11/2026

- [x] Đọc README nguồn MovieLens; không phân phối lại dữ liệu trong ZIP.
- [x] Parser u.data/u.item/u.genre, validate schema; không có duplicate pair.
- [x] Structural audit validation, chọn per-user holdout theo gate.
- [x] Lưu split_decision.json và split_manifest.csv; 3 tests PASS.

## Phase 2 — bản demo đầu tiên đã triển khai

- [x] Toy tests cho RMSE/P@K/R@K và seen-items masking.
- [x] Popularity và regularized Bias-only.
- [x] Validation metrics thật và artifact có provenance.
- [x] Streamlit chọn user → lịch sử → gợi ý Popularity/Bias-only thật.

## Sau demo đầu tiên

- [x] Item-CF, 6 cấu hình validation, diagnostics support/fallback và logic người mới.
- [x] Tích hợp mã giao diện chọn Item-CF và rating trong phiên.
- [x] Kiểm tra trực tiếp các luồng chính người cũ/mới, K=5/10/20, lọc Film-Noir và tải CSV; xem UI_ACCEPTANCE.md. AppTest tự động chưa PASS.
- [x] MF TFRS fit/tuning 6 cấu hình, early stopping và NPZ inference; 14 unit tests đạt.
- [x] Khóa cấu hình trước test; refit 95.285 rating, MF 13 epoch; đánh giá 4.715 rating test, 809 user ranking chung.
- [x] App nạp bundle cuối có checksum; 16 unit tests đạt và 3.772 Top-20 checks đạt.
- [x] Mã app ba trang, theme tối, tải CSV, hướng dẫn và loader final độc lập.
- [x] Báo cáo kết quả, README, kịch bản demo và tài liệu bàn giao.
- [x] Nghiệm thu các tương tác UI đã liệt kê và đối chiếu CSV tải qua trình duyệt với báo cáo gốc.
- [ ] Kiểm thử responsive, cô lập hai phiên, diễn tập và cài sạch máy khác.

Không đánh dấu thuật toán hoặc runtime đã hoàn tất chỉ vì thư mục đã tồn tại.
