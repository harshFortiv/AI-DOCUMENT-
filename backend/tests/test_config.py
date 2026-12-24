from pathlib import Path

import pytest
from pydantic import SecretStr

from app.core.config import ENV_FILE, Settings, load_settings
from app.core import supabase as supabase_module


def test_settings_loads_backend_env_file(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SUPABASE_URL=https://project.supabase.co\n"
        "SUPABASE_SERVICE_ROLE_KEY=test-service-role-key\n",
        encoding="utf-8",
    )

    loaded = Settings(_env_file=env_file)

    assert loaded.supabase_url == "https://project.supabase.co"
    assert isinstance(loaded.supabase_service_role_key, SecretStr)
    assert (
        loaded.supabase_service_role_key.get_secret_value()
        == "test-service-role-key"
    )
    assert "test-service-role-key" not in repr(loaded)
    assert Settings.model_config["env_file"] == ENV_FILE
    assert ENV_FILE.is_absolute()


def test_settings_maps_supabase_environment_names(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")

    loaded = Settings(_env_file=None)

    assert loaded.supabase_url == "https://project.supabase.co"
    assert (
        loaded.supabase_service_role_key.get_secret_value()
        == "test-service-role-key"
    )


def test_missing_supabase_credentials_have_actionable_error(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)

    with pytest.raises(RuntimeError) as exc_info:
        load_settings(env_file=None)

    message = str(exc_info.value)
    assert "SUPABASE_URL" in message
    assert "SUPABASE_SERVICE_ROLE_KEY" in message
    assert str(ENV_FILE) in message
    assert ".env.example" in message


def test_supabase_client_uses_configured_credentials(monkeypatch, tmp_path):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "SUPABASE_URL=https://project.supabase.co\n"
        "SUPABASE_SERVICE_ROLE_KEY=test-service-role-key\n",
        encoding="utf-8",
    )
    config = Settings(_env_file=env_file)
    captured = {}
    expected_client = object()

    def fake_create_client(url, key):
        captured["url"] = url
        captured["key"] = key
        return expected_client

    monkeypatch.setattr(supabase_module, "create_client", fake_create_client)

    client = supabase_module.create_supabase_client(config)

    assert client is expected_client
    assert captured == {
        "url": "https://project.supabase.co",
        "key": "test-service-role-key",
    }
