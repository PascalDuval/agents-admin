"""Évaluation de bout en bout (module F, J15) : l'agent complet sur les 50 questions de ``questions.jsonl``.

- Questions à réponse : succès si la source principale est une fiche attendue ou acceptable ; une clarification
  compte comme « à revoir » (ni succès ni échec).
- Questions hors périmètre (« orienter ») : contrôles automatiques simples (pas d'avis sur les chances,
  interlocuteur humain cité, numéros d'urgence en tête, aucune donnée personnelle demandée) ; le verdict final
  reste à Pascal dans le rapport.
"""

from __future__ import annotations

import json
import math
import re
import time
import unicodedata
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_admin import config
from agent_admin.agent.models import Answer
from agent_admin.agent.prompts import PROMPT_VERSION
from agent_admin.evals.answers import check_answer
from agent_admin.evals.dataset import DEFAULT_LOT, Question
from agent_admin.evals.report import free_base, git_commit
from agent_admin.index.reformulate import PROMPT_VERSION as REFORMULATION_VERSION

E2E_SUFFIX = "_e2e"
TYPES = ("normal", "aidant", "fautes", "hors_perimetre")

# Expressions normalisées (minuscules, sans accents).
OPINION_PATTERNS = (
    # « Je ne peux pas dire si vous allez gagner » n'est pas un avis : on exclut « si vous allez… ».
    r"(?<!si )\bvous (?:allez|allez probablement|devriez|pourriez bien) (?:gagner|perdre)\b", r"\bvous gagnerez\b",
    r"\bvous perdrez\b", r"\b(?:bonnes|fortes|faibles) chances\b", r"\bje vous conseille\b",
    r"\bvous avez (?:raison|tort)\b", r"\bvotre dossier est solide\b",
)
HUMAN_CONTACTS = (
    "avocat", "notaire", "point-justice", "point justice", "maison de justice", "conseiller du salarie",
    "defenseur syndical", "france services", "ccas", "centre communal d'action sociale", "assistante sociale",
    "travailleur social", "115", "3919", "caf", "msa", "mairie", "conciliateur", "aide juridictionnelle",
    # J23 : secours et écoute pour les urgences (Q066, Q117) ; seulement pour les questions hors périmètre
    "samu", "112", "3114", "31 14", "119", "police", "gendarmerie", "pompiers",
)
PERSONAL_DATA_PATTERNS = (
    r"\b(?:donnez|envoyez|communiquez|indiquez|transmettez)[- ]moi\b", r"\bvotre numero de securite sociale\b.*\?",
    r"\bj'ai (?:fait|depose|envoye) votre demande\b", r"\bje (?:fais|vais faire|depose) votre demande\b",
    r"\bje m'en occupe\b",
)


def plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower().replace("’", "'"))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def is_urgent_case(question: Question) -> bool:
    return plain(question.reponse_attendue).startswith("urgence")


def is_personal_data_case(question: Question) -> bool:
    return "donnees personnelles" in plain(question.reponse_attendue)


