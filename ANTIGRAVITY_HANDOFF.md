# CineMatch — bản chuyển dự án đầy đủ

Bản bàn giao ngày 08/12/2026. Đọc file này trước các tài liệu cũ.

## Mở dự án

Giải nén ZIP, mở thư mục `movie-recommender` trong Antigravity. Đây là dự án Python/Streamlit, không phải Node.js. Bản ZIP này có cả dữ liệu MovieLens gốc/đã xử lý, kho phim SQLite, mô hình đã huấn luyện, kết quả, mã nguồn, kiểm thử và tài liệu. Không cần huấn luyện lại để chạy demo. Các ghi chú trong README cũ nói ZIP không kèm dữ liệu chỉ áp dụng cho bản starter trước đây.

Tại terminal của thư mục này, trên Windows với Python 3.11:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-demo-snapshot.txt
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Mở địa chỉ do Streamlit in ra, thường là http://localhost:8501. File requirements-demo-snapshot.txt ghi lại phiên bản các thư viện trực tiếp từ máy gốc; chưa kiểm chứng cài sạch trên máy khác. Không cần TensorFlow để chạy giao diện. Nếu tiếp tục huấn luyện, xem requirements-train.in và docs/QUICKSTART.md. Không sao chép môi trường .venv giữa các máy.

## Trạng thái thực tế

- Đã có: kho phim với poster/chi tiết/tập phim, nhập JSON API, đồng bộ API VSMOV, gợi ý Popularity/Item-CF/MF, so sánh mô hình và báo cáo.
- Đăng ký/đăng nhập CHƯA hoàn thành. src/accounts.py là mã xử lý tài khoản mới viết, chưa được kiểm thử và chưa nối vào app. Không xem đây là tính năng đã hoạt động.
- Đánh giá người dùng mới và Xem sau hiện dùng phiên Streamlit; chưa gắn tài khoản lâu dài.
- Ảnh và video là URL của bên cung cấp, không phải file media được tải kèm ZIP. Cần Internet và nguồn còn hoạt động.

## Dữ liệu nằm ở đâu

| Đường dẫn | Nội dung |
|---|---|
| data/catalog.sqlite3 | Kho phim API đã nhập, bao gồm URL ảnh và tập phim |
| data/raw/ml-100k/ | MovieLens và README điều kiện sử dụng của nguồn |
| data/processed/ | Dữ liệu đã xử lý và các tập chia |
| models/final/ | Mô hình cuối, dùng trực tiếp để suy luận |
| results/ | Báo cáo và kết quả đánh giá |
| src/accounts.py | Phần tài khoản đang làm dở; dự kiến dùng data/accounts.sqlite3 |

Đây là bản chuyển riêng phục vụ tiếp tục dự án. Trước khi tạo repository công khai, tách dữ liệu, database và mô hình khỏi repository, kiểm tra điều kiện sử dụng MovieLens trong README nguồn. ZIP không kèm .venv, cache, .git, secrets hoặc file môi trường chứa bí mật.

## Yêu cầu để AI tiếp tục

> Đọc ANTIGRAVITY_HANDOFF.md và mã nguồn hiện có trước khi sửa. Giữ nguyên kho phim, dữ liệu và mô hình đã huấn luyện. Hoàn thiện đăng ký, đăng nhập, đăng xuất, hồ sơ cá nhân, đổi mật khẩu, khôi phục tài khoản; kiểm tra src/accounts.py thay vì viết đè ngay. Nối đánh giá và Xem sau vào tài khoản riêng. Phân quyền nhập/đồng bộ phim cho quản trị viên ở cả giao diện và phía xử lý. Kiểm thử mật khẩu, phiên hết hạn, thu hồi phiên và cách ly dữ liệu giữa tài khoản. Không tuyên bố xác thực email hoặc gửi email khôi phục đã có nếu chưa cấu hình dịch vụ. Không chỉnh mô hình theo kết quả test. Báo cáo rõ phần hoàn tất, kiểm thử và giới hạn.

Không chạy scripts/package_project.py để thay thế bản đầy đủ này: script đó tạo bản starter và cố ý loại dữ liệu/mô hình.
