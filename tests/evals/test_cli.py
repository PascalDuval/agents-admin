"""Tests de la ligne de commande du module evals (recherche simulée)."""

import json
from datetime import date

from agent_admin.evals import __main__ as cli
from agent_admin.index.models import SearchResult
from agent_admin.index.reformulate import Reformulation


def _setup(tmp_path):
    questions = tmp_path / "questions.jsonl"
    rows = [
        {"id": "Q001", "question": "a", "theme": "t", "type": "normal", "fiches_attendues": ["F1"],
         "fiches_acceptables": []},
        {"id": "Q002", "question": "b", "theme": "t", "type": "normal", "fiches_attendues": ["F2"],
         "fiches_acceptables": []},
    ]
    questions.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    fiches = tmp_path / "fiches.jsonl"
    fiches.write_text("\n".join(json.dumps({"id": f, "titre": f"Titre {f}"}) for f in ("F1", "F2")),
                      encoding="utf-8")
    return questions, fiches


def _search(question: str, k: int = 5):
    result = SearchResult(fiche_id="F1", titre="Titre F1", url="u", date_maj=date(2026, 1, 1), score=1.0,
                          extraits=[])
    return Reformulation(question_corrigee=question, requete_recherche=question), [result]


def test_check_ok_and_error(tmp_path, capsys):
    questions, fiches = _setup(tmp_path)
    assert cli.main(["check", "--questions", str(questions), "--fiches", str(fiches)]) == 0
    assert "2 questions" in capsys.readouterr().out
    fiches.write_text(json.dumps({"id": "F1", "titre": "x"}), encoding="utf-8")
    assert cli.main(["check", "--questions", str(questions), "--fiches", str(fiches)]) == 1


def test_retrieval_and_report(tmp_path, capsys, monkeypatch):
    questions, fiches = _setup(tmp_path)
    out = tmp_path / "rapports"
    monkeypatch.setattr(cli, "search", _search)
    code = cli.main(["retrieval", "--questions", str(questions), "--fiches", str(fiches),
                     "--out", str(out), "--ids", "Q001,Q002", "--label", "test"])
    assert code == 0
    printed = capsys.readouterr().out
    assert "50.0 %" in printed
    json_files = list(out.glob("*_retrieval.json"))
    assert len(json_files) == 1
    json_files[0].with_suffix(".md").unlink()
    assert cli.main(["report", str(json_files[0])]) == 0
    assert json_files[0].with_suffix(".md").exists()


def test_retrieval_limit(tmp_path, monkeypatch):
    questions, fiches = _setup(tmp_path)
    out = tmp_path / "rapports"
    monkeypatch.setattr(cli, "search", _search)
    assert cli.main(["retrieval", "--questions", str(questions), "--fiches", str(fiches),
                     "--out", str(out), "--limit", "1"]) == 0
    run = json.loads(next(out.glob("*.json")).read_text(encoding="utf-8"))
    assert [r["id"] for r in run["resultats"]] == ["Q001"]
