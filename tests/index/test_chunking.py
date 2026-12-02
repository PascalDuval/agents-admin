"""Tests du découpage des fiches en morceaux (sans réseau ni base)."""

from pathlib import Path
from typing import Any

import pytest

from agent_admin.index.chunking import (
    MAX_TOKENS,
    PATH_SEPARATOR,
    SMALL_WORDS,
    chunk_fiche,
    count_words,
    estimate_tokens,
    split_paragraphs,
)
from agent_admin.index.models import text_hash
from agent_admin.ingestion.parse import parse_fiche

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "xml"


def load_fixture(name: str) -> dict[str, Any]:
    fiche = parse_fiche((FIXTURES / name).read_bytes(), name)
    assert fiche is not None
    return fiche.to_dict()


@pytest.fixture(scope="module")
def f1341() -> dict[str, Any]:
    return load_fixture("F1341.xml")


def words(n: int, prefix: str = "mot") -> str:
    return " ".join(f"{prefix}{i}" for i in range(n))


def make_fiche(corps: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    fiche = {
        "id": "F99", "type": "Fiche d'information conditionnée", "titre": "Fiche test",
        "url": "https://exemple.test/F99", "date_maj": "2026-01-01", "description": "Description de test.",
        "source": {"fichier": "F99.xml"}, "avertissements": [], "services_en_ligne": [], "references": [],
        "corps": corps,
    }
    fiche.update(extra)
    return fiche


def node(kind: str, titre: str | None = None, texte: str = "", enfants: list | None = None,
         condition: str | None = None) -> dict[str, Any]:
    return {"type": kind, "titre": titre, "texte": texte, "condition": condition, "enfants": enfants or []}


# 1. F1341 : un résumé, onglets distincts, format de l'en-tête
def test_f1341_has_exactly_one_resume_first(f1341):
    chunks = chunk_fiche(f1341)
    assert [c.type for c in chunks].count("resume") == 1
    assert chunks[0].type == "resume"
    assert chunks[0].chemin == f1341["titre"]


def test_f1341_tabs_give_distinct_chunks(f1341):
    chunks = chunk_fiche(f1341)
    france = [c for c in chunks if f"{PATH_SEPARATOR}En France" in c.chemin]
    abroad = [c for c in chunks if f"{PATH_SEPARATOR}À l'étranger" in c.chemin]
    assert france and abroad
    assert len({c.hash for c in chunks}) == len(chunks)  # même contenu, en-têtes différents


def test_header_format_title_situation_chapter(f1341):
    chunks = chunk_fiche(f1341)
    chunk = next(c for c in chunks if "Préparer les documents à présenter" in c.chemin)
    parts = chunk.chemin.split(PATH_SEPARATOR)
    assert parts[0] == f1341["titre"]
    assert parts[1] in {"En France", "À l'étranger"}
    assert parts[2] == "Préparer les documents à présenter"
    assert chunk.texte.startswith(chunk.chemin + "\n")


def test_condition_added_in_parentheses():
    fiche = make_fiche([node("situation", "Caf", condition="Vous relevez du régime général", enfants=[
        node("chapitre", "Conditions", texte=words(60))])])
    body = chunk_fiche(fiche)[1]
    assert body.chemin == "Fiche test > Caf (Vous relevez du régime général) > Conditions"


# 2. Chapitre long découpé par cas ; plafond respecté
def test_long_chapter_split_by_cases():
    cases = [node("cas", f"Cas {i}", texte=words(250, f"c{i}_")) for i in range(4)]
    fiche = make_fiche([node("texte", enfants=[node("chapitre", "Long chapitre", texte=words(50), enfants=cases)])])
    chunks = chunk_fiche(fiche)[1:]
    assert [c.type for c in chunks].count("cas") == 4
    assert all(c.chemin.startswith("Fiche test > Long chapitre") for c in chunks)
    assert {c.chemin.split(PATH_SEPARATOR)[-1] for c in chunks if c.type == "cas"} == {f"Cas {i}" for i in range(4)}


def test_long_chapter_without_cases_split_by_paragraphs():
    text = "\n".join(words(100, f"p{i}_") for i in range(15))
    fiche = make_fiche([node("texte", enfants=[node("chapitre", "Très long", texte=text)])])
    chunks = chunk_fiche(fiche)[1:]
    assert len(chunks) > 1
    assert {c.type for c in chunks} == {"paragraphe"}


def test_no_chunk_exceeds_token_cap():
    giant_line = words(5000)
    fiche = make_fiche([node("texte", enfants=[node("chapitre", "Énorme", texte=giant_line)])])
    for chunk in chunk_fiche(fiche):
        assert estimate_tokens(chunk.texte) <= MAX_TOKENS


def test_f1341_respects_cap(f1341):
    assert all(estimate_tokens(c.texte) <= MAX_TOKENS for c in chunk_fiche(f1341))


# 3. Question-réponse courte : un seul morceau qr (+ résumé)
def test_short_question_answer_is_one_qr_chunk():
    fiche = load_fixture("F11601.xml")
    chunks = chunk_fiche(fiche)
    assert [c.type for c in chunks] == ["resume", "qr"]


# 4. Petits morceaux fusionnés ; identifiants continus et stables
def test_small_chunks_are_merged_with_sibling():
    fiche = make_fiche([node("texte", enfants=[
        node("chapitre", "Grand", texte=words(200)),
        node("chapitre", "Petit", texte=words(10)),
    ])])
    chunks = chunk_fiche(fiche)
    assert len(chunks) == 2  # résumé + un morceau fusionné
    assert "Petit" in chunks[1].texte and "Grand" in chunks[1].texte


def test_merged_header_lists_titles_with_slash():
    fiche = make_fiche([node("situation", "En France", enfants=[
        node("chapitre", "Choisir le lieu", texte=words(120)),
        node("chapitre", "Vous rendre au lieu", texte=words(20)),
        node("chapitre", "Suivre l'avancement", texte=words(80)),
    ])])
    merged = next(c for c in chunk_fiche(fiche) if "Vous rendre au lieu" in c.chemin)
    assert merged.chemin == "Fiche test > En France > Vous rendre au lieu / Suivre l'avancement"
    assert merged.texte.startswith(merged.chemin + "\n")


def test_merged_header_three_elements():
    fiche = make_fiche([node("texte", enfants=[
        node("chapitre", "A", texte=words(10)),
        node("chapitre", "B", texte=words(10)),
        node("chapitre", "C", texte=words(10)),
    ])])
    assert chunk_fiche(fiche)[1].chemin == "Fiche test > A / B / C"


def test_f1341_merged_chunk_header(f1341):
    expected = ("Carte d'identité d'un majeur : première demande > En France > "
                "Vous rendre au lieu que vous avez choisi pour faire la démarche / "
                "Suivre l'avancement de la fabrication de la carte d'identité")
    assert expected in [c.chemin for c in chunk_fiche(f1341)]


def test_small_chunks_not_merged_across_situations():
    fiche = make_fiche([
        node("situation", "A", enfants=[node("chapitre", "Chap", texte=words(10))]),
        node("situation", "B", enfants=[node("chapitre", "Chap", texte=words(200))]),
    ])
    chunks = chunk_fiche(fiche)[1:]
    assert [c.chemin.split(PATH_SEPARATOR)[1] for c in chunks] == ["A", "B"]


def test_intro_of_split_chapter_merged_into_first_case():
    cases = [node("cas", f"Cas {i}", texte=words(400, f"c{i}_")) for i in range(2)]
    fiche = make_fiche([node("texte", enfants=[node("chapitre", "Chap", texte="Selon votre cas :", enfants=cases)])])
    chunks = chunk_fiche(fiche)[1:]
    assert all(count_words(c.texte) >= SMALL_WORDS for c in chunks)
    assert "Selon votre cas" in chunks[0].texte


def test_ids_continuous_and_stable(f1341):
    first, second = chunk_fiche(f1341), chunk_fiche(f1341)
    assert [c.id for c in first] == [f"F1341#{i:04d}" for i in range(1, len(first) + 1)]
    assert [c.ordre for c in first] == list(range(1, len(first) + 1))
    assert [(c.id, c.hash) for c in first] == [(c.id, c.hash) for c in second]


# 5. Empreinte
def test_hash_same_text_same_hash():
    assert text_hash("abc") == text_hash("abc")
    assert text_hash("abc") != text_hash("abd")


def test_chunk_hash_is_sha256_of_full_text(f1341):
    chunk = chunk_fiche(f1341)[1]
    assert chunk.hash == text_hash(chunk.texte)
    assert len(chunk.hash) == 64


# Divers
def test_resume_contains_description_and_warnings():
    fiche = make_fiche([node("introduction", texte="Introduction de la fiche.")],
                       avertissements=[{"date": "2026-01-01", "titre": "Nouveau montant", "texte": "Détails."}])
    resume = chunk_fiche(fiche)[0]
    assert "Description de test." in resume.texte
    assert "Introduction de la fiche." in resume.texte
    assert "Nouveau montant" in resume.texte


def test_links_attached_when_title_appears():
    link = {"titre": "Formulaire cerfa 12345", "url": "https://exemple.test/cerfa", "type": "Formulaire"}
    other = {"titre": "Autre service", "url": "https://exemple.test/autre", "type": "Téléservice"}
    fiche = make_fiche(
        [node("texte", enfants=[node("chapitre", "Démarche", texte="Remplir le formulaire cerfa 12345. " + words(60))])],
        services_en_ligne=[link, other],
    )
    resume, body = chunk_fiche(fiche)
    assert resume.services == [link, other]
    assert body.services == [link]


def test_split_paragraphs_respects_budget():
    blocks = split_paragraphs("\n".join([words(30)] * 10) + "\n" + words(120), 100)
    assert all(count_words(b) <= 100 for b in blocks)
    assert sum(count_words(b) for b in blocks) == 30 * 10 + 120
