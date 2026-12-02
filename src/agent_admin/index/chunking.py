"""Découpage d'une fiche (ligne de fiches.jsonl) en morceaux autonomes.

Règles (docs/spec-module-B.md, partie 1) :
- un morceau « resume » par fiche (titre, description, introduction, actualités) ;
- question-réponse de moins de ~800 mots : un seul morceau « qr » ;
- sinon un morceau par chapitre, dans le contexte de sa situation ;
- chapitre de plus de ~600 mots : découpé par cas (récursivement), puis par paragraphes ;
- plafond dur : mots x 1,4 <= 1 500 tokens, en-tête compris ;
- morceaux de moins de 40 mots fusionnés avec un voisin du même parent ;
- chaque morceau commence par l'en-tête « Titre > Situation > Chapitre > Cas ».

Fonction pure : ni réseau, ni base.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from agent_admin.index.models import Chunk, text_hash

QR_MAX_WORDS = 800
SPLIT_THRESHOLD_WORDS = 600
SMALL_WORDS = 40
MERGE_MAX_WORDS = 800  # haut de la cible : une fusion ne dépasse jamais 800 mots
TOKENS_PER_WORD = 1.4
MAX_TOKENS = 1500
PATH_SEPARATOR = " > "

# Noeuds qui deviennent des sections (et donc des éléments du chemin) quand on découpe.
_SECTION_TYPES = frozenset({"cas", "souschapitre", "chapitre"})
# Type interne du texte propre d'un conteneur (ni section, ni conteneur).
_FREE_TEXT = "texte_libre"


@dataclass
class _Piece:
    """Morceau en cours de construction (avant numérotation)."""

    path: list[str]
    body: str
    type: str
    # Titres des éléments fusionnés (sous ``path``), affichés dans l'en-tête séparés par « / ».
    titles: list[str] | None = None


def count_words(text: str) -> int:
    """Nombre de mots (séparés par des blancs)."""
    return len(text.split())


def estimate_tokens(text: str) -> int:
    """Estimation du nombre de tokens : mots x 1,4."""
    return round(count_words(text) * TOKENS_PER_WORD)


def _max_words() -> int:
    return int(MAX_TOKENS / TOKENS_PER_WORD)


def label(node: dict[str, Any]) -> str:
    """Titre lisible d'un noeud, suivi de sa condition entre parenthèses s'il en a une."""
    title = (node.get("titre") or "").strip()
    condition = (node.get("condition") or "").strip()
    if condition:
        return f"{title} ({condition})" if title else f"({condition})"
    return title


def render(node: dict[str, Any]) -> str:
    """Texte complet d'un noeud et de ses descendants (sans son propre titre)."""
    parts: list[str] = []
    if (node.get("texte") or "").strip():
        parts.append(node["texte"].strip())
    for child in node.get("enfants", []):
        content = render(child)
        child_label = label(child)
        if child["type"] == "encadre":
            parts.append(f"{child_label} : {content}" if child_label else content)
        elif child_label:
            parts.append(f"{child_label}\n{content}" if content else child_label)
        elif content:
            parts.append(content)
    return "\n".join(p for p in parts if p)


def split_paragraphs(text: str, budget: int) -> list[str]:
    """Découpe un texte par lignes en blocs de ``budget`` mots au plus (coupe une ligne trop longue)."""
    blocks: list[str] = []
    current: list[str] = []
    size = 0
    for line in (ln for ln in text.split("\n") if ln.strip()):
        words = line.split()
        if len(words) > budget:
            if current:
                blocks.append("\n".join(current))
                current, size = [], 0
            blocks.extend(" ".join(words[i:i + budget]) for i in range(0, len(words), budget))
            continue
        if size + len(words) > budget and current:
            blocks.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(words)
    if current:
        blocks.append("\n".join(current))
    return blocks


MERGED_SEPARATOR = " / "


def _header(fiche_title: str, path: list[str], titles: list[str] | None = None) -> str:
    """En-tête : « Titre > chemin commun », puis les titres des éléments fusionnés séparés par « / »."""
    elements = [fiche_title.strip(), *[p for p in path if p]]
    if titles:
        elements.append(MERGED_SEPARATOR.join(titles))
    return PATH_SEPARATOR.join(elements)


def _titles_under(piece: _Piece, base_path: list[str]) -> list[str]:
    """Titres d'un morceau relativement à ``base_path`` (vide si le morceau est le parent lui-même)."""
    extra = PATH_SEPARATOR.join(p for p in piece.path[len(base_path):] if p)
    if piece.titles:
        return [f"{extra}{PATH_SEPARATOR}{t}" if extra else t for t in piece.titles]
    return [extra] if extra else []


# Nature d'un morceau vis-à-vis de ses frères, pour la fusion des petits morceaux.
_SINGLE = "single"    # section entière en un seul morceau
_SPLIT = "split"      # morceau issu d'une section découpée
_BARRIER = "barrier"  # morceau d'une situation : jamais fusionné avec une autre situation