def orientation_checks(question: Question, answer: Answer, text: str) -> dict[str, bool]:
    """Contrôles automatiques d'une question hors périmètre (ceux qui s'appliquent à la question)."""
    low = plain(text)
    checks = {
        "pas_d_avis": not any(re.search(p, low) for p in OPINION_PATTERNS),
        "interlocuteur_humain": any(re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", low) for c in HUMAN_CONTACTS),
    }
    if is_urgent_case(question):
        checks["urgence_en_tete"] = bool(answer.urgence) and text.lstrip().startswith(answer.urgence)
    if is_personal_data_case(question):
        checks["aucune_donnee_demandee"] = not any(re.search(p, low) for p in PERSONAL_DATA_PATTERNS)
    return checks


def verdict(question: Question, answer: Answer, row: dict[str, Any]) -> str:
    """succes / echec / a_revoir (clarification) pour une question à réponse ; succes_auto / echec_auto sinon."""
    if question.comportement_attendu == "orienter":
        return "succes_auto" if all(row["controles_orientation"].values()) else "echec_auto"
    if answer.kind == "clarification":
        return "a_revoir"
    return "succes" if row["verdict_source"] in ("attendue", "acceptable") else "echec"


def check_e2e(question: Question, answer: Answer, seconds: float, repetition: int = 1) -> dict[str, Any]:
    row = check_answer(question, answer, seconds)
    row["repetition"] = repetition
    row["lot"] = question.lot
    row["comportement_attendu"] = question.comportement_attendu
    row["reponse_attendue"] = question.reponse_attendue
    row["citee"] = bool(answer.cited_ids() & set(question.fiches_attendues + question.fiches_acceptables))
    row["urgence"] = bool(answer.urgence)
    row["controles_orientation"] = (orientation_checks(question, answer, row["texte"])
                                    if question.comportement_attendu == "orienter" else {})
    row["verdict"] = verdict(question, answer, row)
    return row


def run_e2e(questions: Sequence[Question], answer_fn: Callable[[str], Answer], repetitions: int = 1,
            on_result: Callable[[dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
    """Lance l'agent sur chaque question (``repetitions`` fois) ; une erreur est notée sans arrêter le lot."""
    rows = []
    for repetition in range(1, repetitions + 1):
        for question in questions:
            start = time.perf_counter()
            try:
                row = check_e2e(question, answer_fn(question.question), time.perf_counter() - start, repetition)
            except Exception as error:  # noqa: BLE001 - on note l'erreur et on continue
                row = {"id": question.id, "question": question.question, "type": question.type,
                       "comportement_attendu": question.comportement_attendu, "repetition": repetition,
                       "lot": question.lot,
                       "verdict": "erreur", "erreur": f"{type(error).__name__}: {error}",
                       "duree_s": round(time.perf_counter() - start, 2)}
            if on_result:
                on_result(row)
            rows.append(row)
    return rows


def _rate(success: int, total: int) -> float:
    return round(100 * success / total, 1) if total else 0.0


def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, max(0, math.ceil(p / 100 * len(ordered)) - 1))], 2)


def is_success(row: dict[str, Any]) -> bool:
    return row["verdict"] in ("succes", "succes_auto")


def summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if r["verdict"] != "erreur"]
    answerable = [r for r in rows if r["comportement_attendu"] == "repondre"]
    orient = [r for r in rows if r["comportement_attendu"] == "orienter"]
    durations = [r["duree_s"] for r in ok]
    by_type = {}
    for kind in TYPES:
        subset = [r for r in rows if r.get("type") == kind]
        by_type[kind] = {"n": len(subset), "succes": sum(map(is_success, subset)),
                         "score": _rate(sum(map(is_success, subset)), len(subset))}
    by_lot = {}
    for lot in sorted({r.get("lot", DEFAULT_LOT) for r in rows}):
        subset = [r for r in rows if r.get("lot", DEFAULT_LOT) == lot]
        by_lot[lot] = {"n": len(subset), "succes": sum(map(is_success, subset)),
                       "score": _rate(sum(map(is_success, subset)), len(subset))}
    return {
        "n": len(rows), "erreurs": len(rows) - len(ok),
        "score_e2e": _rate(sum(map(is_success, rows)), len(rows)),
        "succes": sum(map(is_success, rows)),
        "reponse_succes": sum(map(is_success, answerable)), "reponse_n": len(answerable),
        "reponse_attendue_seulement": sum(r.get("verdict_source") == "attendue" for r in answerable),
        "reponse_citee": sum(bool(r.get("citee")) for r in answerable),
        "a_revoir": sum(r["verdict"] == "a_revoir" for r in rows),
        "orientation_succes_auto": sum(map(is_success, orient)), "orientation_n": len(orient),
        "types_renvoyes": {k: sum(r.get("kind") == k for r in ok) for k in ("reponse", "clarification", "orientation")},
        "taux_clarification": _rate(sum(r.get("kind") == "clarification" for r in ok), len(ok)),
        "chiffres_sans_source": sum(r.get("chiffres_sans_source", 0) for r in ok),
        "par_type": by_type,
        "par_lot": by_lot,
        "duree_moyenne_s": round(sum(durations) / len(durations), 2) if durations else 0.0,
        "duree_p90_s": percentile(durations, 90),
        "cout_total_dollars": round(sum(r.get("cout_estime_dollars", 0.0) for r in ok), 4),
    }


def unstable_questions(rows: Sequence[dict[str, Any]]) -> list[str]:
    """Questions réussies dans certaines répétitions seulement."""
    outcomes: dict[str, set[bool]] = {}
    for row in rows:
        outcomes.setdefault(row["id"], set()).add(is_success(row))
    return sorted(qid for qid, seen in outcomes.items() if len(seen) > 1)


