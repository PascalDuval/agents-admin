"""Tests de l'évaluation de la recherche, avec une recherche simulée (aucun appel réseau)."""

from datetime import date

import pytest

from agent_admin.evals.dataset import Question
from agent_admin.evals.retrieval import compute_metrics, run_retrieval
from agent_admin.index.models import SearchResult
from agent_admin.index.reformulate import Reformulation


def _question(identifier: str, attendues: list[str], acceptables: list[str] | None = None,
              qtype: str = "normal", theme: str = "papiers", comportement: str = "repondre") -> Question:
    return Question(id=identifier, question=f"question {identifier}", theme=theme, type=qtype,
                    fiches_attendues=attendues, fiches_acceptables=acceptables or [],
                    comportement_attendu=comportement)


def _fake_search(answers: dict[str, list[str]], failures: dict[str, int] | None = None):
    """Recherche simulée : renvoie les fiches prévues ; échoue n fois pour certaines questions."""
    failures = dict(failures or {})

    def search_fn(question: str, k: int = 5):
        if failures.get(question, 0) > 0:
            failures[question] -= 1
            raise ConnectionError("réseau coupé")
        fiches = answers[question][:k]
        results = [SearchResult(fiche_id=f, titre=f"Titre {f}", url="u", date_maj=date(2026, 1, 1),
                                score=1.0, extraits=[]) for f in fiches]
        return Reformulation(question_corrigee=question.capitalize(), requete_recherche="mots clés"), results

    return search_fn


# Mini-jeu de 4 questions au résultat connu + 1 hors périmètre.
QUESTIONS = [
    _question("Q001", ["F1"]),                                    # rang 1
    _question("Q002", ["F2"], qtype="aidant"),                    # rang 3
    _question("Q003", ["F3"], acceptables=["F30"], qtype="aidant", theme="famille"),  # acceptable rang 2
    _question("Q004", ["F4"], theme="famille"),                   # absente
    _question("Q005", [], acceptables=["F50"], qtype="hors_perimetre", comportement="orienter"),
]
ANSWERS = {
    "question Q001": ["F1", "F9", "F8", "F7", "F6"],
    "question Q002": ["F9", "F8", "F2", "F7", "F6"],
    "question Q003": ["F9", "F30", "F8", "F7", "F6"],
    "question Q004": ["F9", "F8", "F7", "F6", "F5"],
    "question Q005": ["F50", "F9"],
}


def _run(**kwargs):
    return run_retrieval(QUESTIONS, search_fn=_fake_search(ANSWERS, kwargs.pop("failures", None)),
                         sleep_fn=lambda s: None, **kwargs)


def test_ranks_are_recorded():
    results = {r.id: r for r in _run()}
    assert results["Q001"].rang_attendue == 1
    assert results["Q002"].rang_attendue == 3
    assert results["Q003"].rang_attendue is None and results["Q003"].rang_acceptable == 2
    assert results["Q004"].rang_attendue is None and results["Q004"].rang_acceptable is None
    assert results["Q001"].obtenues[0] == {"id": "F1", "titre": "Titre F1"}
    assert results["Q001"].question_corrigee == "Question q001"


def test_global_metrics():
    metrics = compute_metrics(_run())["global"]
    assert metrics["n"] == 4
    assert metrics["top5_attendue"] == pytest.approx(50.0)
    assert metrics["top5_acceptable"] == pytest.approx(75.0)
    assert metrics["top1"] == pytest.approx(25.0)
    assert metrics["mrr"] == pytest.approx((1 + 1 / 3 + 0 + 0) / 4)
    assert metrics["erreurs"] == 0


def test_metrics_by_type_and_theme():
    metrics = compute_metrics(_run())
    assert metrics["par_type"]["normal"]["top5_attendue"] == pytest.approx(50.0)
    assert metrics["par_type"]["aidant"]["top5_attendue"] == pytest.approx(50.0)
    assert metrics["par_type"]["aidant"]["top5_acceptable"] == pytest.approx(100.0)
    assert metrics["par_theme"]["famille"]["n"] == 2
    assert "hors_perimetre" not in metrics["par_type"]


def test_out_of_scope_is_run_but_not_scored():
    results = {r.id: r for r in _run()}
    assert results["Q005"].obtenues[0]["id"] == "F50"
    assert compute_metrics(list(results.values()))["global"]["n"] == 4


def test_search_error_is_recorded_and_does_not_stop():
    results = {r.id: r for r in _run(failures={"question Q002": 99})}
    assert results["Q002"].erreur is not None
    assert results["Q003"].erreur is None and results["Q003"].rang_acceptable == 2
    metrics = compute_metrics(list(results.values()))["global"]
    assert metrics["erreurs"] == 1
    assert metrics["n"] == 3


def test_transient_error_is_retried():
    sleeps: list[float] = []
    results = run_retrieval(QUESTIONS[:1], search_fn=_fake_search(ANSWERS, {"question Q001": 2}),
                            sleep_fn=sleeps.append)
    assert results[0].erreur is None and results[0].rang_attendue == 1
    assert sleeps == [1, 2]


def test_k_limits_results():
    results = {r.id: r for r in _run(k=2)}
    assert len(results["Q001"].obtenues) == 2
    assert results["Q002"].rang_attendue is None


def test_rappel_counts_ranks_up_to_twenty_while_top_k_ignores_them():
    answers = {"question Q007": ["F9"] * 6 + ["F1"] + ["F8"] * 13}  # F1 au rang 7
    seen_k: list[int] = []
    base = _fake_search(answers)

    def recording_search(question: str, k: int = 5):
        seen_k.append(k)
        return base(question, k=k)

    (result,) = run_retrieval([_question("Q007", ["F1"])], search_fn=recording_search, k=5)
    assert seen_k == [20]
    assert result.rang_attendue is None
    assert result.rang_rappel == 7
    assert len(result.obtenues) == 5


def test_rappel_metric_is_in_group_metrics():
    results = _run(k=5)
    assert compute_metrics(results)["global"]["rappel20"] == 50.0


def test_metrics_by_lot_keep_the_old_score_comparable():
    """J22 : score par lot ; les questions sans lot comptent dans « J7-J8 » (Q001-Q050)."""
    questions = QUESTIONS[:2] + [Question(id="Q051", question="question Q051", theme="caf", type="normal",
                                          fiches_attendues=["F51"], lot="J22")]
    answers = {**ANSWERS, "question Q051": ["F9", "F8", "F7", "F6", "F5"]}
    results = run_retrieval(questions, search_fn=_fake_search(answers), sleep_fn=lambda s: None)
    assert [r.lot for r in results] == ["J7-J8", "J7-J8", "J22"]
    by_lot = compute_metrics(results)["par_lot"]
    assert by_lot["J7-J8"]["n"] == 2 and by_lot["J7-J8"]["top5_attendue"] == 100.0
    assert by_lot["J22"]["n"] == 1 and by_lot["J22"]["top5_attendue"] == 0.0
