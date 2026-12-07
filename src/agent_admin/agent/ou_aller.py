"""Bloc « Où aller » (J14) : la commune de l'usager, le type de guichet et les guichets compétents.

Tout est construit par le code : le code pivot vient des données de la fiche principale (``pivots_locaux``,
puis ``pivots_aide``), d'une demande explicite de l'usager ou d'une règle (carte d'identité : mairie) ;
les adresses et horaires viennent de l'Annuaire, jamais du modèle.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from agent_admin.tools.annuaire import (ANNUAIRE_SITE, AnnuaireError, Commune, Guichet, guichets_competents,
                                        pivot_libre, plain, trouver_communes)

MAX_GUICHETS = 2
FRANCE_SERVICES = "france_services"
GENERIC_HELP = {"france_services", "point_accueil_numerique"}  # aides génériques, pas le guichet de la démarche
SPECIAL_REGIMES = {"msa"}  # régime agricole : après le régime général (CPAM, Caf), sauf demande explicite
COMMUNE_QUESTION = "Dans quelle commune habitez-vous ?"
WHICH_COMMUNE_QUESTION = "Quelle est votre commune ?"
# Lien de la fiche DILA F1341 / F21089 (« Mairie délivrant des cartes d'identité », source ANTS)
ANTS_MAIRIES_URL = "https://passeport.ants.gouv.fr/services/geolocaliser-une-mairie-habilitee"
NOTE_TITRE_IDENTITE = ("Toutes les mairies ne délivrent pas les cartes d'identité et les passeports : vérifiez "
                       f"que celle-ci le fait, ou trouvez une mairie habilitée : {ANTS_MAIRIES_URL}")

# Expressions normalisées (sans accents) qui demandent « où aller ».
WHERE_PATTERNS = (
    r"\bou (?:aller|faire|deposer|demander|envoyer|refaire|renouveler|m'adresser|s'adresser|se rendre|trouver|"
    r"est|se trouve|puis-je|dois-je|je dois|je peux)\b",
    # J15 : « adresse » seul n'est plus une demande (« changer l'adresse sur ma carte grise », Q007)
    r"\bquelle (?:est (?:l'|son |leur ))?adresse\b", r"\badresse (?:de|du|des|d') ?(?:la |le |l')?(?:mairie|caf|cpam|"
    r"msa|prefecture|agence|antenne|guichet|centre|bureau|service|tribunal|france services|france travail|"
    r"impots|sip|urssaf|consulat|ambassade)\b", r"\bhoraires?\b", r"\bpres de chez moi\b", r"\ba cote de chez moi\b",
    r"\bquel guichet\b", r"\bquelle (?:mairie|caf|agence|antenne)\b", r"\bnumero de telephone\b",
)
OFFLINE_PATTERNS = (
    r"\bpas (?:faire |le faire )?en ligne\b", r"\bne sais pas (?:faire|utiliser|le faire)\b.*\b(?:en ligne|internet|ordinateur)",
    r"\bpas d'?(?:internet|ordinateur)\b", r"\bpas a l'aise avec (?:internet|l'informatique|le numerique)\b",
    r"\bsans internet\b", r"\baide pour (?:faire|remplir) en ligne\b",
)
POSTAL_CODE = re.compile(r"(?<![\d,.])(\d{5})(?!\d|[,.]\d|\s*(?:€|euros?))")
COMMUNE_AFTER = re.compile(
    r"(?:j'habite|j’habite|je vis|je réside|je reside|je suis|habite|domicilié|domicilie|commune de|ville de|"
    r"mairie de|près de|pres de)\s+(?:à|a|au|en|sur)?\s*([A-ZÉÈÂÎÔ][\w'’\-]*(?:[ \-](?:[A-ZÉÈÂÎÔ][\w'’\-]*|sur|en|de|du|des|la|le|les|lès))*)")
COMMUNE_A = re.compile(r"\b(?:à|a)\s+([A-ZÉÈÂÎÔ][\w'’\-]*(?:[ \-](?:[A-ZÉÈÂÎÔ][\w'’\-]*|sur|en|de|du|des|la|le|les|lès))*)")
NOT_COMMUNES = {"france", "caf", "cpam", "msa", "urssaf", "france services", "france travail", "pole emploi"}


@dataclass
class OuAller:
    """Résultat de l'outil pour la réponse : commune, type de guichet, guichets (2 au plus), messages."""

    commune: Commune | None = None
    pivot: str = ""
    guichets: list[Guichet] = field(default_factory=list)
    message: str = ""  # aucune commune, aucun guichet, API indisponible…
    note: str = ""  # précision (carte d'identité : mairie habilitée)


