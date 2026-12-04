"""Tests du rapport : JSON, Markdown, comparaison entre deux exécutions."""

import json
from datetime import datetime

from agent_admin.evals.report import (
    build_run,
    compare_runs,
    find_previous,
    load_run,
    render_markdown,
    write_run,
)
from agent_admin.evals.retrieval import QuestionResult


def _result(identifier: str, rang: int | None, acceptable: int | None = None, qtype: str = "normal",
            comportement: str = "repondre", erreur: str | None = None) -> QuestionResult:
    return QuestionResult(
        id=identifier, question=f"question {identifier}", type=qtype, theme="papiers",
        comportement_attendu=comportement, fiches_attendues=["F1"] if comportement == "repondre" else [],
        fiches_acceptables=["F2"], rang_attendue=rang,
        rang_acceptable=acceptable if acceptable is not None else rang,
        obtenues=[{"id": "F9", "titre": "Fiche neuf"}], question_corrigee="Question corrigée",
        requete_recherche="mots", duree=1.5, erreur=erreur,
    )


def _run(results, when="2026-12-04T10:00:00"):
    return build_run(results, k=5, label="essai", commit="abc1234", titles={"F1": "Fiche un"},
                     now=datetime.fromisoformat(when))


def test_markdown_has_all_sections():
    results = [_result("Q001", 1), _result("Q002", None), _result("Q003", None, acceptable=2),
               _result("Q004", None, qtype="hors_perimetre", comportement="orienter"),
               _result("Q005", None, erreur="ConnectionError: réseau")]
    previous = _run([_result("Q001", None), _result("Q002", 1)], when="2026-12-03T10:00:00")
    text = render_markdown(_run(results), previous)
    for section in ("# Évaluation de la recherche", "essai", "abc1234", "## Métriques", "Par type",
                    "Par thème", "## Échecs", "## Réussites limites", "## Hors périmètre",
                    "## Erreurs", "## Comparaison avec le rapport précédent"):
        assert section in text, section
    assert "Fiche un" in text  # titre de la fiche attendue
    assert "Fiche neuf" in text  # fiche obtenue
    assert "Question corrigée" in text


def test_markdown_without_previous():
    text = render_markdown(_run([_result("Q001", 1)]), None)
    assert "Aucun rapport précédent" in text


def test_compare_runs():
    previous = _run([_result("Q001", None), _result("Q002", 1), _result("Q003", 2)])
    current = _run([_result("Q001", 1), _result("Q002", None), _result("Q003", 3)])
    diff = compare_runs(current, previous)
    assert diff["passent"] == ["Q001"]
    assert diff["echouent"] == ["Q002"]
    assert diff["ecart_top5_attendue"] == 0.0


def test_write_load_and_find_previous(tmp_path):
    old = _run([_result("Q001", None)], when="2026-12-03T09:05:00")
    old_json, _ = write_run(old, tmp_path)
    new = _run([_result("Q001", 1)], when="2026-12-04T10:30:00")
    new_json, new_md = write_run(new, tmp_path)
    assert new_json.name == "2026-12-04_1030_retrieval.json"
    assert new_md.name == "2026-12-04_1030_retrieval.md"
    assert find_previous(tmp_path, new_json) == old_json
    assert find_previous(tmp_path, old_json) is None
    loaded = load_run(new_json)
    assert loaded["metriques"]["global"]["top5_attendue"] == 100.0
    assert "Q001" in new_md.read_text(encoding="utf-8")
    assert "passent" in new_md.read_text(encoding="utf-8").lower()
    json.loads(new_json.read_text(encoding="utf-8"))


def test_run_contains_cost_estimate():
    run = _run([_result("Q001", 1), _result("Q002", None)])
    assert run["meta"]["cout_estime_dollars"] > 0
    assert run["meta"]["nb_questions"] == 2
