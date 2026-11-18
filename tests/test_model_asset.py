from airmorse.vision.model_asset import ensure_model


def test_existing_model_is_not_replaced(tmp_path):
    path = tmp_path / "hand_landmarker.task"
    payload = b"x" * 100_001
    path.write_bytes(payload)
    assert ensure_model(path) == path
    assert path.read_bytes() == payload


def test_model_path_prefers_the_bundled_file():
    from airmorse.paths import package_root
    from airmorse.vision.model_asset import model_path

    assert model_path() == package_root() / "models" / "hand_landmarker.task"


def test_missing_bundled_model_falls_back_to_user_folder(tmp_path, monkeypatch):
    from airmorse.vision import model_asset

    monkeypatch.setattr(model_asset, "package_root", lambda: tmp_path / "pkg")
    monkeypatch.setattr(model_asset, "user_data_dir", lambda: tmp_path / "user")
    assert model_asset.model_path() == tmp_path / "user" / "models" / "hand_landmarker.task"
