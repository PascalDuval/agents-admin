"""Tests de la recherche : fusion RRF, regroupement par fiche, orchestration (sans réseau ni base)."""

from datetime import date

import pytest

from agent_admin.index import search as search_mod
from agent_admin.index.models import Chunk
from agent_admin.index.reformulate import Reformulation
from agent_admin.index.search import SearchOptions, group_by_fiche, or_query, rrf


# 6. RRF
def test_rrf_item_in_both_lists_beats_item_in_one():
    ranked = rrf([["a", "b", "c"], ["c", "d"]])
    ids = [item for item, _ in ranked]
    assert ids[0] == "c"  # 3e + 1er > 1er seul
    assert set(ids) == {"a", "b", "c", "d"}


def test_rrf_exact_scores():
    scores = dict(rrf([["a", "b"], ["b"]], k=60))
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)


def test_rrf_empty_lists():
    assert rrf([[], []]) == []
    assert [i for i, _ in rrf([["x", "y"], []])] == ["x", "y"]


# 7. Regroupement
def test_group_max_three_extracts_and_k_fiches_sorted():
    ranked = [(f"F1#{i}", 1.0 - i / 100) for i in range(5)]  # 5 morceaux de F1, les meilleurs
    ranked += [("F2#1", 0.5), ("F3#1", 0.7), ("F4#1", 0.6), ("F5#1", 0.4), ("F6#1", 0.3), ("F7#1", 0.2)]
    fiche_of = {cid: cid.split("#")[0] for cid, _ in ranked}
    groups = group_by_fiche(ranked, fiche_of, k=5)
    assert [g[0] for g in groups] == ["F1", "F3", "F4", "F2", "F5"]
    assert groups[0][2] == ["F1#0", "F1#1", "F1#2"]
    assert all(len(extracts) <= 3 for _, _, extracts in groups)
    assert [g[1] for g in groups] == sorted([g[1] for g in groups], reverse=True)


def test_group_fiche_score_is_best_chunk_score():
    groups = group_by_fiche([("F1#2", 0.2), ("F1#1", 0.9)], {"F1#1": "F1", "F1#2": "F1"})
    assert groups == [("F1", 0.9, ["F1#1", "F1#2"])]


def test_search_options_from_names():
    assert SearchOptions.from_names("rerank") == SearchOptions(rerank=True, titre_ideal=False)
    assert SearchOptions.from_names("rerank,titre_ideal") == SearchOptions(rerank=True, titre_ideal=True)
    assert SearchOptions.from_names("aucune") == SearchOptions(rerank=False, titre_ideal=False)
    assert SearchOptions.from_names("") == SearchOptions(rerank=False, titre_ideal=False)
    assert SearchOptions() == SearchOptions(rerank=True, titre_ideal=False)


def test_search_options_unknown_name_is_an_error():
    with pytest.raises(ValueError, match="option inconnue : poids_titre"):
        SearchOptions.from_names("rerank,poids_titre")
    assert or_query("troubles voisinage tapage nocturne") == "troubles or voisinage or tapage or nocturne"
    assert or_query('  "APL"  or - ') == "APL"
    assert or_query("") == ""


# Orchestration
class FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_search_uses_corrected_question_for_vectors_and_keywords_for_fulltext(monkeypatch):
    seen = {}
    reformulation = Reformulation("Mon voisin fait du bruit la nuit, que faire ?",
                                  "troubles voisinage tapage nocturne", False)

    def fake_embed(texts):
        seen["embed"] = list(texts)
        return [[0.1] * 1024]

    monkeypatch.setattr(search_mod, "fulltext_search",
                        lambda conn, kw, limit=30: seen.setdefault("fulltext", kw) and ["F76#0002", "F2#0001"])
    monkeypatch.setattr(search_mod, "vector_search", lambda conn, emb, limit=30: ["F2#0001", "F3#0001"])
    monkeypatch.setattr(search_mod, "load_chunks", lambda conn, ids: {
        cid: Chunk(cid, cid.split("#")[0], 1, "chapitre", "T", "texte", 1, "h") for cid in ids})
    monkeypatch.setattr(search_mod, "load_fiches", lambda conn, ids: {
        fid: (f"Titre {fid}", f"https://x/{fid}", date(2026, 1, 1)) for fid in ids})

    result_reformulation, results = search_mod.search(
        "mon voisin fai du bruit la nuit", connect=FakeConn, reformulate_fn=lambda q: reformulation,
        embed_fn=fake_embed, options=SearchOptions(rerank=False),
    )
    assert result_reformulation is reformulation
    assert seen["embed"] == ["Mon voisin fait du bruit la nuit, que faire ?"]
    assert seen["fulltext"] == "troubles voisinage tapage nocturne"
    assert results[0].fiche_id == "F2"  # présent dans les deux listes
    assert {r.fiche_id for r in results} == {"F2", "F76", "F3"}
    assert results[0].titre == "Titre F2" and results[0].extraits[0].id == "F2#0001"


