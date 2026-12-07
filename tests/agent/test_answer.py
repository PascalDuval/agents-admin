"""Tests de la réponse : validation, nouvel essai, urgence, flux complet (modèle et recherche simulés)."""

import json
from datetime import date

import pytest

from agent_admin import config
from agent_admin.agent import answer as answer_mod
from agent_admin.agent.answer import MAX_LEADS, MAX_STEPS, answer_question, detect_urgence, parse_answer
from agent_admin.index.models import Chunk, SearchResult
from agent_admin.index.reformulate import Reformulation
from agent_admin.llm import ChatResult


class FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class ScriptedChat:
    """Renvoie les réponses (ou lève les erreurs) dans l'ordre ; garde la trace des appels."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls: list[dict] = []

    def __call__(self, messages, model=None, json_mode=False, temperature=None, timeout=None, **kwargs):
        self.calls.append({"messages": [dict(m) for m in messages], "model": model, "json_mode": json_mode,
                           "temperature": temperature, "timeout": timeout, **kwargs})
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, ChatResult):
            return step
        return ChatResult(text=step, prompt_tokens=10, completion_tokens=5)


def chunk(fiche: str, texte: str = "Démarche : déposer le dossier en mairie.") -> Chunk:
    return Chunk(id=f"{fiche}#0001", fiche_id=fiche, ordre=1, type="resume", chemin="Résumé", texte=texte,
                 nb_mots=8, hash="h")


def result(fiche: str) -> SearchResult:
    return SearchResult(fiche_id=fiche, titre=f"Titre {fiche}", url=f"https://service-public/{fiche}",
                        date_maj=date(2025, 3, 7), score=1.0, extraits=[chunk(fiche)])


def search_returning(results, aucune_pertinente=False):
    def fake(question, k=5, connect=None, **kwargs):
        return Reformulation(question_corrigee=question, requete_recherche="mots", pour_un_proche=False,
                             aucune_pertinente=aucune_pertinente), list(results)
    return fake


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    monkeypatch.setattr(answer_mod, "load_descriptions", lambda conn, ids: {})
    monkeypatch.setattr(answer_mod, "load_fiche_chunks", lambda conn, fid: [])
    monkeypatch.setattr(answer_mod, "load_fiche_types", lambda conn, ids: {})


def reply(**overrides) -> str:
    data = {
        "type": "reponse",
        "reponse_courte": "Vous pouvez faire la démarche en mairie.",
        "source_principale": "F1",
        "etapes": [{"texte": "Déposez le dossier en mairie.", "source": "F1"}],
        "pieces": [],
        "cout": None,
        "delai": None,
        "ou_sadresser": {"texte": "la mairie", "source": "F1"},
        "pistes": [],
        "a_savoir": [],
        "orientation": None,
    }
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


RESULTS = [result("F1"), result("F2")]


def ask(chat, results=RESULTS, **kwargs):
    return answer_question("Ma question ?", search_fn=search_returning(results, **kwargs.pop("pertinence", {})),
                           chat_fn=chat, connect=FakeConn, **kwargs)


def test_valid_first_try_fills_answer_and_sources():
    chat = ScriptedChat(reply())
    answer = ask(chat)
    assert answer.kind == "reponse" and answer.json_attempts == 1
    assert answer.main_source == "F1" and answer.steps[0].text.startswith("Déposez")
    assert answer.sources["F1"].url == "https://service-public/F1"
    assert answer.sources["F1"].date_maj == date(2025, 3, 7)
    assert answer.warnings == [] and answer.removed_count == 0


def test_model_called_with_large_model_json_mode_temperature_and_timeout():
    chat = ScriptedChat(reply())
    ask(chat)
    (call,) = chat.calls
    assert call["model"] == config.MODEL_ANSWER
    assert call["json_mode"] is True and call["temperature"] == 0.2 and call["timeout"] == 45.0
    assert call["max_tokens"] == 1200 and call["reasoning_effort"] == config.ANSWER_REASONING_EFFORT


def test_invalid_json_then_valid_retries_once_with_message():
    chat = ScriptedChat("pas du json", reply())
    answer = ask(chat)
    assert answer.json_attempts == 2
    assert len(chat.calls) == 2
    assert "n'était pas un JSON valide" in chat.calls[1]["messages"][-1]["content"]


def test_invalid_twice_gives_orientation_with_warning():
    chat = ScriptedChat("pas du json", "toujours pas")
    answer = ask(chat)
    assert answer.kind == "orientation" and answer.orientation
    assert len(chat.calls) == 2
    assert any("2 essais" in w for w in answer.warnings)


def test_no_fiche_or_not_relevant_means_no_model_call():
    chat = ScriptedChat()
    assert ask(chat, results=[]).kind == "orientation"
    assert ask(chat, pertinence={"aucune_pertinente": True}).kind == "orientation"
    assert chat.calls == []


def test_network_error_is_retried_once():
    chat = ScriptedChat(ConnectionError("coupure"), reply())
    answer = ask(chat)
    assert answer.kind == "reponse" and len(chat.calls) == 2


def test_unknown_source_is_removed_and_counted():
    body = reply(etapes=[{"texte": "Étape inventée.", "source": "F99"},
                         {"texte": "Étape réelle.", "source": "F1"}])
    answer = ask(ScriptedChat(body))
    assert [s.text for s in answer.steps] == ["Étape réelle."]
    assert answer.removed_count == 1


def test_unknown_main_source_is_replaced_by_fiche_one():
    answer = ask(ScriptedChat(reply(source_principale="F99")))
    assert answer.main_source == "F1" and answer.main_source_replaced is True
    assert any("F99" in w for w in answer.warnings)


def test_lengths_are_bounded_with_warning():
    steps = [{"texte": f"Étape {i}.", "source": "F1"} for i in range(MAX_STEPS + 2)]
    leads = [{"titre": f"P{i}", "texte": "Piste.", "source": "F2"} for i in range(MAX_LEADS + 2)]
    answer = ask(ScriptedChat(reply(etapes=steps, pistes=leads)))
    assert len(answer.steps) == MAX_STEPS and len(answer.leads) == MAX_LEADS
    assert any("etapes" in w for w in answer.warnings) and any("pistes" in w for w in answer.warnings)


def test_orientation_type_requires_text():
    chat = ScriptedChat(json.dumps({"type": "orientation", "orientation": ""}),
                        json.dumps({"type": "orientation", "orientation": "Adressez-vous à la Caf."}))
    answer = ask(chat)
    assert answer.kind == "orientation"  # J15 : message fixe « aucune fiche » avant le texte du modèle
    assert answer.orientation == "Je n'ai pas trouvé de fiche officielle qui répond à votre question. Adressez-vous à la Caf."
    assert answer.json_attempts == 2


def test_parse_rejects_non_object_and_missing_fields():
    with pytest.raises(ValueError):
        parse_answer("[1, 2]", ["F1"], "F1")
    with pytest.raises(ValueError):
        parse_answer(json.dumps({"type": "reponse"}), ["F1"], "F1")


def test_urgence_is_detected_and_normal_flow_still_runs():
    chat = ScriptedChat(reply())
    answer = answer_question("Mon conjoint me frappe, que faire ?", search_fn=search_returning(RESULTS),
                             chat_fn=chat, connect=FakeConn)
    assert answer.urgence and "17" in answer.urgence and "3919" in answer.urgence
    assert len(chat.calls) == 1


@pytest.mark.parametrize("question", [
    "Je veux en finir avec la vie",
    "Je dors dehors depuis hier, que faire ?",
    "procédure d'urgence pour un passeport",
    "Mon passeport est urgent, comment le renouveler ?",
])
def test_urgence_detection_and_false_positives(question):
    expected = question.startswith(("Je veux en finir", "Je dors dehors"))
    assert detect_urgence(question) is expected


def test_aidant_flag_reaches_the_model():
    chat = ScriptedChat(reply())
    answer_question("Comment aider mon père ?", aidant=True, search_fn=search_returning(RESULTS),
                    chat_fn=chat, connect=FakeConn)
    assert "Question d'aidant" in chat.calls[0]["messages"][1]["content"]


def test_debug_holds_context_and_cost_but_not_json_output():
    answer = ask(ScriptedChat(reply()))
    assert "[F1] Titre F1" in answer.debug["contexte"]
    assert answer.debug["cout_modele_dollars"] >= 0
    assert "debug" not in answer.to_dict()


def test_tokens_are_summed_over_both_attempts():
    chat = ScriptedChat("pas du json", ChatResult(text=reply(), prompt_tokens=100, completion_tokens=40))
    answer = ask(chat)
    assert answer.debug["appels_modele"] == 2
    assert answer.debug["tokens_entree"] == 110 and answer.debug["tokens_sortie"] == 45
    assert answer.debug["cout_modele_dollars"] > 0


def test_model_and_reasoning_effort_are_passed_to_the_model():
    chat = ScriptedChat(reply())
    answer = answer_question("Ma question ?", model="mistral-medium-latest", reasoning_effort="none",
                             search_fn=search_returning(RESULTS), chat_fn=chat, connect=FakeConn)
    assert chat.calls[0]["model"] == "mistral-medium-latest"
    assert chat.calls[0]["reasoning_effort"] == "none"
    assert answer.debug["modele"] == "mistral-medium-latest"


def test_empty_reply_is_not_echoed_back_as_assistant_message():
    chat = ScriptedChat(ChatResult(text="", prompt_tokens=1, completion_tokens=1200), reply())
    answer = ask(chat)
    assert answer.kind == "reponse" and answer.json_attempts == 2
    assert all(m["role"] != "assistant" for m in chat.calls[1]["messages"])


# --- J12 : citations vérifiées, personne aidée, prompt C3 -------------------------------

FICHE_TEXT = "Démarche : déposer le dossier en mairie. Le passeport coûte 86 €. Réponse sous 10 jours."


@pytest.fixture
def fiche_chunks(monkeypatch):
    """La fiche n° 1 développée contient FICHE_TEXT (comme load_fiche_chunks en base)."""
    monkeypatch.setattr(answer_mod, "load_fiche_chunks",  # fiches n° 1 et 2 développées (J15)
                        lambda conn, fid: [chunk(fid, FICHE_TEXT if fid == "F1" else "Autre fiche sans chiffre.")])


def results_with_text():
    return [SearchResult(fiche_id=f, titre=f"Titre {f}", url=f"https://service-public/{f}", date_maj=date(2025, 3, 7),
                         score=1.0, extraits=[chunk(f, FICHE_TEXT if f == "F1" else "Autre fiche sans chiffre.")])
            for f in ("F1", "F2")]


def test_element_with_figure_absent_from_cited_fiche_is_removed(fiche_chunks):
    body = reply(cout={"texte": "Le passeport coûte 86 €.", "source": "F1"},
                 delai={"texte": "Réponse sous 15 jours.", "source": "F1"},
                 etapes=[{"texte": "Payez 86 € en ligne.", "source": "F2"},
                         {"texte": "Déposez le dossier en mairie.", "source": "F1"}])
    answer = ask(ScriptedChat(body), results=results_with_text())
    assert answer.cost is not None and answer.delay is None
    assert [s.text for s in answer.steps] == ["Déposez le dossier en mairie."]  # 86 € n'est pas dans F2
    assert answer.unverified_count == 2
    assert any("15 jours" in w for w in answer.warnings)


def test_short_answer_sentence_with_unverified_figure_is_dropped(fiche_chunks):
    body = reply(reponse_courte="Vous pouvez le faire en mairie. Cela coûte 99 €.")
    answer = ask(ScriptedChat(body), results=results_with_text())
    assert answer.kind == "reponse" and answer.short_answer == "Vous pouvez le faire en mairie."
    assert any("reponse_courte" in w for w in answer.warnings)


def test_short_answer_fully_unverified_becomes_orientation(fiche_chunks):
    answer = ask(ScriptedChat(reply(reponse_courte="Cela coûte 99 €.")), results=results_with_text())
    assert answer.kind == "orientation" and answer.orientation
    assert answer.debug.get("appels_modele") == 1


def test_question_figures_are_accepted_in_answer(fiche_chunks):
    chat = ScriptedChat(reply(reponse_courte="Votre père de 85 ans peut faire la démarche en mairie."))
    answer = answer_question("Mon père a 85 ans, que faire ?", search_fn=search_returning(results_with_text()),
                             chat_fn=chat, connect=FakeConn)
    assert answer.short_answer.startswith("Votre père de 85 ans")


def test_aided_person_and_original_question_reach_the_model():
    chat = ScriptedChat(reply())
    answer_question("Mon pere a 85 ans, quelles aides ?", aidant=True, search_fn=search_returning(RESULTS),
                    chat_fn=chat, connect=FakeConn)
    content = chat.calls[0]["messages"][1]["content"]
    assert content.startswith("Question : Mon pere a 85 ans, quelles aides ?")
    assert "« votre père » (masculin)" in content


def test_corrected_question_shown_only_when_different():
    def fake(question, k=5, connect=None, **kwargs):
        return Reformulation(question_corrigee="Ma mère, retraitée, peut-elle ?", requete_recherche="m",
                             pour_un_proche=True), list(RESULTS)
    chat = ScriptedChat(reply())
    answer_question("ma mere retraite peut elle ?", search_fn=fake, chat_fn=chat, connect=FakeConn)
    content = chat.calls[0]["messages"][1]["content"]
    assert "Question corrigée (orthographe) : Ma mère, retraitée, peut-elle ?" in content
    assert "« votre mère » (féminin)" in content
    chat2 = ScriptedChat(reply())
    ask(chat2)
    assert "Question corrigée" not in chat2.calls[0]["messages"][1]["content"]


def test_no_aided_person_line_outside_aidant_mode():
    chat = ScriptedChat(reply())
    answer_question("Mon fils veut un passeport", search_fn=search_returning(RESULTS), chat_fn=chat,
                    connect=FakeConn)
    assert "Personne aidée" not in chat.calls[0]["messages"][1]["content"]


def test_too_many_to_know_is_capped_and_long_short_answer_warned():
    body = reply(a_savoir=[{"texte": "Info A.", "source": "F1"}, {"texte": "Info B.", "source": "F1"}],
                 reponse_courte="Une. Deux. Trois.")
    answer = ask(ScriptedChat(body))
    assert len(answer.to_know) == answer_mod.MAX_TO_KNOW == 1
    assert any("a_savoir" in w for w in answer.warnings) and any("phrases" in w for w in answer.warnings)


def test_prompt_keeps_c4_rules():
    from agent_admin.agent.prompts import SYSTEM_PROMPT
    for rule in ("garde ses conditions", "N'affirme jamais qu'une personne a droit", "« C2S », pas « CSS »",
                 "2 à 4 étapes", "1 point « à savoir » au plus", "commence par « Si… »",
                 "n'écris jamais « votre proche »", "commence par un verbe", "seulement le cas général",
                 "Faites la demande d'enregistrement"):
        assert rule in SYSTEM_PROMPT, rule


def test_on_progress_is_called_once_after_the_search():  # J16 : messages d'étape de l'API web
    steps = []
    answer = ask(ScriptedChat(reply()), on_progress=steps.append)
    assert steps == ["redaction"] and answer.kind == "reponse"
