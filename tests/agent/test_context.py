"""Tests du contexte envoyé au modèle (aucun appel réseau)."""

from datetime import date

from agent_admin.agent.context import (
    LARGE_FICHE_WORDS,
    FicheMaterial,
    build_context,
    header,
    main_fiche_chunks,
)
from agent_admin.index.models import Chunk, SearchResult


def chunk(fiche: str, ordre: int, type_: str, chemin: str, nb_mots: int, cid: str | None = None) -> Chunk:
    text = f"{chemin}\n" + " ".join(f"mot{ordre}" for _ in range(nb_mots))
    return Chunk(id=cid or f"{fiche}#{ordre:04d}", fiche_id=fiche, ordre=ordre, type=type_, chemin=chemin,
                 texte=text, nb_mots=nb_mots, hash="h")


def result(fiche: str, extraits: list[Chunk], titre: str | None = None) -> SearchResult:
    return SearchResult(fiche_id=fiche, titre=titre or f"Titre {fiche}", url=f"https://x/{fiche}",
                        date_maj=date(2025, 3, 7), score=1.0, extraits=extraits)


def test_header_format():
    assert header(result("F1234", [], titre="Carte")) == "[F1234] Carte — mise à jour le 07/03/2025"


def test_small_main_fiche_is_fully_included_in_order():
    chunks = [chunk("F1", 2, "chapitre", "Démarche", 100), chunk("F1", 1, "resume", "Résumé", 50)]
    material = FicheMaterial(result("F1", [chunks[0]]), "chapô", chunks)
    assert [c.ordre for c in main_fiche_chunks(material)] == [1, 2]


def test_large_main_fiche_keeps_summary_extracts_and_key_headings_within_limit():
    summary = chunk("F1", 1, "resume", "Résumé", 200)
    extract = chunk("F1", 5, "chapitre", "Autre partie", 900)
    key = chunk("F1", 7, "chapitre", "Pièces à fournir", 900)
    noise = [chunk("F1", i, "chapitre", f"Infographie {i}", 800) for i in range(2, 5)]
    chunks = [summary, *noise[:1], extract, noise[1], key, noise[2]]
    kept = main_fiche_chunks(FicheMaterial(result("F1", [extract]), "", chunks))
    kept_ids = [c.id for c in kept]
    assert summary.id in kept_ids and extract.id in kept_ids and key.id in kept_ids
    assert sum(c.nb_mots for c in kept) <= LARGE_FICHE_WORDS
    assert kept_ids == sorted(kept_ids, key=lambda i: next(c.ordre for c in chunks if c.id == i))


def test_budget_drops_last_fiches_first_and_keeps_fiche_one():
    big = [chunk("F1", 1, "resume", "Résumé", 2000), chunk("F1", 2, "chapitre", "Démarche", 400)]
    materials = [FicheMaterial(result("F1", [big[0]]), "", big)]
    for n in range(2, 6):
        extracts = [chunk(f"F{n}", 1, "resume", "Résumé", 1500, cid=f"F{n}#1")]
        materials.append(FicheMaterial(result(f"F{n}", extracts), "chapô", []))
    ctx = build_context(materials, budget=5000)
    assert ctx.fiche_ids[0] == "F1"
    assert ctx.fiche_ids == ["F1", "F2"]
    assert "[F1] Titre F1" in ctx.text and "[F5]" not in ctx.text


def test_other_fiches_show_description_and_at_most_three_extracts():
    extracts = [chunk("F2", i, "chapitre", f"Partie {i}", 10, cid=f"F2#{i}") for i in range(1, 6)]
    materials = [FicheMaterial(result("F1", []), "", []), FicheMaterial(result("F2", extracts), "Un chapô.", [])]
    ctx = build_context(materials)
    block = ctx.text.split("\n\n---\n\n")[1]
    assert block.startswith("[F2] Titre F2 — mise à jour le 07/03/2025")
    assert "Description : Un chapô." in block
    assert block.count("Partie") == 3


def test_no_material_gives_empty_context():
    ctx = build_context([])
    assert ctx.text == "" and ctx.fiche_ids == []
