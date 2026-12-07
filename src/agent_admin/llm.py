"""Point d'entrée unique vers l'API Mistral.

Tous les appels au modèle passent par ce module, pour pouvoir les simuler
facilement dans les tests (monkeypatch de ``get_client``, ``chat`` ou ``embed``).
"""

import time
from dataclasses import dataclass
from collections.abc import Sequence
from functools import cache
from typing import Any

from mistralai.client import Mistral

from agent_admin import config


@cache
def get_client() -> Mistral:
    """Renvoie le client Mistral partagé (créé au premier appel)."""
    return Mistral(api_key=config.get_api_key())


@dataclass(frozen=True)
class ChatResult:
    """Réponse du modèle et nombre de tokens facturés (0 si l'API ne les renvoie pas)."""

    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


def chat_result(messages: Sequence[dict[str, Any]], model: str = config.MODEL_LARGE, json_mode: bool = False,
                temperature: float | None = None, timeout: float | None = None, max_tokens: int | None = None,
                reasoning_effort: str | None = None, seed: int | None = None) -> ChatResult:
    """Comme ``chat``, avec l'usage (tokens en entrée et en sortie) renvoyé par l'API.

    ``max_tokens`` plafonne la sortie (réflexion comprise pour les modèles de raisonnement) ;
    ``reasoning_effort`` règle la réflexion cachée (« none », « low », « medium », « high »), si le modèle l'accepte.
    ``seed`` fixe la graine d'échantillonnage (``random_seed`` de l'API) pour des réponses reproductibles.
    """
    options: dict[str, Any] = {}
    if json_mode:
        options["response_format"] = {"type": "json_object"}
    if temperature is not None:
        options["temperature"] = temperature
    if timeout is not None:
        options["timeout_ms"] = int(timeout * 1000)
    if max_tokens is not None:
        options["max_tokens"] = max_tokens
    if reasoning_effort is not None:
        options["reasoning_effort"] = reasoning_effort
    if seed is not None:
        options["random_seed"] = seed
    response = get_client().chat.complete(model=model, messages=list(messages), **options)
    content = response.choices[0].message.content
    if not isinstance(content, str):
        # Réponse découpée en morceaux : on ne garde que les parties textuelles.
        content = "".join(getattr(chunk, "text", "") for chunk in content or [])
    usage = getattr(response, "usage", None)
    return ChatResult(text=content,
                      prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
                      completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0))


def chat(messages: Sequence[dict[str, Any]], model: str = config.MODEL_LARGE, json_mode: bool = False,
         temperature: float | None = None, timeout: float | None = None, max_tokens: int | None = None,
         seed: int | None = None) -> str:
    """Envoie une conversation au modèle et renvoie le texte de la réponse.

    ``messages`` suit le format de l'API : ``[{"role": "user", "content": "..."}]``.
    ``json_mode=True`` impose une réponse au format JSON (``response_format`` de l'API).
    ``timeout`` (secondes) borne la durée de l'appel.
    """
    return chat_result(messages, model=model, json_mode=json_mode, temperature=temperature,
                       timeout=timeout, max_tokens=max_tokens, seed=seed).text


def embed(texts: Sequence[str]) -> list[list[float]]:
    """Calcule les embeddings (mistral-embed, 1024 dimensions) d'une liste de textes."""
    if not texts:
        return []
    response = get_client().embeddings.create(model=config.MODEL_EMBED, inputs=list(texts))
    return [item.embedding for item in response.data]


MAX_ATTEMPTS = 5
BASE_DELAY_SECONDS = 2.0
_sleep = time.sleep  # remplacé dans les tests


class EmbeddingError(RuntimeError):
    """Échec définitif du calcul des embeddings (après plusieurs réessais)."""


def is_retryable(error: Exception) -> bool:
    """Vrai pour une limite de débit (429), une erreur serveur (5xx) ou une coupure réseau."""
    status = getattr(error, "status_code", None)
    if isinstance(status, int):
        return status == 429 or status >= 500
    names = {cls.__name__ for cls in type(error).__mro__}
    return bool(names & {"NoResponseError", "TransportError", "TimeoutException", "ConnectionError",
                         "TimeoutError"})


def embed_with_retry(texts: Sequence[str]) -> list[list[float]]:
    """Comme ``embed``, avec réessais et attente croissante (2 s, 4 s, 8 s…) sur 429, 5xx et réseau.

    Lève EmbeddingError après 5 échecs consécutifs, ou tout de suite pour une autre erreur.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return embed(texts)
        except Exception as error:  # noqa: BLE001 - tri ci-dessous
            if not is_retryable(error):
                raise EmbeddingError(f"Erreur de l'API Mistral (embeddings), sans réessai : {error}") from error
            if attempt == MAX_ATTEMPTS:
                raise EmbeddingError(
                    f"L'API Mistral (embeddings) a échoué {MAX_ATTEMPTS} fois de suite ; arrêt. "
                    f"Dernière erreur : {error}. Relancez la commande plus tard : elle reprendra là où elle s'est arrêtée."
                ) from error
            _sleep(BASE_DELAY_SECONDS * 2 ** (attempt - 1))
    raise AssertionError("inatteignable")
