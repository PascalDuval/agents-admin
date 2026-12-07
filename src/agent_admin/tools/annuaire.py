"""Outil Annuaire (module D, J14) : le guichet compétent pour une commune et un type de guichet.

Trois API ouvertes, gratuites, sans clé (champs relevés dans ``docs/donnees.md``, section « API Annuaire ») :
1. API Découpage administratif (geo.api.gouv.fr) : nom ou code postal -> commune(s), code INSEE ;
2. compétence géographique des services locaux : code INSEE + code pivot -> identifiant(s) des guichets ;
3. Annuaire de l'administration : identifiant -> nom, adresse, téléphone, horaires, site.

Seule la commune est envoyée aux API ; aucune question de l'usager n'est transmise ni journalisée.
Les réponses sont gardées 7 jours dans ``data/cache/annuaire/`` (non versionné).

Usage (test manuel) :
    uv run python -m agent_admin.tools.annuaire "69003" mairie
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import ssl
import sys
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import truststore

GEO_URL = "https://geo.api.gouv.fr/communes"
ANNUAIRE_URL = "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets"
COMPETENCE_DATASET = "api-lannuaire-administration-locale-competence-geographique"
SERVICES_DATASET = "api-lannuaire-administration"
ANNUAIRE_SITE = "https://lannuaire.service-public.gouv.fr/"
LICENCE_ANNUAIRE = "Annuaire : Service-Public.gouv.fr / DILA"
USER_AGENT = "agent-admin/0.1 (prototype d'information administrative)"
TIMEOUT_SECONDS = 5.0
RETRIES = 2  # nouveaux essais après le premier appel
CACHE_DIR = Path("data/cache/annuaire")
CACHE_TTL_SECONDS = 7 * 24 * 3600
MAX_COMMUNES = 12
MAX_IDS = 20  # identifiants de guichets lus pour une commune et un pivot
CITIES_WITH_DISTRICTS = {"75056", "69123", "13055"}  # Paris, Lyon, Marseille
SERVICE_FIELDS = ("id,nom,pivot,adresse,telephone,plage_ouverture,commentaire_plage_ouverture,site_internet,"
                  "url_service_public,date_modification,code_insee_commune")

# Demandes libres de l'usager -> code pivot (codes vérifiés dans l'API de compétence, voir docs/donnees.md).
# Les expressions les plus longues d'abord (« sous-préfecture » avant « préfecture »).
FREE_PIVOTS: tuple[tuple[str, str], ...] = (
    ("maison departementale des personnes handicapees", "maison_handicapees"),
    ("allocations familiales", "caf"),
    ("securite sociale", "cpam"),
    ("assurance maladie", "cpam"),
    ("france services", "france_services"),
    ("maison de services au public", "france_services"),
    ("france travail", "france_travail"),
    ("pole emploi", "france_travail"),
    ("sous-prefecture", "sous_pref"),
    ("sous prefecture", "sous_pref"),
    ("centre des impots", "sip"),
    ("hotel de ville", "mairie"),
    ("mission locale", "mission_locale"),
    ("point justice", "point_justice"),
    ("commissariat", "commissariat_police"),
    ("gendarmerie", "gendarmerie"),
    ("prefecture", "prefecture"),
    ("mairie", "mairie"),
    ("impots", "sip"),
    ("urssaf", "urssaf"),
    ("carsat", "carsat"),
    ("ameli", "cpam"),
    ("cpam", "cpam"),
    ("secu", "cpam"),
    ("mdph", "maison_handicapees"),
    ("msap", "france_services"),
    ("ccas", "ccas"),
    ("adil", "adil"),
    ("caf", "caf"),
    ("msa", "msa"),
)

DAYS = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")


class AnnuaireError(Exception):
    """Une API ne répond pas ou renvoie une réponse illisible."""


@dataclass(frozen=True)
class Commune:
    """Commune (ou arrondissement municipal) renvoyée par l'API Découpage administratif."""

    code: str  # code INSEE
    nom: str
    departement: str
    codes_postaux: tuple[str, ...] = ()
    centre: tuple[float, float] | None = None  # (longitude, latitude)

    @property
    def libelle(self) -> str:
        return f"{self.nom} ({self.departement})"


@dataclass(frozen=True)
class Guichet:
    """Guichet de l'Annuaire, tel que l'usager le lit : adresse, téléphone, horaires, liens."""

    id: str
    nom: str
    adresse: list[str]  # lignes, la dernière est « code postal ville »
    code_postal: str
    ville: str
    telephones: list[str] = field(default_factory=list)
    horaires: list[str] = field(default_factory=list)
    commentaire_horaires: str = ""
    site: str = ""
    url_annuaire: str = ""
    date_maj: str = ""  # JJ/MM/AAAA
    position: tuple[float, float] | None = None  # (longitude, latitude)


