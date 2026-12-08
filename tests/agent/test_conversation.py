"""Tests du J13 : clarification, conversation sur plusieurs tours, règles « délai » et « faire la demande »."""

import builtins
import json
from datetime import date
from pathlib import Path

import pytest

from agent_admin.agent import __main__ as cli
from agent_admin.agent import answer as answer_mod
from agent_admin.agent.answer import (add_request_step, answer_question, is_unknown, parse_answer,
                                      search_question)
from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, ClarifyQuestion, Sourced, Tour
from agent_admin.agent.render import render_text
from agent_admin.agent.verify import is_deadline
from agent_admin.index.models import Chunk
from agent_admin.index.reformulate import Reformulation

from .test_answer import RESULTS, FakeConn, ScriptedChat, reply


def clarification(*questions) -> str:
    items = questions or ({"question": "Vous êtes locataire ou propriétaire ?", "choix": ["Locataire", "Propriétaire"]},)
    return json.dumps({"type": "clarification", "questions": list(items)}, ensure_ascii=False)


class RecordingSearch:
    """Recherche simulée qui note les questions reçues."""

    def __init__(self):
        self.queries: list[str] = []

    def __call__(self, question, k=5, connect=None, **kwargs):
        self.queries.append(question)
        return Reformulation(question_corrigee=question, requete_recherche="mots", pour_un_proche=False), list(RESULTS)


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    monkeypatch.setattr(answer_mod, "load_descriptions", lambda conn, ids: {})
    monkeypatch.setattr(answer_mod, "load_fiche_chunks", lambda conn, fid: [])
    monkeypatch.setattr(answer_mod, "load_fiche_types", lambda conn, ids: {})


def ask(chat, question="Quelle aide pour mon chauffage ?", historique=(), search=None):
    return answer_question(question, historique=historique, search_fn=search or RecordingSearch(), chat_fn=chat,
                           connect=FakeConn)


# --- Validation du type « clarification » ------------------------------------------------

def test_clarification_is_parsed_and_unknown_choice_added():
    answer = parse_answer(clarification(), ["F1"], "F1")
    assert answer.kind == "clarification"
    assert answer.questions == [ClarifyQuestion("Vous êtes locataire ou propriétaire ?",
                                                ["Locataire", "Propriétaire", UNKNOWN_CHOICE])]


def test_unknown_choice_from_model_is_not_duplicated():
    body = clarification({"question": "Votre statut ?", "choix": ["Salarié", "Indépendant", "Je ne sais pas"]})
    assert parse_answer(body, ["F1"], "F1").questions[0].choices == ["Salarié", "Indépendant", UNKNOWN_CHOICE]


@pytest.mark.parametrize("questions, message", [
    ([{"question": f"Q{i} ?", "choix": ["A", "B"]} for i in range(3)], "2 au plus"),
    ([{"question": "Statut ?", "choix": ["Salarié"]}], "2 à 4 choix"),
    ([{"question": "Statut ?", "choix": ["A", "B", "C", "D", "E"]}], "2 à 4 choix"),
    ([{"question": "", "choix": ["A", "B"]}], "obligatoires"),
    ([], "sans questions"),
])
def test_bad_clarifications_are_refused(questions, message):
    with pytest.raises(ValueError, match=message):
        parse_answer(json.dumps({"type": "clarification", "questions": questions}), ["F1"], "F1")


def test_long_question_is_only_warned():
    long_q = "Est-ce que vous êtes actuellement salarié du secteur privé ou bien fonctionnaire ou encore indépendant ?"
    answer = parse_answer(clarification({"question": long_q, "choix": ["Salarié", "Fonctionnaire"]}), ["F1"], "F1")
    assert any("mots" in w for w in answer.warnings)


def test_clarification_refused_when_not_allowed():
    with pytest.raises(ValueError, match="réponds maintenant"):
        parse_answer(clarification(), ["F1"], "F1", allow_clarification=False)


