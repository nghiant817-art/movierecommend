import streamlit as st

from src.vsmov_sync import SyncJob, make_tasks


@st.fragment(run_every=1)
def render_sync():
    st.subheader("Đồng bộ phim VSMOV")
    st.caption("Tự lấy thông tin, poster và nguồn phát từ API. Mỗi lần tối đa 100 phim; dữ liệu được lưu sau từng phim. Công cụ dùng trên máy cá nhân.")
    job = st.session_state.get("vsmov_job")
    state = job.snapshot() if job else None
    active = bool(state and state["running"])
    mode = st.selectbox("Chế độ đồng bộ", ["Nhập phim mới cập nhật", "Bổ sung phim MovieLens thiếu dữ liệu"], disabled=active, key="sync_mode")
    count = st.number_input("Số phim tối đa mỗi lượt", min_value=1, max_value=100, value=20, disabled=active, key="sync_count")
    start = st.number_input("Trang bắt đầu" if mode.startswith("Nhập") else "Vị trí bắt đầu trong danh sách còn thiếu", min_value=1, max_value=10000, value=1, disabled=active, key="sync_start")
    if st.button("Bắt đầu đồng bộ", disabled=active, type="primary"):
        try:
            tasks = make_tasks("latest" if mode.startswith("Nhập") else "enrich", int(start), int(count))
        except (OSError, ValueError) as error:
            st.error(str(error))
        else:
            st.session_state.vsmov_job = SyncJob(tasks, int(count)).start()
            st.rerun(scope="fragment")
    if not job:
        return
    columns = st.columns(4)
    columns[0].metric("Đã lưu / cập nhật", state["saved"])
    columns[1].metric("Liên kết MovieLens", state["linked"])
    columns[2].metric("Không khớp", state["skipped"])
    columns[3].metric("Lỗi", len(state["errors"]))
    st.write(state["current"])
    st.progress(min(state["attempted"] / job.limit, 1.0), text=f"Đã xử lý chi tiết {state['attempted']} / tối đa {job.limit} phim")
    if active:
        if st.button("Dừng đồng bộ"):
            job.stop.set()
            st.info("Đang dừng. Yêu cầu mạng đang chạy có thể cần tối đa khoảng 15 giây.")
    else:
        remaining = [entry["task"] for entry in state["errors"]] + state["pending"]
        if remaining and st.button("Thử lại lỗi / Tiếp tục phần còn lại"):
            st.session_state.vsmov_job = SyncJob(remaining, int(count)).start()
            st.rerun(scope="fragment")
        if state["saved"]:
            st.success("Phim đã được lưu. Mở Kho phim hoặc Gợi ý phim để xem dữ liệu mới.")
    if state["errors"]:
        st.dataframe([{"Phim / yêu cầu": e["task"].get("title", e["task"]["path"]), "Lỗi": e["message"]} for e in state["errors"]], hide_index=True)
    if state["logs"]:
        with st.expander("Các phim đã lưu trong lượt này"):
            st.write("\n\n".join(state["logs"]))
