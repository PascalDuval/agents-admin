"""Analyse d'un fichier XML du flux DILA v3.5 (fiches F et ressources R).

Fonctions pures : elles reçoivent les octets du fichier et renvoient des objets,
sans lire ni écrire sur le disque.
"""

import re
import xml.etree.ElementTree as ET

from agent_admin.ingestion.models import Avertissement, Fiche, Lien, Noeud, Source, Theme
from agent_admin.ingestion.text import inline_text, normalize, render_children, render_element, title_of

DC = "{http://purl.org/dc/elements/1.1/}"
BASE_URL = "https://www.service-public.gouv.fr/particuliers/vosdroits/"

KEPT_TYPES: frozenset[str] = frozenset(
    {
        "Fiche d'information conditionnée",
        "Fiche Question-réponse conditionnée",
        "Fiche Comment faire si conditionné",
        "Fiche avec liens externes",
    }
)

# Encadrés : titre fixe imposé par la spec.
BOX_TITLES: dict[str, str] = {
    "ASavoir": "À savoir",
    "Attention": "Attention",
    "ANoter": "À noter",
    "Exemple": "Exemple",
    "Rappel": "Rappel",
}
# Bloc dépliable « En savoir plus » : encadré qui garde son propre titre.
COMPLEMENT_DEFAULT_TITLE = "En savoir plus"
# Conteneurs sans titre dont le contenu est rattaché au noeud parent.
TRANSPARENT: frozenset[str] = frozenset({"Texte", "FragmentConditionne"})
SECTION_TYPES: dict[str, str] = {"Chapitre": "chapitre", "SousChapitre": "souschapitre"}

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class FicheInvalide(ValueError):
    """Fiche lisible mais inutilisable (titre ou date manquants)."""


# --- Conditions -----------------------------------------------------------


def questionnaire_labels(root: ET.Element) -> dict[str, str]:
    """Associe chaque variable ``T…`` au libellé du choix qui la rend vraie."""
    labels: dict[str, str] = {}
    for choice in root.iter("Choix"):
        label = inline_text(choice.find("IntituleSiSelectionne")) or title_of(choice)
        if not label:
            continue
        for affect in choice.iterfind("SiSelectionne/affecteVrai"):
            var = affect.get("var")
            if var:
                labels.setdefault(var, label)
    return labels


def condition_label(element: ET.Element, labels: dict[str, str]) -> str | None:
    """Libellé lisible d'une expression de condition, ou None (jamais de variable T…)."""
    tag = element.tag
    if tag == "estVrai":
        return labels.get(element.get("var", ""))
    if tag in ("Condition", "ou", "et"):
        parts = [condition_label(child, labels) for child in element]
        unique = list(dict.fromkeys(part for part in parts if part))
        if not unique:
            return None
        return (" ou " if tag == "ou" else " et ").join(unique)
    return None  # estFaux, estIndefini : pas de libellé positif.


def node_condition(element: ET.Element, labels: dict[str, str]) -> str | None:
    """Condition lisible portée directement par un élément, ou None."""
    condition = element.find("Condition")
    return condition_label(condition, labels) if condition is not None else None


# --- Corps ----------------------------------------------------------------


def _walk(node: Noeud, element: ET.Element, lines: list[str], labels: dict[str, str]) -> None:
    """Répartit les enfants XML : sous-noeuds structurels ou lignes de texte propre."""
    for child in element:
        tag = child.tag
        if tag in SECTION_TYPES:
            node.enfants.append(_section(child, SECTION_TYPES[tag], labels))
        elif tag == "BlocCas":
            node.enfants.extend(_section(cas, "cas", labels) for cas in child.findall("Cas"))
        elif tag in BOX_TITLES:
            box = Noeud(type="encadre", titre=BOX_TITLES[tag], condition=node_condition(child, labels))
            node.enfants.append(_fill(box, child, labels))
        elif tag == "Complement":
            box = Noeud(type="encadre", titre=title_of(child) or COMPLEMENT_DEFAULT_TITLE,
                        condition=node_condition(child, labels))
            node.enfants.append(_fill(box, child, labels))
        elif tag in TRANSPARENT:
            _walk(node, child, lines, labels)  # ex. Situation > Texte > Chapitre
        else:
            lines.extend(render_element(child))


def _fill(node: Noeud, element: ET.Element, labels: dict[str, str]) -> Noeud:
    """Remplit le texte propre et les enfants d'un noeud."""
    lines: list[str] = []
    _walk(node, element, lines, labels)
    node.texte = "\n".join(lines)
    return node


def _section(element: ET.Element, node_type: str, labels: dict[str, str]) -> Noeud:
    node = Noeud(type=node_type, titre=title_of(element), condition=node_condition(element, labels))
    return _fill(node, element, labels)


def parse_body(root: ET.Element, labels: dict[str, str]) -> list[Noeud]:
    """Construit l'arbre du corps : introduction, texte, situations."""
    body: list[Noeud] = []
    for child in root:
        if child.tag == "Introduction":
            intro = Noeud(type="introduction", texte="\n".join(render_children(child)),
                          condition=node_condition(child, labels))
            body.append(intro)
        elif child.tag == "Texte":
            body.append(_fill(Noeud(type="texte"), child, labels))
        elif child.tag == "ListeSituations":
            body.extend(_section(situation, "situation", labels) for situation in child.findall("Situation"))
    return body


