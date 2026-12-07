"""Citations vérifiées (J12) : chaque chiffre d'un élément doit figurer dans la fiche qu'il cite.

Un « chiffre » est un nombre suivi d'une unité : montant (€, euros), pourcentage, durée (heures, jours,
semaines, mois, ans). Le contrôle porte sur le texte de la fiche tel que le modèle l'a reçu (son bloc du
contexte) ; les chiffres de la question de l'usager (« mon père a 85 ans ») sont aussi admis.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

_NUMBER = r"\d+(?:[   .]\d{3})*(?:,\d+)?"
_UNITS: dict[str, str] = {
    "€": "€", "euro": "€", "euros": "€",
    "%": "%", "pour cent": "%",
    "h": "heure", "heure": "heure", "heures": "heure",
    "jour": "jour", "jours": "jour",
    "semaine": "semaine", "semaines": "semaine",
    "mois": "mois",
    "an": "an", "ans": "an", "année": "an", "années": "an",
}
_UNIT = "|".join(sorted((re.escape(u) for u in _UNITS), key=len, reverse=True))
# Dans la réponse : le nombre est directement suivi de son unité (« 1 200 € », « 10 jours »).
FIGURE = re.compile(rf"(?<![\w,.])({_NUMBER})\s*({_UNIT})(?![\w])", re.IGNORECASE)
# Dans la fiche : jusqu'à 2 mots entre le nombre et l'unité (« 3 derniers mois », « 24 heures maximum »).
FIGURE_LOOSE = re.compile(rf"(?<![\w,.])({_NUMBER})\s*(?:[^\W\d]+\s+){{0,2}}?({_UNIT})(?![\w])", re.IGNORECASE)

Figure = tuple[str, str]  # (valeur normalisée, unité normalisée)


def _value(raw: str) -> str:
    return re.sub(r"[   .]", "", raw).replace(",", ".")


def _figures(text: str, pattern: re.Pattern[str]) -> list[tuple[Figure, str]]:
    return [((_value(m.group(1)), _UNITS[m.group(2).lower()]), m.group(0)) for m in pattern.finditer(text)]


def figures(text: str) -> list[tuple[Figure, str]]:
    """Chiffres d'un texte de réponse : ((valeur, unité), texte tel qu'écrit)."""
    return _figures(text, FIGURE)


def known_figures(texts: Iterable[str]) -> set[Figure]:
    """Chiffres présents dans des textes de référence (fiche, question), écriture souple."""
    found: set[Figure] = set()
    for text in texts:
        found |= {figure for figure, _ in _figures(text, FIGURE_LOOSE)}
        found |= {figure for figure, _ in _figures(text, FIGURE)}
    return found


def unverified_figures(text: str, references: Iterable[str]) -> list[str]:
    """Chiffres de ``text`` absents des textes de référence (liste vide : tout est vérifié)."""
    known = known_figures(references)
    return [written for figure, written in figures(text) if figure not in known]


def split_sentences(text: str) -> list[str]:
    """Découpe simple en phrases (point, point d'exclamation ou d'interrogation suivi d'un espace)."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


MONTHS = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre",
          "novembre", "decembre")
DEADLINE_WORDS = ("des que possible", "au plus tard", "au plus tot", "avant le ", "avant la ", "avant l'",
                  "date limite", "pas de delai", "jusqu'au", "dans les meilleurs delais", "chaque annee",
                  "tous les ans", "des l'annee", "a l'avance", "qui precede")
DATE = re.compile(r"\b\d{1,2}(?:er)?\s+(?:" + "|".join(MONTHS) + r")\b|\b\d{1,2}/\d{1,2}\b")
OPENING_HOURS = re.compile(r"\b24\s*h?\s*/\s*24\b|\b7\s*j?\s*/\s*7\b|\b24 heures sur 24\b|\b7 jours sur 7\b")


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def is_deadline(text: str) -> bool:
    """Vrai si le texte contient une durée (« sous 10 jours ») ou une échéance (« au plus tard le… »)."""
    plain = _plain(text)
    if OPENING_HOURS.search(plain):  # « 24h/24, 7j/7 » : des horaires d'ouverture, pas un délai (J15)
        text = plain = OPENING_HOURS.sub(" ", plain)
    return bool(figures(text)) or bool(DATE.search(plain)) or any(word in plain for word in DEADLINE_WORDS)
