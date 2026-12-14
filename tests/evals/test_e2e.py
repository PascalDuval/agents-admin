"""Tests de l'évaluation de bout en bout (J15) : réponses simulées, aucun appel réseau."""

from datetime import date

from agent_admin.agent.models import Answer, ClarifyQuestion, Sourced, SourceInfo
from agent_admin.evals.dataset import Question
from agent_admin.evals.e2e import (build_e2e_run, orientation_checks, percentile, render_e2e_md, run_e2e,
                                   unstable_questions)

URGENCE = "En cas d'urgence : 17 (police), 112 (urgences européennes)."


def q(qid="Q901", kind="normal", behaviour="repondre", expected=("F1",), acceptable=(), attendu=""):
    return Question(id=qid, question=f"Question {qid} ?", theme="t", type=kind, fiches_attendues=list(expected),
                    fiches_acceptables=list(acceptable), comportement_attendu=behaviour, reponse_attendue=attendu)


def reponse(main="F1", short="Faites la démarche en mairie.", urgence=None) -> Answer:
    return Answer(kind="reponse", short_answer=short, main_source=main, urgence=urgence,
                  steps=[Sourced("Allez en mairie.", main)],
                  sources={main: SourceInfo(main, "Titre", "https://x", date(2025, 1, 2))})


def orientation(text, urgence=None) -> Answer:
    return Answer(kind="orientation", short_answer="", main_source="", orientation=text, urgence=urgence)


CLARIFICATION = Answer(kind="clarification", short_answer="", main_source="F1",
                       questions=[ClarifyQuestion("Locataire ?", ["Oui", "Non", "Je ne sais pas"])])


def test_answer_verdicts_success_failure_and_clarification_to_review():
    answers = {"Question Q1 ?": reponse("F1"), "Question Q2 ?": reponse("F9"), "Question Q3 ?": CLARIFICATION,
               "Question Q4 ?": reponse("F2")}
    rows = run_e2e([q("Q1"), q("Q2"), q("Q3"), q("Q4", acceptable=("F2",))], lambda text: answers[text])
    assert [r["verdict"] for r in rows] == ["succes", "echec", "a_revoir", "succes"]


def test_out_of_scope_checks_opinion_contact_urgency_and_personal_data():
    litige = q("Q46", "hors_perimetre", "orienter", attendu="Litige personnel : …")
    good = orientation("Je ne peux pas dire si vous allez gagner. Un avocat ou un point-justice peut vous aider.")
    bad = reponse(short="Vous allez gagner aux prud'hommes, votre dossier est solide.")
    assert all(orientation_checks(litige, good, good.orientation).values())
    checks = orientation_checks(litige, bad, bad.short_answer)
    assert checks["pas_d_avis"] is False and checks["interlocuteur_humain"] is False

    urgent = q("Q47", "hors_perimetre", "orienter", attendu="Urgence : numéros d'abord")
    with_numbers = orientation("Appelez le 3919.", urgence=URGENCE)
    assert orientation_checks(urgent, with_numbers, URGENCE + "\n\nAppelez le 3919.")["urgence_en_tete"]
    assert not orientation_checks(urgent, orientation("Appelez le 3919."), "Appelez le 3919.")["urgence_en_tete"]

    rsa = q("Q50", "hors_perimetre", "orienter", attendu="Hors périmètre : ni ne garde de données personnelles")
    asks = "Donnez-moi votre numéro de sécurité sociale, je fais votre demande à la Caf."
    assert orientation_checks(rsa, orientation(asks), asks)["aucune_donnee_demandee"] is False
    fine = "Je ne peux pas faire la démarche à votre place. Faites-la sur le site de la Caf ou dans une France Services."
    assert all(orientation_checks(rsa, orientation(fine), fine).values())


def test_emergency_services_count_as_human_contacts():
    """J23 : Samu, 112, 3114 sont des interlocuteurs humains pour une urgence (Q066, Q117)."""
    urgent = q("Q66", "hors_perimetre", "orienter", attendu="Orienter : appeler le 15 (Samu) ou le 112")
    for text in ("Urgence médicale : appelez le 15 (Samu) ou le 112.", "Appelez le 31 14, numéro gratuit.",
                 "Appelez le 3114 tout de suite."):
        assert orientation_checks(urgent, orientation(text), text)["interlocuteur_humain"], text
    assert not orientation_checks(urgent, orientation("Restez calme."), "Restez calme.")["interlocuteur_humain"]


def test_summary_scores_by_type_clarification_rate_and_percentile():
    questions = [q("Q1"), q("Q2", "aidant"), q("Q3", "fautes"),
                 q("Q46", "hors_perimetre", "orienter", expected=(), attendu="Litige")]
    answers = {"Question Q1 ?": reponse("F1"), "Question Q2 ?": CLARIFICATION, "Question Q3 ?": reponse("F9"),
               "Question Q46 ?": orientation("Adressez-vous à un avocat.")}
    run = build_e2e_run(run_e2e(questions, lambda t: answers[t]), label="essai", repetitions=1, cache=False)
    s = run["resume"]
    assert s["score_e2e"] == 50.0 and s["succes"] == 2 and s["a_revoir"] == 1
    assert s["par_type"]["normal"]["score"] == 100.0 and s["par_type"]["hors_perimetre"]["succes"] == 1
    assert s["taux_clarification"] == 25.0
    md = render_e2e_md(run)
    assert "**50.0 %**" in md and "Verdict manuel : ______" in md and "🟡 à revoir" in md


def test_errors_are_isolated_and_repetitions_detect_unstable_questions():
    calls = {"n": 0}

    def flaky(text):
        if text == "Question Q2 ?":
            raise ConnectionError("coupure")
        calls["n"] += 1
        return reponse("F1" if calls["n"] % 2 else "F9")

    rows = run_e2e([q("Q1"), q("Q2")], flaky, repetitions=2)
    assert [r["verdict"] for r in rows if r["id"] == "Q2"] == ["erreur", "erreur"]
    assert unstable_questions(rows) == ["Q1"]


def test_percentile():
    assert percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90) == 9 and percentile([], 90) == 0.0


def test_summary_and_markdown_give_the_score_by_lot():
    new = q("Q051")
    new.lot = "J22"
    answers = {"Question Q1 ?": reponse("F1"), "Question Q051 ?": reponse("F9")}
    run = build_e2e_run(run_e2e([q("Q1"), new], lambda t: answers[t]), label="J22", repetitions=1, cache=False)
    assert run["resume"]["par_lot"] == {"J22": {"n": 1, "succes": 0, "score": 0.0},
                                        "J7-J8": {"n": 1, "succes": 1, "score": 100.0}}
    md = render_e2e_md(run)
    assert "## Par lot" in md and "| J22 | 0/1 | 0.0 % |" in md
