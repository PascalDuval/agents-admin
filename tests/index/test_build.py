"""Tests unitaires de la commande build (sans réseau ni base)."""

from agent_admin.index.build import estimate_cost, plan_changes, summarize_chunks
from agent_admin.index.models import Chunk, text_hash


def chunk(cid: str, texte: str, kind: str = "chapitre") -> Chunk:
    return Chunk(id=cid, fiche_id=cid.split("#")[0], ordre=int(cid.split("#")[1]), type=kind,
                 chemin="T", texte=texte, nb_mots=len(texte.split()), hash=text_hash(texte))


def test_plan_changes_classifies_chunks():
    chunks = [chunk("F1#0001", "inchangé"), chunk("F1#0002", "nouveau texte"), chunk("F1#0003", "créé")]
    existing = {"F1#0001": text_hash("inchangé"), "F1#0002": text_hash("ancien texte"), "F1#0004": "x"}
    plan = plan_changes(chunks, existing)
    assert [c.id for c in plan.unchanged] == ["F1#0001"]
    assert [c.id for c in plan.modified] == ["F1#0002"]
    assert [c.id for c in plan.created] == ["F1#0003"]
    assert plan.deleted_ids == ["F1#0004"]


def test_plan_changes_second_run_is_all_unchanged():
    chunks = [chunk("F1#0001", "a"), chunk("F1#0002", "b")]
    plan = plan_changes(chunks, {c.id: c.hash for c in chunks})
    assert len(plan.unchanged) == 2 and not (plan.created or plan.modified or plan.deleted_ids)


def test_summarize_chunks():
    rows = summarize_chunks([chunk("F1#0001", "a b c", "resume"), chunk("F1#0002", "a b"),
                             chunk("F1#0003", "a b c d")])
    assert rows == [("chapitre", 2, 3, 4), ("resume", 1, 3, 3)]


def test_estimate_cost():
    assert estimate_cost(1_000_000) == 0.10
    assert estimate_cost(0) == 0