def test_first_turn_clarification_reaches_the_user_without_citation_check():
    answer = ask(ScriptedChat(clarification()))
    assert answer.kind == "clarification" and len(answer.questions) == 1
    assert "recherche" in answer.debug
    text = render_text(answer)
    assert "Vous êtes locataire ou propriétaire ?" in text and f"3. {UNKNOWN_CHOICE}" in text


def test_three_questions_trigger_the_json_retry():
    many = clarification(*[{"question": f"Q{i} ?", "choix": ["A", "B"]} for i in range(3)])
    chat = ScriptedChat(many, clarification())
    answer = ask(chat)
    assert answer.kind == "clarification" and answer.json_attempts == 2
    assert "2 au plus" in chat.calls[1]["messages"][-1]["content"]


# --- Conversation sur plusieurs tours -----------------------------------------------------

def first_turn(choices, search=None):
    search = search or RecordingSearch()
    answer = ask(ScriptedChat(clarification()), search=search)
    return Tour(question="Quelle aide pour mon chauffage ?", answer=answer, choices=list(choices),
                search=answer.debug["recherche"]), search


def test_search_question_is_enriched_with_choices():
    tour, _ = first_turn(["Locataire"])
    assert search_question("Quelle aide pour mon chauffage ?", [tour]) == "Quelle aide pour mon chauffage ? Vous êtes locataire ou propriétaire ? Locataire."
    assert search_question("Autre question ?", []) == "Autre question ?"


def test_second_turn_searches_with_choice_and_must_answer():
    tour, search = first_turn(["Locataire"])
    chat = ScriptedChat(reply())
    answer = ask(chat, historique=[tour], search=search)
    assert answer.kind == "reponse"
    assert search.queries == ["Quelle aide pour mon chauffage ?", "Quelle aide pour mon chauffage ? Vous êtes locataire ou propriétaire ? Locataire."]
    content = chat.calls[0]["messages"][1]["content"]
    assert "Vous êtes locataire ou propriétaire ? → Locataire" in content
    assert "Ne pose plus de question" in content


def test_unknown_choice_does_not_search_again():
    tour, search = first_turn([UNKNOWN_CHOICE])
    answer = ask(ScriptedChat(reply()), historique=[tour], search=search)
    assert answer.kind == "reponse" and len(search.queries) == 1


@pytest.mark.parametrize("choice", ["Je ne sais pas", "je sais pas", "Je ne sais pas.", ""])
def test_unknown_variants(choice):
    assert is_unknown(choice)


def test_second_turn_clarification_forces_an_answer():
    tour, search = first_turn(["Propriétaire"])
    chat = ScriptedChat(clarification(), reply())
    answer = ask(chat, historique=[tour], search=search)
    assert answer.kind == "reponse" and answer.json_attempts == 2
    assert "cas le plus courant" in chat.calls[1]["messages"][-1]["content"]


def test_second_turn_clarification_twice_gives_orientation():
    tour, search = first_turn(["Propriétaire"])
    answer = ask(ScriptedChat(clarification(), clarification()), historique=[tour], search=search)
    assert answer.kind == "orientation"


def test_previous_exchanges_reach_the_model():
    done = Tour(question="Je déménage, qui prévenir ?",
                answer=Answer(kind="reponse", short_answer="Prévenez la Caf.", main_source="F1"))
    chat = ScriptedChat(reply())
    ask(chat, question="Et pour les impôts ?", historique=[done])
    content = chat.calls[0]["messages"][1]["content"]
    assert content.startswith("Échanges précédents :")
    assert "Je déménage, qui prévenir ? → réponse : Prévenez la Caf." in content
    assert "Ne pose plus de question" not in content  # aucune question posée jusqu'ici