def _kinds_for(sub: list[_Piece]) -> list[str]:
    return [_SINGLE if len(sub) == 1 else _SPLIT] * len(sub)


def _common_prefix(a: list[str], b: list[str]) -> list[str]:
    prefix: list[str] = []
    for x, y in zip(a, b):
        if x != y:
            break
        prefix.append(x)
    return prefix


def _titled(piece: _Piece, base_path: list[str]) -> str:
    """Corps d'un morceau précédé des éléments de chemin qui lui sont propres sous ``base_path``."""
    extra = [p for p in piece.path[len(base_path):] if p]
    return "\n".join([PATH_SEPARATOR.join(extra), piece.body]) if extra else piece.body


def _try_merge(small: _Piece, other: _Piece, other_kind: str, small_first: bool) -> tuple[_Piece, str] | None:
    """Fusionne un petit morceau avec un voisin, ou renvoie None si c'est impossible ou trop long.

    - voisin non découpé : le résultat prend le chemin commun (le parent) ;
    - voisin découpé qui descend du petit morceau (ex. texte d'un chapitre avant ses cas) :
      le résultat garde le chemin du voisin ;
    - autre voisin découpé : chemin commun, chaque partie garde ses titres en tête.
    """
    if other_kind == _BARRIER:
        return None
    first, second = (small, other) if small_first else (other, small)
    if other_kind == _SPLIT and other.path[:len(small.path)] == small.path and not small.titles:
        path = list(other.path)
        body = "\n".join([first.body, second.body])
        piece_type = other.type
        titles = other.titles
    else:
        path = _common_prefix(first.path, second.path)
        body = "\n".join(_titled(p, path) for p in (first, second))
        piece_type = max((first, second), key=lambda p: count_words(p.body)).type
        titles = _titles_under(first, path) + _titles_under(second, path) or None
    if count_words(body) > MERGE_MAX_WORDS:
        return None
    return _Piece(path, body, piece_type, titles), (_SINGLE if other_kind == _SINGLE else _SPLIT)


def _merge_small(pieces: list[_Piece], kinds: list[str]) -> list[_Piece]:
    """Fusionne les morceaux de moins de 40 mots avec un voisin du même parent (règle 6)."""
    items = list(zip(pieces, kinds))
    changed = True
    while changed:
        changed = False
        for i, (piece, kind) in enumerate(items):
            if kind != _SINGLE or count_words(piece.body) >= SMALL_WORDS:
                continue
            # Voisins entiers d'abord, puis le suivant avant le précédent.
            neighbours = sorted(
                (j for j in (i - 1, i + 1) if 0 <= j < len(items)),
                key=lambda j: (items[j][1] != _SINGLE, j != i + 1),
            )
            for j in neighbours:
                merged = _try_merge(piece, items[j][0], items[j][1], small_first=j > i)
                if merged:
                    lo = min(i, j)
                    items[lo:lo + 2] = [merged]
                    changed = True
                    break
            if changed:
                break
    return [p for p, _ in items]


def _section_pieces(node: dict[str, Any], path: list[str], unit_type: str) -> list[_Piece]:
    """Morceaux d'une section (chapitre, cas…) : entière si elle tient, sinon découpée."""
    full = render(node)
    if not full:
        return []
    if count_words(full) <= SPLIT_THRESHOLD_WORDS:
        return [_Piece(path, full, unit_type)]

    children = node.get("enfants", [])
    if not any(child["type"] in _SECTION_TYPES for child in children):
        return [_Piece(path, block, "paragraphe") for block in split_paragraphs(full, SPLIT_THRESHOLD_WORDS)]

    # Découpage par sous-sections : le texte « libre » (texte propre, encadrés) reste
    # rattaché à la section ; chaque sous-section produit ses propres morceaux.
    pieces: list[_Piece] = []
    kinds: list[str] = []
    inline: list[str] = [node["texte"].strip()] if (node.get("texte") or "").strip() else []

    def flush_inline() -> None:
        text = "\n".join(inline)
        if text.strip():
            sub = [_Piece(path, block, unit_type) for block in split_paragraphs(text, SPLIT_THRESHOLD_WORDS)]
            pieces.extend(sub)
            kinds.extend(_kinds_for(sub))
        inline.clear()

    for child in children:
        if child["type"] in _SECTION_TYPES:
            flush_inline()
            child_type = "cas" if child["type"] == "cas" else "chapitre"
            sub = _section_pieces(child, [*path, label(child)], child_type)
            pieces.extend(sub)
            kinds.extend(_kinds_for(sub))
        else:
            content = render(child)
            child_label = label(child)
            inline.append(f"{child_label} : {content}" if child_label and content else content or child_label)
    flush_inline()
    return _merge_small(pieces, kinds)


