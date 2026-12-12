# Triển khai CineMatch trên Render

Blueprint `render.yaml` tạo một Web Service ở Singapore và gắn ổ đĩa 1 GB. SQLite lưu tài khoản, đánh giá, phim đã lưu, lịch sử, yêu cầu phim và thay đổi thư viện dưới `/var/data`.

## Đưa bản triển khai lên GitHub

Giải nén `outputs/cinematch-render.zip`, rồi đưa **nội dung trong thư mục đã giải nén** vào một repo riêng tư hoặc một nhánh deploy. Tệp `render.yaml` phải nằm ở thư mục gốc của nhánh. Dùng toàn bộ gói để code, cấu hình và mô hình cùng phiên bản.

Gói chứa thư viện phim hiện tại làm dữ liệu ban đầu. Máy chủ tạo một cơ sở dữ liệu tài khoản mới. Render tải MovieLens 100K từ GroupLens trong lúc build và kiểm tra checksum trước khi khởi động ứng dụng.

## Tạo dịch vụ

1. Trong Render, chọn **New → Blueprint** rồi kết nối repo và chọn nhánh chứa `render.yaml`.
2. Kiểm tra gói **Starter** và ổ đĩa **1 GB** trên màn hình xác nhận.
3. Sau khi Render báo deploy thành công, mở tên miền dịch vụ và kiểm tra `/healthz`. Đăng ký tài khoản mới để thử lưu phim.

## Cấp quyền quản trị

Đăng ký tài khoản trên web. Mở **Shell** của dịch vụ Render và chạy:

```bash
python scripts/manage_web_role.py ten_dang_nhap admin
```

Đăng xuất rồi đăng nhập lại. Dùng tên đăng nhập của tài khoản vừa tạo trên web.

## Giữ tài khoản trên Render Free

Tạo một cơ sở dữ liệu PostgreSQL, ví dụ trên [Neon Free](https://neon.com/docs/introduction/plans).
Trong Neon, chọn **Connect** và sao chép chuỗi kết nối của cơ sở dữ liệu. Trong dịch vụ CineMatch
trên Render, đặt biến môi trường bí mật `CINEMATCH_DATABASE_URL` bằng chuỗi kết nối đó, rồi
deploy nhánh chứa bản hỗ trợ PostgreSQL. CineMatch tự tạo các bảng khi khởi động. Khi biến này được
đặt, tài khoản, quyền quản trị, phiên đăng nhập, đánh giá, phim đã lưu, lịch sử xem, báo lỗi và yêu cầu phim
được lưu ở PostgreSQL. Thư viện phim tiếp tục dùng `CINEMATCH_CATALOG_DB`.

Nếu có bản sao SQLite cũ, chạy lệnh sau với cùng `CINEMATCH_DATABASE_URL` trước khi có người đăng ký
trên cơ sở dữ liệu mới.

```bash
python scripts/migrate_web_accounts.py /path/to/accounts.sqlite3
```

Người dùng đăng nhập lại bằng mật khẩu cũ sau khi chuyển dữ liệu. Nếu Render đã xoá tệp SQLite và
không có bản sao, tài khoản trong tệp đó cần được tạo lại.

## Bật chatbot Groq

Trong mục **Environment** của dịch vụ Render, đặt `GROQ_API_KEY` bằng khóa từ Groq Console. Có thể đổi mô hình bằng `GROQ_MODEL`, mặc định là `openai/gpt-oss-20b`. Sau khi redeploy, chatbot sẽ dùng Groq để trò chuyện về phim. Khi Groq vắng mặt hoặc gặp lỗi, chatbot vẫn gợi ý bằng các mô hình CineMatch và bộ lọc thể loại.

- [Groq Console API keys](https://console.groq.com/keys)

- [Hướng dẫn triển khai FastAPI](https://render.com/docs/deploy-fastapi)
- [Ổ đĩa lưu dữ liệu](https://render.com/docs/disks)
- [Bảng giá Render](https://render.com/pricing)
- [Điều khoản dữ liệu MovieLens 100K](https://files.grouplens.org/datasets/movielens/ml-100k-README.txt)
