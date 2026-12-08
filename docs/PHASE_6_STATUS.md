# Phase 6 — Giao diện và bàn giao

**Cập nhật sau khi người dùng mở server:** đã kiểm tra trực tiếp các luồng chính thành công. Xem UI_ACCEPTANCE.md để biết bằng chứng và phạm vi chưa bao phủ. Các ghi nhận server tắt/AppTest timeout bên dưới là lịch sử, không còn là tình trạng của lần kiểm tra trình duyệt mới nhất.

## Đã triển khai

- Theme tối với màu nhấn xanh, khu vực giới thiệu và thẻ phim.
- Ba trang: gợi ý người cũ/mới, so sánh với giải thích metrics, giới thiệu phương pháp và thống kê catalog.
- Nút xuất danh sách gợi ý và bảng metrics CSV, encoding UTF-8 BOM cho Excel. Bảng gợi ý ghi nhãn phương pháp/score.
- Trạng thái không có phim phù hợp, thiếu model hoặc checksum sai có thông báo.
- Loader ưu tiên bundle final; không cần nạp baseline/CF/MF trung gian trước khi nạp bản cuối. Không import TensorFlow trong app.
- run_demo.ps1 kiểm tra bộ file theo phiên bản final hoặc train.
- docs/DEMO_SCRIPT.md: kịch bản 5–7 phút, số liệu thật và cách xử lý sự cố.
- docs/HANDOFF.md: phạm vi, cấu trúc mã, dàn ý báo cáo/slide, checklist nộp bài.

## Bằng chứng kiểm tra

- 16 unit tests PASS, 1 AppTest SKIPPED theo opt-in; lần chạy cuối 5,29 giây.
- Compile app/src/scripts/tests PASS.
- Sao chép chỉ các file bundle final vào thư mục tạm, không có models/baselines_train hoặc artifact trung gian: load_demo nạp thành công 95.285 rating fit và báo cáo test, không import TensorFlow.
- Checksum tất cả nguồn đã khóa ở Phase 5 vẫn khớp. Không thay đổi mã thuật toán, dữ liệu fit, cấu hình hoặc kết quả test.
- Đã từng mở được trang bản trước qua trình duyệt; không dùng quan sát đó để kết luận bản giao diện mới hoạt động đầy đủ.
- Khi tiếp tục nghiệm thu, localhost:8501 trả ERR_CONNECTION_REFUSED (server đã tắt). Thử khởi động trong môi trường tự động không đưa được server lên; tiến trình đã dừng. AppTest riêng hết hạn sau 45 giây, không tính là passed.

## Chưa nghiệm thu

Kiểm tra tương tác trình duyệt đầy đủ, bố cục responsive, file CSV tải thực tế và cài sạch máy khác. Không tuyên bố Phase 6 nghiệm thu hoàn tất. Mã giao diện và tài liệu đã bàn giao để tiếp tục kiểm tra trực tiếp trên máy.

## Chạy và kiểm tra trực tiếp

Trong Terminal VS Code tại movie-recommender:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Giữ Terminal mở. Mở http://localhost:8501, rồi làm các bước trong DEMO_SCRIPT.md. Kiểm tra:

1. Chuyển đủ bốn phương pháp, K=5/10/20 và thể loại; số thẻ đúng số ứng viên còn lại.
2. Lịch sử người cũ là train+validation; không gợi ý phim đã chấm.
3. Người mới chưa chấm → Popularity; chấm/lưu/cập nhật → CF; xóa phiên → Popularity.
4. So sánh có bảng test, 809 user ranking, nút CSV; đường học MF ghi rõ validation.
5. CSV mở đúng tiếng Việt và khớp bảng đang xem; không gọi CSV là model hoặc kết quả test mới.
6. Trang Giới thiệu hiển thị 943 user, 1.671 phim và 95.285 rating fit.

Nếu chạy AppTest trên máy trực tiếp: `$env:RUN_STREAMLIT_TESTS='1'`, rồi `.\.venv\Scripts\python.exe -m pytest tests/test_app.py -v`, cuối cùng `Remove-Item Env:\RUN_STREAMLIT_TESTS`. Ghi lại kết quả thực tế; không đánh dấu đạt trước khi chạy xong.
