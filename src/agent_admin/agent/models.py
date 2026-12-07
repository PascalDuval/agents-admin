"""Structures de la réponse de l'agent (sorties validées du modèle et habillage par le code)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any

from agent_admin.agent.orientation import Contact
from agent_admin.agent.ou_aller import OuAller

ANSWER_TYPES: frozenset[str] = frozenset({"reponse", "orientation", "clarification"})
UNKNOWN_CHOICE = "Je ne sais pas"


@dataclass(frozen=True)
class Sourced:
    """Un élément (étape, pièce, coût…) et l'identifiant de la fiche dont il vient."""

    text: str
    source: str
    extract: str | None = None  # identifiant de morceau (J12), facultatif


@dataclass(frozen=True)
class Lead:
    """Piste complémentaire pour une question large."""

    title: str
    text: str
    source: str


@dataclass(frozen=True)
class ClarifyQuestion:
    """Question de clarification : une phrase courte et ses choix (« Je ne sais pas » toujours en dernier)."""

    text: str
    choices: list[str]
    kind: str = "choix"  # « choix » (modèle), « commune » (saisie libre) ou « commune_choix » (J14)
    values: list[str] = field(default_factory=list)  # codes INSEE des choix pour « commune_choix »


@dataclass(frozen=True)
class SourceInfo:
    """Fiche citée : titre, lien et date de mise à jour, pris dans la base (jamais dans la sortie du modèle)."""

    fiche_id: str
    title: str
    url: str
    date_maj: date


@dataclass
class Answer:
    """Réponse complète de l'agent."""

    kind: str  # "reponse" ou "orientation"
    short_answer: str
    main_source: str
    urgence: str | None = None  # numéros d'urgence affichés en tête de réponse
    steps: list[Sourced] = field(default_factory=list)
    documents: list[Sourced] = field(default_factory=list)
    cost: Sourced | None = None
    delay: Sourced | None = None
    where: Sourced | None = None
    leads: list[Lead] = field(default_factory=list)
    to_know: list[Sourced] = field(default_factory=list)
    orientation: str | None = None
    questions: list[ClarifyQuestion] = field(default_factory=list)  # type « clarification » (J13)
    ou_aller: OuAller | None = None  # bloc « Où aller » construit par le code avec l'Annuaire (J14)
    interlocuteurs: list[Contact] = field(default_factory=list)  # liste fixe du code (J15), jamais le modèle
    notices: list[str] = field(default_factory=list)  # avertissements fixes du code, affichés en tête (J15)
    sources: dict[str, SourceInfo] = field(default_factory=dict)
    removed_count: int = 0
    unverified_count: int = 0  # éléments retirés car un chiffre est absent de la fiche citée (J12)
    main_source_replaced: bool = False
    json_attempts: int = 1
    warnings: list[str] = field(default_factory=list)
    debug: dict[str, Any] = field(default_factory=dict)  # contexte, durées, coût estimé (affiché par --debug seulement)

    def cited_ids(self) -> set[str]:
        """Identifiants des fiches effectivement citées dans la réponse (source principale comprise)."""
        items: list[Sourced | Lead] = [*self.steps, *self.documents, *self.to_know, *self.leads]
        items += [x for x in (self.cost, self.delay, self.where) if x is not None]
        return {item.source for item in items} | {self.main_source}

    def to_dict(self) -> dict[str, Any]:
        """Objet JSON prêt pour l'API (dates en ISO, informations de débogage exclues)."""
        data = asdict(self)
        data.pop("debug")
        for info in data["sources"].values():
            info["date_maj"] = info["date_maj"].isoformat()
        return data


@dataclass
class Tour:
    """Un tour de conversation, gardé en mémoire seulement (jamais écrit sur disque).

    ``choices`` : réponses de l'usager aux questions de clarification, dans l'ordre des questions.
    ``search`` : reformulation et fiches de ce tour, réutilisées si la réponse n'apporte rien de nouveau.
    """

    question: str
    answer: Answer
    choices: list[str] = field(default_factory=list)
    search: tuple[Any, list[Any]] | None = None

    @property
    def kind(self) -> str:
        return self.answer.kind
