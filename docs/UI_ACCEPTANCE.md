# Kiểm tra giao diện trực tiếp

Kiểm tra trên server người dùng mở tại http://localhost:8501, qua một tab thử riêng. Không thay đổi mô hình hoặc kết quả test; rating thử chỉ nằm trong phiên kiểm tra và đã xóa.

## Đã quan sát hoạt động

- Mở giao diện mới: theme tối, header, lựa chọn user và 4 phương pháp.
- Popularity user 1, K=10: hiển thị 10 gợi ý và lịch sử fit 267 rating.
- MF: kết quả chuyển sang score xếp hạng, ví dụ Close Shave, A (1995) với score 5,301; giao diện đã giải thích score có thể ngoài [1,5].
- Đổi K từ 10 sang 5: hiển thị 5 gợi ý.
- Lượt kiểm tra bổ sung: chọn K=20 với Popularity user 1, xác nhận đủ 20 thẻ GỢI Ý trên trang.
- Lọc Film-Noir rồi chọn Item-CF: 5 phim đều có thể loại Film-Noir; nhãn 0/5 dùng baseline.
- Bias-only: danh sách Film-Noir đổi thành thứ hạng theo bias, không lỗi.
- Người mới chưa có rating: Popularity, số phim đã chấm 0.
- Lưu Toy Story 4 sao: 1 phim đã chấm, trung bình 4,00, chuyển sang Item-CF, thông báo ít dữ liệu và fallback 5/5 trong bộ lọc Film-Noir.
- Cập nhật cùng phim lên 5 sao: trung bình 5,00; không tạo rating trùng.
- Tải danh sách CSV: trình duyệt tải thành công cinematch_recommendations.csv.
- Đọc file CSV gợi ý đã tải: đủ 5 dòng, rank 1–5, method Item-CF, các phim thuộc Film-Noir; có movie_id/title/genres/score.
- Tải bảng metrics qua nút Tải bảng kết quả CSV: nhận cinematch_test_metrics.csv. Đối chiếu bằng pandas với results/phase5/test_metrics.csv: khớp toàn bộ hàng và cột, gồm cả giá trị N/A của Popularity.
- Xóa toàn bộ rating thử trong phiên: quay về nhãn Popularity chưa có rating.
- Trang So sánh: kết quả test cuối, kết luận MF RMSE thấp nhất/Popularity Recall@10 cao nhất, 809 user ranking và 4.704 rating warm.
- Mở phần đường học MF: biểu đồ và lựa chọn cấu hình hiển thị, ghi rõ validation.
- Trang Giới thiệu: 943 user, 1.671 phim, 95.285 rating fit; bảng phương pháp và giới hạn dữ liệu hiển thị.

## Phạm vi chưa kiểm tra trong lượt này

Chưa bao phủ mọi user/thể loại, màn hình điện thoại, cô lập hai phiên song song hoặc cài trên máy sạch. AppTest tự động vẫn là opt-in, chưa có kết quả PASS; không gộp kiểm tra trực tiếp này với kết quả unit tests.

Không phát hiện lỗi chặn sử dụng trong các luồng đã thử. Đây là nghiệm thu chức năng chính trên máy hiện tại, không phải kiểm thử toàn diện mọi cấu hình màn hình/môi trường.
