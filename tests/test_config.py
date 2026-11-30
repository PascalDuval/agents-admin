"""Tests du chargement de la configuration (aucun appel à l'API Mistral)."""

import pytest

from agent_admin import config


def test_model_names() -> None:
    assert config.MODEL_LARGE == "mistral-large-latest"
    assert config.MODEL_SMALL == "mistral-small-latest"
    assert config.MODEL_EMBED == "mistral-embed"


def test_api_key_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MISTRAL_API_KEY", "  cle-de-test  ")
    assert config.get_api_key() == "cle-de-test"
    assert config.MISTRAL_API_KEY == "cle-de-test"


def test_missing_api_key_raises_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    with pytest.raises(config.ConfigError, match="MISTRAL_API_KEY"):
        config.get_api_key()
    with pytest.raises(config.ConfigError, match="introuvable"):
        _ = config.MISTRAL_API_KEY


@pytest.mark.parametrize("value", ["", "   ", "a_remplir"])
def test_placeholder_api_key_is_rejected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("MISTRAL_API_KEY", value)
    with pytest.raises(config.ConfigError):
        config.get_api_key()


def test_unknown_attribute_raises_attribute_error() -> None:
    with pytest.raises(AttributeError):
        _ = config.DOES_NOT_EXIST  # type: ignore[attr-defined]
