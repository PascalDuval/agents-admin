"""Tests de la lecture et de la validation du jeu de questions."""

import hashlib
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


def test_lot_absent_is_read_as_the_first_lot(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q("Q001"), _q("Q051", lot="J22")])
    questions = load_questions(path)
    assert [q.lot for q in questions] == ["J7-J8", "J22"]
    report = check_dataset(path, KNOWN)
    assert report.errors == []
    assert report.by_lot == {"J7-J8": 1, "J22": 1}


def test_unknown_lot_is_an_error(tmp_path):
    path = _write(tmp_path / "q.jsonl", [_q(lot="J99"), _q("Q002", lot="")])
    errors = check_dataset(path, KNOWN).errors
    assert any("Q001" in e and "lot inconnu" in e and "J99" in e for e in errors)
    assert any("Q002" in e and "lot inconnu" in e for e in errors)


# Empreinte de Q001-Q050 au J22 (spec J22, § 4) : ces 50 lignes ne doivent plus changer (texte, fiches, ordre).
FROZEN_50 = "386fbe40ba1a3a18ba8c077fcb74ebd2cc026e6c0335361ebbd272ead0ec0b8e"


def fingerprint(rows: list[dict]) -> str:
    text = "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_first_50_questions_are_frozen():
    path = Path(__file__).resolve().parents[2] / "evals" / "questions.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert [r["id"] for r in rows[:50]] == [f"Q{n:03d}" for n in range(1, 51)]
    assert all("lot" not in r for r in rows[:50])
    assert fingerprint(rows[:50]) == FROZEN_50


def test_fingerprint_detects_a_change():
    row = _q()
    assert fingerprint([row]) != fingerprint([{**row, "question": "Comment faire ?!"}])


def test_load_fiche_titles(tmp_path):
    path = _write(tmp_path / "fiches.jsonl", [{"id": "F1", "titre": "Un"}, {"id": "F2", "titre": "Deux"}])
    assert load_fiche_titles(path) == {"F1": "Un", "F2": "Deux"}
    assert load_fiche_titles(tmp_path / "absent.jsonl") == {}
