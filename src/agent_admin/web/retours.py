"""Retours des usagers (J20) : « Utile ? Oui / Non » et « Signaler une erreur ».

Un retour ne contient jamais la question, la réponse, la commune, la session, l'adresse IP ni l'heure. Le
commentaire facultatif est nettoyé (e-mails, numéros, liens) avant d'être enregistré dans la table ``retours``.

Lecture par Pascal : ``uv run python -m agent_admin.web.retours [--depuis JJ/MM/AAAA]``.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Callable, Iterable, Sequence
from dataclasses import astuple, dataclass, fields
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, model_validator

COMMENT_MAX = 300
SCHEMA_PATH = Path(__file__).with_name("retours.sql")

# Catégories de « Signaler une erreur » : valeur envoyée → libellé affiché (le même que dans app.js).
CATEGORIES: dict[str, str] = {
    "fausse": "Information fausse",
    "pas_ma_demarche": "Ce n'est pas ma démarche",
    "pas_clair": "Pas clair",
    "lien_telephone": "Lien ou téléphone qui ne marche pas",
    "autre": "Autre",
}

RETOUR_ERROR = "Votre avis n'a pas pu être enregistré. Réessayez plus tard."
RETOUR_LIMIT = "Vous avez envoyé beaucoup d'avis aujourd'hui. Merci, revenez demain."
COMMENT_ERROR = f"Le commentaire est trop long ({COMMENT_MAX} caractères au plus)."

_URL = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# 6 chiffres ou plus, séparés ou non par des espaces, points ou tirets (jusqu'à 3 : « 06  12 », « 06 - 12 »)
_NUMBER = re.compile(r"\d(?:[\s.\-]{0,3}\d){5,}")
_ALLOWED_HOSTS = ("service-public.gouv.fr",)


def _keep_url(url: str) -> bool:
    host = urlsplit(url if "://" in url else "https://" + url).hostname or ""
    return any(host == allowed or host.endswith("." + allowed) for allowed in _ALLOWED_HOSTS)


def clean_comment(text: str | None) -> str | None:
    """Commentaire sans e-mail (→ [e-mail]), ni numéro de 6 chiffres ou plus (→ [numéro]), ni lien hors
    service-public.gouv.fr (→ [lien]) ; espaces superflus retirés ; None si vide."""
    if text is None:
        return None
    text = text.replace("\x00", "")
    kept: list[str] = []

    def protect(match: re.Match[str]) -> str:
        if _keep_url(match.group(0)):
            kept.append(match.group(0))
            return f"\x00{len(kept) - 1}\x00"
        return "[lien]"

    cleaned = _URL.sub(protect, text)
    cleaned = _EMAIL.sub("[e-mail]", cleaned)
    cleaned = _NUMBER.sub("[numéro]", cleaned)
    cleaned = re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned or None


class RetourRequest(BaseModel):
    """Corps de ``POST /api/retour`` : champs inconnus refusés."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["utile", "signalement"]
    utile: bool | None = None
    categorie: Literal["fausse", "pas_ma_demarche", "pas_clair", "lien_telephone", "autre"] | None = None
    commentaire: str | None = Field(default=None, max_length=COMMENT_MAX)
    fiche: str | None = Field(default=None, pattern=r"^[FN]\d{1,7}$")
    kind: Literal["reponse", "orientation"]
    aidant: bool = False
    historique: bool = False

    @model_validator(mode="after")
    def consistent(self) -> RetourRequest:
        if self.type == "utile":
            if self.utile is None or self.categorie is not None or self.commentaire is not None:
                raise ValueError("Un avis « Utile ? » contient seulement oui ou non.")
        elif self.categorie is None or self.utile is not None:
            raise ValueError("Un signalement doit indiquer le problème.")
        return self


@dataclass(frozen=True)
class Retour:
    """Ligne de la table ``retours`` (aucune colonne pour la question, la réponse, l'IP ou la session)."""

    jour: date
    type: str
    utile: bool | None
    categorie: str | None
    commentaire: str | None
    fiche: str | None
    kind: str
    aidant: bool
    historique: bool
    prompt_version: str
    commit: str


COLUMNS: tuple[str, ...] = tuple(field.name for field in fields(Retour))


def build_retour(body: RetourRequest, *, today: date, prompt_version: str, commit: str) -> Retour:
    return Retour(jour=today, type=body.type, utile=body.utile, categorie=body.categorie,
                  commentaire=clean_comment(body.commentaire), fiche=body.fiche, kind=body.kind,
                  aidant=body.aidant, historique=body.historique, prompt_version=prompt_version, commit=commit)


class RetourStore(Protocol):
    def save(self, retour: Retour) -> None: ...


class NeonRetourStore:
    """Enregistrement dans Neon ; la table est créée au premier retour (``CREATE TABLE IF NOT EXISTS``)."""

    def __init__(self, connect: Callable[[], Any] | None = None) -> None:
        self._connect = connect
        self._ready = False

    def _open(self) -> Any:
        if self._connect is not None:
            return self._connect()
        from agent_admin import db

        return db.connect(with_vector=False)

    def save(self, retour: Retour) -> None:
        with self._open() as conn:
            if not self._ready:
                conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
                self._ready = True
            placeholders = ", ".join(["%s"] * len(COLUMNS))
            conn.execute(f"INSERT INTO retours ({', '.join(COLUMNS)}) VALUES ({placeholders})", astuple(retour))
            conn.commit()


