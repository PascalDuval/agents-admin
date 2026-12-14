"""Lecture et validation du jeu de questions ``evals/questions.jsonl`` (lecture seule)."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_QUESTIONS = Path("evals/questions.jsonl")
DEFAULT_FICHES = Path("data/processed/fiches.jsonl")
TYPES = ("normal", "aidant", "fautes", "hors_perimetre")
BEHAVIOURS = ("repondre", "orienter")
DEFAULT_LOT = "J7-J8"  # Q001-Q050 n'ont pas de champ « lot » (J22)
LOTS = (DEFAULT_LOT, "J22", "J23")  # lots connus : en ajouter un à chaque extension du jeu
ID_PATTERN = re.compile(r"Q\d{3}")


class DatasetError(Exception):
    """Le jeu de questions ne peut pas être lu."""


@dataclass
class Question:
    """Une question annotée du jeu de test."""

    id: str
    question: str
    theme: str
    type: str
    fiches_attendues: list[str]
    fiches_acceptables: list[str] = field(default_factory=list)
    comportement_attendu: str = "repondre"
    reponse_attendue: str = ""
    lot: str = DEFAULT_LOT


@dataclass
class CheckReport:
    """Résultat de la validation : erreurs bloquantes, avertissements, résumé."""

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    by_type: dict[str, int] = field(default_factory=dict)
    by_theme: dict[str, int] = field(default_factory=dict)
    by_lot: dict[str, int] = field(default_factory=dict)
    count: int = 0


def read_records(path: Path) -> list[tuple[int, dict[str, Any] | None, str | None]]:
    """Lit le fichier ligne par ligne : (numéro de ligne, objet ou None, message d'erreur ou None)."""
    records: list[tuple[int, dict[str, Any] | None, str | None]] = []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                records.append((number, None, f"ligne {number} : JSON invalide ({exc.msg})"))
                continue
            if not isinstance(value, dict):
                records.append((number, None, f"ligne {number} : un objet JSON est attendu"))
                continue
            records.append((number, value, None))
    return records


def to_question(record: dict[str, Any]) -> Question:
    """Construit une Question à partir d'une ligne (les champs inconnus sont ignorés)."""
    return Question(
        id=str(record.get("id", "")),
        question=str(record.get("question", "")),
        theme=str(record.get("theme", "")),
        type=str(record.get("type", "")),
        fiches_attendues=list(record.get("fiches_attendues") or []),
        fiches_acceptables=list(record.get("fiches_acceptables") or []),
        comportement_attendu=str(record.get("comportement_attendu") or "repondre"),
        reponse_attendue=str(record.get("reponse_attendue") or ""),
        lot=str(record.get("lot", DEFAULT_LOT)),
    )


def load_questions(path: Path = DEFAULT_QUESTIONS) -> list[Question]:
    """Charge les questions ; lève DatasetError si une ligne n'est pas du JSON valide."""
    questions = []
    for _, record, error in read_records(path):
        if error:
            raise DatasetError(error)
        assert record is not None
        questions.append(to_question(record))
    return questions


def load_fiche_titles(path: Path = DEFAULT_FICHES) -> dict[str, str]:
    """Identifiant -> titre de toutes les fiches connues ({} si le fichier est absent)."""
    if not path.exists():
        return {}
    titles: dict[str, str] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                record = json.loads(line)
                titles[record["id"]] = record.get("titre", "")
    return titles


def check_question(question: Question, known_fiches: dict[str, str] | set[str]) -> tuple[list[str], list[str]]:
    """Erreurs et avertissements pour une question."""
    errors: list[str] = []
    warnings: list[str] = []
    qid = question.id or "(sans id)"
    if not ID_PATTERN.fullmatch(question.id):
        errors.append(f"{qid} : identifiant invalide (format attendu Q001)")
    if question.type not in TYPES:
        errors.append(f"{qid} : type inconnu « {question.type} »")
    if question.comportement_attendu not in BEHAVIOURS:
        errors.append(f"{qid} : comportement_attendu inconnu « {question.comportement_attendu} »")
    if question.comportement_attendu == "repondre" and not question.fiches_attendues:
        errors.append(f"{qid} : aucune fiche attendue alors que l'agent doit répondre")
    if question.lot not in LOTS:
        errors.append(f"{qid} : lot inconnu « {question.lot} » (connus : {', '.join(LOTS)})")
    if not question.question.strip():
        errors.append(f"{qid} : question vide")
    for fiche in question.fiches_attendues + question.fiches_acceptables:
        if fiche not in known_fiches:
            errors.append(f"{qid} : fiche {fiche} absente de la base actuelle (fiches.jsonl)")
    if not question.reponse_attendue.strip():
        warnings.append(f"{qid} : réponse attendue vide")
    for fiche in set(question.fiches_attendues) & set(question.fiches_acceptables):
        warnings.append(f"{qid} : {fiche} est à la fois attendue et acceptable")
    return errors, warnings


def check_dataset(path: Path, known_fiches: dict[str, str] | set[str]) -> CheckReport:
    """Valide tout le jeu : format, identifiants uniques, types, fiches existantes."""
    report = CheckReport()
    seen: set[str] = set()
    questions: list[Question] = []
    for _, record, error in read_records(path):
        if error:
            report.errors.append(error)
            continue
        assert record is not None
        question = to_question(record)
        if question.id in seen:
            report.errors.append(f"{question.id} : identifiant en double")
        seen.add(question.id)
        errors, warnings = check_question(question, known_fiches)
        report.errors.extend(errors)
        report.warnings.extend(warnings)
        questions.append(question)
    report.count = len(questions)
    report.by_type = dict(Counter(q.type for q in questions))
    report.by_theme = dict(Counter(q.theme for q in questions))
    report.by_lot = dict(Counter(q.lot for q in questions))
    return report
