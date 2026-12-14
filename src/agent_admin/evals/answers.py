"""Évaluation des réponses de l'agent : rapport Markdown et JSON avec contrôles automatiques (module F, J11)."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, Tour
from agent_admin import config
from agent_admin.agent.answer import MAX_TOKENS, TIMEOUT_SECONDS
from agent_admin.agent.prompts import PROMPT_VERSION
from agent_admin.agent.render import render_text
from agent_admin.agent.verify import unverified_figures
from agent_admin.evals.dataset import Question
from agent_admin.evals.report import EMBED_COST, RERANK_COST, REFORMULATION_COST, free_base, git_commit

ANSWERS_SUFFIX = "_answers"
DIGITS = re.compile(r"€|%|\b\d+\s*(?:euros?|jours?|mois|ans?)\b", re.IGNORECASE)
FIGURE = re.compile(r"\d[\d\s.,]*\s*(?:€|%|euros?|jours?|mois|ans?)(?=\W|$)", re.IGNORECASE)
SEARCH_COST = REFORMULATION_COST + RERANK_COST + EMBED_COST  # reformulation, reclassement, embedding


def unsourced_figures(short_answer: str, sourced_texts: Sequence[str]) -> list[str]:
    """Chiffres (montant, %, jours, mois, ans) de la réponse courte qu'aucun élément sourcé ne contient."""
    sourced = " ".join(sourced_texts)
    figures = [re.sub(r"\s+", " ", f).strip() for f in FIGURE.findall(short_answer)]
    return [f for f in figures if f not in sourced]


def source_status(question: Question, answer: Answer) -> str:
    """attendue / acceptable si la source principale est la bonne fiche ; citée si elle apparaît ailleurs."""
    if answer.kind == "orientation":
        return "orientation"
    if answer.main_source in question.fiches_attendues:
        return "attendue"
    if answer.main_source in question.fiches_acceptables:
        return "acceptable"
    if answer.cited_ids() & set(question.fiches_attendues + question.fiches_acceptables):
        return "citée"
    return "absente"


def check_answer(question: Question, answer: Answer, seconds: float, search_cost: float = SEARCH_COST) -> dict[str, Any]:
    """Contrôles automatiques d'une réponse (le jugement juste/incomplète/fausse reste à Pascal)."""
    model_called = answer.kind != "orientation" or bool(answer.warnings)
    sourced_texts = [item.text for item in answer.steps + answer.documents + answer.to_know + answer.leads]
    sourced_texts += [x.text for x in (answer.cost, answer.delay, answer.where) if x is not None]
    outside_elements = unsourced_figures(answer.short_answer, sourced_texts)
    # J13 : un chiffre de la réponse courte est sourcé s'il figure dans un élément ou dans les fiches envoyées
    # au modèle (le contrôle des citations du J12 l'a déjà vérifié contre les fiches citées).
    # J23 : un chiffre repris de la question de l'usager (« mon fils de 8 ans ») n'est pas inventé (comme verify.py).
    unsourced = unverified_figures(answer.short_answer,
                                   [*sourced_texts, answer.debug.get("contexte", ""), question.question])
    return {
        "id": question.id,
        "question": question.question,
        "type": question.type,
        "kind": answer.kind,
        "json_du_premier_coup": (answer.json_attempts == 1) if model_called else None,
        "source_principale": answer.main_source,
        "verdict_source": source_status(question, answer),
        "fiches_attendues": question.fiches_attendues,
        "fiches_acceptables": question.fiches_acceptables,
        "elements_retires": answer.removed_count,
        "elements_non_verifies": answer.unverified_count,
        "chiffres_sans_source": len(unsourced),
        "chiffres_sans_source_detail": unsourced,
        "chiffres_hors_elements": outside_elements,  # ancien contrôle (J11) : texte des éléments seulement
        "chiffres_bruts": len(DIGITS.findall(answer.short_answer + " " + (answer.orientation or ""))),
        "pistes": len(answer.leads),
        "avertissements": answer.warnings,
        "sources": {fid: {"titre": s.title, "url": s.url, "date_maj": s.date_maj.isoformat()}
                    for fid, s in answer.sources.items()},
        "duree_s": round(seconds, 2),
        "duree_recherche_s": answer.debug.get("duree_recherche_s"),
        "duree_modele_s": answer.debug.get("duree_modele_s"),
        "appels_modele": answer.debug.get("appels_modele", 0),
        "tokens_entree": answer.debug.get("tokens_entree", 0),
        "tokens_sortie": answer.debug.get("tokens_sortie", 0),
        "cout_modele_dollars": answer.debug.get("cout_modele_dollars", 0.0),
        "cout_recherche_dollars": round(search_cost, 6),
        "cout_estime_dollars": round(answer.debug.get("cout_modele_dollars", 0.0) + search_cost, 6),
        "texte": render_text(answer),
    }


