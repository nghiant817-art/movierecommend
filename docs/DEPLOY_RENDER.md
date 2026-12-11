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

- [Hướng dẫn triển khai FastAPI](https://render.com/docs/deploy-fastapi)
- [Ổ đĩa lưu dữ liệu](https://render.com/docs/disks)
- [Bảng giá Render](https://render.com/pricing)
- [Điều khoản dữ liệu MovieLens 100K](https://files.grouplens.org/datasets/movielens/ml-100k-README.txt)