# --- Métadonnées ----------------------------------------------------------


def _iso_date(value: str | None) -> str | None:
    match = _DATE.search(value or "")
    return match.group(0) if match else None


def _links(root: ET.Element, tag: str) -> list[Lien]:
    """Liens déclarés en racine de la fiche (dédoublonnés par URL)."""
    links: dict[str, Lien] = {}
    for element in root.findall(tag):
        url = (element.get("URL") or "").strip()
        title = title_of(element)
        if url and title and url not in links:
            links[url] = Lien(titre=title, url=url, type=element.get("type"))
    return list(links.values())


def _breadcrumb(root: ET.Element, fiche_id: str) -> list[str]:
    """Fil d'Ariane sans l'accueil ni la fiche elle-même."""
    levels = root.findall("FilDAriane/Niveau")
    return [
        inline_text(level)
        for level in levels
        if level.get("ID") not in ("Particuliers", fiche_id) and inline_text(level)
    ]


def _warnings(root: ET.Element) -> list[Avertissement]:
    return [
        Avertissement(
            date=_iso_date(element.get("date")),
            titre=title_of(element) or "",
            texte="\n".join(render_children(element)),
        )
        for element in root.findall("Avertissement")
    ]


def _theme(root: ET.Element) -> Theme | None:
    element = root.find("Theme")
    if element is None or not element.get("ID"):
        return None
    return Theme(id=element.get("ID", ""), titre=title_of(element) or "")


# --- Points d'entrée ------------------------------------------------------


def pivots(root: ET.Element, *tags: str) -> list[str]:
    """Codes pivot (``PivotLocal``) placés sous les éléments ``tags``, sans doublon, dans l'ordre de la fiche."""
    codes: list[str] = []
    for tag in tags:
        for element in root.iter(tag):
            for pivot in element.iter("PivotLocal"):
                code = normalize(pivot.text)
                if code and code not in codes:
                    codes.append(code)
    return codes


def parse_fiche(xml_bytes: bytes, nom_fichier: str) -> Fiche | None:
    """Analyse une fiche F. Renvoie None si son type est exclu.

    Lève ``ET.ParseError`` si le XML est illisible et ``FicheInvalide`` s'il
    manque le titre ou la date de mise à jour.
    """
    root = ET.fromstring(xml_bytes)
    if root.tag != "Publication" or root.get("type") not in KEPT_TYPES:
        return None
    fiche_id = root.get("ID") or normalize(root.findtext(f"{DC}identifier"))
    if not fiche_id:
        raise FicheInvalide("identifiant (@ID) manquant")
    title = normalize(root.findtext(f"{DC}title"))
    if not title:
        raise FicheInvalide("titre (dc:title) manquant")
    date_maj = _iso_date(root.findtext(f"{DC}date"))
    if not date_maj:
        raise FicheInvalide("date de mise à jour (dc:date) manquante ou illisible")

    labels = questionnaire_labels(root)
    return Fiche(
        id=fiche_id,
        type=root.get("type", ""),
        titre=title,
        url=(root.get("spUrl") or "").strip() or f"{BASE_URL}{fiche_id}",
        date_maj=date_maj,
        date_modif_importante=_iso_date(root.get("dateDerniereModificationImportante")),
        description=normalize(root.findtext(f"{DC}description")),
        theme=_theme(root),
        fil_ariane=_breadcrumb(root, fiche_id),
        avertissements=_warnings(root),
        services_en_ligne=_links(root, "ServiceEnLigne"),
        references=_links(root, "Reference"),
        liens_internes=list(
            dict.fromkeys(
                link.get("LienPublication", "")
                for link in root.iter("LienInterne")
                if link.get("LienPublication")
            )
        ),
        corps=parse_body(root, labels),
        source=Source(fichier=nom_fichier),
        pivots_locaux=pivots(root, "OuSAdresser", "OuSAdresserSupport"),
        pivots_aide=pivots(root, "QuiPeutMAider"),
    )


def parse_ressource(xml_bytes: bytes, nom_fichier: str) -> tuple[str, dict[str, str | None]] | None:
    """Analyse une ressource R : renvoie ``(ID, {titre, url, type})`` ou None.

    L'URL est celle du service lui-même (``LienWeb``) si elle existe, sinon la
    page Service-Public de la ressource.
    """
    root = ET.fromstring(xml_bytes)
    if root.tag != "ServiceComplementaire":
        return None
    resource_id = root.get("ID") or nom_fichier.removesuffix(".xml")
    web = root.find("LienWeb")
    url = (web.get("URL") if web is not None else None) or root.get("spUrl") or f"{BASE_URL}{resource_id}"
    return resource_id, {
        "titre": normalize(root.findtext(f"{DC}title")),
        "url": url.strip(),
        "type": root.get("type"),
    }
