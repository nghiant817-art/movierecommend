# Phase 2 — baseline và demo

Ngày 18/11/2026. Có Popularity, regularized Bias-only, evaluator và Streamlit. CF/MF trên MovieLens chưa triển khai. Model toy Phase 0 không phải MF của dự án.

## Protocol

Fit chỉ 90.570 tương tác train; đánh giá 4.715 tương tác validation. Script không đọc test.csv. Catalog gồm 1.666 phim xuất hiện trong train, loại lịch sử train riêng từng user. Relevance >= 4, macro average, full catalog, K=5/10/20.

841/943 user có positive hợp lệ và đủ ứng viên; 102 user không có positive hợp lệ bị loại khỏi ranking, công bố rõ. RMSE warm trên 4.710 record; 5 record phim chưa biết được đo thêm bằng fallback global mean + known user bias.

Bias-only dùng 20 vòng cập nhật luân phiên, regularization=10, cố định trước validation. Không thực hiện tuning baseline. User bias là hằng số khi xếp hạng phim cho một user; thứ hạng Bias-only chưa cá nhân hóa ngoài việc loại phim đã thấy.

## Kết quả validation

| Model | RMSE warm | Precision@10 | Recall@10 | Recall@20 |
|---|---:|---:|---:|---:|
| Popularity | N/A | 0,029132 | 0,084126 | 0,144828 |
| Bias-only | 1,009363 | 0,017241 | 0,046889 | 0,078656 |

Chưa có kết quả test. Kết quả này là mốc so sánh cho CF/MF, không phải xác suất thích phim. Tính năng lọc thể loại chỉ ở UI, không dùng để thay catalog của bảng benchmark.

## Các chức năng demo

- Chọn người dùng, phương pháp, K và thể loại.
- Hiển thị phim chưa được user đánh giá trong train, tên/thể loại và score có nhãn.
- Mở lịch sử train; xem bảng và biểu đồ validation; xem nguồn/giới hạn dữ liệu.
- Nạp artifact có kiểm tra checksum và cache; không fit lại khi đổi widget.
- Chưa hỗ trợ nhập rating cho người dùng mới; sẽ làm ở Phase 3 Item-CF.

## Chạy và tái tạo

Trong thư mục movie-recommender:

```powershell
.\.venv\Scripts\python.exe scripts/train_baselines.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Máy khác cần tải dataset, chạy prepare_data.py trước. ZIP chỉ đóng gói mã và báo cáo tổng hợp, không có dataset, per-user ratings/metrics hoặc artifact model có ID; tái tạo artifact bằng train_baselines.py tại local.

## Đầu ra

- models/baselines_train/model.npz và metadata.json (local).
- results/phase2/validation_report.json, validation_metrics.csv.
- results/phase2/per_user_private.csv (local, không đóng gói).
- Tests: toy metrics, tie-break/mask/filter, save-load, fallback, cohort, bias fitting; Streamlit AppTest chọn model/K/thể loại và chuyển trang.

## Trạng thái kiểm tra giao diện

Lần chạy ngày 18/11/2026: **7 passed, 1 skipped** trong 4,40 giây. Bảy unit test đạt; một AppTest được bỏ qua theo cơ chế opt-in bên dưới.

AppTest chưa hoàn tất: môi trường kiểm tra bị kẹt ở socket.accept khi Streamlit tạo asyncio event loop, trước khi chạy mã giao diện. Chưa xác nhận giao diện hoạt động qua trình duyệt. Không tính test bị bỏ qua là test đạt.

Test giao diện tách thành opt-in để bộ unit test không bị treo trong môi trường chặn socket. Trên máy Windows chạy trực tiếp, sau khi chuẩn bị dữ liệu và baseline:

```powershell
$env:RUN_STREAMLIT_TESTS = '1'
.\.venv\Scripts\python.exe -m pytest tests/test_app.py -v
Remove-Item Env:\RUN_STREAMLIT_TESTS
```

Mở demo bằng `.\run_demo.ps1`, hoặc lệnh Streamlit ở trên. Kiểm tra thủ công: đổi người dùng, Popularity/Bias-only, K, thể loại, mở lịch sử, chuyển trang so sánh và giới thiệu. AppTest kiểm tra hành vi widget, không thay thế kiểm tra bố cục trực quan.
