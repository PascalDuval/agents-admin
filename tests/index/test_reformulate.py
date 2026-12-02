"""Tests de la reformulation (client Mistral simulé)."""

import json

import pytest

from agent_admin import config, llm
from agent_admin.index.reformulate import Reformulation, reformulate


def fake_chat(monkeypatch, reply=None, error=None):
    calls = []

    def fake(messages, model=None, json_mode=False, temperature=None):
        calls.append({"messages": messages, "model": model, "json_mode": json_mode})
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
    json.dumps({"question_corrigee": "Q ?"}),  # champ manquant
    json.dumps({"question_corrigee": "Q ?", "requete_recherche": "", "pour_un_proche": False}),
    json.dumps({"question_corrigee": "Q ?", "requete_recherche": "q", "pour_un_proche": "oui"}),
])
def test_invalid_json_falls_back_to_raw_question(monkeypatch, reply):
    fake_chat(monkeypatch, reply)
    assert reformulate("  ma question  ") == Reformulation.raw("ma question")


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
