"""Tests du rapport des réponses de l'agent (réponses simulées, aucun appel réseau)."""

from datetime import date

from agent_admin.agent.models import Answer, Lead, Sourced, SourceInfo
from agent_admin.evals.answers import check_answer, render_answers_md, run_answers, source_status, summary
from agent_admin.evals.dataset import Question


def question(attendues=("F1",), acceptables=("F2",)) -> Question:
    return Question(id="Q901", question="Question inventée ?", theme="papiers", type="normal",
                    fiches_attendues=list(attendues), fiches_acceptables=list(acceptables),
                    comportement_attendu="repondre")


def answer(main="F1", short="Réponse sans chiffre.", steps=(), json_attempts=1, warnings=()) -> Answer:
    return Answer(kind="reponse", short_answer=short, main_source=main,
                  steps=[Sourced(t, s) for t, s in steps], json_attempts=json_attempts, warnings=list(warnings),
                  sources={main: SourceInfo(main, "Titre", "https://x", date(2025, 1, 2))} if main else {})


def test_verdicts():
    assert source_status(question(), answer(main="F1")) == "attendue"
    assert source_status(question(), answer(main="F2")) == "acceptable"
    assert source_status(question(), answer(main="F9", steps=[("Étape.", "F1")])) == "citée"
    assert source_status(question(), answer(main="F9")) == "absente"
    orientation = Answer(kind="orientation", short_answer="", main_source="", orientation="Mairie.")
    assert source_status(question(), orientation) == "orientation"


def test_digits_without_source_are_counted_in_short_answer():
    row = check_answer(question(), answer(short="Le délai est de 2 mois.", steps=[("Étape.", "F1")]), 1.0)
    assert row["chiffres_sans_source"] == 1
    clean = check_answer(question(), answer(short="Déposez le dossier.", steps=[("Pièce : 2 photos.", "F1")]), 1.0)
    assert clean["chiffres_sans_source"] == 0


def test_json_check_only_when_model_was_called():
    assert check_answer(question(), answer(json_attempts=2), 1.0)["json_du_premier_coup"] is False
    orientation = Answer(kind="orientation", short_answer="", main_source="", orientation="Mairie.")
    assert check_answer(question(), orientation, 1.0)["json_du_premier_coup"] is None


def test_summary_counts_and_errors_are_isolated():
    rows = [check_answer(question(), answer(), 1.0),
            {"id": "Q902", "question": "q", "erreur": "ConnectionError: coupure", "duree_s": 0.5}]
    s = summary(rows)
    assert s["n"] == 2 and s["erreurs"] == 1
    assert s["source_attendue_ou_acceptable"] == 1 and s["json_du_premier_coup"] == 1


def test_run_answers_keeps_going_after_an_error():
    def fake(text):
        if text == "boum":
            raise ConnectionError("coupure")
        return answer()

    qs = [question(), Question(id="Q902", question="boum", theme="t", type="normal", fiches_attendues=["F1"],
                               fiches_acceptables=[], comportement_attendu="repondre")]
    rows = run_answers(qs, fake)
    assert [("erreur" in r) for r in rows] == [False, True]


def test_markdown_has_table_notes_and_checks():
    run = {"meta": {"date": "2026-12-06T10:00:00", "label": "J11", "commit": "abc", "prompt_version": "C1"},
           "resume": summary([check_answer(question(), answer(), 1.0)]),
           "resultats": [check_answer(question(), answer(), 1.0)]}
    text = render_answers_md(run)
    assert "| Q901 | attendue (F1) | oui |" in text
    assert "Notes : ______" in text
    assert "Chiffres sans source : 0" in text
    assert "Réponse sans chiffre." in text


def test_short_answer_figure_found_in_context_is_sourced():
    a = answer(short="Vous devez avoir au moins 18 ans.")
    a.debug = {"contexte": "[F1] Titre\n\nVous avez au moins 18 ans et vos ressources sont modestes."}
    row = check_answer(question(), a, 1.0)
    assert row["chiffres_sans_source"] == 0 and row["chiffres_hors_elements"] == ["18 ans"]


def test_figure_repeated_from_the_question_is_not_unsourced():
    """J23 (Q095) : « votre enfant de 8 ans » reprend la question, ce n'est pas un chiffre inventé."""
    q = question()
    q.question = "Mon fils de 8 ans est autiste, quelle aide ?"
    row = check_answer(q, answer(short="Demandez l'AEEH pour votre enfant de 8 ans."), 1.0)
    assert row["chiffres_sans_source"] == 0
    other = check_answer(q, answer(short="L'aide dure 3 ans."), 1.0)
    assert other["chiffres_sans_source"] == 1
