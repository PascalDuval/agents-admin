"""Modèles de données du module d'ingestion, avec sérialisation JSON."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

NODE_TYPES: frozenset[str] = frozenset(
    {"introduction", "situation", "chapitre", "souschapitre", "cas", "encadre", "texte"}
)


@dataclass
class Noeud:
    """Un noeud du corps d'une fiche (situation, chapitre, cas, encadré...)."""

    type: str
    titre: str | None = None
    texte: str = ""
    condition: str | None = None
    enfants: list[Noeud] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Noeud:
        """Reconstruit un noeud (et ses enfants) depuis un dictionnaire."""
        return cls(
            type=data["type"],
            titre=data.get("titre"),
            texte=data.get("texte", ""),
            condition=data.get("condition"),
            enfants=[cls.from_dict(child) for child in data.get("enfants", [])],
        )


@dataclass
class Avertissement:
    """Alerte d'actualité affichée en tête de fiche."""

    date: str | None
    titre: str
    texte: str


@dataclass
class Lien:
    """Lien sortant : service en ligne, texte de référence..."""

    titre: str
    url: str
    type: str | None = None


@dataclass
class Theme:
    """Thème principal de la fiche."""

    id: str
    titre: str


@dataclass
class Source:
    """Origine de la fiche, nécessaire pour la mention de licence."""

    fichier: str
    archive: str | None = None
    date_archive: str | None = None


@dataclass
class Fiche:
    """Fiche pratique normalisée (une ligne de fiches.jsonl)."""

    id: str
    type: str
    titre: str
    url: str
    date_maj: str
    source: Source
    date_modif_importante: str | None = None
    description: str = ""
    theme: Theme | None = None
    fil_ariane: list[str] = field(default_factory=list)
    avertissements: list[Avertissement] = field(default_factory=list)
    services_en_ligne: list[Lien] = field(default_factory=list)
    references: list[Lien] = field(default_factory=list)
    liens_internes: list[str] = field(default_factory=list)
    corps: list[Noeud] = field(default_factory=list)
    pivots_locaux: list[str] = field(default_factory=list)  # codes pivot de « Où s'adresser » (guichet, J14)
    pivots_aide: list[str] = field(default_factory=list)  # codes pivot de « Qui peut m'aider » (aide, J14)

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la fiche sous forme de dictionnaire sérialisable en JSON."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Fiche:
        """Reconstruit une fiche depuis le dictionnaire produit par to_dict."""
        theme = data.get("theme")
        return cls(
            id=data["id"],
            type=data["type"],
            titre=data["titre"],
            url=data["url"],
            date_maj=data["date_maj"],
            source=Source(**data["source"]),
            date_modif_importante=data.get("date_modif_importante"),
            description=data.get("description", ""),
            theme=Theme(**theme) if theme else None,
            fil_ariane=list(data.get("fil_ariane", [])),
            avertissements=[Avertissement(**a) for a in data.get("avertissements", [])],
            services_en_ligne=[Lien(**s) for s in data.get("services_en_ligne", [])],
            references=[Lien(**r) for r in data.get("references", [])],
            liens_internes=list(data.get("liens_internes", [])),
            corps=[Noeud.from_dict(n) for n in data.get("corps", [])],
            pivots_locaux=list(data.get("pivots_locaux", [])),
            pivots_aide=list(data.get("pivots_aide", [])),
        )
