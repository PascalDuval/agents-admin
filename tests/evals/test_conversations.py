"""Tests des conversations scriptées du J13 (réponses simulées, aucun appel réseau)."""

from pathlib import Path

from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, ClarifyQuestion
from agent_admin.evals.answers import run_answers
from agent_admin.evals.conversations import (build_conversations_run, load_conversations, match_choice,
                                             render_conversations_md, run_conversations)
from agent_admin.evals.dataset import Question

TABLE = """# Titre

| N° | Question | Comportement attendu | Choix scripté |
|---|---|---|---|
| C1 | Quelle aide pour mon chauffage ? | Clarifier | Locataire |
| C2 | J'habite au Maroc, passeport ? | Consulat | |
"""

CLARIFY = Answer(kind="clarification", short_answer="", main_source="F1",
                 questions=[ClarifyQuestion("Vous êtes locataire ou propriétaire ?",
                                            ["Locataire", "Propriétaire", UNKNOWN_CHOICE])])
FINAL = Answer(kind="reponse", short_answer="Demandez l'aide à la Caf.", main_source="F1")


def test_load_conversations_reads_the_table(tmp_path: Path):
    path = tmp_path / "q.md"
    path.write_text(TABLE, encoding="utf-8")
    conversations = load_conversations(path)
    assert [(c.id, c.question, c.choices) for c in conversations] == [
        ("C1", "Quelle aide pour mon chauffage ?", ["Locataire"]), ("C2", "J'habite au Maroc, passeport ?", [])]


def test_real_file_has_five_conversations_and_q046():
    ids = [c.id for c in load_conversations(Path("evals/questions_J13_clarification.md"))]
    assert ids == ["C1", "C2", "C3", "C4", "C5", "Q046"]


def test_match_choice_without_accents_or_falls_back_to_unknown():
    question = ClarifyQuestion("Statut ?", ["Salarié du privé", "Fonctionnaire", UNKNOWN_CHOICE])
    assert match_choice(question, "salarie") == "Salarié du privé"
    assert match_choice(question, "Indépendant") == UNKNOWN_CHOICE
    assert match_choice(question, "") == UNKNOWN_CHOICE
    vehicle = ClarifyQuestion("Quel véhicule ?", ["Voiture", "Moto ou 2/3 roues", UNKNOWN_CHOICE])
    assert match_choice(vehicle, "Voiture / Occasion") == "Voiture"
    assert match_choice(vehicle, "Camion / Moto") == "Moto ou 2/3 roues"


def test_conversation_plays_clarification_then_final_answer(tmp_path: Path):
    path = tmp_path / "q.md"
    path.write_text(TABLE, encoding="utf-8")
    calls = []

    def fake(question, historique=()):
        calls.append([list(t.choices) for t in historique])
        return CLARIFY if not historique else FINAL

    rows = run_conversations(load_conversations(path)[:1], fake)
    assert calls == [[], [["Locataire"]]]
    row = rows[0]
    assert row["questions_posees"] == 1 and row["type_final"] == "reponse"
    assert [t["role"] for t in row["tours"]] == ["agent", "usager", "agent"]
    md = render_conversations_md(build_conversations_run(rows, label="essai"))
    assert "**Usager choisit :** Locataire" in md and "Demandez l'aide à la Caf." in md


def test_answers_eval_replies_unknown_to_a_clarification():
    seen = []

    def fake(question, historique=()):
        seen.append([list(t.choices) for t in historique])
        return CLARIFY if not historique else FINAL

    q = Question(id="Q901", question="Question ?", theme="t", type="normal", fiches_attendues=["F1"],
                 fiches_acceptables=[], comportement_attendu="repondre")
    rows = run_answers([q], fake)
    assert seen == [[], [[UNKNOWN_CHOICE]]]
    assert rows[0]["clarification"] == ["Vous êtes locataire ou propriétaire ?"]
    assert rows[0]["verdict_source"] == "attendue"