# --- Accès HTTP avec cache --------------------------------------------------------------

Fetch = Callable[[str, dict[str, Any]], Any]


def http_fetch(url: str, params: dict[str, Any]) -> Any:
    """GET JSON, délai de 5 s, 2 nouveaux essais (erreur réseau, 429, 5xx)."""
    last: Exception | None = None
    # Certificats du système (magasin Windows) : nécessaire derrière un proxy ou un antivirus qui inspecte le TLS.
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    with httpx.Client(timeout=TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT}, verify=context) as client:
        for attempt in range(RETRIES + 1):
            try:
                response = client.get(url, params=params)
                if response.status_code == 429 or response.status_code >= 500:
                    raise AnnuaireError(f"HTTP {response.status_code}")
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, AnnuaireError, ValueError) as error:
                last = error
                if isinstance(error, httpx.HTTPStatusError) and error.response.status_code < 500:
                    break  # 4xx : inutile de réessayer
                if attempt < RETRIES:
                    time.sleep(0.5 * (attempt + 1))
    raise AnnuaireError(f"API indisponible ({url}) : {last}")


class CachedFetch:
    """Enveloppe un ``fetch`` avec un cache JSON sur disque (une entrée par URL et paramètres)."""

    def __init__(self, fetch: Fetch = http_fetch, directory: Path = CACHE_DIR, ttl: float = CACHE_TTL_SECONDS,
                 clock: Callable[[], float] = time.time) -> None:
        self.fetch, self.directory, self.ttl, self.clock = fetch, directory, ttl, clock

    def _path(self, url: str, params: dict[str, Any]) -> Path:
        key = json.dumps([url, sorted(params.items())], ensure_ascii=False)
        return self.directory / (hashlib.sha256(key.encode("utf-8")).hexdigest()[:32] + ".json")

    def __call__(self, url: str, params: dict[str, Any]) -> Any:
        path = self._path(url, params)
        if path.exists():
            try:
                entry = json.loads(path.read_text(encoding="utf-8"))
                if self.clock() - entry["saved_at"] < self.ttl:
                    return entry["data"]
            except (ValueError, KeyError):
                pass  # entrée illisible : on la remplace
        data = self.fetch(url, params)
        self.directory.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"saved_at": self.clock(), "data": data}, ensure_ascii=False), encoding="utf-8")
        return data


_default_fetch: Fetch | None = None


def default_fetch() -> Fetch:
    global _default_fetch
    if _default_fetch is None:
        _default_fetch = CachedFetch()
    return _default_fetch


# --- Communes ----------------------------------------------------------------------------

def plain(text: str) -> str:
    """Minuscules, sans accents, apostrophes et tirets uniformisés."""
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return " ".join("".join(ch for ch in decomposed if not unicodedata.combining(ch)).split())


def _commune(item: dict[str, Any]) -> Commune:
    centre = (item.get("centre") or {}).get("coordinates")
    return Commune(code=item["code"], nom=item["nom"], departement=item.get("codeDepartement", ""),
                   codes_postaux=tuple(item.get("codesPostaux") or ()),
                   centre=(float(centre[0]), float(centre[1])) if centre else None)


GEO_FIELDS = "nom,code,codesPostaux,codeDepartement,centre"


def trouver_communes(saisie: str, fetch: Fetch | None = None) -> list[Commune]:
    """Nom de commune ou code postal -> communes (code INSEE, nom, département).

    Code postal de Paris, Lyon ou Marseille : l'arrondissement remplace la ville. Nom : les communes au nom
    exact d'abord (plusieurs départements possibles) ; sinon les propositions de l'API, à faire choisir.
    """
    fetch = fetch or default_fetch()
    saisie = saisie.strip()
    if not saisie:
        return []
    if re.fullmatch(r"\d{5}", saisie):
        items = fetch(GEO_URL, {"codePostal": saisie, "fields": GEO_FIELDS})
        communes = [_commune(i) for i in items or []]
        if any(c.code in CITIES_WITH_DISTRICTS for c in communes):
            districts = fetch(GEO_URL, {"codePostal": saisie, "type": "arrondissement-municipal",
                                        "fields": GEO_FIELDS})
            if districts:
                communes = [c for c in communes if c.code not in CITIES_WITH_DISTRICTS]
                communes += [_commune(i) for i in districts]
        return communes[:MAX_COMMUNES]
    items = fetch(GEO_URL, {"nom": saisie, "fields": GEO_FIELDS, "boost": "population", "limit": MAX_COMMUNES})
    communes = [_commune(i) for i in items or []]
    exact = [c for c in communes if plain(c.nom) == plain(saisie)]
    return exact or communes[:5]


