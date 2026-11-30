"""Normalisation et rendu en texte brut des éléments XML des fiches.

Rendu : un ``Paragraphe`` donne une ligne, une ``Liste`` des lignes « - élément »,
un ``Tableau`` un tableau Markdown simple. Les liens gardent leur texte visible,
sans URL.
"""

import re
import xml.etree.ElementTree as ET

_SPACES = re.compile(r"\s+")
_NBSP = str.maketrans({" ": " ", " ": " "})

# Éléments sans texte à afficher dans le corps.
_SKIPPED: frozenset[str] = frozenset(
    {"Titre", "TitreRiche", "Condition", "Source", "Colonne", "ImageIllustration", "Credits"}
)
# Éléments rendus par leur seul titre (le lien visible).
_TITLE_ONLY: frozenset[str] = frozenset({"ServiceEnLigne", "OuSAdresser", "QuiPeutMAider"})


def normalize(text: str | None) -> str:
    """Remplace les espaces insécables, réduit les espaces multiples et rogne."""
    if not text:
        return ""
    return _SPACES.sub(" ", text.translate(_NBSP)).strip()


def inline_text(element: ET.Element | None) -> str:
    """Texte visible d'un élément et de ses descendants, normalisé."""
    if element is None:
        return ""
    return normalize("".join(element.itertext()))


def title_of(element: ET.Element) -> str | None:
    """Titre lisible d'un élément (enfant ``Titre``), ou None."""
    title = inline_text(element.find("Titre"))
    return title or None


def render_children(element: ET.Element) -> list[str]:
    """Rend en lignes de texte tous les enfants d'un élément."""
    lines: list[str] = []
    for child in element:
        lines.extend(render_element(child))
    return lines


def render_element(element: ET.Element) -> list[str]:
    """Rend un élément de contenu en lignes de texte."""
    tag = element.tag
    if tag in _SKIPPED:
        return []
    if tag == "Paragraphe":
        text = inline_text(element)
        return [text] if text else []
    if tag == "Liste":
        return render_list(element)
    if tag == "Tableau":
        return render_table(element)
    if tag in _TITLE_ONLY:
        title = title_of(element)
        return [title] if title else []
    if len(element):
        # Conteneur (Texte, FragmentConditionne, Cas dans une liste...) : on descend,
        # en gardant son titre éventuel en première ligne.
        title = title_of(element)
        return ([title] if title else []) + render_children(element)
    text = inline_text(element)
    return [text] if text else []


def render_list(element: ET.Element) -> list[str]:
    """Rend une ``Liste`` en lignes « - élément » (sous-listes indentées)."""
    lines: list[str] = []
    for item in element.findall("Item"):
        item_lines = render_children(item)
        if not item_lines:
            continue
        lines.append(f"- {item_lines[0]}")
        lines.extend(f"  {line}" for line in item_lines[1:])
    return lines


def _cell_text(cell: ET.Element) -> str:
    return " ".join(render_children(cell)).replace("|", "\\|")


def render_table(element: ET.Element) -> list[str]:
    """Rend un ``Tableau`` en tableau Markdown (titre éventuel, en-tête, lignes)."""
    rows = [[_cell_text(cell) for cell in row.findall("Cellule")] for row in element.findall("Rangée")]
    rows = [row for row in rows if any(row)]
    if not rows:
        return []
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    lines: list[str] = []
    title = inline_text(element.find("TitreRiche")) or inline_text(element.find("Titre"))
    if title:
        lines.append(title)
    header, *body = rows
    lines.append("| " + " | ".join(header) + " |")
    lines.append("|" + " --- |" * width)
    lines.extend("| " + " | ".join(row) + " |" for row in body)
    return lines