def test_search_rerank_reorders_top_k_from_pool_of_twenty(monkeypatch):
    reformulation = Reformulation("Question ?", "mots clés", False)
    pool_sizes = []

    def fake_rerank(reform, results):
        pool_sizes.append(len(results))
        return [r.fiche_id for r in reversed(results)], True

    monkeypatch.setattr(search_mod, "fulltext_search", lambda conn, kw, limit=30: ["F1#1", "F2#1", "F3#1", "F4#1", "F5#1", "F6#1", "F7#1"])
    monkeypatch.setattr(search_mod, "vector_search", lambda conn, emb, limit=30: [])
    monkeypatch.setattr(search_mod, "load_chunks", lambda conn, ids: {
        cid: Chunk(cid, cid.split("#")[0], 1, "chapitre", "T", "texte", 1, "h") for cid in ids})
    monkeypatch.setattr(search_mod, "load_fiches", lambda conn, ids: {
        fid: (f"Titre {fid}", f"https://x/{fid}", date(2026, 1, 1)) for fid in ids})
    monkeypatch.setattr(search_mod.rerank_mod, "rerank", fake_rerank)

    result_reformulation, results = search_mod.search(
        "question", connect=FakeConn, reformulate_fn=lambda q: reformulation,
        embed_fn=lambda texts: [[0.1] * 1024], k=5, options=SearchOptions(rerank=True),
    )
    assert pool_sizes == [7]
    assert [r.fiche_id for r in results] == ["F7", "F6", "F5", "F4", "F3"]
    assert result_reformulation.aucune_pertinente is True


def test_titre_ideal_option_adds_a_second_vector_search_in_one_embedding_call(monkeypatch):
    reformulation = Reformulation("Ma mère peut-elle avoir une mutuelle gratuite ?", "mutuelle gratuite", True,
                                  titre_ideal="Complémentaire santé solidaire")
    embed_calls, vector_calls = [], []

    def fake_embed(texts):
        embed_calls.append(list(texts))
        return [[float(i)] * 1024 for i, _ in enumerate(texts)]

    def fake_vector(conn, emb, limit=30):
        vector_calls.append(emb[0])
        return ["F20314#1"] if emb[0] == 0.0 else ["F10027#1"]

    monkeypatch.setattr(search_mod, "fulltext_search", lambda conn, kw, limit=30: ["F20314#1"])
    monkeypatch.setattr(search_mod, "vector_search", fake_vector)
    monkeypatch.setattr(search_mod, "load_chunks", lambda conn, ids: {
        cid: Chunk(cid, cid.split("#")[0], 1, "chapitre", "T", "texte", 1, "h") for cid in ids})
    monkeypatch.setattr(search_mod, "load_fiches", lambda conn, ids: {
        fid: (f"Titre {fid}", f"https://x/{fid}", date(2026, 1, 1)) for fid in ids})

    _, results = search_mod.search("q", connect=FakeConn, reformulate_fn=lambda q: reformulation,
                                   embed_fn=fake_embed, options=SearchOptions(rerank=False, titre_ideal=True))
    assert embed_calls == [["Ma mère peut-elle avoir une mutuelle gratuite ?", "Complémentaire santé solidaire"]]
    assert vector_calls == [0.0, 1.0]
    assert [r.fiche_id for r in results] == ["F20314", "F10027"]

    embed_calls.clear()
    search_mod.search("q", connect=FakeConn, reformulate_fn=lambda q: reformulation, embed_fn=fake_embed,
                      options=SearchOptions(rerank=False, titre_ideal=False))
    assert embed_calls == [["Ma mère peut-elle avoir une mutuelle gratuite ?"]]


