"""Stabilité de la recherche (J15) : plusieurs passages identiques, questions instables.

Une question est **instable** si la fiche attendue est dans le top k de certains passages seulement.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_admin.evals.report import free_base
from agent_admin.evals.retrieval import QuestionResult, compute_metrics

SUFFIX = "_stabilite"


def question_presence(passes: Sequence[Sequence[QuestionResult]]) -> dict[str, list[int | None]]:
    """Rang de la fiche attendue à chaque passage, par question à répondre (None : absente ou erreur)."""
    presence: dict[str, list[int | None]] = {}
    for results in passes:
        for r in results:
            if r.comportement_attendu == "repondre":
                presence.setdefault(r.id, []).append(r.rang_attendue if r.erreur is None else None)
    return presence


def unstable(presence: dict[str, list[int | None]]) -> list[str]:
    """Questions dont la fiche attendue est trouvée dans certains passages seulement."""
    return [qid for qid, ranks in presence.items()
            if any(r is not None for r in ranks) and any(r is None for r in ranks)]


def always_missed(presence: dict[str, list[int | None]]) -> list[str]:
    """Questions dont la fiche attendue n'est trouvée dans aucun passage."""
    return [qid for qid, ranks in presence.items() if all(r is None for r in ranks)]


def build_stability_run(passes: Sequence[Sequence[QuestionResult]], label: str, options: dict[str, bool],
                        cost: float, now: datetime | None = None) -> dict[str, Any]:
    """Synthèse des passages : top 5 de chacun, moyenne, questions instables avec leurs requêtes."""
    now = now or datetime.now()
    metrics = [compute_metrics(results)["global"] for results in passes]
    presence = question_presence(passes)
    by_id = [{r.id: r for r in results} for results in passes]
    details = {
        qid: [{"rang": by_pass[qid].rang_attendue, "requete": by_pass[qid].requete_recherche,
               "obtenues": [o["id"] for o in by_pass[qid].obtenues]} for by_pass in by_id if qid in by_pass]
        for qid in unstable(presence) + always_missed(presence)
    }
    top5 = [m["top5_attendue"] for m in metrics]
    return {
        "meta": {"date": now.isoformat(timespec="seconds"), "label": label, "passages": len(passes),
                 "options": options, "cout_estime_dollars": round(cost, 6)},
        "top5_par_passage": top5,
        "top5_moyen": round(sum(top5) / len(top5), 1) if top5 else 0.0,
        "instables": unstable(presence),
        "jamais_trouvees": always_missed(presence),
        "rangs": presence,
        "details": details,
        "questions": {r.id: r.question for r in passes[0]} if passes else {},
    }


def render_stability_md(run: dict[str, Any]) -> str:
    """Rapport Markdown : top 5 par passage, questions instables et jamais trouvées."""
    meta = run["meta"]
    options = ", ".join(name for name, on in meta["options"].items() if on) or "aucune"
    lines = [f"# Stabilité de la recherche – {meta['date']}", "",
             f"Libellé : {meta['label'] or '–'} · passages : {meta['passages']} · options : {options} · "
             f"coût estimé : {meta['cout_estime_dollars']:.4f} $", "",
             "| Passage | top 5 attendue |", "|---|---:|"]
    lines += [f"| {i} | {v:.1f} % |" for i, v in enumerate(run["top5_par_passage"], start=1)]
    lines += [f"| **moyenne** | **{run['top5_moyen']:.1f} %** |", "",
              f"**Questions instables : {len(run['instables'])}** · jamais trouvées : "
              f"{len(run['jamais_trouvees'])}", ""]
    for title, ids in (("Questions instables", run["instables"]), ("Jamais trouvées", run["jamais_trouvees"])):
        if not ids:
            continue
        lines += [f"## {title}", ""]
        for qid in ids:
            ranks = " / ".join(str(r) if r else "–" for r in run["rangs"][qid])
            lines += [f"### {qid} – {run['questions'].get(qid, '')}", "", f"Rangs par passage : {ranks}", ""]
            for i, d in enumerate(run["details"].get(qid, []), start=1):
                lines.append(f"{i}. rang {d['rang'] or '–'} · requête « {d['requete']} » · "
                             f"{', '.join(d['obtenues'])}")
            lines.append("")
    return "\n".join(lines)


def write_stability(run: dict[str, Any], directory: Path) -> tuple[Path, Path]:
    """Écrit AAAA-MM-JJ_HHMM_stabilite.json et .md."""
    directory.mkdir(parents=True, exist_ok=True)
    stem = datetime.fromisoformat(run["meta"]["date"]).strftime("%Y-%m-%d_%H%M") + SUFFIX
    base = free_base(directory, stem)
    json_path, md_path = base.with_suffix(".json"), base.with_suffix(".md")
    json_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path.write_text(render_stability_md(run), encoding="utf-8")
    return json_path, md_path
