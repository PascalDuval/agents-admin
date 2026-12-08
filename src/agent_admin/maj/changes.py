"""Comparaison de deux versions du corpus : fiches nouvelles, modifiées, disparues, redirigées, datées dans le futur.

Fonctions pures (aucun réseau, aucune base) : testées dans ``tests/maj/``.
"""

from __future__ import annotations

import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from agent_admin.evals.dataset import Question

MAX_ERROR_RATIO = 0.01  # au plus 1 % de fichiers illisibles
MIN_COUNT_RATIO, MAX_COUNT_RATIO = 0.9, 1.1  # nombre de fiches entre 90 % et 110 % de la veille


@dataclass
class Changes:
    """Différences entre la version précédente et la nouvelle archive."""

    nouvelles: list[str] = field(default_factory=list)
    modifiees: list[str] = field(default_factory=list)
    disparues: list[str] = field(default_factory=list)
    redirigees: dict[str, str] = field(default_factory=dict)  # fiche disparue -> fiche ou dossier qui la remplace
    futures: list[tuple[str, str]] = field(default_factory=list)  # (fiche, date_maj) après la date de l'archive

    @property
    def total(self) -> int:
        return len(self.nouvelles) + len(self.modifiees) + len(self.disparues)


def _natural(identifier: str) -> tuple[str, int]:
    digits = "".join(ch for ch in identifier if ch.isdigit())
    return identifier[:1], int(digits) if digits else 0


def comparable(fiche: dict[str, Any]) -> dict[str, Any]:
    """Contenu d'une fiche sans sa provenance (nom et date de l'archive changent chaque jour)."""
    return {key: value for key, value in fiche.items() if key != "source"}


def compare_fiches(previous: Iterable[dict[str, Any]], current: Iterable[dict[str, Any]]) -> Changes:
    """Fiches nouvelles, modifiées (date ou contenu) et disparues, triées par identifiant."""
    before = {f["id"]: comparable(f) for f in previous}
    after = {f["id"]: comparable(f) for f in current}
    return Changes(
        nouvelles=sorted(after.keys() - before.keys(), key=_natural),
        modifiees=sorted((i for i in after.keys() & before.keys() if after[i] != before[i]), key=_natural),
        disparues=sorted(before.keys() - after.keys(), key=_natural),
    )


def read_redirections(zip_path: Path) -> dict[str, str]:
    """``redirections.xml`` de l'archive : ancien identifiant -> nouvel identifiant (vide si absent)."""
    with zipfile.ZipFile(zip_path) as archive:
        names = [n for n in archive.namelist() if Path(n).name.lower() == "redirections.xml"]
        if not names:
            return {}
        root = ElementTree.fromstring(archive.read(names[0]))
    return {item.get("from", ""): item.get("to", "") for item in root.iter("Redirection")
            if item.get("from") and item.get("to")}


def future_fiches(fiches: Iterable[dict[str, Any]], archive_day: date | None) -> list[tuple[str, str]]:
    """Fiches dont la date de mise à jour est postérieure à la date de l'archive (changements à venir)."""
    if archive_day is None:
        return []
    day = archive_day.isoformat()
    found = [(f["id"], str(f.get("date_maj") or "")) for f in fiches if str(f.get("date_maj") or "") > day]
    return sorted(found, key=lambda item: (item[1], _natural(item[0])))


def build_changes(previous: Sequence[dict[str, Any]], current: Sequence[dict[str, Any]],
                  redirections: dict[str, str], archive_day: date | None) -> Changes:
    """Différences + redirections des fiches disparues + fiches datées dans le futur."""
    changes = compare_fiches(previous, current)
    changes.redirigees = {old: redirections[old] for old in changes.disparues if old in redirections}
    changes.futures = future_fiches(current, archive_day)
    return changes


def ingestion_problems(report: dict[str, Any], previous_count: int) -> list[str]:
    """Contrôles avant de toucher à la base : fichiers illisibles, nombre de fiches anormal."""
    problems = []
    read, errors, written = report.get("fichiers_lus", 0), report.get("nb_erreurs", 0), report.get("fiches_ecrites", 0)
    if read and errors / read >= MAX_ERROR_RATIO:
        problems.append(f"{errors} fichiers illisibles sur {read} dans l'archive (1 % au plus) : archive abîmée ?")
    if written == 0:
        problems.append("Aucune fiche lue dans l'archive : archive vide ou tronquée ?")
    elif previous_count and not MIN_COUNT_RATIO <= written / previous_count <= MAX_COUNT_RATIO:
        problems.append(f"{written} fiches au lieu de {previous_count} la veille (écart de plus de 10 %) : "
                        "archive incomplète ou changement du flux ?")
    return problems


def dataset_findings(questions: Sequence[Question], current_ids: set[str], changes: Changes,
                     redirections: dict[str, str]) -> tuple[list[str], list[str]]:
    """Effets sur le jeu de test (jamais modifié automatiquement) : (alertes, informations).

    Alerte : une fiche **attendue** n'existe plus (la question devient fausse, à corriger à la main).
    Information : une fiche attendue a été modifiée, ou une fiche seulement acceptable a disparu.
    """
    alerts: list[str] = []
    infos: list[str] = []
    modified = set(changes.modifiees)
    for question in questions:
        for fiche in question.fiches_attendues:
            if fiche not in current_ids:
                target = redirections.get(fiche)
                where = f", redirigée vers {target}" if target else ""
                alerts.append(f"{question.id} attend la fiche {fiche}, qui n'existe plus{where} : corriger la "
                              "question à la main dans evals/questions.jsonl.")
            elif fiche in modified:
                infos.append(f"{question.id} : la fiche attendue {fiche} a été modifiée.")
        for fiche in question.fiches_acceptables:
            if fiche not in current_ids:
                infos.append(f"{question.id} : la fiche acceptable {fiche} n'existe plus.")
    return alerts, infos