def test_titre_ideal_option_without_title_keeps_one_vector_search(monkeypatch):
    reformulation = Reformulation("Question ?", "mots", False, titre_ideal="")
    embed_calls = []
    monkeypatch.setattr(search_mod, "fulltext_search", lambda conn, kw, limit=30: ["F1#1"])
    monkeypatch.setattr(search_mod, "vector_search", lambda conn, emb, limit=30: [])
    monkeypatch.setattr(search_mod, "load_chunks", lambda conn, ids: {
        cid: Chunk(cid, cid.split("#")[0], 1, "chapitre", "T", "texte", 1, "h") for cid in ids})
    monkeypatch.setattr(search_mod, "load_fiches", lambda conn, ids: {
        fid: (f"Titre {fid}", f"https://x/{fid}", date(2026, 1, 1)) for fid in ids})
    search_mod.search("q", connect=FakeConn, reformulate_fn=lambda q: reformulation,
                      embed_fn=lambda texts: embed_calls.append(list(texts)) or [[0.1] * 1024],
                      options=SearchOptions(rerank=False, titre_ideal=True))
    assert embed_calls == [["Question ?"]]


def test_question_brute_option_adds_raw_vector_and_fulltext_searches(monkeypatch):
    reformulation = Reformulation("Ma mère peut-elle avoir une mutuelle gratuite ?", "mutuelle aide santé", True)
    embed_calls, fulltext_calls = [], []

    def fake_embed(texts):
        embed_calls.append(list(texts))
        return [[float(i)] * 1024 for i, _ in enumerate(texts)]

    def fake_fulltext(conn, keywords, limit=30):
        fulltext_calls.append(keywords)
        return ["F10027#1"] if "gratuite" in keywords else ["F20314#1"]

    monkeypatch.setattr(search_mod, "fulltext_search", fake_fulltext)
    monkeypatch.setattr(search_mod, "vector_search", lambda conn, emb, limit=30: ["F20314#1"])
    monkeypatch.setattr(search_mod, "load_chunks", lambda conn, ids: {
        cid: Chunk(cid, cid.split("#")[0], 1, "chapitre", "T", "texte", 1, "h") for cid in ids})
    monkeypatch.setattr(search_mod, "load_fiches", lambda conn, ids: {
        fid: (f"Titre {fid}", f"https://x/{fid}", date(2026, 1, 1)) for fid in ids})

    raw = "ma mere peut elle avoir une mutuelle gratuite"
    _, results = search_mod.search(raw, connect=FakeConn, reformulate_fn=lambda q: reformulation,
                                   embed_fn=fake_embed, options=SearchOptions(rerank=False, question_brute=True))
    assert embed_calls == [["Ma mère peut-elle avoir une mutuelle gratuite ?", raw]]  # un seul appel
    assert fulltext_calls == ["mutuelle aide santé", raw]
    assert {r.fiche_id for r in results} == {"F20314", "F10027"}

    embed_calls.clear(), fulltext_calls.clear()
    search_mod.search(raw, connect=FakeConn, reformulate_fn=lambda q: reformulation, embed_fn=fake_embed,
                      options=SearchOptions(rerank=False))
    assert embed_calls == [["Ma mère peut-elle avoir une mutuelle gratuite ?"]] and fulltext_calls == ["mutuelle aide santé"]

    embed_calls.clear(), fulltext_calls.clear()  # repli sur la question brute : pas de doublon
    search_mod.search(raw, connect=FakeConn, reformulate_fn=Reformulation.raw, embed_fn=fake_embed,
                      options=SearchOptions(rerank=False, question_brute=True))
    assert embed_calls == [[raw]] and fulltext_calls == [raw]
