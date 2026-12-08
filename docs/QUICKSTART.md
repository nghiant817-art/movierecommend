# Chạy CineMatch sau Phase 5

Từ thư mục movie-recommender trên máy đang làm:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

Mở http://localhost:8501 sau khi Terminal báo server khởi động. Bản hiện tại dùng lịch sử train+validation, có 4 phương pháp và bảng test cuối. App không import TensorFlow. Nếu thấy câu hỏi Email lúc chạy Streamlit lần đầu, để trống rồi Enter.

Có thể chạy `.\run_demo.ps1`; script tự chuyển về thư mục dự án và kiểm tra file cần thiết. Nếu PowerShell không cho chạy script, dùng lệnh Python ở trên.

Kiểm tra giao diện tự động là opt-in vì cần socket local: đặt `$env:RUN_STREAMLIT_TESTS = '1'` rồi chạy `.\.venv\Scripts\python.exe -m pytest tests/test_app.py -v`; sau đó `Remove-Item Env:\RUN_STREAMLIT_TESTS`. Phần này chưa được xác nhận trong môi trường tự động hiện tại do socket bị chặn. Mặc định pytest bỏ qua test giao diện và chạy unit tests.

## Tái tạo trên máy khác

Cài Python 3.11, tạo .venv, cài requirements-train.in (gồm dependencies app và pytest) để huấn luyện đủ mô hình. Snapshot requirements-windows-py311.lock.txt ghi môi trường đã chạy, chưa kiểm chứng clean reinstall máy khác.

ZIP có báo cáo và khóa cấu hình tham khảo từ lần chạy gốc nhưng không có model/data. Chỉ trên bản ZIP vừa giải nén, chạy `.\scripts\prepare_reproduction.ps1` để chuyển khóa/báo cáo Phase 5 thành reference_final_locked.json và reference_phase5 trước khi tái tạo. Script từ chối chạy khi đã có model cuối và không xóa bản tham khảo. Không chạy bước này trên workspace hiện tại đã hoàn tất.

Tải MovieLens 100K ZIP vào data/raw/ml-100k.zip và đọc README nguồn; sau đó chạy lần lượt (dừng nếu một lệnh lỗi):

```powershell
.\.venv\Scripts\python.exe scripts/prepare_data.py
.\.venv\Scripts\python.exe scripts/train_baselines.py
.\.venv\Scripts\python.exe scripts/train_cf.py
.\.venv\Scripts\python.exe scripts/train_mf.py
.\.venv\Scripts\python.exe scripts/verify_mf_inference.py
.\.venv\Scripts\python.exe scripts/diagnose_cf.py --include-mf
.\.venv\Scripts\python.exe scripts/evaluate_final.py
.\.venv\Scripts\python.exe scripts/verify_final.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

ZIP không chứa dataset, mappings, model có ID hoặc per-user metrics; tái tạo các file này ở local. Đóng gói bằng scripts/package_project.py, không dùng package_phase0.py ở các phase sau.

Đã có Popularity/Bias-only/Item-CF và chế độ người dùng mới. Chọn "Người dùng mới", tìm phim, chấm sao và bấm "Lưu / cập nhật đánh giá". Có thể xóa toàn bộ đánh giá phiên. Không có rating thì dùng Popularity với nhãn rõ ràng; có rating thì dùng Item-CF, các phim thiếu láng giềng dùng baseline. Rating phiên không ghi vào dataset hoặc model.

Đã có MF trên MovieLens: chọn "MF" ở chế độ người dùng có sẵn. Người mới dùng CF/Popularity vì MF chưa có embedding cho ID mới. Trang so sánh hiển thị test nếu bundle cuối có đủ file và checksum khớp; đường học MF được ghi rõ là từ bước chọn cấu hình trên validation. Khi chưa chạy Phase 5, app dùng mô hình train và bảng validation.

evaluate_final.py khóa cấu hình trước khi đọc test, từ chối nguồn đã thay đổi so với khóa và không chạy lại nếu đã có báo cáo hoàn tất. Lần tái tạo mới dùng seed 42 và cùng grid; so sánh với báo cáo tham khảo, không chỉnh tham số để đuổi theo test. Chưa kiểm chứng cài sạch trên máy khác.

Nếu app đang chạy, tải lại trang; nếu chưa thấy bản mới, Ctrl+C ở terminal rồi chạy lại Streamlit. Trong bản cuối, lịch sử đã thấy chỉ gồm train+validation, không gồm test.
