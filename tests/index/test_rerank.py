"""Tests du reclassement avec Mistral Small (client simulé)."""

import json
from datetime import date

import pytest

from agent_admin import config, llm
from agent_admin.index import rerank as rerank_mod
from agent_admin.index.models import Chunk, SearchResult
from agent_admin.index.reformulate import Reformulation


def fake_llm_chat(monkeypatch, reply=None, error=None):
    calls = []

    def fake(messages, model=None, json_mode=False, temperature=None, timeout=None, seed=None):
        calls.append({
            "messages": messages,
            "model": model,
            "json_mode": json_mode,
            "temperature": temperature,
            "timeout": timeout,
            "seed": seed,
        })
        if error:
            raise error
        return reply

    monkeypatch.setattr(llm, "chat", fake)
    return calls


def make_result(fiche_id, titre, texte="contenu"):
    """Helper : créer un SearchResult."""
    return SearchResult(
        fiche_id=fiche_id,
        titre=titre,
        url=f"https://test/{fiche_id}",
        date_maj=date(2026, 1, 1),
        score=0.9,
        extraits=[Chunk(id=f"{fiche_id}#1", fiche_id=fiche_id, ordre=1, type="resume",
                        chemin="Test", texte=texte, nb_mots=10, hash="abc")],
    )


def test_rerank_valid_response(monkeypatch):
    reply = json.dumps({"classement": ["F2", "F1", "F3"], "aucune_pertinente": False})
    fake_llm_chat(monkeypatch, reply)

    reformulation = Reformulation("Question ?", "keywords", False)
    results = [make_result("F1", "Titre 1"), make_result("F2", "Titre 2"), make_result("F3", "Titre 3")]

    classement, aucune_pert = rerank_mod.rerank(reformulation, results)
    assert classement == ["F2", "F1", "F3"]
    assert aucune_pert is False


def test_rerank_handles_unknown_ids(monkeypatch):
    reply = json.dumps({"classement": ["F2", "FXX", "F1"], "aucune_pertinente": False})
    fake_llm_chat(monkeypatch, reply)

    reformulation = Reformulation("Q?", "kw")
    results = [make_result("F1", "T1"), make_result("F2", "T2")]

    classement, _ = rerank_mod.rerank(reformulation, results)
    # FXX est ignoré, F1 complété
    assert "FXX" not in classement
    assert set(classement) == {"F1", "F2"}


def test_rerank_removes_duplicates(monkeypatch):
    reply = json.dumps({"classement": ["F1", "F2", "F1"], "aucune_pertinente": False})
    fake_llm_chat(monkeypatch, reply)

    reformulation = Reformulation("Q?", "kw")
    results = [make_result("F1", "T1"), make_result("F2", "T2")]

    classement, _ = rerank_mod.rerank(reformulation, results)
    assert classement == ["F1", "F2"]  # F1 en doublon supprimé


def test_rerank_fallback_on_invalid_json(monkeypatch):
    fake_llm_chat(monkeypatch, "pas du json")

    reformulation = Reformulation("Q?", "kw")
    results = [make_result("F1", "T1"), make_result("F2", "T2")]

    classement, aucune_pert = rerank_mod.rerank(reformulation, results)
    assert classement == ["F1", "F2"]  # ordre d'origine
    assert aucune_pert is None


def test_rerank_fallback_on_timeout(monkeypatch):
    fake_llm_chat(monkeypatch, error=TimeoutError("délai"))

    reformulation = Reformulation("Q?", "kw")
    results = [make_result("F1", "T1"), make_result("F2", "T2")]

    classement, aucuna_pert = rerank_mod.rerank(reformulation, results)
    assert classement == ["F1", "F2"]  # ordre d'origine
    assert aucuna_pert is None


def test_rerank_completes_missing_fiches(monkeypatch):
    # Modèle ne retourne que 2 fiches sur 3
    reply = json.dumps({"classement": ["F2", "F1"], "aucune_pertinente": False})
    fake_llm_chat(monkeypatch, reply)

    reformulation = Reformulation("Q?", "kw")
    results = [make_result("F1", "T1"), make_result("F2", "T2"), make_result("F3", "T3")]

    classement, _ = rerank_mod.rerank(reformulation, results)
    assert classement == ["F2", "F1", "F3"]  # F3 ajoutée à la fin


def test_rerank_uses_correct_model_and_params(monkeypatch):
    reply = json.dumps({"classement": [], "aucune_pertinente": False})
    calls = fake_llm_chat(monkeypatch, reply)

    reformulation = Reformulation("Q?", "kw", pour_un_proche=True)
    results = [make_result("F1", "T1")]

    rerank_mod.rerank(reformulation, results)

    assert len(calls) == 1
    assert calls[0]["model"] == config.MODEL_SMALL
    assert calls[0]["json_mode"] is True
    assert calls[0]["temperature"] == 0.0


def test_rerank_empty_input(monkeypatch):
    fake_llm_chat(monkeypatch, "{}")

    reformulation = Reformulation("Q?", "kw")
    classement, aucuna_pert = rerank_mod.rerank(reformulation, [])
    assert classement == []
    assert aucuna_pert is None
