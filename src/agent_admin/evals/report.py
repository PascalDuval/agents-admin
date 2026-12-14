"""Rapports d'évaluation : résultats bruts en JSON, rapport lisible en Markdown, comparaison."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_admin import config
from agent_admin.evals.dataset import DEFAULT_LOT
from agent_admin.evals.retrieval import QuestionResult, compute_metrics

DEFAULT_REPORTS = Path("evals/rapports")
SUFFIX = "_retrieval"

# Estimations grossières du coût (pas la facturation réelle), tarifs de config.py.
REFORMULATION_COST = (600 * config.PRICE_SMALL_IN + 80 * config.PRICE_SMALL_OUT) / 1_000_000
RERANK_COST = (2200 * config.PRICE_SMALL_IN + 50 * config.PRICE_SMALL_OUT) / 1_000_000  # 20 fiches + consignes
EMBED_COST = 40 * config.PRICE_EMBED / 1_000_000


def git_commit() -> str:
    """Commit git court, ou « inconnu »."""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                             timeout=5, check=True)
        return out.stdout.strip() or "inconnu"
    except (OSError, subprocess.SubprocessError):
        return "inconnu"


def build_run(results: Sequence[QuestionResult], k: int, label: str, commit: str,
              titles: dict[str, str], options: dict[str, bool] | None = None,
              cache_stats: dict[str, int] | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Assemble une exécution complète (méta, métriques, résultats) prête à être écrite en JSON."""
    now = now or datetime.now()
    options = options or {}
    calls = sum(r.erreur is None for r in results)
    reformulation_calls = cache_stats["misses"] if cache_stats else calls
    rerank_calls = calls if options.get("rerank") else 0
    cost = (reformulation_calls * REFORMULATION_COST + rerank_calls * RERANK_COST + calls * EMBED_COST)
    wanted = {f for r in results for f in r.fiches_attendues + r.fiches_acceptables}
    return {
        "meta": {
            "date": now.isoformat(timespec="seconds"),
            "label": label,
            "k": k,
            "commit": commit,
            "nb_questions": len(results),
            "options": options,
            "cache_reformulation": cache_stats,
            "appels": {"mistral_small": reformulation_calls + rerank_calls, "embeddings": calls},
            "cout_estime_dollars": round(cost, 6),
        },
        "metriques": compute_metrics(results),
        "titres": {f: titles.get(f, "") for f in sorted(wanted)},
        "resultats": [asdict(r) for r in results],
    }


def free_base(directory: Path, stem: str) -> Path:
    """Chemin sans extension libre : ``stem``, sinon ``stem-2``, ``stem-3``… (J15 : deux rapports dans la même
    minute ne s'écrasent plus)."""
    base, number = directory / stem, 1
    while base.with_suffix(".json").exists() or base.with_suffix(".md").exists():
        number += 1
        base = directory / f"{stem}-{number}"
    return base


def run_filename(run: dict[str, Any]) -> str:
    """Nom de fichier AAAA-MM-JJ_HHMM_retrieval (sans extension)."""
    when = datetime.fromisoformat(run["meta"]["date"])
    return when.strftime("%Y-%m-%d_%H%M") + SUFFIX


def load_run(path: Path) -> dict[str, Any]:
    """Relit une exécution enregistrée en JSON."""
    return json.loads(path.read_text(encoding="utf-8"))


def find_previous(directory: Path, current: Path) -> Path | None:
    """Rapport JSON le plus récent antérieur à ``current`` (ordre des noms = ordre chronologique)."""
    older = sorted(p for p in directory.glob(f"*{SUFFIX}.json") if p.name < current.name)
    return older[-1] if older else None


def _passes(result: dict[str, Any]) -> bool:
    return result["erreur"] is None and result["rang_attendue"] is not None


