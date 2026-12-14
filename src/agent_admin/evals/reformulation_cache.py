"""Cache des reformulations : les mêmes reformulations servent à comparer des options de recherche.

La clé dépend du modèle et du prompt de reformulation : toute modification du prompt invalide le cache.
Les reformulations en échec (repli sur la question brute) ne sont pas enregistrées.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from agent_admin import config
from agent_admin.index import reformulate as reformulate_module
from agent_admin.index.reformulate import Reformulation

CACHED_FIELDS = ("question_corrigee", "requete_recherche", "pour_un_proche",
                 "titre_ideal", "situation_personne", "besoin_aidant")


def prompt_version() -> str:
    """Empreinte courte du modèle et du prompt de reformulation."""
    text = f"{config.MODEL_SMALL}\n{reformulate_module.PROMPT_VERSION}\n{reformulate_module.SYSTEM_PROMPT}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def cache_key(question: str) -> str:
    """Clé d'une question pour la version courante du prompt."""
    return hashlib.sha256(f"{prompt_version()}|{question}".encode("utf-8")).hexdigest()


class ReformulationCache:
    """Fichier JSON des reformulations, avec compteurs de succès (hits) et de manques (misses)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data: dict[str, dict[str, object]] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )
        self.hits = 0
        self.misses = 0

    def wrap(self, reformulate_fn: Callable[[str], Reformulation]) -> Callable[[str], Reformulation]:
        """Renvoie une fonction de reformulation qui relit le cache avant d'appeler ``reformulate_fn``."""

        def cached(question: str) -> Reformulation:
            key = cache_key(question)
            if key in self.data:
                self.hits += 1
                return Reformulation(**self.data[key])
            self.misses += 1
            reformulation = reformulate_fn(question)
            if not reformulation.brute:
                self.data[key] = {name: getattr(reformulation, name) for name in CACHED_FIELDS}
            return reformulation

        return cached

    def save(self) -> None:
        """Écrit le cache sur disque."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
