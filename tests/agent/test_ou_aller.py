"""Tests du bloc « Où aller » (J14) : commune, code pivot, guichets de l'Annuaire (API simulées)."""

from functools import partial

import pytest

from agent_admin.agent import __main__ as cli
from agent_admin.agent import answer as answer_mod
from agent_admin.agent.answer import answer_question
from agent_admin.agent.models import UNKNOWN_CHOICE, Tour
from agent_admin.agent.ou_aller import (COMMUNE_QUESTION, FRANCE_SERVICES, NOTE_TITRE_IDENTITE, asks_where,
                                       choose_pivot, commune_in_question, find_guichets, needs_offline_help)
from agent_admin.agent.render import render_text
from agent_admin.tools.annuaire import AnnuaireError, Commune, guichets_competents, trouver_communes

from ..tools.test_annuaire import FakeApi
from .test_answer import RESULTS, FakeConn, ScriptedChat, reply, search_returning

NANTUA = Commune("01269", "Nantua", "01", ("01130",), (5.6079, 46.1486))


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    monkeypatch.setattr(answer_mod, "load_descriptions", lambda conn, ids: {})
    monkeypatch.setattr(answer_mod, "load_fiche_chunks", lambda conn, fid: [])
    monkeypatch.setattr(answer_mod, "load_fiche_types", lambda conn, ids: {})


def ask(question, chat, api=None, pivots=(["mairie"], []), historique=(), commune=None):
    api = api or FakeApi()
    return answer_question(question, historique=historique, commune=commune, search_fn=search_returning(RESULTS),
                           chat_fn=chat, connect=FakeConn, communes_fn=partial(trouver_communes, fetch=api),
                           guichets_fn=partial(guichets_competents, fetch=api), pivots_fn=lambda fid, c: pivots)


# --- Repérage ----------------------------------------------------------------------------

@pytest.mark.parametrize("question, expected", [
    ("Où refaire ma carte d'identité ?", True), ("Quels sont les horaires de la Caf ?", True),
    ("Quelle est l'adresse de la CPAM ?", True), ("Une Caf près de chez moi ?", True),
    ("Vous êtes locataire ou propriétaire ?", False), ("Comment renouveler mon passeport ?", False),
    ("J'ai déménagé, comment changer l'adresse sur ma carte grise ?", False),  # Q007 (J15)
    ("Je change d'adresse, que faire ?", False), ("Quelle adresse pour envoyer mon dossier ?", True),
])
def test_asks_where(question, expected):
    assert asks_where(question) is expected


@pytest.mark.parametrize("question, commune", [
    ("Où refaire ma carte d'identité ? J'habite à Nantua.", "Nantua"),
    ("Où envoyer mes feuilles de soins ? J'habite à Brest", "Brest"),
    ("Je vis à Saint-Martin-en-Haut, où aller ?", "Saint-Martin-en-Haut"),
    ("Où demander l'aide au logement ? Je suis à Lyon 69003", "69003"),
    ("J'habite Lyon 69003, où faire ma demande ?", "69003"),
    ("Où refaire ma carte d'identité ? Mon code postal est 01130.", "01130"),
    ("Le plafond est de 12 345,50 euros, où le demander ?", None),
    ("Le passeport coûte 86 €, où le faire ?", None),
    ("Où demander l'aide à la Caf ?", None),
])
def test_commune_in_question(question, commune):
    assert commune_in_question(question) == commune


def test_offline_help():
    assert needs_offline_help("Je ne sais pas faire en ligne, où demander la prime d'activité ?")
    assert needs_offline_help("Je n'ai pas d'ordinateur")
    assert not needs_offline_help("Où demander la prime d'activité ?")


# --- Choix du code pivot ------------------------------------------------------------------

def test_pivot_from_where_to_go_then_specific_help_then_rules():
    assert choose_pivot("Où ?", ["caf", "msa"], ["france_services"]) == ("caf", "")
    assert choose_pivot("Où ?", [], ["france_services", "caf", "msa"]) == ("caf", "")
    assert choose_pivot("Où ?", [], ["france_services"], "", "Carte d'identité : renouvellement") == (
        "mairie", NOTE_TITRE_IDENTITE)
    assert choose_pivot("Où ?", [], [], "la mairie de votre commune") == ("mairie", "")
    assert choose_pivot("Où ?", [], []) == (FRANCE_SERVICES, "")


def test_agricultural_regime_comes_after_the_general_one():
    assert choose_pivot("Où ?", ["msa", "cpam"], []) == ("cpam", "")
    assert choose_pivot("Où ?", [], ["msa", "caf"]) == ("caf", "")
    assert choose_pivot("Où ?", ["msa"], []) == ("msa", "")
    assert choose_pivot("Où ?", ["msa"], [], "votre CPAM (caisse primaire d'assurance maladie)") == ("cpam", "")
    assert choose_pivot("Où est la MSA ?", ["cpam", "msa"], []) == ("msa", "")


def test_explicit_request_and_offline_help_win():
    assert choose_pivot("Où est la Caf ?", ["mairie"], []) == ("caf", "")
    assert choose_pivot("Je ne sais pas faire en ligne, où aller ?", ["caf"], []) == (FRANCE_SERVICES, "")


# --- Recherche des guichets ---------------------------------------------------------------

