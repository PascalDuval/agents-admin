"""Tests de l'analyse des fiches réelles (fixtures du flux DILA)."""

import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator

import pytest

from agent_admin.ingestion.models import Noeud
from agent_admin.ingestion.parse import FicheInvalide, parse_fiche, parse_ressource

VARIABLE = re.compile(r"\bT\d{4,}\b")


def walk(nodes: list[Noeud]) -> Iterator[Noeud]:
    for node in nodes:
        yield node
        yield from walk(node.enfants)


# --- F1341 : situations + cas ----------------------------------------------


def test_f1341_metadata(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    assert fiche.id == "F1341"
    assert fiche.titre == "Carte d'identité d'un majeur : première demande"
    assert fiche.url == "https://www.service-public.gouv.fr/particuliers/vosdroits/F1341"
    assert fiche.date_maj == "2026-04-08"
    assert fiche.date_modif_importante == "2026-04-08"
    assert fiche.theme is not None and fiche.theme.id == "N19810"
    assert fiche.fil_ariane == ["Papiers - Citoyenneté - Élections", "Carte d'identité"]
    assert fiche.source.fichier == "F1341.xml"


def test_f1341_links(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    assert any(s.url.startswith("https://passeport.ants.gouv.fr") for s in fiche.services_en_ligne)
    assert all(s.titre and s.url for s in fiche.services_en_ligne)
    assert len(fiche.references) == 4
    assert all(r.url.startswith("http") for r in fiche.references)
    assert "F10619" in fiche.liens_internes
    assert len(fiche.liens_internes) == len(set(fiche.liens_internes))


def test_f1341_two_situations_with_chapters(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    situations = [n for n in fiche.corps if n.type == "situation"]
    assert [s.titre for s in situations] == ["En France", "À l'étranger"]
    for situation in situations:
        chapters = [n for n in situation.enfants if n.type == "chapitre"]
        assert len(chapters) == 5
        assert all(c.titre for c in chapters)


def test_f1341_readable_nested_cases(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    documents = fiche.corps[1].enfants[1]
    assert documents.titre == "Préparer les documents à présenter"
    cases = [n for n in documents.enfants if n.type == "cas"]
    assert [c.titre for c in cases] == [
        "Vous avez un passeport valide",
        "Vous avez un passeport périmé",
        "Vous n'avez pas de passeport",
    ]
    nested = [n.titre for n in cases[1].enfants if n.type == "cas"]
    assert nested[0] == "Date d’expiration : moins de 5 ans"
    assert any(n.type == "encadre" and n.titre == "À savoir" for n in documents.enfants)


def test_f1341_texts_are_normalized(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche is not None
    for node in walk(fiche.corps):
        for text in (node.titre or "", node.texte):
            assert " " not in text and " " not in text
        assert node.titre is None or node.titre == node.titre.strip()


# --- F11601 : question-réponse courte --------------------------------------


def test_f11601_single_text_node(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F11601.xml"), "F11601.xml")
    assert fiche is not None
    assert fiche.type == "Fiche Question-réponse conditionnée"
    assert [n.type for n in fiche.corps] == ["texte"]
    assert fiche.corps[0].texte
    assert not any(n.type == "chapitre" for n in walk(fiche.corps))


# --- F1225 : questionnaire + chapitres conditionnés ------------------------


def test_f1225_conditioned_chapters_have_readable_conditions(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1225.xml"), "F1225.xml")
    assert fiche is not None
    chapters = [n for n in walk(fiche.corps) if n.type == "chapitre"]
    assert len(chapters) == 9
    by_title = {c.titre: c.condition for c in chapters}
    assert by_title["Salaire de base"] == "Vous touchez un salaire"
    for node in walk(fiche.corps):
        assert node.condition is None or not VARIABLE.search(node.condition)
        assert not VARIABLE.search(node.texte)


# --- Exclusions et erreurs -------------------------------------------------


def test_guided_search_is_excluded(xml_bytes) -> None:
    assert parse_fiche(xml_bytes("F34300.xml"), "F34300.xml") is None


def test_broken_xml_raises_parse_error(xml_bytes) -> None:
    with pytest.raises(ET.ParseError):
        parse_fiche(xml_bytes("F99999_casse.xml"), "F99999_casse.xml")


def test_missing_date_is_rejected() -> None:
    xml = (
        b'<Publication xmlns:dc="http://purl.org/dc/elements/1.1/" ID="F1" '
        b'type="Fiche d\'information conditionn\xc3\xa9e"><dc:title>Titre</dc:title></Publication>'
    )
    with pytest.raises(FicheInvalide, match="date"):
        parse_fiche(xml, "F1.xml")


def test_missing_title_is_rejected() -> None:
    xml = (
        b'<Publication xmlns:dc="http://purl.org/dc/elements/1.1/" ID="F1" '
        b'type="Fiche d\'information conditionn\xc3\xa9e"><dc:date>modified 2026-01-02</dc:date></Publication>'
    )
    with pytest.raises(FicheInvalide, match="titre"):
        parse_fiche(xml, "F1.xml")


def test_url_fallback_when_spurl_missing() -> None:
    xml = (
        b'<Publication xmlns:dc="http://purl.org/dc/elements/1.1/" ID="F42" '
        b'type="Fiche avec liens externes"><dc:title>T</dc:title>'
        b"<dc:date>modified 2026-01-02</dc:date></Publication>"
    )
    fiche = parse_fiche(xml, "F42.xml")
    assert fiche is not None
    assert fiche.url == "https://www.service-public.gouv.fr/particuliers/vosdroits/F42"
    assert fiche.date_modif_importante is None


# --- Ressources R ----------------------------------------------------------


def test_parse_ressource(xml_bytes) -> None:
    parsed = parse_ressource(xml_bytes("R45668.xml"), "R45668.xml")
    assert parsed is not None
    resource_id, info = parsed
    assert resource_id == "R45668"
    assert info["type"] == "Téléservice"
    assert info["titre"] == "Pré-demande pour une 1re demande de carte d'identité"
    assert str(info["url"]).startswith("https://passeport.ants.gouv.fr/")


def test_parse_ressource_ignores_publications(xml_bytes) -> None:
    assert parse_ressource(xml_bytes("F1341.xml"), "F1341.xml") is None


# --- Blocs « En savoir plus » et fragments conditionnés ---------------------

NESTED = """<Publication xmlns:dc="http://purl.org/dc/elements/1.1/" ID="F7"
 type="Fiche d'information conditionnée"><dc:title>T</dc:title><dc:date>modified 2026-01-02</dc:date>
<Texte><Chapitre><Titre><Paragraphe>Montant</Paragraphe></Titre>
<Paragraphe>Le montant dépend des revenus.</Paragraphe>
<Complement><Titre>En savoir plus si vous percevez le RSA</Titre>
 <BlocCas affichage="radio"><Cas><Titre>Vous vivez seul</Titre><Paragraphe>100 €</Paragraphe></Cas></BlocCas>
</Complement>
<FragmentConditionne><Condition><estVrai var="T1"/></Condition>
 <Paragraphe>Texte du fragment.</Paragraphe>
 <BlocCas affichage="radio"><Cas><Titre>Vous êtes en couple</Titre><Paragraphe>150 €</Paragraphe></Cas></BlocCas>
</FragmentConditionne>
<Liste type="puce"><Item><Complement><Titre>Question dans une liste</Titre>
 <Paragraphe>Réponse.</Paragraphe></Complement></Item></Liste>
</Chapitre></Texte></Publication>""".encode()


def test_complement_and_fragment_keep_case_titles() -> None:
    fiche = parse_fiche(NESTED, "F7.xml")
    assert fiche is not None
    chapter = fiche.corps[0].enfants[0]
    assert chapter.texte.splitlines() == [
        "Le montant dépend des revenus.",
        "Texte du fragment.",
        "- Question dans une liste",
        "  Réponse.",
    ]
    complement, cas_fragment = chapter.enfants
    assert (complement.type, complement.titre) == ("encadre", "En savoir plus si vous percevez le RSA")
    assert [(n.type, n.titre, n.texte) for n in complement.enfants] == [("cas", "Vous vivez seul", "100 €")]
    assert (cas_fragment.type, cas_fragment.titre, cas_fragment.texte) == ("cas", "Vous êtes en couple", "150 €")


# --- Codes pivot (J14) ------------------------------------------------------------

def test_f1341_pivot_is_help_only(xml_bytes) -> None:
    fiche = parse_fiche(xml_bytes("F1341.xml"), "F1341.xml")
    assert fiche.pivots_locaux == [] and fiche.pivots_aide == ["france_services"]


def test_pivots_from_where_to_go_are_deduplicated_in_order() -> None:
    xml = """<Publication ID="F9" type="Fiche Question-réponse conditionnée" xmlns:dc="http://purl.org/dc/elements/1.1/">
      <dc:title>Aide</dc:title><dc:date>modified 2026-01-02</dc:date>
      <OuSAdresser type="Local personnalisé sur SP"><Titre>Caf</Titre><PivotLocal>caf</PivotLocal></OuSAdresser>
      <OuSAdresser type="Local personnalisé sur SP"><Titre>MSA</Titre><PivotLocal>msa</PivotLocal></OuSAdresser>
      <OuSAdresser type="Local personnalisé sur SP"><Titre>Caf</Titre><PivotLocal>caf</PivotLocal></OuSAdresser>
      <QuiPeutMAider><Titre>France Services</Titre><PivotLocal>france_services</PivotLocal></QuiPeutMAider>
    </Publication>""".encode()
    fiche = parse_fiche(xml, "F9.xml")
    assert fiche.pivots_locaux == ["caf", "msa"] and fiche.pivots_aide == ["france_services"]
