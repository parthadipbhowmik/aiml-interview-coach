"""Config tests. Run: pytest tests/test_config.py"""

import pytest

from claimsense import config
from claimsense.config import ConfigError, get_settings


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    # Never read the real .env during tests.
    monkeypatch.setattr(config, "load_dotenv", lambda path=None: None)
    for k in ("OPENAI_API_KEY", "CLAIMSENSE_MODEL", "CLAIMSENSE_MODEL_TIMEOUT_S"):
        monkeypatch.delenv(k, raising=False)


def test_missing_key_fails_with_clear_message():
    with pytest.raises(ConfigError, match="OPENAI_API_KEY is not set"):
        get_settings()


def test_placeholder_key_is_rejected(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "REPLACE_ME")
    with pytest.raises(ConfigError):
        get_settings()


def test_key_never_appears_in_repr_or_error(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret-value-123")
    s = get_settings()
    assert "sk-secret-value-123" not in repr(s)
    assert "sk-secret-value-123" not in str(s)
    monkeypatch.setenv("CLAIMSENSE_MODEL_TIMEOUT_S", "abc")
    with pytest.raises(ConfigError) as exc:
        get_settings()
    assert "sk-secret-value-123" not in str(exc.value)


def test_defaults_and_overrides(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert get_settings().model_timeout_s == 30
    monkeypatch.setenv("CLAIMSENSE_MODEL", "other-model")
    monkeypatch.setenv("CLAIMSENSE_MODEL_TIMEOUT_S", "5")
    s = get_settings()
    assert (s.model, s.model_timeout_s) == ("other-model", 5.0)


def test_key_optional_when_not_required():
    assert get_settings(require_api_key=False).openai_api_key == ""
