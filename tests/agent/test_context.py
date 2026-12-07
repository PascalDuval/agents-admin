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


# --- J15 : fiche « Comment faire si » dans l'ordre, fiche n° 2 développée -------------------

def test_long_guide_fiche_keeps_first_steps_in_order_instead_of_key_headings():
    summary = chunk("F16507", 1, "resume", "Un proche est décédé", 200)
    first_steps = [chunk("F16507", i, "chapitre", f"Faire constater le décès {i}", 600) for i in (2, 3)]
    later = [chunk("F16507", i, "chapitre", "Démarche auprès de la banque", 1200) for i in (4, 5)]
    chunks = [summary, *first_steps, *later]
    guide = FicheMaterial(result("F16507", []), "", chunks, fiche_type="Fiche Comment faire si conditionné")
    assert [c.ordre for c in main_fiche_chunks(guide)] == [1, 2, 3]  # 200 + 600 + 600, puis plafond
    other = FicheMaterial(result("F16507", []), "", chunks, fiche_type="Fiche d'information")
    assert [c.ordre for c in main_fiche_chunks(other)] == [1, 4]  # chapitres clés (« Démarche »), plafond


def test_second_fiche_is_developed_when_budget_allows_otherwise_summarized():
    from agent_admin.agent.context import SECOND_FICHE_WORDS
    first = FicheMaterial(result("F1", []), "", [chunk("F1", 1, "resume", "Résumé", 300)])
    second_chunks = [chunk("F2", 1, "resume", "Résumé F2", 100), chunk("F2", 2, "chapitre", "Délai", 200)]
    second = FicheMaterial(result("F2", [second_chunks[0]]), "chapô", second_chunks)
    third = FicheMaterial(result("F3", [chunk("F3", 1, "resume", "Résumé F3", 50)]), "", [])
    context = build_context([first, second, third])
    assert "mot2 mot2" in context.blocks["F2"] and "Description" not in context.blocks["F2"]
    assert context.fiche_ids == ["F1", "F2", "F3"]

    tight = build_context([first, second, third], budget=500)  # pas la place : fiche n° 2 résumée
    assert "Description : chapô" in tight.blocks["F2"] and "mot2" not in tight.blocks["F2"]
    big = FicheMaterial(result("F2", []), "", [chunk("F2", i, "chapitre", "Délai", 500) for i in range(1, 6)])
    assert len(build_context([first, big]).blocks["F2"].split()) <= SECOND_FICHE_WORDS + 20
