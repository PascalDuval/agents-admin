"""Tests du client Mistral : réessais des embeddings (client simulé, aucun appel réseau)."""

import pytest

from agent_admin import llm


class FakeHTTPError(Exception):
    def __init__(self, status_code: int):
        super().__init__(f"HTTP {status_code}")
        self.status_code = status_code


@pytest.fixture
def sleeps(monkeypatch):
    calls: list[float] = []
    monkeypatch.setattr(llm, "_sleep", calls.append)
    return calls


def scripted_embed(monkeypatch, outcomes):
    """Remplace llm.embed : chaque appel consomme le prochain résultat (exception ou valeur)."""
    calls = []

    def fake(texts):
        calls.append(list(texts))
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(llm, "embed", fake)
    return calls


def test_retries_on_429_then_succeeds(monkeypatch, sleeps):
    calls = scripted_embed(monkeypatch, [FakeHTTPError(429), FakeHTTPError(503), [[0.1], [0.2]]])
    assert llm.embed_with_retry(["a", "b"]) == [[0.1], [0.2]]
    assert len(calls) == 3
    assert sleeps == [2.0, 4.0]  # attente croissante


def test_stops_after_five_consecutive_failures(monkeypatch, sleeps):
    scripted_embed(monkeypatch, [FakeHTTPError(429)] * 5)
    with pytest.raises(llm.EmbeddingError, match="5 fois de suite"):
        llm.embed_with_retry(["a"])
    assert len(sleeps) == 4


def test_non_retryable_error_stops_immediately(monkeypatch, sleeps):
    calls = scripted_embed(monkeypatch, [FakeHTTPError(401)])
    with pytest.raises(llm.EmbeddingError, match="sans réessai"):
        llm.embed_with_retry(["a"])
    assert len(calls) == 1 and sleeps == []


def test_network_error_is_retryable():
    assert llm.is_retryable(ConnectionError("coupure"))
    assert not llm.is_retryable(ValueError("autre"))


def test_chat_passes_timeout_in_milliseconds(monkeypatch):
    seen: dict = {}

    class FakeChat:
        def complete(self, **kwargs):
            seen.update(kwargs)

            class Choice:
                class message:  # noqa: N801 - imite la réponse du SDK
                    content = '{"ok": true}'

            class Response:
                choices = [Choice]

            return Response

    class FakeClient:
        chat = FakeChat()

    monkeypatch.setattr(llm, "get_client", lambda: FakeClient())
    assert llm.chat([{"role": "user", "content": "x"}], json_mode=True, temperature=0.2, timeout=30.0) == '{"ok": true}'
    assert seen["timeout_ms"] == 30000
    assert seen["response_format"] == {"type": "json_object"}
    assert "random_seed" not in seen
    seen.clear()
    llm.chat([{"role": "user", "content": "x"}], temperature=0.0, seed=42)
    assert seen["random_seed"] == 42