def test_history_is_never_written_to_disk(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("écriture sur disque interdite")

    real_open = builtins.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            forbidden()
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(Path, "write_bytes", forbidden)
    tour, search = first_turn(["Locataire"])
    assert ask(ScriptedChat(reply()), historique=[tour], search=search).kind == "reponse"


# --- Règles de code : « faire la demande » et délai ---------------------------------------

def service_chunk(title="Demande de prime d'activité - Caf", kind="Téléservice") -> Chunk:
    return Chunk(id="F1#0001", fiche_id="F1", ordre=1, type="resume", chemin="Prime", texte="Prime d'activité.",
                 nb_mots=2, hash="h", services=[{"url": "https://caf.fr", "type": kind, "titre": title}])


def simple_answer(*steps: str) -> Answer:
    return Answer(kind="reponse", short_answer="Oui.", main_source="F1", steps=[Sourced(s, "F1") for s in steps])


def test_request_step_added_when_missing():
    answer = add_request_step(simple_answer("Vérifiez vos droits avec le simulateur."), "F1", [service_chunk()])
    assert answer.steps[-1] == Sourced("Faites la demande en ligne : « Demande de prime d'activité - Caf ».", "F1")
    assert any("faire la demande" in w for w in answer.warnings)


def test_request_step_not_added_when_a_step_already_says_it():
    answer = add_request_step(simple_answer("Faites votre demande sur le site de la Caf."), "F1", [service_chunk()])
    assert len(answer.steps) == 1


def test_request_step_needs_a_request_teleservice_and_the_main_fiche():
    assert len(add_request_step(simple_answer("Simulez."), "F1", [service_chunk(kind="Outil de recherche")]).steps) == 1
    assert len(add_request_step(simple_answer("Simulez."), "F1", [service_chunk(title="Simulateur")]).steps) == 1
    assert len(add_request_step(simple_answer("Simulez."), "F9", [service_chunk()]).steps) == 1


def test_request_step_keeps_at_most_max_steps():
    answer = add_request_step(simple_answer("A.", "B.", "C.", "D."), "F1", [service_chunk()])
    assert len(answer.steps) == answer_mod.MAX_STEPS and answer.steps[-1].text.startswith("Faites la demande")


def test_request_step_added_in_full_flow(monkeypatch):
    monkeypatch.setattr(answer_mod, "load_fiche_chunks", lambda conn, fid: [service_chunk()])
    body = reply(etapes=[{"texte": "Vérifiez vos droits avec le simulateur.", "source": "F1"}])
    answer = ask(ScriptedChat(body), question="Ai-je droit à la prime d'activité ?")
    assert [s.text for s in answer.steps][-1].startswith("Faites la demande en ligne")


@pytest.mark.parametrize("text, expected", [
    ("Immédiat, sans rendez-vous.", False),
    ("Sans rendez-vous.", False),
    ("Sous 24 heures.", True),
    ("Pas de délai légal : faites-le dès que possible.", True),
    ("Avant le 31 mai.", True),
    ("Au plus tard le 14e jour après le décès.", True),
    ("Vous pouvez faire la demande dès l'année qui précède l'expiration.", True),
    ("Faites la demande au plus tôt avant le vote.", True),
    ("24h/24, 7j/7", False),  # horaires d'ouverture (J15, Q048)
    ("24 heures sur 24 et 7 jours sur 7", False),  # Q047
    ("Le 115 répond 24 h/24 ; rappelez sous 8 jours.", True),
])
def test_is_deadline(text, expected):
    assert is_deadline(text) is expected


def test_delay_without_duration_becomes_null():
    answer = parse_answer(reply(delai={"texte": "Immédiat, sans rendez-vous.", "source": "F1"}), ["F1"], "F1")
    assert answer.delay is None and any("delai sans durée" in w for w in answer.warnings)


def test_prompt_c8_rules():
    from agent_admin.agent.prompts import PROMPT_VERSION, SYSTEM_PROMPT
    assert PROMPT_VERSION == "C8"
    for rule in ("« son département »", "jamais « votre »", "elles ne se contredisent jamais",
                 '"type": "clarification"', "2 au plus dans toute la conversation", "En cas de doute, réponds",
                 "« À l'étranger »", "congé de proche aidant", "« Immédiat »", "n'est jamais une étape répétée",
                 "probablement", "Ordre obligatoire en mode aidant",
                 "« Dans le cas le plus courant, … »"):
        assert rule in SYSTEM_PROMPT, rule


# --- Ligne de commande --conversation ------------------------------------------------------

def scripted_inputs(*lines):
    queue = list(lines)
    return lambda prompt="": queue.pop(0)


def test_cli_conversation_asks_choices_and_answers(capsys):
    calls = []
    clarify = Answer(kind="clarification", short_answer="", main_source="F1",
                     questions=[ClarifyQuestion("Vous êtes locataire ou propriétaire ?",
                                                ["Locataire", "Propriétaire", UNKNOWN_CHOICE])])
    final = Answer(kind="reponse", short_answer="Demandez l'aide à la Caf.", main_source="F1")

    def fake_answer(question, historique=(), aidant=False):
        calls.append((question, [(t.kind, list(t.choices)) for t in historique]))
        return clarify if not historique else final

    code = cli.run_conversation(input_fn=scripted_inputs("Quelle aide pour mon chauffage ?", "1", "q"),
                                answer_fn=fake_answer)
    assert code == 0
    assert calls == [("Quelle aide pour mon chauffage ?", []),
                     ("Quelle aide pour mon chauffage ?", [("clarification", ["Locataire"])])]
    out = capsys.readouterr().out
    assert "1. Locataire" in out and "Demandez l'aide à la Caf." in out


def test_cli_pick_choice():
    question = ClarifyQuestion("Statut ?", ["Salarié", "Indépendant", UNKNOWN_CHOICE])
    assert cli.pick_choice(question, "2") == "Indépendant"
    assert cli.pick_choice(question, "salarié") == "Salarié"
    assert cli.pick_choice(question, "") == UNKNOWN_CHOICE
    assert cli.pick_choice(question, "9") == "9"


def test_cli_main_conversation_flag(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli, "run_conversation", lambda aidant=False, debug=False: seen.update(a=aidant) or 0)
    assert cli.main(["--conversation", "--aidant"]) == 0 and seen == {"a": True}


def test_no_fiche_means_orientation_without_model_call():
    chat = ScriptedChat()
    def empty(question, k=5, connect=None, **kwargs):
        return Reformulation(question_corrigee=question, requete_recherche="m", pour_un_proche=False,
                             aucune_pertinente=True), list(RESULTS)
    answer = answer_question("Mon voisin fait du bruit, que faire ?", search_fn=empty, chat_fn=chat, connect=FakeConn)
    assert answer.kind == "orientation" and chat.calls == []
    off_topic = ScriptedChat(json.dumps({"type": "orientation", "orientation": "Adressez-vous à un avocat."}))
    assert ask(off_topic).kind == "orientation"


def test_urgence_numbers_stay_first_on_orientation():
    def empty(question, k=5, connect=None, **kwargs):
        return Reformulation(question_corrigee=question, requete_recherche="m", pour_un_proche=False), []
    answer = answer_question("Je vais dormir dehors ce soir", search_fn=empty, chat_fn=ScriptedChat(), connect=FakeConn)
    assert answer.kind == "orientation" and render_text(answer).startswith("Pour un hébergement d'urgence : appelez le 115.")



def test_candidate_titles_are_not_sent_to_the_model():  # J15 : retirés du prompt C7 (trop de clarifications)
    from agent_admin.agent.prompts import SYSTEM_PROMPT
    chat = ScriptedChat(reply())
    ask(chat)
    assert "Titres des fiches trouvées" not in chat.calls[0]["messages"][1]["content"]
    assert "Titres des fiches trouvées" not in SYSTEM_PROMPT
