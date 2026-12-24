import json

import pytest
from pydantic import ValidationError

from app.config import SettingsStore
from app.schemas import AppSettings


def test_default_settings():
    store = SettingsStore("unused-settings.json")
    settings = store.load()
    assert settings.ai_name == "Sathish AI"
    assert settings.default_model == "qwen2.5:0.5b"
    assert settings.context_length == 2048


def test_settings_round_trip_with_tamil(tmp_path):
    path = tmp_path / "settings.json"
    store = SettingsStore(path)
    expected = AppSettings(ai_name="தமிழ் AI", language="tamil", context_length=1024)
    store.save(expected)
    actual = store.load()
    assert actual == expected
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["ai_name"] == "தமிழ் AI"


def test_invalid_settings_file_falls_back_to_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{invalid", encoding="utf-8")
    assert SettingsStore(path).load() == AppSettings()


def test_context_length_validation():
    with pytest.raises(ValidationError):
        AppSettings(context_length=10)
