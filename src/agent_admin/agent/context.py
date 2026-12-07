"""Contexte envoyé au modèle : fiches n° 1 et 2 développées (J15), fiches 3 à 5 résumées, budget de mots."""

from __future__ import annotations

from dataclasses import dataclass, field

from agent_admin.index.models import Chunk, SearchResult

LARGE_FICHE_WORDS = 2500  # plafond de la fiche n° 1 en version large
SECOND_FICHE_WORDS = 1500  # plafond de la fiche n° 2 développée (J15), si le budget le permet
BUDGET_WORDS = 8000  # budget total du contexte
MAX_EXTRACTS = 3  # extraits par fiche dans les fiches résumées
KEY_HEADINGS = ("démarche", "pièces", "coût", "délai", "où s'adresser", "où s’adresser")
GUIDE_TYPE = "comment faire si"  # fiches « Comment faire si » : étapes dans l'ordre chronologique (J15)


@dataclass(frozen=True)
class FicheMaterial:
    """Ce qu'il faut pour rédiger le bloc d'une fiche : résultat de recherche, chapô, tous les morceaux."""

    result: SearchResult
    description: str
    chunks: list[Chunk]
    fiche_type: str = ""  # type DILA (« Fiche Comment faire si conditionné »…)


@dataclass(frozen=True)
class Context:
    """Texte envoyé au modèle et identifiants des fiches qu'il contient (seules sources autorisées)."""

    text: str
    fiche_ids: list[str]
    blocks: dict[str, str] = field(default_factory=dict)  # texte de chaque fiche, pour vérifier les citations


def header(result: SearchResult) -> str:
    return f"[{result.fiche_id}] {result.titre} — mise à jour le {result.date_maj:%d/%m/%Y}"


def words(text: str) -> int:
    return len(text.split())


def is_guide(material: FicheMaterial) -> bool:
    """Vrai pour une fiche « Comment faire si » (guide d'étapes : « Un proche est décédé »…)."""
    return GUIDE_TYPE in material.fiche_type.lower()


def main_fiche_chunks(material: FicheMaterial, limit: int = LARGE_FICHE_WORDS) -> list[Chunk]:
    """Fiche entière si elle tient dans le plafond ; sinon résumé, extraits et chapitres clés, dans l'ordre.

    Fiche « Comment faire si » trop longue : résumé, extraits, puis les premières étapes dans l'ordre de la
    fiche (les démarches à faire en premier) au lieu des chapitres clés (J15, Q029).
    """
    ordered = sorted(material.chunks, key=lambda c: c.ordre)
    if sum(c.nb_mots for c in material.chunks) <= limit:
        return ordered
    extract_ids = {c.id for c in material.result.extraits}
    rest = (ordered if is_guide(material)
            else [c for c in material.chunks if any(key in c.chemin.lower() for key in KEY_HEADINGS)])
    priority = (
        [c for c in material.chunks if c.type == "resume"]
        + [c for c in material.chunks if c.id in extract_ids]
        + rest
    )
    kept: dict[str, Chunk] = {}
    total = 0
    for chunk in priority:
        if chunk.id in kept or total + chunk.nb_mots > limit:
            continue
        kept[chunk.id] = chunk
        total += chunk.nb_mots
    return sorted(kept.values(), key=lambda c: c.ordre)


def main_block(material: FicheMaterial, limit: int = LARGE_FICHE_WORDS) -> str:
    body = "\n\n".join(c.texte for c in main_fiche_chunks(material, limit))
    return f"{header(material.result)}\n\n{body}"


def summary_block(material: FicheMaterial) -> str:
    lines = [header(material.result)]
    if material.description:
        lines.append(f"Description : {material.description}")
    lines += [e.texte for e in material.result.extraits[:MAX_EXTRACTS]]
    return "\n\n".join(lines)


def build_context(materials: list[FicheMaterial], budget: int = BUDGET_WORDS) -> Context:
    """Fiche n° 1 développée ; fiche n° 2 développée si ses morceaux sont fournis et que le budget le permet
    (sinon résumée) ; les suivantes résumées. Les dernières fiches sont retirées si le budget est dépassé."""
    if not materials:
        return Context(text="", fiche_ids=[])
    blocks = [(materials[0].result.fiche_id, main_block(materials[0]))]
    blocks += [(m.result.fiche_id, summary_block(m)) for m in materials[1:]]
    if len(materials) > 1 and materials[1].chunks:
        developed = main_block(materials[1], SECOND_FICHE_WORDS)
        extra = words(developed) - words(blocks[1][1])
        if sum(words(text) for _, text in blocks) + extra <= budget:
            blocks[1] = (materials[1].result.fiche_id, developed)
    while len(blocks) > 1 and sum(words(text) for _, text in blocks) > budget:
        blocks.pop()
    return Context(text="\n\n---\n\n".join(text for _, text in blocks), fiche_ids=[fid for fid, _ in blocks],
                   blocks=dict(blocks))