def run_answers(questions: Sequence[Question], answer_fn: Callable[[str], Answer],
                on_result: Callable[[dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
    """Lance l'agent sur chaque question ; une erreur est notée sans arrêter le lot."""
    results = []
    for question in questions:
        start = time.perf_counter()
        try:
            answer = answer_fn(question.question)
            clarification: Answer | None = None
            if answer.kind == "clarification":  # J13 : l'éval répond « Je ne sais pas » pour obtenir la réponse
                clarification = answer
                tour = Tour(question=question.question, answer=answer,
                            choices=[UNKNOWN_CHOICE] * len(answer.questions), search=answer.debug.get("recherche"))
                answer = answer_fn(question.question, historique=[tour])
            row = check_answer(question, answer, time.perf_counter() - start)
            row["clarification"] = [q.text for q in clarification.questions] if clarification else []
            if clarification:
                extra = clarification.debug.get("cout_modele_dollars", 0.0)
                row["cout_modele_dollars"] = round(row["cout_modele_dollars"] + extra, 6)
                row["cout_estime_dollars"] = round(row["cout_estime_dollars"] + extra, 6)
        except Exception as error:  # noqa: BLE001 - on note l'erreur et on continue
            row = {"id": question.id, "question": question.question, "type": question.type,
                   "erreur": f"{type(error).__name__}: {error}",
                   "duree_s": round(time.perf_counter() - start, 2)}
        if on_result:
            on_result(row)
        results.append(row)
    return results


def summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if "erreur" not in r]
    json_checked = [r for r in ok if r["json_du_premier_coup"] is not None]
    return {
        "n": len(rows),
        "erreurs": len(rows) - len(ok),
        "json_du_premier_coup": sum(bool(r["json_du_premier_coup"]) for r in json_checked),
        "json_controles": len(json_checked),
        "source_attendue_ou_acceptable": sum(r["verdict_source"] in ("attendue", "acceptable") for r in ok),
        "chiffres_sans_source": sum(r["chiffres_sans_source"] for r in ok),
        "elements_non_verifies": sum(r.get("elements_non_verifies", 0) for r in ok),
        "clarifications": sum(bool(r.get("clarification")) for r in ok),
        "cout_total_dollars": round(sum(r.get("cout_estime_dollars", 0.0) for r in rows), 6),
        "duree_moyenne_s": round(sum(r["duree_s"] for r in ok) / len(ok), 2) if ok else 0.0,
    }


def build_answers_run(rows: Sequence[dict[str, Any]], label: str, model: str = config.MODEL_ANSWER,
                      reasoning_effort: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    return {"meta": {"date": now.isoformat(timespec="seconds"), "label": label, "commit": git_commit(),
                     "prompt_version": PROMPT_VERSION, "modele": model,
                     "reasoning_effort": reasoning_effort or "non réglé", "max_tokens": MAX_TOKENS,
                     "delai_s": TIMEOUT_SECONDS},
            "resume": summary(rows), "resultats": list(rows)}




def answers_filename(run: dict[str, Any]) -> str:
    when = datetime.fromisoformat(run["meta"]["date"])
    return when.strftime("%Y-%m-%d_%H%M") + ANSWERS_SUFFIX


def render_answers_md(run: dict[str, Any]) -> str:
    meta, s = run["meta"], run["resume"]
    lines = [
        "# Évaluation des réponses de l'agent", "",
        f"- Date : {meta['date']}", f"- Label : {meta['label'] or '–'}", f"- Commit : {meta['commit']}",
        f"- Prompt : {meta['prompt_version']}",
        f"- Modèle : {meta.get('modele', '–')} · réflexion : {meta.get('reasoning_effort', '–')} · "
        f"max_tokens : {meta.get('max_tokens', '–')} · délai : {meta.get('delai_s', '–')} s", "",
        "## Contrôles automatiques", "",
        f"- JSON valide du premier coup : {s['json_du_premier_coup']}/{s['json_controles']} (objectif : 9/10)",
        f"- Source principale attendue ou acceptable : {s['source_attendue_ou_acceptable']}/{s['n']} (objectif : 8/10)",
        f"- Chiffres sans source : {s['chiffres_sans_source']} (objectif : 0)",
        f"- Éléments retirés car un chiffre est absent de la fiche citée : {s.get('elements_non_verifies', 0)}",
        f"- Questions de clarification posées (l'évaluation répond « Je ne sais pas ») : {s.get('clarifications', 0)}",
        f"- Coût total estimé : {s['cout_total_dollars']:.4f} $ (objectif : < 0,10 $)",
        f"- Durée moyenne : {s['duree_moyenne_s']:.1f} s · erreurs : {s['erreurs']}", "",
        "## Tableau", "",
        "| Question | Verdict source | JSON 1er coup | Retirés | Non vérifiés | Chiffres sans source | Pistes | Recherche | Modèle | Tokens entrée / sortie | Coût modèle | Coût total |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in run["resultats"]:
        if "erreur" in r:
            lines.append(f"| {r['id']} | erreur après {r['duree_s']} s : {r['erreur']} | – | – | – | – | – | – | – | – | – | – |")
            continue
        json_ok = "–" if r["json_du_premier_coup"] is None else ("oui" if r["json_du_premier_coup"] else "non")
        search_s = "–" if r["duree_recherche_s"] is None else f"{r['duree_recherche_s']} s"
        model_s = "–" if r["duree_modele_s"] is None else f"{r['duree_modele_s']} s"
        lines.append(f"| {r['id']} | {r['verdict_source']} ({r['source_principale'] or '–'}) | {json_ok} | "
                     f"{r['elements_retires']} | {r.get('elements_non_verifies', 0)} | {r['chiffres_sans_source']} | {r['pistes']} | {search_s} | "
                     f"{model_s} | {r['tokens_entree']} / {r['tokens_sortie']} | {r['cout_modele_dollars']:.4f} $ | "
                     f"{r['cout_estime_dollars']:.4f} $ |")
    lines += ["", "## Réponses", "", "Notes à compléter par Pascal : juste / incomplète / fausse, ton convient (oui / non).", ""]
    for r in run["resultats"]:
        lines += [f"### {r['id']} ({r.get('type', '')})", "", f"Question : {r.get('question', '')}", ""]
        if "erreur" in r:
            lines += [f"Erreur : {r['erreur']}", ""]
            continue
        if r.get("clarification"):
            lines += ["Clarification demandée : " + " / ".join(r["clarification"]) + " → « Je ne sais pas »", ""]
        lines += [r["texte"], f"Fiches attendues : {', '.join(r['fiches_attendues']) or '–'} · "
                              f"acceptables : {', '.join(r['fiches_acceptables']) or '–'}",
                  "Notes : ______", ""]
        if r["avertissements"]:
            lines += ["Avertissements : " + " ; ".join(r["avertissements"]), ""]
    return "\n".join(lines) + "\n"


def write_answers(run: dict[str, Any], directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    base = free_base(directory, answers_filename(run))
    json_path, md_path = base.with_suffix(".json"), base.with_suffix(".md")
    json_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path.write_text(render_answers_md(run), encoding="utf-8")
    return json_path, md_path
