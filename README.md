# CineMatch · Hệ thống gợi ý phim

**Bản demo chính** là CineMatch Web (FastAPI) tại `http://127.0.0.1:8000`. Bản này có gợi ý theo rating, hồ sơ MovieLens mẫu, bảng so sánh mô hình và tài khoản local. Xem [hướng dẫn cài và chạy web](HUONG_DAN_MO_WEB.md) và [kiểm thử web](docs/WEB_ACCEPTANCE.md). Poster, trailer và nguồn phát bên ngoài là phần bổ sung.

**Bản Streamlit** tại `http://localhost:8501` phục vụ đối chiếu kết quả và xuất CSV. Các ghi chú Phase 0–6 bên dưới nói về bản này.

**Nghiệm thu UI:** đã kiểm tra trực tiếp các luồng chính trên máy hiện tại, gồm đổi model/K/thể loại, chấm/cập nhật/xóa rating phiên, tải CSV gợi ý và xem các trang. Chi tiết: [UI_ACCEPTANCE.md](docs/UI_ACCEPTANCE.md). Các ghi chú chưa kiểm tra trình duyệt ở bản ghi cũ bên dưới đã được cập nhật bởi biên bản này; responsive và cài sạch vẫn cần kiểm tra.

**Giao diện và bàn giao:** đã bổ sung theme tối, hướng dẫn, tải gợi ý/kết quả CSV và nạp bundle cuối độc lập với model trung gian. Các luồng chính, K=5/10/20 và CSV đã được kiểm tra trực tiếp; CSV metrics khớp báo cáo gốc. Xem [trạng thái Phase 6](docs/PHASE_6_STATUS.md), [kịch bản demo](docs/DEMO_SCRIPT.md) và [bàn giao](docs/HANDOFF.md). Chưa bao phủ responsive, hai phiên song song hoặc cài sạch.

**Cập nhật Phase 5:** đã khóa cấu hình, refit train+validation và đánh giá test cho Popularity, Bias-only, Item-CF, MF. App tự nạp bundle cuối và hiển thị test metrics. Hướng dẫn ở [docs/QUICKSTART.md](docs/QUICKSTART.md); kết quả và giới hạn ở [docs/PHASE_5_STATUS.md](docs/PHASE_5_STATUS.md).

Trạng thái: có metrics validation/test thật, 16 unit tests đạt; 3.772 kiểm tra Top-20 (943 user × 4 phương pháp) trên bundle cuối đạt. Kiểm thử giao diện cần chạy trực tiếp vì môi trường tự động chặn socket. ZIP không phân phối dataset hay model chứa ID; khi tái tạo từ ZIP mới, lưu báo cáo tham khảo bằng scripts/prepare_reproduction.ps1 trước theo QUICKSTART. Xem docs/PHASE_1_STATUS.md về giới hạn timestamp ties.

Đọc [kế hoạch v2](docs/PROJECT_PLAN.md) và [backlog](docs/BACKLOG.md) trước khi triển khai.
Repository dự báo thuê xe trước đó chỉ là tài liệu tham khảo, không phải code nền.

## Thành phần đã chuẩn bị

- Kế hoạch v2 sau review, quy tắc audit/split và tiêu chí nghiệm thu.
- `configs/default.json`: seed, gate chọn split, grid CF/MF và metric.
- `scripts/check_environment.py`: kiểm tra interpreter và import core/train, ghi JSON.
- Bộ train đã kiểm chứng import/train/NPZ parity, cùng snapshot phiên bản trong requirements-windows-py311.lock.txt. Chưa thử clean reinstall trên máy khác.
- Thuật toán baseline/Item-CF, evaluator chung và mã giao diện Streamlit.

## Bắt đầu trên Windows

1. Cần Python 3.11 hoạt động. Alias WindowsApps không đủ. Nếu `py` không có, dùng đường dẫn tuyệt đối tới python.exe đã cài thật.
2. Mở terminal tại thư mục chứa README này.
3. Máy hiện tại đã cài môi trường. Các lệnh dưới dành cho máy mới; chưa kiểm chứng cài sạch trên máy khác.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.in
.\.venv\Scripts\python.exe scripts/check_environment.py --profile core
```

Sau khi core đạt, kiểm tra môi trường train:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-train.in
.\.venv\Scripts\python.exe scripts/check_environment.py --profile train
```

Các file `.in` là danh sách package đầu vào, không bảo đảm mọi phiên bản latest tương thích.
Nếu TensorFlow/Keras/TFRS xung đột, chọn một bộ tương thích theo tài liệu chính thức và ghi lại; không cài đè hàng loạt vào Python hệ thống.
Phase 0 đã kiểm tra MF toy, export NPZ và đối chiếu NumPy. Model toy không phải kết quả MF trên MovieLens.

## Dữ liệu

Lấy MovieLens 100K từ https://grouplens.org/datasets/movielens/100k/ và đọc README đi kèm.
Đặt các file sau vào `data/raw/ml-100k/`: u.data, u.item, u.genre, README.
Bộ khởi động không đính kèm hoặc phân phối lại dataset.

## Trình tự triển khai

Environment → data audit/split → evaluator + Popularity/Bias-only → app Popularity → CF/MF → final test → app đầy đủ.
Các lệnh chuẩn bị dữ liệu, train baseline/CF/MF, refit/test, kiểm tra suy luận và mở app được ghi trong QUICKSTART. Giai đoạn tiếp theo là hoàn thiện giao diện, kiểm thử trực tiếp, chuẩn bị báo cáo/thuyết trình và chạy thử trên môi trường sạch. Không tuning lại từ kết quả test.

## Quy tắc

- Không điền số giả vào bảng kết quả.
- Không dùng test để chọn split, hyperparameter hoặc seed.
- Không nhập TensorFlow trong app; MF inference dùng NPZ/NumPy đã kiểm chứng tương đương.
- Không sửa dataset gốc, không lấy missing rating thành 0.
- Ghi trạng thái PASS/BLOCKED/NOT RUN đúng với bằng chứng.
