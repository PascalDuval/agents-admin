"""Tests de la reformulation (client Mistral simulé)."""

import json

import pytest

from agent_admin import config, llm
from agent_admin.index.reformulate import Reformulation, reformulate


def fake_chat(monkeypatch, reply=None, error=None):
    calls = []

    def fake(messages, model=None, json_mode=False, temperature=None, seed=None):
        calls.append({"messages": messages, "model": model, "json_mode": json_mode, "seed": seed})
        if error:
            raise error
        return reply

    monkeypatch.setattr(llm, "chat", fake)
    return calls


def test_valid_json_is_read(monkeypatch):
    reply = json.dumps({"question_corrigee": "Ma mère a 80 ans, a-t-elle droit à une aide au logement ?",
                        "requete_recherche": "aide au logement personne âgée APL ALS",
                        "pour_un_proche": True})
    calls = fake_chat(monkeypatch, reply)
    result = reformulate("Ma mère a 80 ans, a t elle droit a une aide pour son loyer ?")
    assert result == Reformulation("Ma mère a 80 ans, a-t-elle droit à une aide au logement ?",
                                   "aide au logement personne âgée APL ALS", True, brute=False)
    assert calls[0]["model"] == config.MODEL_SMALL and calls[0]["json_mode"] is True


@pytest.mark.parametrize("reply", [
    "pas du json",
    "[1, 2]",
    json.dumps({"question_corrigee": "", "requete_recherche": "q"}),
])
def test_invalid_json_falls_back_to_raw_question(monkeypatch, reply):
    fake_chat(monkeypatch, reply)
    assert reformulate("  ma question  ") == Reformulation.raw("ma question")


@pytest.mark.parametrize("reply", [
    json.dumps({"question_corrigee": "Ma question ?"}),  # champ manquant
    json.dumps({"question_corrigee": "Ma question ?", "requete_recherche": "", "pour_un_proche": False}),
    json.dumps({"question_corrigee": "Ma question ?", "requete_recherche": "q", "pour_un_proche": "oui"}),
])
def test_invalid_reply_with_corrected_question_falls_back_to_it(monkeypatch, reply):
    fake_chat(monkeypatch, reply)
    assert reformulate("  ma qestion  ") == Reformulation.raw("Ma question ?")


def test_network_error_falls_back_to_raw_question(monkeypatch):
    fake_chat(monkeypatch, error=ConnectionError("coupure"))
    result = reformulate("bruit la nuit")
    assert result.brute is True
    assert result.question_corrigee == result.requete_recherche == "bruit la nuit"
    assert result.pour_un_proche is False


def test_empty_question_makes_no_call(monkeypatch):
    calls = fake_chat(monkeypatch, "{}")
    assert reformulate("   ").brute is True
    assert calls == []


def test_new_optional_fields_present(monkeypatch):
    reply = json.dumps({
        "question_corrigee": "Ma mère ne peut pas se déplacer, comment lui faire faire une demande de handicap ?",
        "requete_recherche": "reconnaissance handicap mobilité réduite MDPH",
        "pour_un_proche": True,
        "titre_ideal": "Demander la reconnaissance du handicap",
        "situation_personne": "personne mobilité réduite déplacement difficile",
        "besoin_aidant": "aidant aider personne",
    })
    fake_chat(monkeypatch, reply)
    result = reformulate("Ma mère ne peut pas se déplacer, comment lui faire faire une demande de handicap ?")
    assert result.titre_ideal == "Demander la reconnaissance du handicap"
    assert result.situation_personne == "personne mobilité réduite déplacement difficile"
    assert result.besoin_aidant == "aidant aider personne"


def test_new_optional_fields_absent_default_to_empty(monkeypatch):
    reply = json.dumps({
        "question_corrigee": "Ma question ?",
        "requete_recherche": "mots clés",
        "pour_un_proche": False,
    })
    fake_chat(monkeypatch, reply)
    result = reformulate("Ma question ?")
    assert result.titre_ideal == ""
    assert result.situation_personne == ""
    assert result.besoin_aidant == ""


def test_new_optional_fields_invalid_default_to_empty(monkeypatch):
    reply = json.dumps({
        "question_corrigee": "Ma question ?",
        "requete_recherche": "mots clés",
        "pour_un_proche": False,
        "titre_ideal": 123,  # nombre au lieu de string
        "situation_personne": None,  # null au lieu de string
        "besoin_aidant": ["liste"],  # liste au lieu de string
    })
    fake_chat(monkeypatch, reply)
    result = reformulate("Ma question ?")
    assert result.titre_ideal == ""
    assert result.situation_personne == ""
    assert result.besoin_aidant == ""


def test_invalid_reply_is_retried_once(monkeypatch):
    replies = [json.dumps({"question_corrigee": "Q ?"}),
               json.dumps({"question_corrigee": "Q ?", "requete_recherche": "mots", "pour_un_proche": False})]
    calls = []

    def fake(messages, model=None, json_mode=False, temperature=None, seed=None):
        calls.append(1)
        return replies.pop(0)

    monkeypatch.setattr(llm, "chat", fake)
    result = reformulate("q")
    assert result.brute is False and result.requete_recherche == "mots"
    assert len(calls) == 2


def test_two_failures_fall_back_after_exactly_two_calls(monkeypatch):
    calls = fake_chat(monkeypatch, error=ConnectionError("coupure"))
    assert reformulate("bruit la nuit").brute is True
    assert len(calls) == 2


def test_prompt_r3_keeps_decisive_circumstances_and_official_terms():
    """J23 (R3) : la requête garde les circonstances qui changent la démarche et le terme officiel des fiches."""
    from agent_admin.index import reformulate as module
    assert module.PROMPT_VERSION == "R3"
    for rule in ("Garder les circonstances décisives", "ne peut pas se déplacer", "enfant gravement malade",
                 "Mettre le mot courant et le terme officiel", "versé à tort indu"):
        assert rule in module.SYSTEM_PROMPT, rule