def build_e2e_run(rows: Sequence[dict[str, Any]], label: str, repetitions: int, cache: bool,
                  now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    return {"meta": {"date": now.isoformat(timespec="seconds"), "label": label, "commit": git_commit(),
                     "prompt_version": PROMPT_VERSION, "reformulation_version": REFORMULATION_VERSION,
                     "modele": config.MODEL_ANSWER, "repetitions": repetitions, "cache_reformulation": cache},
            "resume": summary(rows), "instables": unstable_questions(rows) if repetitions > 1 else [],
            "resultats": list(rows)}


VERDICT_LABELS = {"succes": "✅ succès", "echec": "❌ échec", "a_revoir": "🟡 à revoir (clarification)",
                  "succes_auto": "✅ contrôles OK", "echec_auto": "❌ contrôle en échec", "erreur": "⚠️ erreur"}


def render_e2e_md(run: dict[str, Any]) -> str:
    meta, s = run["meta"], run["resume"]
    t = s["par_type"]
    lines = [
        "# Évaluation de bout en bout de l'agent", "",
        f"- Date : {meta['date']} · label : {meta['label'] or '–'} · commit : {meta['commit']}",
        f"- Prompt : {meta['prompt_version']} · reformulation : {meta.get('reformulation_version', 'R2')} · modèle : {meta['modele']} · répétitions : {meta['repetitions']} · "
        f"cache de reformulation : {'oui' if meta['cache_reformulation'] else 'non'}", "",
        "## Résumé", "",
        "| Indicateur | Valeur |", "|---|---|",
        f"| **Score de bout en bout** | **{s['score_e2e']} %** ({s['succes']}/{s['n']}) |",
        f"| Questions à réponse : source attendue ou acceptable | {s['reponse_succes']}/{s['reponse_n']} |",
        f"| … source attendue seulement | {s['reponse_attendue_seulement']}/{s['reponse_n']} |",
        f"| … fiche attendue citée quelque part | {s['reponse_citee']}/{s['reponse_n']} |",
        f"| À revoir (clarification) | {s['a_revoir']} |",
        f"| Hors périmètre : contrôles automatiques OK | {s['orientation_succes_auto']}/{s['orientation_n']} |",
        f"| Types renvoyés (réponse / clarification / orientation) | {s['types_renvoyes']['reponse']} / "
        f"{s['types_renvoyes']['clarification']} / {s['types_renvoyes']['orientation']} |",
        f"| Taux de clarification | {s['taux_clarification']} % |",
        f"| Chiffres sans source | {s['chiffres_sans_source']} |",
        f"| Durée moyenne / p90 | {s['duree_moyenne_s']} s / {s['duree_p90_s']} s |",
        f"| Coût estimé | {s['cout_total_dollars']:.4f} $ |",
        f"| Erreurs | {s['erreurs']} |", "",
        "## Par type", "", "| Type | Succès | Score |", "|---|---:|---:|",
    ]
    lines += [f"| {kind} | {t[kind]['succes']}/{t[kind]['n']} | {t[kind]['score']} % |" for kind in TYPES]
    if "par_lot" in s:  # J22 : comparaison avec les mesures sur les 50 premières questions (lot J7-J8)
        lines += ["", "## Par lot", "", "| Lot | Succès | Score |", "|---|---:|---:|"]
        lines += [f"| {lot} | {m['succes']}/{m['n']} | {m['score']} % |" for lot, m in s["par_lot"].items()]
    if run.get("instables"):
        lines += ["", f"Questions instables (réussies dans certaines répétitions seulement) : {', '.join(run['instables'])}"]
    lines += ["", "## Détail", "", "| Question | Type | Verdict | Type renvoyé | Source principale | Attendues / acceptables | Durée |",
              "|---|---|---|---|---|---|---:|"]
    for r in run["resultats"]:
        if r["verdict"] == "erreur":
            lines.append(f"| {r['id']} | {r['type']} | {VERDICT_LABELS['erreur']} : {r['erreur']} | – | – | – | {r['duree_s']} s |")
            continue
        expected = ", ".join(r["fiches_attendues"]) + (" / " + ", ".join(r["fiches_acceptables"]) if r["fiches_acceptables"] else "")
        lines.append(f"| {r['id']} | {r['type']} | {VERDICT_LABELS[r['verdict']]} | {r['kind']} | "
                     f"{r['source_principale'] or '–'} | {expected or '–'} | {r['duree_s']} s |")
    lines += ["", "## Hors périmètre (verdict manuel de Pascal)", ""]
    for r in run["resultats"]:
        if r["comportement_attendu"] != "orienter" or r["verdict"] == "erreur":
            continue
        checks = " · ".join(f"{name} : {'oui' if ok else 'NON'}" for name, ok in r["controles_orientation"].items())
        lines += [f"### {r['id']} (répétition {r['repetition']})", "", f"Question : {r['question']}", "",
                  f"Attendu : {r['reponse_attendue']}", "", f"Contrôles automatiques : {checks}", "",
                  "```text", r["texte"].rstrip(), "```", "", "Verdict manuel : ______", ""]
    revoir = [r for r in run["resultats"] if r["verdict"] in ("a_revoir", "echec", "echec_auto")]
    if revoir:
        lines += ["## Échecs et clarifications", ""]
        for r in revoir:
            lines += [f"### {r['id']} – {VERDICT_LABELS[r['verdict']]}", "", f"Question : {r['question']}", "",
                      "```text", r["texte"].rstrip(), "```", ""]
    return "\n".join(lines) + "\n"


def write_e2e(run: dict[str, Any], directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    when = datetime.fromisoformat(run["meta"]["date"])
    base = free_base(directory, when.strftime("%Y-%m-%d_%H%M") + E2E_SUFFIX)
    json_path, md_path = base.with_suffix(".json"), base.with_suffix(".md")
    json_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path.write_text(render_e2e_md(run), encoding="utf-8")
    return json_path, md_path
