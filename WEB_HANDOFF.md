# CineMatch Web — handoff (cập nhật liên tục)

Ngày bắt đầu: 08/12/2026. Đọc cùng ANTIGRAVITY_HANDOFF.md.

Trạng thái ngày 10/12/2026: FastAPI là demo chính. Xem [hướng dẫn hiện tại](HUONG_DAN_MO_WEB.md) và [kiểm thử web](docs/WEB_ACCEPTANCE.md). Phần dưới ghi lại kế hoạch thiết kế và bàn giao ban đầu.

## Mục tiêu
Web thật (HTML/Tailwind tĩnh + FastAPI) thay giao diện Streamlit, theo phong cách file mẫu index.html của người dùng
(nền xám xanh #E2E8F0, xanh #3B82F6, Space Grotesk, thẻ trắng bo rounded-3xl, huy hiệu pill, tiêu đề gradient).
Chỉ cần đủ yêu cầu đề: Popularity, Item-CF, MF (TFRS, suy luận NumPy), RMSE/P@K/R@K; người không biết code dùng được.
Web dùng artifact đã huấn luyện. Bản hiện tại hỗ trợ đăng nhập local và Google khi được cấu hình.

## Luồng người dùng (do AI tự quyết)
1. Trang chủ: hero + nút "Bắt đầu".
2. Bước 1: chọn >=5 phim đã xem từ lưới phim phổ biến (có lọc thể loại, tìm kiếm), chấm 1-5 sao.
3. Bước 2: nhận Top K gợi ý (Item-CF cho người mới; Popularity khi chưa chấm). Mỗi thẻ có lý do/điểm.
4. Bấm thẻ -> modal chi tiết; nếu phim có trong kho VSMOV thì có poster/trailer/tập; nếu không ghi rõ "chưa có nguồn phát".
5. Tab "So sánh mô hình": bảng RMSE/P@K/R@K test + lời giải thích (Popularity thắng ranking vì lệch phổ biến).
6. Tab "Người dùng mẫu": chọn user MovieLens + phương pháp (Popularity/Bias/Item-CF/MF).

## Kiến trúc
- web/server.py: FastAPI, dùng src.demo_resources.load_demo, src.catalog_store; phục vụ web/static.
- web/static/index.html (+ app.js): giao diện.
- Chạy: `.\.venv\Scripts\python.exe -m uvicorn web.server:app --port 8000` sau khi cài `requirements-web.txt`.
- Triển khai online: xem phần "Deploy" cuối file (chưa làm nếu chưa ghi hoàn tất).

## Trạng thái (tick khi xong)
- [x] Cài fastapi/uvicorn vào .venv (và tạo `requirements-web.txt`)
- [x] `web/server.py` + API (đọc model có sẵn, cache `catalog_map`, ưu tiên gu thể loại cho người mới, tự động bổ sung từ VSMOV, đăng ký/đăng nhập/đổi mật khẩu/khôi phục/Google Sign-In qua `src/accounts.py` + `data/accounts.sqlite3`)
- [x] `web/static/index.html` + `web/static/app.js` giao diện HTML/Tailwind (có modal Đăng nhập / Đăng ký / Khôi phục / Google / Hồ sơ)
- [x] Kiểm thử API (`tests/test_web_api.py`: 6/6 passed, gồm tách dữ liệu giữa tài khoản, đổi/khôi phục mật khẩu, phân quyền admin và Google Sign-In giả lập)
- [x] Chạy thử live server (`uvicorn`) + kiểm tra trên trình duyệt
- [x] Thêm hướng dẫn mở web cho nhóm (`HUONG_DAN_MO_WEB.md`) và cập nhật `.gitignore`

## Lưu ý
- Poster/video chỉ có cho ~200 phim VSMOV, chỉ 10 liên kết MovieLens; còn lại dùng thẻ placeholder.
- Streamlit app cũ vẫn giữ nguyên (app/app.py) để đối chiếu.