def centre_commune(code_insee: str, fetch: Fetch | None = None) -> tuple[float, float] | None:
    """Centre de la commune (pour trier les guichets par distance) ; None si inconnu."""
    fetch = fetch or default_fetch()
    try:
        item = fetch(f"{GEO_URL}/{code_insee}", {"fields": "centre"})
    except AnnuaireError:
        return None
    coords = ((item or {}).get("centre") or {}).get("coordinates")
    return (float(coords[0]), float(coords[1])) if coords else None


# --- Guichets ----------------------------------------------------------------------------

def _json_list(value: Any) -> list[Any]:
    """Les champs de l'Annuaire sont des listes encodées en texte JSON (ou null)."""
    if isinstance(value, list):
        return value
    if not value:
        return []
    try:
        decoded = json.loads(value)
    except (TypeError, ValueError):
        return []
    return decoded if isinstance(decoded, list) else []


def heure(value: str) -> str:
    """« 08:30:00 » -> « 8 h 30 » ; « 12:00:00 » -> « 12 h »."""
    match = re.match(r"(\d{1,2}):(\d{2})", value or "")
    if not match:
        return ""
    hours, minutes = int(match.group(1)), match.group(2)
    return f"{hours} h" if minutes == "00" else f"{hours} h {minutes}"


def format_plage(plage: dict[str, Any]) -> str:
    """Une plage d'ouverture lisible : « Du lundi au mercredi : 8 h 30 – 12 h, 13 h 30 – 17 h »."""
    start, end = plage.get("nom_jour_debut", ""), plage.get("nom_jour_fin", "")
    if not start:
        return ""
    consecutive = start in DAYS and end in DAYS and DAYS.index(end) == DAYS.index(start) + 1
    if end and end != start and consecutive:
        days = f"{start} et {end.lower()}"
    elif end and end != start:
        days = f"Du {start.lower()} au {end.lower()}"
    else:
        days = start
    slots = []
    for n in (1, 2):
        begin, finish = heure(plage.get(f"valeur_heure_debut_{n}", "")), heure(plage.get(f"valeur_heure_fin_{n}", ""))
        if begin and finish:
            slots.append(f"{begin} – {finish}")
    text = f"{days} : {', '.join(slots)}" if slots else days
    comment = (plage.get("commentaire") or "").strip()
    return f"{text} ({comment})" if comment else text


def _day_index(plage: dict[str, Any]) -> int:
    name = plage.get("nom_jour_debut", "")
    return DAYS.index(name) if name in DAYS else len(DAYS)


def parse_guichet(record: dict[str, Any]) -> Guichet:
    """Un enregistrement de l'Annuaire -> Guichet (adresse d'accueil plutôt que postale)."""
    addresses = [a for a in _json_list(record.get("adresse")) if isinstance(a, dict)]
    address = next((a for a in addresses if a.get("type_adresse") == "Adresse"), addresses[0] if addresses else {})
    lines = [address.get(k, "").strip() for k in ("complement1", "complement2", "numero_voie", "service_distribution")]
    postal, city = address.get("code_postal", "").strip(), address.get("nom_commune", "").strip()
    lines = [line for line in lines if line] + ([f"{postal} {city}".strip()] if postal or city else [])
    position = None
    try:
        position = (float(address["longitude"]), float(address["latitude"]))
    except (KeyError, TypeError, ValueError):
        pass
    phones = [_phone(t) for t in _json_list(record.get("telephone")) if isinstance(t, dict)]
    plages = sorted((p for p in _json_list(record.get("plage_ouverture")) if isinstance(p, dict)), key=_day_index)
    sites = [s.get("valeur", "").strip() for s in _json_list(record.get("site_internet")) if isinstance(s, dict)]
    return Guichet(
        id=record.get("id", ""), nom=(record.get("nom") or "").strip(), adresse=lines, code_postal=postal,
        ville=city, telephones=[p for p in phones if p][:2], horaires=[h for h in map(format_plage, plages) if h],
        commentaire_horaires=(record.get("commentaire_plage_ouverture") or "").strip(),
        site=next((s for s in sites if s), ""), url_annuaire=(record.get("url_service_public") or "").strip(),
        date_maj=(record.get("date_modification") or "")[:10], position=position,
    )


def _phone(item: dict[str, Any]) -> str:
    """Numéro et, s'il y en a une, la 1re phrase de sa description (« Pour les étudiants. »)."""
    number = (item.get("valeur") or "").strip()
    description = (item.get("description") or "").strip()
    first = re.split(r"(?<=\.)\s", description, maxsplit=1)[0].rstrip(".") if description else ""
    return f"{number} ({first})" if number and first else number


