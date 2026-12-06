"""Contexte envoyé au modèle : fiche n° 1 développée, fiches 2 à 5 résumées, budget de mots."""

from __future__ import annotations

from dataclasses import dataclass, field

from agent_admin.index.models import Chunk, SearchResult

LARGE_FICHE_WORDS = 2500  # plafond de la fiche n° 1 en version large
BUDGET_WORDS = 8000  # budget total du contexte
MAX_EXTRACTS = 3  # extraits par fiche dans les fiches 2 à 5
KEY_HEADINGS = ("démarche", "pièces", "coût", "délai", "où s'adresser", "où s’adresser")


@dataclass(frozen=True)
class FicheMaterial:
    """Ce qu'il faut pour rédiger le bloc d'une fiche : résultat de recherche, chapô, tous les morceaux."""

    result: SearchResult
    description: str
    chunks: list[Chunk]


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


def main_fiche_chunks(material: FicheMaterial) -> list[Chunk]:
    """Fiche entière si elle tient dans le plafond ; sinon résumé, extraits et chapitres clés, dans l'ordre."""
    if sum(c.nb_mots for c in material.chunks) <= LARGE_FICHE_WORDS:
        return sorted(material.chunks, key=lambda c: c.ordre)
    extract_ids = {c.id for c in material.result.extraits}
    priority = (
        [c for c in material.chunks if c.type == "resume"]
        + [c for c in material.chunks if c.id in extract_ids]
        + [c for c in material.chunks if any(key in c.chemin.lower() for key in KEY_HEADINGS)]
    )
    kept: dict[str, Chunk] = {}
    total = 0
    for chunk in priority:
        if chunk.id in kept or total + chunk.nb_mots > LARGE_FICHE_WORDS:
            continue
        kept[chunk.id] = chunk
        total += chunk.nb_mots
    return sorted(kept.values(), key=lambda c: c.ordre)


def main_block(material: FicheMaterial) -> str:
    body = "\n\n".join(c.texte for c in main_fiche_chunks(material))
    return f"{header(material.result)}\n\n{body}"


def summary_block(material: FicheMaterial) -> str:
    lines = [header(material.result)]
    if material.description:
        lines.append(f"Description : {material.description}")
    lines += [e.texte for e in material.result.extraits[:MAX_EXTRACTS]]
    return "\n\n".join(lines)


def build_context(materials: list[FicheMaterial], budget: int = BUDGET_WORDS) -> Context:
    """Bloc de la fiche n° 1 puis des suivantes ; les dernières fiches sont retirées si le budget est dépassé."""
    if not materials:
        return Context(text="", fiche_ids=[])
    blocks = [(materials[0].result.fiche_id, main_block(materials[0]))]
    blocks += [(m.result.fiche_id, summary_block(m)) for m in materials[1:]]
    while len(blocks) > 1 and sum(words(text) for _, text in blocks) > budget:
        blocks.pop()
    return Context(text="\n\n---\n\n".join(text for _, text in blocks), fiche_ids=[fid for fid, _ in blocks],
                   blocks=dict(blocks))
