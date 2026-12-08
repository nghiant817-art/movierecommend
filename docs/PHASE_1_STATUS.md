# Phase 1 — chuẩn bị dữ liệu và khóa split

Hoàn tất ngày 18/11/2026. Chưa huấn luyện hoặc đánh giá model trên MovieLens.

## Kết quả kiểm tra

| Hạng mục | Kết quả |
|---|---:|
| Rating | 100.000 |
| Người dùng | 943 |
| Phim | 1.682 |
| Thiếu trường rating | 0 |
| Cặp user–movie trùng | 0 |
| Rating ít nhất/user | 20 |
| Trung vị số rating/user | 65 |
| Mật độ ma trận | 6,3047% |
| Phim thiếu năm phát hành | 1, giữ nullable |

ZIP kiểm tra CRC thành công. Raw được giải nén theo danh sách tên file cho phép, không chạy script trong dataset. Dữ liệu demographic không được đưa vào pipeline.

## Quyết định split

Global temporal không đạt gate đã định trước:

- 113/247 user validation từng xuất hiện trong train (45,75%).
- Chỉ 17,05% interaction validation có cả user và movie trong train.
- Yêu cầu hai tỷ lệ >= 70%; không dùng rating labels hoặc điểm model để lựa chọn.

Chọn per-user temporal: 5 record cuối/user làm test, 5 record trước đó làm validation, phần còn lại train.

| Tập | Số record |
|---|---:|
| Train | 90.570 |
| Validation | 4.715 |
| Test | 4.715 |

943/943 user validation có lịch sử train; 99,894% interaction validation là warm-start. Tỷ lệ thực tế khoảng 90,57/4,715/4,715, không còn là 70/15/15.

**Giới hạn cần báo cáo:** 666 user có timestamp bằng nhau tại ít nhất một biên chia. Tie-break xác định bằng movie_id rồi interaction_id, không chứng minh thứ tự xem thật. Split theo user không mô phỏng một mốc thời gian chung; train của người khác có thể muộn hơn held-out của user đang xét.

## Đầu ra local

- data/processed/ratings.csv và movies.csv.
- train.csv, validation.csv, test.csv.
- split_manifest.csv; mappings chỉ tạo từ train, phải tạo mapping riêng khi refit train+validation.
- results/phase1/data_audit.json và split_decision.json.
- Config đánh dấu split_locked=true; chạy lại sẽ từ chối ghi đè nếu manifest khác.

## Kiểm chứng

3 pytest PASS: global timestamp ties/thứ tự; số record và determinism per-user; quyết định split không phụ thuộc rating labels. Parser còn kiểm tra schema, rating range, ID, duplicate và số lượng kỳ vọng.

Chỉ có thống kê EDA tổng hợp, không dùng làm feature hoặc fallback. Chưa tính test metrics hoặc xếp hạng test.

## Tái tạo

Từ thư mục movie-recommender, sau khi đặt ZIP nguồn ở data/raw/ml-100k.zip:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_split.py -q
.\.venv\Scripts\python.exe scripts/prepare_data.py
```

README nguồn yêu cầu xin phép riêng khi phân phối lại dữ liệu. ZIP dự án chỉ gồm mã, cấu hình và báo cáo tổng hợp; không gồm raw/processed dataset.

Bước tiếp theo: evaluator RMSE/P@K/R@K, Popularity, Bias-only và demo Streamlit đầu tiên.