def _distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def sort_guichets(guichets: Sequence[Guichet], commune_nom: str = "",
                  centre: tuple[float, float] | None = None) -> list[Guichet]:
    """Le guichet situé dans la commune d'abord, puis par distance au centre de la commune."""
    def key(g: Guichet) -> tuple[int, float, str]:
        in_town = bool(commune_nom) and plain(commune_nom).split(" ")[0] in plain(g.ville)
        distance = _distance_km(centre, g.position) if centre and g.position else float("inf")
        return (0 if in_town else 1, distance, g.nom)
    return sorted(guichets, key=key)


def _quote_list(values: Sequence[str]) -> str:
    return ", ".join('"' + v.replace('"', "") + '"' for v in values)


def guichets_competents(code_insee: str, pivot: str, fetch: Fetch | None = None, commune_nom: str = "",
                        centre: tuple[float, float] | None = None) -> list[Guichet]:
    """Code INSEE + code pivot -> guichets compétents pour cette commune, du plus proche au plus loin.

    Liste vide si aucun guichet n'est compétent (ou si le pivot est inconnu). Lève AnnuaireError si une API
    est indisponible.
    """
    fetch = fetch or default_fetch()
    if not re.fullmatch(r"[0-9AB]{5}", code_insee) or not re.fullmatch(r"[a-z_]+", pivot):
        return []
    competence = fetch(f"{ANNUAIRE_URL}/{COMPETENCE_DATASET}/records", {
        "where": f'code_insee_commune="{code_insee}" and code_type_service_local="{pivot}"', "limit": 10})
    ids: list[str] = []
    for row in (competence or {}).get("results", []):
        for identifier in _json_list(row.get("id_service_local")):
            if isinstance(identifier, str) and identifier not in ids:
                ids.append(identifier)
    if not ids:
        return []
    services = fetch(f"{ANNUAIRE_URL}/{SERVICES_DATASET}/records", {
        "where": f"id in ({_quote_list(ids[:MAX_IDS])})", "select": SERVICE_FIELDS, "limit": MAX_IDS})
    guichets = [parse_guichet(r) for r in (services or {}).get("results", [])]
    if centre is None:
        centre = centre_commune(code_insee, fetch)
    return sort_guichets(guichets, commune_nom, centre)


def pivot_libre(texte: str) -> str | None:
    """Demande libre (« la sécu », « le pôle emploi »…) -> code pivot de l'Annuaire, ou None."""
    words = f" {plain(texte).replace(chr(39), ' ')} "
    for phrase, code in FREE_PIVOTS:
        if f" {phrase} " in words:
            return code
    return None


# --- Ligne de commande -------------------------------------------------------------------

def render_guichet(guichet: Guichet) -> list[str]:
    """Lignes lisibles d'un guichet (utilisées par la CLI et par l'agent)."""
    lines = [guichet.nom, *[f"  {line}" for line in guichet.adresse]]
    if guichet.telephones:
        lines += [f"  Téléphone : {phone}" for phone in guichet.telephones]
    if guichet.horaires:
        lines.append("  Horaires :")
        lines += [f"    {h}" for h in guichet.horaires]
    if guichet.commentaire_horaires:
        lines.append(f"  {guichet.commentaire_horaires}")
    if guichet.site:
        lines.append(f"  Site : {guichet.site}")
    if guichet.url_annuaire:
        lines.append(f"  Fiche de l'annuaire : {guichet.url_annuaire}")
    if guichet.date_maj:
        lines.append(f"  (mise à jour le {guichet.date_maj})")
    return lines


def main(argv: list[str] | None = None) -> int:
    from agent_admin.console import use_utf8_output

    use_utf8_output()
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print('Usage : python -m agent_admin.tools.annuaire "<commune ou code postal>" <pivot ou organisme>',
              file=sys.stderr)
        return 1
    saisie, demande = args
    pivot = pivot_libre(demande) or demande
    try:
        communes = trouver_communes(saisie)
        if not communes:
            print(f"Aucune commune ne correspond à « {saisie} ».")
            return 1
        if len(communes) > 1:
            print(f"{len(communes)} communes correspondent : " + ", ".join(f"{c.libelle} [{c.code}]" for c in communes))
        commune = communes[0]
        print(f"Commune : {commune.libelle}, code INSEE {commune.code} · type de guichet : {pivot}\n")
        guichets = guichets_competents(commune.code, pivot, commune_nom=commune.nom, centre=commune.centre)
    except AnnuaireError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    if not guichets:
        print(f"Aucun guichet « {pivot} » compétent trouvé. Voir {ANNUAIRE_SITE}")
        return 0
    for guichet in guichets:
        print("\n".join(render_guichet(guichet)) + "\n")
    print(LICENCE_ANNUAIRE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