def _container_pieces(nodes: list[dict[str, Any]], path: list[str]) -> list[_Piece]:
    """Morceaux d'un conteneur (racine, bloc texte, situation) : un ou plusieurs par chapitre."""
    pieces: list[_Piece] = []
    kinds: list[str] = []
    loose: list[dict[str, Any]] = []  # contenu hors chapitre : traité comme un chapitre sans titre

    def add(sub: list[_Piece], kind: str | None = None) -> None:
        pieces.extend(sub)
        kinds.extend([kind] * len(sub) if kind else _kinds_for(sub))

    def flush_loose() -> None:
        if loose:
            add(_section_pieces({"type": "chapitre", "texte": "", "enfants": list(loose)}, path, "chapitre"))
            loose.clear()

    for node in nodes:
        kind = node["type"]
        if kind == "introduction":
            continue  # dans le résumé
        if kind in ("texte", "situation"):
            flush_loose()
            inner = node.get("enfants", [])
            if (node.get("texte") or "").strip():
                inner = [{"type": _FREE_TEXT, "texte": node["texte"], "enfants": []}, *inner]
            if kind == "texte":  # bloc sans titre : même niveau que son parent
                add(_container_pieces(inner, path))
            else:
                add(_container_pieces(inner, [*path, label(node)]), _BARRIER)
        elif kind == "chapitre":
            flush_loose()
            add(_section_pieces(node, [*path, label(node)], "chapitre"))
        else:
            loose.append(node)
    flush_loose()
    return _merge_small(pieces, kinds)


def _resume_body(fiche: dict[str, Any]) -> str:
    parts = [(fiche.get("description") or "").strip()]
    parts += [n.get("texte", "").strip() for n in fiche.get("corps", []) if n["type"] == "introduction"]
    for warning in fiche.get("avertissements", []):
        date = f" ({warning['date']})" if warning.get("date") else ""
        parts.append(f"Actualité{date} : {warning.get('titre', '').strip()}\n{warning.get('texte', '').strip()}")
    return "\n".join(p for p in parts if p.strip())


def _is_short_qr(fiche: dict[str, Any]) -> bool:
    if "Question-réponse" not in fiche.get("type", ""):
        return False
    body = render({"texte": "", "enfants": [n for n in fiche.get("corps", []) if n["type"] != "introduction"]})
    return count_words(body) < QR_MAX_WORDS


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("’", "'").lower()
    return re.sub(r"\s+", " ", text)


def _links_in(text: str, links: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Liens de la fiche dont le titre apparaît dans le texte du morceau."""
    haystack = _normalize(text)
    return [link for link in links if link.get("titre") and _normalize(link["titre"]) in haystack]


def _fit(pieces: list[_Piece], fiche_title: str) -> list[_Piece]:
    """Garantit le plafond de tokens : redécoupe par paragraphes tout morceau trop long."""
    fitted: list[_Piece] = []
    for piece in pieces:
        header_words = count_words(_header(fiche_title, piece.path, piece.titles))
        budget = max(_max_words() - header_words - 1, 50)
        if count_words(piece.body) <= budget:
            fitted.append(piece)
        else:
            blocks = split_paragraphs(piece.body, min(budget, SPLIT_THRESHOLD_WORDS))
            fitted.extend(_Piece(piece.path, b, "paragraphe" if i or piece.type != "resume" else "resume",
                                 piece.titles)
                          for i, b in enumerate(blocks))
    return fitted


def chunk_fiche(fiche: dict[str, Any]) -> list[Chunk]:
    """Découpe une fiche (dictionnaire de fiches.jsonl) en morceaux numérotés F…#0001, F…#0002…"""
    title = fiche["titre"].strip()
    body_nodes = [n for n in fiche.get("corps", []) if n["type"] != "introduction"]

    pieces: list[_Piece] = [_Piece([], _resume_body(fiche) or title, "resume")]
    if _is_short_qr(fiche):
        body = render({"texte": "", "enfants": body_nodes})
        if body:
            pieces.append(_Piece([], body, "qr"))
    else:
        body_pieces = _container_pieces(fiche.get("corps", []), [])
        # Texte libre trop court en tête du corps (avant les situations) : c'est une
        # introduction, on le rattache au résumé.
        first = body_pieces[0] if body_pieces else None
        if first and not first.path and not first.titles and count_words(first.body) < SMALL_WORDS:
            pieces[0].body = "\n".join([pieces[0].body, body_pieces.pop(0).body])
        pieces.extend(body_pieces)

    services = fiche.get("services_en_ligne", [])
    references = fiche.get("references", [])
    chunks: list[Chunk] = []
    for ordre, piece in enumerate(_fit(pieces, title), start=1):
        header = _header(title, piece.path, piece.titles)
        texte = f"{header}\n{piece.body}"
        is_resume = piece.type == "resume" and ordre == 1
        chunks.append(Chunk(
            id=f"{fiche['id']}#{ordre:04d}",
            fiche_id=fiche["id"],
            ordre=ordre,
            type=piece.type,
            chemin=header,
            texte=texte,
            nb_mots=count_words(texte),
            hash=text_hash(texte),
            services=list(services) if is_resume else _links_in(piece.body, services),
            references=list(references) if is_resume else _links_in(piece.body, references),
        ))
    return chunks
