import json

import pytest

from src.final_bundle import final_files, load_final_bundle


def test_final_bundle_rejects_missing_files(tmp_path):
    with pytest.raises(ValueError, match="Thiếu file"):
        load_final_bundle(tmp_path)


def test_final_bundle_rejects_changed_config_before_loading_models(tmp_path):
    for path in final_files(tmp_path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")
    metadata = {"locked_config_sha256": "wrong", "fit_sha256": "wrong", "model_sha256": {}}
    (tmp_path / "models/final/metadata.json").write_text(json.dumps(metadata))
    with pytest.raises(ValueError, match="Checksum"):
        load_final_bundle(tmp_path)
