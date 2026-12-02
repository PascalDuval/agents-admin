"""Modèles de données du module index."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date
from typing import Any

CHUNK_TYPES: frozenset[str] = frozenset({"resume", "qr", "chapitre", "cas", "paragraphe"})


def text_hash(text: str) -> str:
    """Empreinte SHA-256 (hexadécimale) d'un texte."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass
class Chunk:
    """Morceau de fiche prêt à être vectorisé.

    ``texte`` est le texte complet envoyé à l'embedding : en-tête (``chemin``),
    saut de ligne, puis le contenu du morceau.
    """

    id: str
    fiche_id: str
    ordre: int
    type: str
    chemin: str
    texte: str
    nb_mots: int
    hash: str
    services: list[dict[str, Any]] = field(default_factory=list)
    references: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class SearchResult:
    """Fiche trouvée par la recherche, avec ses meilleurs extraits."""

    fiche_id: str
    titre: str
    url: str
    date_maj: date
    score: float
    extraits: list[Chunk]  # 1 à 3 morceaux, du plus pertinent au moins pertinent