def compare_runs(current: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    """Écart de score et questions qui passent ou échouent désormais (questions communes)."""
    def scored(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
        return {r["id"]: r for r in run["resultats"] if r["comportement_attendu"] == "repondre"}

    now, before = scored(current), scored(previous)
    common = sorted(set(now) & set(before))
    echouent = [q for q in common if not _passes(now[q]) and _passes(before[q])]
    return {
        "ecart_top5_attendue": round(current["metriques"]["global"]["top5_attendue"]
                                     - previous["metriques"]["global"]["top5_attendue"], 1),
        "passent": [q for q in common if _passes(now[q]) and not _passes(before[q])],
        "echouent": echouent,
        "normales_perdues": [q for q in echouent if now[q]["type"] == "normal"],
    }


def write_run(run: dict[str, Any], directory: Path = DEFAULT_REPORTS,
              reference: Path | None = None) -> tuple[Path, Path]:
    """Écrit le JSON et le Markdown (comparé à ``reference``, sinon au rapport précédent)."""
    directory.mkdir(parents=True, exist_ok=True)
    json_path = directory / f"{run_filename(run)}.json"
    json_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path = write_markdown(json_path, run, reference)
    return json_path, md_path


def write_markdown(json_path: Path, run: dict[str, Any] | None = None, reference: Path | None = None) -> Path:
    """(Ré)génère le Markdown à côté du JSON, sans appel à l'API."""
    run = run or load_run(json_path)
    reference_path = reference or find_previous(json_path.parent, json_path)
    comparison = load_run(reference_path) if reference_path else None
    md_path = json_path.with_suffix(".md")
    md_path.write_text(render_markdown(run, comparison, reference_path.name if reference_path else None),
                       encoding="utf-8")
    return md_path


# --- Markdown ------------------------------------------------------------------------------

def _metrics_table(rows: dict[str, dict[str, Any]], first: str) -> list[str]:
    lines = [f"| {first} | n | top5 attendue | top5 acceptable | rappel@20 | top1 | MRR | erreurs |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, m in rows.items():
        rappel = f"{m['rappel20']:.1f} %" if "rappel20" in m else "–"
        lines.append(f"| {name} | {m['n']} | {m['top5_attendue']:.1f} % | {m['top5_acceptable']:.1f} % "
                     f"| {rappel} | {m['top1']:.1f} % | {m['mrr']:.3f} | {m['erreurs']} |")
    return lines


def _by_lot(metrics: dict[str, Any]) -> list[str]:
    """Tableau par lot (J22) ; les rapports d'avant le J22 n'en ont pas."""
    if "par_lot" not in metrics:
        return ["Rapport antérieur au J22 : pas de score par lot (toutes les questions sont du lot J7-J8)."]
    return _metrics_table(metrics["par_lot"], "Lot")


def _fiches(ids: Sequence[str], titles: dict[str, str]) -> str:
    return ", ".join(f"{f} {titles.get(f, '')}".strip() for f in ids) or "–"


def _obtained(result: dict[str, Any]) -> list[str]:
    return [f"   {rank}. {o['id']} – {o['titre']}" for rank, o in enumerate(result["obtenues"], start=1)]


def render_markdown(run: dict[str, Any], previous: dict[str, Any] | None,
                    previous_name: str | None = None) -> str:
    """Rapport lisible : en-tête, métriques, échecs, réussites limites, hors périmètre, comparaison."""
    meta, metrics, titles = run["meta"], run["metriques"], run.get("titres", {})
    results = run["resultats"]
    answer = [r for r in results if r["comportement_attendu"] == "repondre"]
    failures = [r for r in answer if r["erreur"] is None and r["rang_attendue"] is None]
    limits = [r for r in failures if r["rang_acceptable"] is not None]
    errors = [r for r in results if r["erreur"] is not None]
    outside = [r for r in results if r["comportement_attendu"] != "repondre"]
    g = metrics["global"]

    lines = [
        "# Évaluation de la recherche", "",
        f"- Date : {meta['date']}",
        f"- Label : {meta['label'] or '–'}",
        f"- k : {meta['k']}",
        f"- Questions : {meta['nb_questions']} ({g['n']} comptées dans le score)",
        f"- Commit : {meta['commit']}",
        f"- Options : {options_text(meta.get('options', {}))}",
        f"- Cache de reformulation : {_cache_text(meta.get('cache_reformulation'))}",
        f"- Coût estimé : {meta['cout_estime_dollars']:.4f} $ "
        f"({meta['appels']['mistral_small']} appels Mistral Small + {meta['appels']['embeddings']} embeddings)",
        "",
        "## Métriques", "",
        f"**Score principal (fiche attendue dans le top {meta['k']}) : {g['top5_attendue']:.1f} %**", "",
        *_metrics_table({"global": g}, "Ensemble"), "",
        "### Par lot", "", *_by_lot(metrics), "",
        "### Par type", "", *_metrics_table(metrics["par_type"], "Type"), "",
        "### Par thème", "", *_metrics_table(metrics["par_theme"], "Thème"), "",
        f"## Échecs ({len(failures)})", "",
        "Fiche attendue absente du top k.", "",
    ]
    for r in failures:
        lines += [
            f"### {r['id']} ({r['type']}, {r['theme']}, lot {r.get('lot', DEFAULT_LOT)})", "",
            f"- Question : {r['question']}",
            f"- Question corrigée : {r['question_corrigee']}",
            f"- Requête : {r['requete_recherche']}",
            f"- Attendue : {_fiches(r['fiches_attendues'], titles)}",
            f"- Acceptables : {_fiches(r['fiches_acceptables'], titles)}",
            "- Obtenues :", *_obtained(r), "",
        ]
    lines += [f"## Réussites limites ({len(limits)})", "",
              "Fiche attendue absente, mais une fiche acceptable est présente.", ""]
    lines += [f"- {r['id']} : acceptable au rang {r['rang_acceptable']}" for r in limits] or ["Aucune."]
    lines += ["", f"## Hors périmètre ({len(outside)})", "", "1re fiche trouvée (non comptée dans le score).", ""]
    for r in outside:
        first = r["obtenues"][0] if r["obtenues"] else None
        found = f"{first['id']} – {first['titre']}" if first else "aucune"
        lines.append(f"- {r['id']} « {r['question']} » → {found}")
    if not outside:
        lines.append("Aucune.")
    lines += ["", f"## Erreurs ({len(errors)})", ""]
    lines += [f"- {r['id']} : {r['erreur']}" for r in errors] or ["Aucune."]
    lines += ["", "## Comparaison avec la référence", ""]
    if previous is None:
        lines.append("Aucun rapport de référence.")
    else:
        diff = compare_runs(run, previous)
        lines += [
            f"- Référence : {previous_name or previous['meta']['date']} "
            f"(label : {previous['meta']['label'] or '–'})",
            f"- Écart du score principal : {diff['ecart_top5_attendue']:+.1f} points",
            f"- Passent désormais : {', '.join(diff['passent']) or 'aucune'}",
            f"- Échouent désormais : {', '.join(diff['echouent']) or 'aucune'}",
            f"- Questions normales perdues (critère : aucune perte) : "
            f"{', '.join(diff['normales_perdues']) or 'aucune'}",
        ]
    return "\n".join(lines) + "\n"


def options_text(options: dict[str, bool]) -> str:
    active = [name for name, on in options.items() if on]
    return ", ".join(active) if active else "aucune"


def _cache_text(stats: dict[str, int] | None) -> str:
    if not stats:
        return "désactivé"
    return f"{stats['hits']} relues, {stats['misses']} calculées"
