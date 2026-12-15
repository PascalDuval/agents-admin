"""Résultat d'un passage de mise à jour : rapport Markdown, historique CSV, état (fichiers de ``data/maj/``)."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from agent_admin.maj.changes import Changes

# Statuts d'un passage
OK, NOTHING_NEW, DRY_RUN, ALERT, ERROR = "ok", "rien de nouveau", "essai", "alerte", "erreur"
HISTORY_COLUMNS = ("date", "statut", "archive", "fiches", "nouvelles", "modifiees", "disparues", "cout_dollars",
                   "top5", "e2e", "taille_mo", "alertes")
STALE_DAYS = 3  # sans passage réussi depuis 3 jours : /api/health signale une alerte
LIST_MAX = 30  # fiches listées au plus par rubrique dans le rapport


@dataclass
class MajResult:
    """Tout ce qu'un passage a mesuré ; ``statut`` et ``code`` en découlent."""

    jour: date
    dry_run: bool = False
    rien_de_nouveau: bool = False
    archive: str = ""
    sha256: str = ""
    date_archive: str = ""
    fiches: int = 0
    fiches_veille: int = 0
    changes: Changes | None = None
    build: dict[str, int] = field(default_factory=dict)
    cout_estime: float = 0.0
    cout_reel: float = 0.0
    top5: float | None = None
    top5_reference: float | None = None
    reference_creee: bool = False
    e2e: float | None = None
    hors_perimetre: str | None = None
    tailles: dict[str, float] = field(default_factory=dict)
    alertes: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    infos: list[str] = field(default_factory=list)
    erreur: str | None = None
    rapports: list[str] = field(default_factory=list)
    archives_supprimees: list[str] = field(default_factory=list)

    @property
    def statut(self) -> str:
        if self.erreur:
            return ERROR
        if self.alertes:
            return ALERT
        if self.rien_de_nouveau:
            return NOTHING_NEW
        return DRY_RUN if self.dry_run else OK

    @property
    def code(self) -> int:
        """0 = OK ou rien de nouveau, 1 = erreur technique, 2 = alerte qualité ou taille."""
        return {ERROR: 1, ALERT: 2}.get(self.statut, 0)


def _percent(value: float | None) -> str:
    return "–" if value is None else f"{value:.1f} %".replace(".", ",")


def _dollars(value: float) -> str:
    return f"{value:.4f} $".replace(".", ",")


def headline(result: MajResult) -> str:
    """Première ligne du rapport : ce qu'il faut retenir, en une phrase."""
    if result.statut == ERROR:
        return f"❌ Mise à jour impossible : {result.erreur}. La base n'a pas changé ou reprendra au prochain passage."
    if result.statut == ALERT:
        return f"⚠️ À regarder : {result.alertes[0]}" + (f" (+ {len(result.alertes) - 1} autre(s))"
                                                       if len(result.alertes) > 1 else "")
    if result.statut == NOTHING_NEW:
        e2e = f" Bout en bout : {_percent(result.e2e)}, hors périmètre {result.hors_perimetre}." if result.e2e else ""
        return "✅ Rien de nouveau : l'archive est la même que la dernière traitée." + e2e
    modified = result.changes.total if result.changes else 0
    score = ""
    if result.top5 is not None:
        trend = "référence créée" if result.reference_creee else "stable"
        score = f", score {_percent(result.top5)} ({trend})"
    if result.statut == DRY_RUN:
        return f"🔎 Essai (rien n'a été modifié) : {modified} fiche(s) changée(s), coût estimé {_dollars(result.cout_estime)}."
    return f"✅ Mise à jour faite : {modified} fiche(s) changée(s){score}."


def french_date(text: str) -> str:
    """AAAA-MM-JJ -> JJ/MM/AAAA (texte laissé tel quel s'il n'est pas une date)."""
    try:
        return date.fromisoformat(text).strftime("%d/%m/%Y")
    except ValueError:
        return text or "–"


def _ids(items: list[str]) -> str:
    shown = ", ".join(items[:LIST_MAX])
    return shown + (f" … (+ {len(items) - LIST_MAX})" if len(items) > LIST_MAX else "") if items else "aucune"