def test_find_guichets_keeps_two_counters():
    result = find_guichets(NANTUA, "france_services", partial(guichets_competents, fetch=FakeApi()))
    assert [g.nom for g in result.guichets] == ["France services - Nantua", "France services - Izernore"]


def test_no_counter_falls_back_to_france_services():
    result = find_guichets(NANTUA, "prefecture", partial(guichets_competents, fetch=FakeApi()))
    assert result.pivot == FRANCE_SERVICES and result.guichets and "France Services" in result.message


def test_api_down_gives_a_clear_message_and_no_address():
    result = find_guichets(NANTUA, "mairie", partial(guichets_competents, fetch=FakeApi(fail=True)))
    assert result.guichets == [] and "lannuaire.service-public.gouv.fr" in result.message


# --- Agent de bout en bout (modèle et API simulés) -----------------------------------------

def test_where_question_with_commune_adds_counters_built_by_code():
    chat = ScriptedChat(reply())
    answer = ask("Où refaire ma carte d'identité ? J'habite à Nantua.", chat, pivots=([], ["france_services"]))
    assert answer.kind == "reponse" and answer.ou_aller.pivot == "mairie"
    text = render_text(answer)
    assert "Où aller (Nantua (01))" in text and "17 rue de l'Hôtel-de-Ville" in text
    assert "Annuaire : Service-Public.gouv.fr / DILA" in text
    assert "Nantua" not in chat.calls[0]["messages"][1]["content"].split("Fiches :")[0].replace(
        "J'habite à Nantua.", "")  # la commune n'est envoyée qu'avec la question de l'usager


def test_where_question_without_commune_asks_for_it_without_model_call():
    chat = ScriptedChat()
    answer = ask("Où refaire ma carte d'identité ?", chat)
    assert answer.kind == "clarification" and chat.calls == []
    assert answer.questions[0].text == COMMUNE_QUESTION and answer.questions[0].choices == []
    tour = Tour("Où refaire ma carte d'identité ?", answer, choices=["Nantua"], search=answer.debug["recherche"])
    final = ask("Où refaire ma carte d'identité ?", ScriptedChat(reply()), historique=[tour])
    assert final.kind == "reponse" and final.ou_aller.guichets[0].nom == "Mairie - Nantua"


def test_postal_code_with_several_communes_asks_which_one():
    answer = ask("Où refaire ma carte d'identité ? Mon code postal : 01130", ScriptedChat())
    question = answer.questions[0]
    assert question.kind == "commune_choix" and "Nantua (01)" in question.choices
    assert question.choices[-1] == UNKNOWN_CHOICE and len(question.values) == len(question.choices) - 1
    tour = Tour("Où refaire ma carte d'identité ?", answer, choices=["Nantua (01)"], search=answer.debug["recherche"])
    final = ask("Où refaire ma carte d'identité ?", ScriptedChat(reply()), historique=[tour])
    assert final.ou_aller.commune.code == "01269" and final.ou_aller.guichets[0].nom == "Mairie - Nantua"


def test_unknown_commune_gives_clear_message_and_no_address():
    answer = ask("Où refaire ma carte d'identité ? J'habite à Zorglubville.", ScriptedChat(reply()))
    assert answer.kind == "reponse" and answer.ou_aller.guichets == []
    assert "Je ne trouve pas de commune « Zorglubville »" in render_text(answer)


def test_commune_option_and_no_where_question_still_uses_where_to_go():
    answer = ask("Comment demander l'aide au logement ?", ScriptedChat(reply()), pivots=(["caf"], []),
                 commune="69003")
    assert answer.ou_aller.commune.code == "69383" and "Caf" in answer.ou_aller.guichets[0].nom


def test_no_commune_and_no_where_question_means_no_annuaire_call():
    api = FakeApi()
    answer = ask("Comment renouveler mon passeport ?", ScriptedChat(reply(ou_sadresser=None)), api=api)
    assert answer.ou_aller is None and api.calls == []


def test_commune_question_counts_in_the_clarification_limit():
    first = ask("Où refaire ma carte d'identité ?", ScriptedChat())
    tour = Tour("Où refaire ma carte d'identité ?", first, choices=["Nantua"], search=first.debug["recherche"])
    chat = ScriptedChat(reply())
    ask("Où refaire ma carte d'identité ?", chat, historique=[tour])
    assert "Ne pose plus de question" in chat.calls[0]["messages"][1]["content"]


def test_cli_commune_option(monkeypatch, capsys):
    seen = {}

    def fake(question, aidant=False, commune=None):
        seen.update(question=question, commune=commune)
        return ask(question, ScriptedChat(reply()), commune=commune)

    monkeypatch.setattr(cli, "answer_question", fake)
    assert cli.main(["--commune", "Nantua", "Où refaire ma carte d'identité ?"]) == 0
    assert seen["commune"] == "Nantua" and "Mairie - Nantua" in capsys.readouterr().out


def test_unknown_commune_answer_does_not_ask_again():
    first = ask("Où refaire ma carte d'identité ? Mon code postal : 01130", ScriptedChat())
    tour = Tour("Où refaire ma carte d'identité ? Mon code postal : 01130", first, choices=[UNKNOWN_CHOICE],
                search=first.debug["recherche"])
    final = ask("Où refaire ma carte d'identité ? Mon code postal : 01130", ScriptedChat(reply()), historique=[tour])
    assert final.kind == "reponse" and final.ou_aller.guichets == []
    assert "Sans votre commune" in final.ou_aller.message
