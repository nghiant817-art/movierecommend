import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.mark.skipif(os.environ.get("RUN_STREAMLIT_TESTS") != "1", reason="Opt-in UI integration test requires local sockets and prepared data: RUN_STREAMLIT_TESTS=1")
def test_app_navigation_and_filters():
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "app/app.py"), default_timeout=30).run()
    assert not app.exception
    assert app.metric[2].value == "10"
    app.selectbox[1].select("Bias-only").run()
    assert not app.exception
    app.selectbox[2].select(5).run()
    assert app.metric[2].value == "5"
    app.selectbox[3].select("Film-Noir").run()
    assert not app.exception
    app.sidebar.radio[0].set_value("So sánh mô hình").run()
    assert not app.exception and len(app.dataframe) >= 1
    app.sidebar.radio[0].set_value("Giới thiệu").run()
    assert not app.exception
    if (root / "models/item_cf_train/model.npz").exists() or (root / "models/final/item_cf.npz").exists():
        app.sidebar.radio[0].set_value("Gợi ý phim").run()
        app.selectbox[1].select("Item-CF").run()
        assert not app.exception
        next(r for r in app.radio if r.label == "Hồ sơ").set_value("Người dùng mới").run()
        assert not app.exception and app.metric[0].value == "0"
        next(b for b in app.button if b.label == "Lưu / cập nhật đánh giá").click().run()
        assert not app.exception and app.metric[0].value == "1"
        next(b for b in app.button if b.label == "Xóa toàn bộ đánh giá phiên").click().run()
        assert not app.exception and app.metric[0].value == "0"
    if (root / "models/mf_train/metadata.json").exists() or (root / "models/final/mf.npz").exists():
        app.sidebar.radio[0].set_value("Gợi ý phim").run()
        next(r for r in app.radio if r.label == "Hồ sơ").set_value("Người dùng có sẵn").run()
        app.selectbox[1].select("MF").run()
        assert not app.exception
