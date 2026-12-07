"""Tests du rapport de stabilité de la recherche (J15) : résultats simulés, aucun appel réseau."""

from agent_admin.evals.retrieval import QuestionResult
from agent_admin.evals.stability import build_stability_run, render_stability_md, unstable, question_presence


def result(qid, rank, behaviour="repondre", requete="mots", erreur=None):
    return QuestionResult(id=qid, question=f"Question {qid} ?", type="normal", theme="t",
                          comportement_attendu=behaviour, fiches_attendues=["F1"], fiches_acceptables=[],
                          rang_attendue=rank, rang_acceptable=rank, obtenues=[{"id": "F1", "titre": "T"}],
                          requete_recherche=requete, erreur=erreur)


def test_unstable_questions_are_found_in_some_passes_only():
    passes = [
        [result("Q1", 1), result("Q2", 2, requete="complémentaire solidaire"), result("Q3", None), result("Q46", None, "orienter")],
        [result("Q1", 1), result("Q2", None, requete="mutuelle gratuite"), result("Q3", None), result("Q46", None, "orienter")],
        [result("Q1", 2), result("Q2", 1), result("Q3", None, erreur="coupure"), result("Q46", None, "orienter")],
    ]
    presence = question_presence(passes)
    assert presence == {"Q1": [1, 1, 2], "Q2": [2, None, 1], "Q3": [None, None, None]}
    assert unstable(presence) == ["Q2"]

    run = build_stability_run(passes, label="essai", options={"rerank": True}, cost=0.01)
    assert run["instables"] == ["Q2"] and run["jamais_trouvees"] == ["Q3"]
    assert run["top5_par_passage"] == [66.7, 33.3, 100.0] and run["top5_moyen"] == 66.7
    assert [d["requete"] for d in run["details"]["Q2"]] == ["complémentaire solidaire", "mutuelle gratuite", "mots"]
    md = render_stability_md(run)
    assert "**Questions instables : 1**" in md and "Rangs par passage : 2 / – / 1" in md


def test_reports_written_in_the_same_minute_do_not_overwrite_each_other(tmp_path):
    from agent_admin.evals.report import free_base
    first = free_base(tmp_path, "2026-12-07_1221_conversations")
    first.with_suffix(".json").write_text("{}", encoding="utf-8")
    second = free_base(tmp_path, "2026-12-07_1221_conversations")
    assert first.name == "2026-12-07_1221_conversations" and second.name == "2026-12-07_1221_conversations-2"
