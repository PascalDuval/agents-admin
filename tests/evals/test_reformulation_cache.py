"""Tests du cache de reformulations (reformulation simulée, aucun appel réseau)."""

import json

from agent_admin.evals import reformulation_cache as cache_mod
from agent_admin.evals.reformulation_cache import ReformulationCache, cache_key
from agent_admin.index import reformulate as reformulate_module
from agent_admin.index.reformulate import Reformulation


def _fake_reformulate(calls: list[str]):
    def fake(question: str) -> Reformulation:
        calls.append(question)
        return Reformulation(question_corrigee=question.capitalize(), requete_recherche="mots clés",
                             pour_un_proche=True, titre_ideal="Titre", situation_personne="situation",
                             besoin_aidant="besoin")
    return fake


def test_second_call_is_read_from_cache(tmp_path):
    calls: list[str] = []
    cache = ReformulationCache(tmp_path / "r.json")
    cached = cache.wrap(_fake_reformulate(calls))
    first = cached("ma question")
    second = cached("ma question")
    assert calls == ["ma question"]
    assert second == first
    assert (cache.hits, cache.misses) == (1, 1)


def test_cache_survives_save_and_reload(tmp_path):
    path = tmp_path / "sous" / "r.json"
    calls: list[str] = []
    cache = ReformulationCache(path)
    cache.wrap(_fake_reformulate(calls))("question")
    cache.save()
    reloaded = ReformulationCache(path)
    result = reloaded.wrap(_fake_reformulate(calls))("question")
    assert calls == ["question"]
    assert result.titre_ideal == "Titre" and result.pour_un_proche is True


def test_brute_reformulation_is_not_stored(tmp_path):
    cache = ReformulationCache(tmp_path / "r.json")
    cached = cache.wrap(lambda q: Reformulation.raw(q))
    cached("question")
    cached("question")
    assert cache.data == {}
    assert cache.misses == 2


def test_key_changes_with_prompt(tmp_path, monkeypatch):
    before = cache_key("question")
    monkeypatch.setattr(reformulate_module, "SYSTEM_PROMPT", reformulate_module.SYSTEM_PROMPT + " modifié")
    assert cache_key("question") != before


def test_key_changes_with_model(monkeypatch):
    before = cache_key("question")
    monkeypatch.setattr(cache_mod.config, "MODEL_SMALL", "autre-modele")
    assert cache_key("question") != before


def test_file_is_plain_json(tmp_path):
    path = tmp_path / "r.json"
    cache = ReformulationCache(path)
    cache.wrap(_fake_reformulate([]))("question")
    cache.save()
    data = json.loads(path.read_text(encoding="utf-8"))
    (entry,) = data.values()
    assert set(entry) == set(cache_mod.CACHED_FIELDS)


def test_key_changes_with_reformulation_version(monkeypatch):
    before = cache_key("question")
    monkeypatch.setattr(reformulate_module, "PROMPT_VERSION", "R99")
    assert cache_key("question") != before
