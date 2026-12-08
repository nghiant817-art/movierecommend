# Kịch bản demo CineMatch — 5 đến 7 phút

## Chuẩn bị

Mở Terminal ở thư mục movie-recommender và chạy `.\.venv\Scripts\python.exe -m streamlit run app/app.py`. Nếu hỏi Email, để trống rồi Enter. Giữ Terminal mở, truy cập http://localhost:8501. Không chạy lại tuning hay evaluate_final.py trong buổi demo.

## 1. Giới thiệu — 45 giây

Mở trang Giới thiệu. Nói: “Nhóm xây dựng hệ thống gợi ý phim với MovieLens 100K, chạy CPU, so sánh Popularity, Item-based CF và Matrix Factorization. Bias-only là baseline bổ sung. MF được huấn luyện bằng TensorFlow Recommenders; app nạp mô hình để suy luận bằng NumPy.”

Chỉ số bản cuối: 943 user, 1.671 phim trong catalog fit, 95.285 rating dùng huấn luyện. Toàn dataset có 1.682 phim; không nhầm catalog fit với toàn dataset.

## 2. Người dùng có sẵn — 90 giây

Mở Gợi ý phim, chọn user 1 và K=10. Đổi lần lượt Popularity → Bias-only → Item-CF → MF. Mở lịch sử để giải thích phim đã chấm trong train+validation được loại khỏi ứng viên. Chọn một thể loại rồi trở lại Tất cả.

Nói: “Popularity dựa trên số lượt đánh giá tích cực. CF dùng điểm của phim tương đồng đã được người dùng chấm. MF học vector user/phim. Score xếp hạng không phải xác suất thích phim.” Không khẳng định danh sách của mọi phương pháp luôn khác nhau.

Bấm Tải danh sách gợi ý CSV nếu cần minh họa xuất kết quả. File chứa movie_id, tên, thể loại, score, thứ hạng và phương pháp; không phải video phim.

## 3. Người dùng mới — 90 giây

Chọn Người dùng mới. Khi chưa có rating, chỉ nhãn Popularity. Tìm một phim, chọn số sao, bấm Lưu / cập nhật đánh giá. Chấm thêm vài phim; khuyến khích ít nhất 5. Mở lịch sử phiên để kiểm tra số rating. Có thể sửa điểm bằng cách chọn lại cùng phim và lưu.

Nói: “CF nhận trực tiếp rating trong phiên và không huấn luyện lại mô hình. Phim thiếu láng giềng dùng baseline; giao diện công bố số fallback. MF không có embedding của người mới nên không dùng MF cho chế độ này.” Đánh giá chỉ tồn tại trong phiên, không ghi vào dataset.

Bấm Xóa toàn bộ đánh giá phiên để trở lại Popularity. Không mô tả đây là đăng nhập/tài khoản thật hoặc hệ thống lưu hồ sơ lâu dài.

## 4. So sánh — 90 giây

Mở So sánh mô hình. Xác nhận tiêu đề Kết quả test cuối cùng.

| Phương pháp | RMSE | Recall@10 |
|---|---:|---:|
| Popularity | N/A | 0,07744 |
| Bias-only | 1,02863 | 0,04574 |
| Item-CF | 1,04663 | 0,02017 |
| MF | 1,01244 | 0,05904 |

Nói: “MF dự đoán rating tốt nhất trong các mô hình ở lần thử này, nhưng Popularity tìm lại positive trong Top-K tốt nhất. Mục tiêu rating prediction và ranking không đồng nhất.”

Giải thích: RMSE càng thấp càng tốt; Precision@K là tỷ lệ hit trong K gợi ý; Recall@K là số hit chia số positive hợp lệ. Cùng 809 user ranking; 134 user không có positive hợp lệ được loại và công bố. RMSE warm dùng 4.704 rating. Tập test có tổng 4.715 rating.

Mở đường học MF: nhấn mạnh đó là quá trình chọn cấu hình trên validation, không phải dùng test để chọn epoch. Cấu hình đã khóa trước test; refit MF 13 epoch cố định.

## 5. Kết thúc — 30 giây

Nêu giới hạn: dataset cũ, một seed, timestamp ties, positive quan sát không đầy đủ, người mới chưa có benchmark riêng. Hướng phát triển: đánh giá thêm seed/cohort, dữ liệu mới và trải nghiệm người dùng; cần tập đánh giá mới nếu tiếp tục tuning sau khi đã xem test.

## Khi gặp sự cố

- Không mở được trang: kiểm tra Terminal còn chạy và Local URL đúng cổng. Đừng đóng Terminal.
- Không thấy bản mới: tải lại trang; nếu cần Ctrl+C rồi chạy lại lệnh Streamlit.
- Lỗi checksum: không sửa JSON để bỏ kiểm tra. Dùng đúng bundle và dữ liệu của cùng lần chạy.
- Có báo cáo trong ZIP nhưng chưa có model: làm theo QUICKSTART để tái tạo; không huấn luyện gấp ngay trước lúc trình bày.
- Không có internet khi demo: ứng dụng suy luận không cần poster/API mạng khi đã có dữ liệu và artifact tại máy.
