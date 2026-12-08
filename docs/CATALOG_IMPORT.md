# Nhập phim từ JSON API

Trong Kho phim, mở **Nhập phim bằng JSON API**, dán toàn bộ phản hồi JSON rồi bấm **Nhập / cập nhật phim**.

- Bắt buộc status=true, movie.name và movie.slug. Giữ movie._id để cập nhật cùng bản ghi.
- Dữ liệu được lưu trong data/catalog.sqlite3, tồn tại sau khi khởi động lại web. Sao lưu file này để giữ phim đã nhập. ZIP mã nguồn không chứa cơ sở dữ liệu cá nhân; hai ví dụ trong examples được nhập khi kho trống.
- Trùng ID nguồn sẽ cập nhật, không thêm bản sao. Hiện thiết kế cho một nguồn API; chưa có phân quyền quản trị, chỉ dùng trình nhập trên bản chạy cá nhân.
- Chỉ phim lẻ trùng tên gốc đã chuẩn hóa và năm phát hành với duy nhất một phim MovieLens mới tự liên kết. Không đoán khi tên khác hoặc có nhiều kết quả. Các ID nguồn/TMDB không phải ID MovieLens.
- The English Patient (1996) được liên kết MovieLens 286. Thẻ gợi ý dùng tên Việt, poster và nguồn phát mới khi mô hình chọn phim này; không ép phim vào Top K, không thay đổi mô hình, dữ liệu huấn luyện hay đánh giá test.
- Mọi phim gợi ý dùng cùng mẫu thẻ với kho phim. Phim chưa được nhập có khung ảnh thay thế và thông tin chưa có được ghi rõ. Thể loại dùng lọc mô hình vẫn là thể loại MovieLens.
- Điểm TMDB hiển thị riêng với điểm xếp hạng. Không có lượt đánh giá hiển thị Chưa có đánh giá.
- Nhiều máy chủ/tập được giữ lại. Không có trailer hoặc nguồn phát thì không tạo liên kết giả. Khả năng phát phụ thuộc nguồn bên ngoài.
- Xem sau vẫn chỉ lưu trong phiên, chưa phải hồ sơ tài khoản lâu dài.

Kiểm tra: tests/test_catalog_store.py kiểm tra ghép tên/năm, nhập lại không trùng, dữ liệu tồn tại khi đọc lại, URL không hợp lệ và trường tùy chọn.

Đã kiểm tra trực tiếp trên trình duyệt: JSON thiếu trường báo lỗi; nhập lại English Patient thành công với MovieLens ID 286; người dùng 1, Popularity hiển thị Bệnh Nhân Người Anh ở vị trí 1 với 289 lượt đánh giá tích cực, poster và bộ chọn Full. Những phim chưa có dữ liệu API hiển thị khung poster thay thế. Chưa xác nhận phát video từ nguồn ngoài.
