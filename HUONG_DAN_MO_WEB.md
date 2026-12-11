# Hướng dẫn mở & chạy CineMatch Web

Tài liệu dành cho thành viên nhóm khi tải dự án từ Git về máy Windows (Python 3.11).

## 1. Yêu cầu trước khi chạy
- **Python 3.11** (không dùng alias WindowsApps mặc định nếu chưa cài Python thật).
- Dữ liệu xử lý `data/processed/`, bundle `models/final/` và báo cáo trong `results/`. `data/catalog.sqlite3` chỉ bổ sung poster và nguồn phát.
  > Lưu ý: `.gitignore` đang ẩn `data/raw/`, `data/processed/`, `models/` và `data/accounts.sqlite3`. Nếu thành viên mới clone repo chưa có dữ liệu/mô hình, hãy copy bộ dữ liệu của nhóm vào đúng thư mục hoặc làm theo `docs/QUICKSTART.md`.

## 2. Cài môi trường (chỉ làm 1 lần)
Mở PowerShell tại thư mục gốc `movie-recommender`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
```

*(Nếu `py -3.11` không có, thay bằng đường dẫn tới `python3.11.exe` trên máy bạn, ví dụ `C:\Users\<Ten>\.local\bin\python3.11.exe`.)*

## 3. Mở trang web chính (FastAPI + HTML/Tailwind)
```powershell
.\.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000
```

Mở trình duyệt vào: **http://127.0.0.1:8000** (hoặc **http://localhost:8000**).

Để demo offline, đặt `$env:CINEMATCH_OFFLINE = "1"` trước khi chạy. Điều này tắt đồng bộ VSMOV và nút tích hợp Google sẽ hiển thị trạng thái chưa bật. Giao diện dùng CSS local. Poster, trailer và tập phim từ bên ngoài vẫn cần Internet.

Các đường dẫn chính:
- `/` — Trang chủ, Gợi ý cho tôi và Xem phim. Hai tab Người dùng mẫu và So sánh mô hình chỉ hiện khi đăng nhập admin.
- `/watch` — Thư viện phim. Tìm bằng tên Việt hoặc tên gốc, lọc theo loại phim, thể loại, quốc gia, năm và nguồn phát.
- `/login` — Đăng nhập & Khôi phục mật khẩu
- `/register` — Đăng ký tài khoản mới
- `/settings` — Cài đặt tài khoản (đổi ảnh đại diện, tên, mật khẩu, đăng xuất)
- `/admin` — Quản trị thư viện. Nhập/cập nhật phim qua JSON, ghim nổi bật, ẩn/hiện nội dung và mở hai công cụ mô hình.

Khách xem được danh mục và nguồn phát sẵn có. Người dùng đăng nhập có danh sách lưu và lịch sử tập đã mở riêng theo tài khoản. Khi mở lại một phim từ lịch sử, giao diện chọn nguồn đã dùng và đánh dấu tập đã mở. Video nhúng được phát bởi nhà cung cấp ngoài nên lịch sử không lưu mốc thời gian trong video.

Đăng ký trên web tạo tài khoản thường. Để cấp quyền quản trị cho một tài khoản đã có, người vận hành chạy ở PowerShell trong thư mục dự án:

```powershell
.\.venv\Scripts\python.exe scripts/manage_web_role.py ten_dang_nhap admin
```

Tài khoản vừa đổi quyền cần đăng nhập lại. Dùng `member` thay cho `admin` để hạ quyền nếu vẫn còn một admin khác. Không có tài khoản quản trị mặc định. Trang quản trị nhận payload như [mẫu JSON nhập catalog](examples/english_patient.json). Giữ `movie._id` hoặc `movie.slug` khi cập nhật bản ghi và chỉ nhập nguồn có quyền sử dụng.

### (Tùy chọn) Bật đăng nhập bằng Google
Tạo OAuth Client ID trên Google Cloud Console (thêm `http://127.0.0.1:8000` và `http://localhost:8000` vào *Authorized JavaScript origins*), sau đó chạy:

```powershell
$env:GOOGLE_CLIENT_ID = "your-client-id.apps.googleusercontent.com"
.\.venv\Scripts\python.exe -m uvicorn web.server:app --host 127.0.0.1 --port 8000
```

## 4. (Tùy chọn) Chạy bản Streamlit cũ để đối chiếu
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-demo-snapshot.txt
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

## 5. Kiểm tra nhanh bằng test
```powershell
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest tests/test_web_api.py -q
```

Xem [biên bản kiểm thử web](docs/WEB_ACCEPTANCE.md) để chạy lại trên Edge và xem phạm vi đã kiểm tra.

Khi sửa class Tailwind, chạy lệnh sau ở thư mục gốc để cập nhật CSS local. Người mở demo chỉ cần bản CSS đã tạo.

```powershell
npx --yes tailwindcss@3.4.17 -c web/tailwind.config.cjs -i web/tailwind.css -o web/static/site.css --minify
```