def asks_where(question: str) -> bool:
    """Vrai si l'usager demande où aller (adresse, horaires, guichet près de chez lui)."""
    text = plain(question)
    return any(re.search(pattern, text) for pattern in WHERE_PATTERNS)


def needs_offline_help(question: str) -> bool:
    """Vrai si l'usager dit ne pas savoir faire la démarche en ligne (on oriente vers France Services)."""
    text = plain(question)
    return any(re.search(pattern, text) for pattern in OFFLINE_PATTERNS)


def commune_in_question(question: str) -> str | None:
    """Code postal ou nom de commune écrit dans la question (à vérifier ensuite avec l'API Découpage)."""
    postal = POSTAL_CODE.search(question)
    if postal:
        return postal.group(1)
    for pattern in (COMMUNE_AFTER, COMMUNE_A):
        for match in pattern.finditer(question):
            name = match.group(1).strip(" -'’")
            if name and plain(name) not in NOT_COMMUNES:
                return name
    return None


def choose_pivot(question: str, pivots_locaux: Sequence[str], pivots_aide: Sequence[str],
                 where_text: str = "", fiche_title: str = "") -> tuple[str, str]:
    """(code pivot, note) : aide au numérique, organisme demandé, données de la fiche, puis règles du code."""
    if needs_offline_help(question):
        return FRANCE_SERVICES, ""
    explicit = pivot_libre(question)
    if explicit:
        return explicit, ""
    general_first = lambda codes: sorted(codes, key=lambda code: code in SPECIAL_REGIMES)  # noqa: E731
    from_where = pivot_libre(where_text)
    data_codes = list(pivots_locaux) or [p for p in pivots_aide if p not in GENERIC_HELP]
    if data_codes and all(c in SPECIAL_REGIMES for c in data_codes) and from_where and from_where not in SPECIAL_REGIMES:
        return from_where, ""  # la fiche ne donne que le régime agricole (ex. F11616 : msa) ; la réponse cite la CPAM
    if pivots_locaux:
        return general_first(pivots_locaux)[0], ""
    specific = [p for p in pivots_aide if p not in GENERIC_HELP]
    if specific:
        return general_first(specific)[0], ""
    from_text = pivot_libre(where_text)
    title = plain(fiche_title)
    if from_text == "mairie" or (not from_text and ("carte d'identite" in title or "passeport" in title)):
        identity = "carte d'identite" in title or "passeport" in title
        return "mairie", NOTE_TITRE_IDENTITE if identity else ""
    if from_text:
        return from_text, ""
    return FRANCE_SERVICES, ""


def find_guichets(commune: Commune, pivot: str,
                  guichets_fn: Callable[..., list[Guichet]] = guichets_competents) -> OuAller:
    """Guichets compétents ; sinon France Services ; sinon lien vers l'annuaire. Jamais d'adresse inventée."""
    result = OuAller(commune=commune, pivot=pivot)
    try:
        guichets = guichets_fn(commune.code, pivot, commune_nom=commune.nom, centre=commune.centre)
        if not guichets and pivot != FRANCE_SERVICES:
            result.message = (f"Je n'ai pas trouvé ce guichet pour {commune.libelle} dans l'annuaire. "
                              "Un espace France Services peut vous aider :")
            result.pivot = FRANCE_SERVICES
            guichets = guichets_fn(commune.code, FRANCE_SERVICES, commune_nom=commune.nom, centre=commune.centre)
    except AnnuaireError:
        result.message = ("L'annuaire des services publics ne répond pas pour le moment. Vous pouvez chercher "
                          f"le guichet sur {ANNUAIRE_SITE}")
        return result
    result.guichets = guichets[:MAX_GUICHETS]
    if not result.guichets:
        result.message = f"Je n'ai pas trouvé de guichet pour {commune.libelle}. Cherchez-le sur {ANNUAIRE_SITE}"
    return result


def resolve_commune(text: str, communes_fn: Callable[[str], list[Commune]] = trouver_communes
                    ) -> tuple[list[Commune], str]:
    """(communes trouvées, message) ; message clair si aucune commune ou API indisponible."""
    try:
        communes = communes_fn(text)
    except AnnuaireError:
        return [], ("L'annuaire des services publics ne répond pas pour le moment. Vous pouvez chercher "
                    f"le guichet sur {ANNUAIRE_SITE}")
    if not communes:
        return [], (f"Je ne trouve pas de commune « {text} ». Vérifiez l'orthographe ou indiquez votre "
                    "code postal.")
    return communes, ""
