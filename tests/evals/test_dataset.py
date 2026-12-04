"""Tests de la lecture et de la validation du jeu de questions."""

import json
from pathlib import Path

import pytest

from agent_admin.evals.dataset import DatasetError, check_dataset, load_fiche_titles, load_questions

KNOWN = {"F1": "Fiche un", "F2": "Fiche deux", "F3": "Fiche trois"}


def _write(path: Path, rows: list) -> Path:
    lines = [r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _q(identifier: str = "Q001", **extra) -> dict:
    row = {"id": identifier, "question": "Comment faire ?", "theme": "papiers", "type": "normal",
           "fiches_attendues": ["F1"], "fiches_acceptables": [], "reponse_attendue": "Comme ça."}
    row.update(extra)
    return row


def test_valid_dataset_has_no_error(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q("Q001"), _q("Q002", type="aidant", fiches_acceptables=["F2"]),
                                          _q("Q003", type="hors_perimetre", fiches_attendues=[],
                                             comportement_attendu="orienter")])
    report = check_dataset(path, KNOWN)
    assert report.errors == []
    assert report.by_type == {"normal": 1, "aidant": 1, "hors_perimetre": 1}
    assert report.by_theme == {"papiers": 3}


def test_unknown_fields_are_tolerated(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(chapitre=["Né en France"], nouveau_champ=1)])
    assert check_dataset(path, KNOWN).errors == []
    assert load_questions(path)[0].fiches_attendues == ["F1"]


def test_duplicate_id(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q("Q001"), _q("Q001")])
    assert any("Q001" in e and "double" in e for e in check_dataset(path, KNOWN).errors)


def test_bad_id_format_and_invalid_json(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q("X1"), "{pas du json"])
    errors = check_dataset(path, KNOWN).errors
    assert any("X1" in e for e in errors)
    assert any("ligne 2" in e for e in errors)


def test_unknown_type(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(type="bizarre")])
    assert any("bizarre" in e for e in check_dataset(path, KNOWN).errors)


def test_unknown_behaviour(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(comportement_attendu="deviner")])
    assert any("deviner" in e for e in check_dataset(path, KNOWN).errors)


def test_missing_fiche(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(fiches_acceptables=["F999"])])
    assert any("F999" in e for e in check_dataset(path, KNOWN).errors)


def test_answer_question_without_expected_fiche(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(fiches_attendues=[])])
    assert any("Q001" in e and "attendue" in e for e in check_dataset(path, KNOWN).errors)


def test_warnings(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(reponse_attendue="", fiches_acceptables=["F1"])])
    report = check_dataset(path, KNOWN)
    assert report.errors == []
    assert any("vide" in w for w in report.warnings)
    assert any("F1" in w and "acceptable" in w for w in report.warnings)


def test_load_questions_defaults_and_errors(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q()])
    question = load_questions(path)[0]
    assert question.comportement_attendu == "repondre"
    bad = _write(tmp_path / "bad.jsonl", ["{pas du json"])
    with pytest.raises(DatasetError):
        load_questions(bad)


def test_load_fiche_titles(tmp_path):
    path = _write(tmp_path / "fiches.jsonl", [{"id": "F1", "titre": "Un"}, {"id": "F2", "titre": "Deux"}])
    assert load_fiche_titles(path) == {"F1": "Un", "F2": "Deux"}
    assert load_fiche_titles(tmp_path / "absent.jsonl") == {}