class MemoryRetourStore:
    """Pour les tests : garde les retours en mémoire."""

    def __init__(self) -> None:
        self.items: list[Retour] = []

    def save(self, retour: Retour) -> None:
        self.items.append(retour)


# --- Durée de conservation (J24) -----------------------------------------------------------------

RETENTION_MONTHS = 12  # écrit dans donnees-personnelles.html ; purge quotidienne par agent_admin.maj


def retention_cutoff(today: date, months: int = RETENTION_MONTHS) -> date:
    """Premier jour gardé : les retours d'un jour antérieur à cette date ont plus de ``months`` mois.

    Même jour du mois, ``months`` mois plus tôt ; si ce jour n'existe pas (29 février, 31…), le dernier jour du mois.
    """
    month_index = today.year * 12 + (today.month - 1) - months
    year, month = divmod(month_index, 12)
    month += 1
    for day in range(today.day, 27, -1):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    return date(year, month, min(today.day, 28))


def purge_old(conn: Any, today: date, months: int = RETENTION_MONTHS) -> int:
    """Supprime les retours de plus de ``months`` mois ; renvoie le nombre de lignes supprimées.

    Ne fait rien si la table n'existe pas encore (aucun retour reçu).
    """
    exists = conn.execute("SELECT to_regclass('retours') IS NOT NULL").fetchone()[0]
    if not exists:
        return 0
    cursor = conn.execute("DELETE FROM retours WHERE jour < %s", (retention_cutoff(today, months),))
    return int(cursor.rowcount or 0)


# --- Lecture (ligne de commande) -----------------------------------------------------------------

def fetch(conn: Any, depuis: date | None) -> list[Retour]:
    """Retours depuis une date (incluse), du plus ancien au plus récent."""
    conn.execute(SCHEMA_PATH.read_text(encoding="utf-8"))
    sql = f"SELECT {', '.join(COLUMNS)} FROM retours"
    params: tuple[Any, ...] = ()
    if depuis is not None:
        sql += " WHERE jour >= %s"
        params = (depuis,)
    rows = conn.execute(sql + " ORDER BY jour, id", params).fetchall()
    return [Retour(*row) for row in rows]


def _cell(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def _table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> list[str]:
    cells = [[_cell(v) for v in row] for row in rows]
    widths = [max([len(h)] + [len(r[i]) for r in cells]) for i, h in enumerate(headers)]
    line = lambda values: "  ".join(v.ljust(w) for v, w in zip(values, widths)).rstrip()  # noqa: E731
    return [line(headers), line(["-" * w for w in widths])] + [line(r) for r in cells]


def summarize(retours: Sequence[Retour]) -> str:
    """Tableau des « Oui » / « Non » par fiche, puis la liste des signalements."""
    votes: dict[str, list[int]] = {}
    for item in retours:
        if item.type == "utile":
            counts = votes.setdefault(item.fiche or "(sans fiche)", [0, 0])
            counts[0 if item.utile else 1] += 1
    reports = [r for r in retours if r.type == "signalement"]
    lines = [f"Avis « Utile ? » : {sum(sum(v) for v in votes.values())}"]
    if votes:
        ordered = sorted(votes.items(), key=lambda kv: (-(kv[1][0] + kv[1][1]), kv[0]))
        lines += _table(["Fiche", "Oui", "Non"], [(fiche, oui, non) for fiche, (oui, non) in ordered])
    lines += ["", f"Signalements : {len(reports)}"]
    if reports:
        lines += _table(["Jour", "Fiche", "Problème", "Commentaire"],
                        [(r.jour, r.fiche, CATEGORIES.get(r.categorie or "", r.categorie), r.commentaire)
                         for r in reports])
    return "\n".join(lines)


def parse_day(text: str) -> date:
    try:
        return datetime.strptime(text, "%d/%m/%Y").date()
    except ValueError as error:
        raise argparse.ArgumentTypeError("date attendue au format JJ/MM/AAAA (ex. 08/12/2026)") from error


def main(argv: list[str] | None = None, connect: Callable[[], Any] | None = None) -> int:
    from agent_admin.console import use_utf8_output

    use_utf8_output()
    parser = argparse.ArgumentParser(prog="python -m agent_admin.web.retours",
                                     description="Affiche les retours des usagers (votes et signalements).")
    parser.add_argument("--depuis", type=parse_day, help="seulement les retours depuis ce jour (JJ/MM/AAAA)")
    args = parser.parse_args(argv)
    if connect is None:
        from agent_admin import db

        def connect() -> Any:
            return db.connect(with_vector=False)
    try:
        with connect() as conn:
            retours = fetch(conn, args.depuis)
    except Exception as error:  # noqa: BLE001 - message simple, sans la chaîne de connexion
        print(f"Impossible de lire les retours ({type(error).__name__}). Vérifiez DATABASE_URL dans .env.",
              file=sys.stderr)
        return 1
    print(summarize(retours))
    return 0


if __name__ == "__main__":
    sys.exit(main())
