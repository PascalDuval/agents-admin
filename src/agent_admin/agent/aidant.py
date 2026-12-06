"""Mode aidant : désignation et genre de la personne aidée, repérés dans la question (J12).

Le modèle reçoit « votre père (masculin) » au lieu d'une consigne générique, pour ne plus écrire
« votre proche » ni se tromper de genre (relecture J11, Q026).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

MASCULIN = "masculin"
FEMININ = "féminin"
PLURIEL = "pluriel"

# (expression normalisée sans accents, désignation à employer, genre). Les plus longues d'abord :
# « mon grand-père » doit l'emporter sur « père ».
_KINSHIP: tuple[tuple[str, str, str], ...] = (
    (r"(?:mon|notre) grand[- ]pere|(?:mon|notre) papi|(?:mon|notre) papy", "votre grand-père", MASCULIN),
    (r"(?:ma|notre) grand[- ]mere|(?:ma|notre) mamie|(?:ma|notre) mami", "votre grand-mère", FEMININ),
    (r"(?:mon|notre) beau[- ]pere", "votre beau-père", MASCULIN),
    (r"(?:ma|notre) belle[- ]mere", "votre belle-mère", FEMININ),
    (r"(?:mes|nos) grands[- ]parents", "vos grands-parents", PLURIEL),
    (r"(?:mes|nos) parents", "vos parents", PLURIEL),
    (r"(?:mon|notre) pere|(?:mon|notre) papa", "votre père", MASCULIN),
    (r"(?:ma|notre) mere|(?:ma|notre) maman", "votre mère", FEMININ),
    (r"(?:mon|notre) fils", "votre fils", MASCULIN),
    (r"(?:ma|notre) fille", "votre fille", FEMININ),
    (r"(?:mes|nos) enfants", "vos enfants", PLURIEL),
    (r"(?:mon|notre) enfant", "votre enfant", ""),
    (r"mon mari|mon epoux", "votre mari", MASCULIN),
    (r"ma femme|mon epouse", "votre femme", FEMININ),
    (r"mon conjoint|mon compagnon", "votre conjoint", MASCULIN),
    (r"ma conjointe|ma compagne", "votre conjointe", FEMININ),
    (r"mon frere", "votre frère", MASCULIN),
    (r"ma soeur", "votre sœur", FEMININ),
    (r"mon oncle", "votre oncle", MASCULIN),
    (r"ma tante", "votre tante", FEMININ),
    (r"mon neveu", "votre neveu", MASCULIN),
    (r"ma niece", "votre nièce", FEMININ),
    (r"mon voisin", "votre voisin", MASCULIN),
    (r"ma voisine", "votre voisine", FEMININ),
)


@dataclass(frozen=True)
class AidedPerson:
    """Désignation de la personne aidée telle que l'usager la donne, et son genre (vide si inconnu)."""

    designation: str
    gender: str


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("œ", "oe"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).replace("’", "'")


def find_aided_person(question: str) -> AidedPerson | None:
    """Première personne aidée nommée dans la question (« mon père » → « votre père », masculin)."""
    normalized = _normalize(question)
    best: tuple[int, AidedPerson] | None = None
    for pattern, designation, gender in _KINSHIP:
        match = re.search(rf"\b(?:{pattern})\b", normalized)
        if match and (best is None or match.start() < best[0]):
            best = (match.start(), AidedPerson(designation=designation, gender=gender))
    return best[1] if best else None


def instruction(person: AidedPerson) -> str:
    """Consigne transmise au modèle pour nommer la personne aidée."""
    pronoun = {MASCULIN: "« il »", FEMININ: "« elle »", PLURIEL: "« ils »"}.get(person.gender)
    gender = f" ({person.gender})" if person.gender else ""
    text = (f"Personne aidée : « {person.designation} »{gender}. Désigne-la toujours ainsi"
            f"{f' ou par {pronoun}' if pronoun else ''}, jamais par « votre proche » ; accorde les adjectifs "
            f"et participes en conséquence.")
    return text