def render_markdown(result: MajResult) -> str:
    """Rapport en français simple, de haut en bas : à retenir, archive, fiches, coût, qualité, taille, détails."""
    lines = [f"# Mise à jour des fiches – {result.jour:%d/%m/%Y}", "", headline(result), ""]
    if result.alertes:
        lines += ["## Alertes (à traiter)", ""] + [f"- {a}" for a in result.alertes] + [""]
    if result.avertissements:
        lines += ["## Avertissements", ""] + [f"- {a}" for a in result.avertissements] + [""]
    lines += ["## Archive", "",
              f"- Fichier : {result.archive or '–'} (du {french_date(result.date_archive)})",
              f"- Données : Service-Public.gouv.fr / DILA",
              f"- Fiches : {result.fiches} (veille : {result.fiches_veille})", ""]
    if result.changes:
        c = result.changes
        lines += ["## Fiches", "",
                  f"- Nouvelles ({len(c.nouvelles)}) : {_ids(c.nouvelles)}",
                  f"- Modifiées ({len(c.modifiees)}) : {_ids(c.modifiees)}",
                  f"- Disparues ({len(c.disparues)}) : {_ids(c.disparues)}"]
        if c.redirigees:
            lines.append("- Redirigées : " + ", ".join(f"{old} → {new}" for old, new in c.redirigees.items()))
        if c.futures:
            lines.append(f"- Datées dans le futur ({len(c.futures)}, changements à venir) : "
                         + ", ".join(f"{fid} ({french_date(day)})" for fid, day in c.futures[:LIST_MAX]))
        lines.append("")
    if result.build:
        b = result.build
        lines += ["## Base", "",
                  f"- Morceaux : {b.get('created', 0)} créés, {b.get('modified', 0)} modifiés, "
                  f"{b.get('deleted', 0)} supprimés, {b.get('embedded', 0)} vectorisés", ""]
    lines += ["## Coût", "", f"- Estimé avant (embeddings) : {_dollars(result.cout_estime)}",
              f"- Réel (embeddings + évaluations) : {_dollars(result.cout_reel)}", ""]
    lines += ["## Qualité", ""]
    if result.top5 is None:
        lines.append("- Recherche : non mesurée")
    else:
        ref = "référence créée aujourd'hui" if result.reference_creee else f"référence {_percent(result.top5_reference)}"
        lines.append(f"- Recherche (fiche attendue dans le top 5) : {_percent(result.top5)} ({ref})")
    if result.e2e is not None:
        lines.append(f"- Bout en bout : {_percent(result.e2e)} ; hors périmètre : {result.hors_perimetre}")
    lines.append("")
    if result.tailles:
        t = result.tailles
        mo = {key: f"{t.get(key, 0.0):.1f}".replace(".", ",") for key in ("base", "fiches", "chunks", "retours")}
        lines += ["## Taille de la base Neon", "",
                  f"- Base : {mo['base']} Mo sur 1 024 Mo (fiches {mo['fiches']}, morceaux {mo['chunks']}, "
                  f"retours {mo['retours']})", ""]
    if result.infos:
        lines += ["## Pour information", ""] + [f"- {i}" for i in result.infos] + [""]
    if result.rapports or result.archives_supprimees:
        lines += ["## Fichiers", ""] + [f"- Rapport : {r}" for r in result.rapports]
        lines += [f"- Archive ancienne supprimée : {a}" for a in result.archives_supprimees] + [""]
    return "\n".join(lines).rstrip() + "\n"


def history_row(result: MajResult) -> dict[str, Any]:
    c = result.changes
    return {
        "date": result.jour.isoformat(), "statut": result.statut, "archive": result.archive,
        "fiches": result.fiches or "", "nouvelles": len(c.nouvelles) if c else "",
        "modifiees": len(c.modifiees) if c else "", "disparues": len(c.disparues) if c else "",
        "cout_dollars": f"{result.cout_reel:.4f}", "top5": "" if result.top5 is None else f"{result.top5:.1f}",
        "e2e": "" if result.e2e is None else f"{result.e2e:.1f}",
        "taille_mo": f"{result.tailles['base']:.1f}" if "base" in result.tailles else "",
        "alertes": len(result.alertes),
    }


def append_history(path: Path, result: MajResult) -> None:
    """Ajoute une ligne à ``historique.csv`` (en-tête écrit à la création), séparateur « ; » pour Excel."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", encoding="utf-8-sig" if new else "utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HISTORY_COLUMNS, delimiter=";")
        if new:
            writer.writeheader()
        writer.writerow(history_row(result))


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def maj_status(etat_path: Path, today: date) -> str:
    """État de la mise à jour pour ``/api/health`` : ``ok``, ``alerte`` ou ``inconnu`` (sans détail)."""
    return passage_status(load_json(etat_path).get("dernier_passage"), today)


def passage_status(passage: dict[str, Any] | None, today: date) -> str:
    """``ok``, ``alerte`` ou ``inconnu`` d'après le dernier passage (fichier ``etat.json`` ou table ``maj_etat``)."""
    passage = passage or {}
    if not passage.get("date"):
        return "inconnu"
    try:
        day = datetime.fromisoformat(passage["date"]).date()
    except ValueError:
        return "inconnu"
    if passage.get("statut") in (ALERT, ERROR) or today - day > timedelta(days=STALE_DAYS):
        return "alerte"
    return "ok"
