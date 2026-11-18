from airmorse.config import AppConfig, SharedSettings, load_config, save_config
from airmorse.gesture.pinch import TAU_PINCH_MAX


def test_roundtrip(tmp_path):
    path = tmp_path / "config.json"
    original = AppConfig(
        tau_pinch=0.22,
        tau_commit=1.1,
        inject_keys=True,
        always_on_top=True,
        uppercase=False,
        camera_index=2,
    )
    save_config(path, original)
    loaded = load_config(path)
    assert loaded.tau_pinch == 0.22
    assert loaded.tau_commit == 1.1
    assert loaded.inject_keys is True
    assert loaded.always_on_top is True
    assert loaded.camera_index == 2
    assert loaded.uppercase is False


def test_out_of_range_values_are_clamped(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(
        '{"tau_pinch": 9, "tau_commit": 0.1, "inject_keys": "yes", "camera_index": -3}',
        encoding="utf-8",
    )
    loaded = load_config(path)
    assert loaded.tau_pinch == TAU_PINCH_MAX
    assert loaded.tau_commit == 0.5
    assert loaded.inject_keys is False
    assert loaded.camera_index == 0


def test_missing_and_corrupt_files_use_defaults(tmp_path):
    assert load_config(tmp_path / "missing.json") == AppConfig()
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert load_config(broken) == AppConfig()


def test_shared_settings_update():
    settings = SharedSettings(AppConfig())
    settings.set_tau_pinch(0.25)
    assert settings.snapshot()[0] == 0.25
    settings.set_tau_pinch(5)
    assert settings.snapshot()[0] == TAU_PINCH_MAX


def test_config_lives_in_the_user_folder(tmp_path, monkeypatch):
    import airmorse.config as config

    monkeypatch.setattr(config, "user_data_dir", lambda: tmp_path / "user")
    monkeypatch.setattr(config, "project_root", lambda: tmp_path / "src")
    assert config.config_path() == tmp_path / "user" / "config.json"


def test_legacy_config_is_copied_once(tmp_path, monkeypatch):
    import airmorse.config as config

    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "config.json").write_text('{"tau_commit": 1.2}', encoding="utf-8")
    monkeypatch.setattr(config, "user_data_dir", lambda: tmp_path / "user")
    monkeypatch.setattr(config, "project_root", lambda: tmp_path / "src")
    path = config.config_path()
    assert path == tmp_path / "user" / "config.json"
    assert load_config(path).tau_commit == 1.2
