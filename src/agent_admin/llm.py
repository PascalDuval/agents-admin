"""Point d'entrée unique vers l'API Mistral.

Tous les appels au modèle passent par ce module, pour pouvoir les simuler
facilement dans les tests (monkeypatch de ``get_client``, ``chat`` ou ``embed``).
"""

from collections.abc import Sequence
from functools import cache
from typing import Any

from mistralai.client import Mistral

from agent_admin import config


@cache
def get_client() -> Mistral:
    """Renvoie le client Mistral partagé (créé au premier appel)."""
    return Mistral(api_key=config.get_api_key())


def chat(messages: Sequence[dict[str, Any]], model: str = config.MODEL_LARGE) -> str:
    """Envoie une conversation au modèle et renvoie le texte de la réponse.

    ``messages`` suit le format de l'API : ``[{"role": "user", "content": "..."}]``.
    """
    response = get_client().chat.complete(model=model, messages=list(messages))
    content = response.choices[0].message.content
    if isinstance(content, str):
        return content
    # Réponse découpée en morceaux : on ne garde que les parties textuelles.
    return "".join(getattr(chunk, "text", "") for chunk in content or [])


def embed(texts: Sequence[str]) -> list[list[float]]:
    """Calcule les embeddings (mistral-embed, 1024 dimensions) d'une liste de textes."""
    if not texts:
        return []
    response = get_client().embeddings.create(model=config.MODEL_EMBED, inputs=list(texts))
    return [item.embedding for item in response.data]
