import streamlit as st
import streamlit.components.v1 as components


EPISODES = [
    ("v1", "562634cf-aa23-49bd-9b87-993cba6ee9b9"),
    ("v1", "22207569-d50c-4b0e-945f-e68410961b09"),
    ("v1", "b0b248c0-1553-415f-bb21-036672875da5"),
    ("v1", "9644b2d7-dfbf-4481-8c4f-b2410f5da6a0"),
    ("v1", "f84578de-33e3-43d5-a0cd-afc47530e55f"),
    ("v1", "60c386ca-6f3b-487d-943d-46581e5180a5"),
    ("v1", "3cfcd37a-41a4-4d63-be1e-992e5cff26c3"),
    ("v1", "dbc29a69-36a8-4254-9a87-edabb5e9d732"),
    ("v9", "6f3ea7db-8858-42f3-b9fb-7d6e042ee648"),
    ("v1", "8e83f2c1-e9ab-4106-90c1-d51930cbcfe1"),
]
POSTER = "https://vsmov.com/storage/images/32g5MD6eHPAZ5NAgkNAURb4eupm.jpg"


def render_catalog_preview():
    st.subheader("Kho phim")
    st.caption("Bản xem thử từ dữ liệu API bạn cung cấp · Chưa tự động cập nhật")
    card, details = st.columns([1, 2], gap="large")
    with card:
        with st.container(border=True):
            st.image(POSTER, width="stretch")
            st.caption("Chất lượng: HD · Phụ đề: Vietsub")
            st.caption("Tập hiện tại: 10 / 12")
            st.subheader("Mật Vụ Thư Ký")
            st.write("**Tên gốc:** Love in Disguise")
            st.write("**Năm:** 2026")
            st.write("**Quốc gia:** Hàn Quốc")
            st.write("**Thời lượng:** 70 phút")
            st.caption("Điểm TMDB: Chưa có đánh giá")
            if st.button("Xem chi tiết", type="primary", width="stretch"):
                st.session_state.preview_details = True
            saved = st.session_state.get("preview_watch_later", False)
            if st.button("♥ Đã lưu · Bỏ lưu" if saved else "♡ Xem sau", width="stretch"):
                st.session_state.preview_watch_later = not saved
                st.rerun()
            st.caption("Xem sau chỉ lưu trong phiên hiện tại.")
    with details:
        if not st.session_state.get("preview_details", False):
            st.info("Chọn Xem chi tiết để đọc nội dung và chọn tập phim.")
            return
        st.subheader("Mật Vụ Thư Ký")
        st.write("**Tên gốc:** Love in Disguise")
        st.write("**Trạng thái:** Đang phát hành")
        st.write("**Thể loại:** Chính Kịch · Hài · Hành Động · Hình Sự")
        st.write("**Nội dung:** Kể về một cựu sĩ quan đặc nhiệm (Seol In-ah) cải trang thành nam giới để làm thư ký và bí mật điều tra một người thừa kế tập đoàn tài phiệt (Yim Si-wan) bị tình nghi trong một vụ án mạng.")
        st.write("**Đạo diễn:** Park Dan-hee")
        st.write("**Diễn viên:** Yim Si-wan, Seorina, Kim Jung-hyun, Yeon Woo")
        st.caption("Trailer: Chưa có từ nguồn cung cấp.")
        st.divider()
        st.write("**Máy chủ:** Vietsub #1")
        st.write("**Số tập hiện có:** 10 · **Tổng số tập dự kiến:** 12")
        selected = st.selectbox("Chọn tập", range(1, len(EPISODES) + 1), format_func=lambda n: f"Tập {n}")
        host, video_id = EPISODES[selected - 1]
        url = f"https://{host}.streamvsmov.com/video/{video_id}"
        if st.checkbox("Mở trình phát từ nguồn bên ngoài"):
            components.iframe(url, height=440, scrolling=False)
            st.caption("Nếu nguồn chặn nhúng hoặc không khả dụng, trình phát có thể không tải được.")
            st.link_button(f"Mở tập {selected} tại nguồn", url)
        st.caption("Thông tin và nguồn phát theo mẫu API. Phim này chưa thuộc catalog huấn luyện MovieLens.")
