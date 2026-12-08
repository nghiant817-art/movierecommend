# Hướng dẫn mở & chạy CineMatch Web

Tài liệu dành cho thành viên nhóm khi tải dự án từ Git về máy Windows (Python 3.11).

## 1. Yêu cầu trước khi chạy
- **Python 3.11** (không dùng alias WindowsApps mặc định nếu chưa cài Python thật).
- Thư mục dữ liệu & mô hình (`data/processed/`, `models/final/`, `data/catalog.sqlite3`).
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

Các đường dẫn chính:
- `/` — Trang chủ, Gợi ý cho tôi, Xem phim, Người dùng mẫu, So sánh mô hình
- `/login` — Đăng nhập & Khôi phục mật khẩu
- `/register` — Đăng ký tài khoản mới
- `/settings` — Cài đặt tài khoản (đổi ảnh đại diện, tên, mật khẩu, đăng xuất)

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
.\.venv\Scripts\python.exe -m pytest -q
```
