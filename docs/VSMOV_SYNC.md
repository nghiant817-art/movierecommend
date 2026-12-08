# Đồng bộ phim VSMOV

Mở menu **Đồng bộ phim VSMOV**, chọn chế độ, số phim tối đa, vị trí/trang bắt đầu rồi bấm **Bắt đầu đồng bộ**.

- Nhập phim mới: đọc API danh sách phân trang, lấy chi tiết và lưu. Mỗi lượt đọc tối đa 10 trang, tối đa 100 yêu cầu chi tiết.
- Bổ sung MovieLens: tìm tên gốc của các phim còn thiếu liên kết; chỉ lưu phim lẻ có tên/năm khớp duy nhất. Tìm kiếm đọc tối đa 20 kết quả cho mỗi tên, nên có thể bỏ sót; không ghép gần đúng.
- Mọi lần lưu dùng cùng bộ kiểm tra JSON và cập nhật SQLite như nhập thủ công. Không thay đổi mô hình hay thứ hạng gợi ý.
- Dừng giữa lượt giữ phần còn lại trong phiên; bấm Thử lại lỗi / Tiếp tục phần còn lại để chạy tiếp. Khi đóng phiên hoặc khởi động lại máy chủ, hàng đợi không được khôi phục, nhưng phim đã lưu vẫn còn trong data/catalog.sqlite3.
- Tác vụ chạy nền trong tiến trình Streamlit. Có thể chuyển sang Kho phim trong lúc chạy. Không phải lịch chạy tự động định kỳ.
- Timeout mạng 15 giây, tối đa 3 lần thử cho lỗi tạm thời; nghỉ ít nhất 0,6 giây giữa các tác vụ. Không tắt kiểm tra chứng chỉ HTTPS.
- Nếu báo DNS/mạng, kiểm tra kết nối của máy chạy Streamlit. Công cụ không báo thành công khi chưa tải/lưu được phim.
- API dùng theo tài liệu https://vsmov.com/api-document: /api/danh-sach/phim-moi-cap-nhat?page=..., /api/tim-kiem?keyword=...&limit=20, /api/phim/{slug}.
- Bộ đọc danh sách nhận items hoặc data.items; nếu API đổi cấu trúc sẽ báo lỗi rõ ràng. Dữ liệu danh sách và ghép MovieLens cần được kiểm chứng với kết nối thực tế.
- Công cụ dành cho bản dùng cá nhân. Chưa có đăng nhập/phân quyền để công khai chức năng ghi dữ liệu.

Kiểm tra tự động dùng dữ liệu giả lập cho phân trang, loại trùng, giới hạn lượt, dừng, giữ lỗi để thử lại và định dạng danh sách lồng nhau. Các kiểm tra này không chứng minh API ngoài đang hoạt động.

Đã kiểm tra thực tế trên Streamlit ngày 19/11/2026: chọn giới hạn 1 phim, tải và lưu Đêm Xuân thành công, 0 lỗi. Kết nối từ lệnh shell bị lỗi DNS nhưng tiến trình Streamlit truy cập được nguồn. Chế độ bổ sung MovieLens chưa được xác nhận đầu-cuối với API thật.
