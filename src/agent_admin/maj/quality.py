"""Seuils d'alerte de la mise à jour : recherche, bout en bout, taille de la base (fonctions pures)."""

from __future__ import annotations

from typing import Any

TOP5_MAX_DROP = 2.0  # points de pourcentage
E2E_MIN = 88.0  # % de bout en bout (J21 : 92 % sur 50 questions ; J23 : 88 % sur 122, décision de Pascal)
SIZE_WARNING_MB = 700.0
SIZE_ALERT_MB = 850.0
NEON_LIMIT_MB = 1024.0


def retrieval_alert(top5: float, reference: float | None) -> str | None:
    """Alerte si le top 5 baisse de plus de 2 points par rapport à la référence."""
    if reference is None or reference - top5 <= TOP5_MAX_DROP:
        return None
    return (f"La recherche baisse : {top5:.1f} % en top 5 contre {reference:.1f} % pour la référence "
            f"({reference - top5:.1f} points de moins). Regarder le rapport de recherche.")


def reference_mismatch(questions: int, reference_questions: int | None) -> str | None:
    """J22 : la référence ne vaut que pour le jeu de test sur lequel elle a été mesurée (même nombre de questions)."""
    if reference_questions == questions:
        return None
    before = f"{reference_questions} questions" if reference_questions else "un nombre de questions inconnu"
    return (f"Jeu de test modifié : recréez la référence ({questions} questions aujourd'hui, {before} pour la "
            "référence ; aucune comparaison faite). Commande : uv run python -m agent_admin.maj "
            "--nouvelle-reference")


def e2e_alerts(summary: dict[str, Any]) -> list[str]:
    """Alertes de l'évaluation de bout en bout : score sous E2E_MIN (88 %), hors périmètre incomplet."""
    alerts = []
    score = float(summary.get("score_e2e", 0.0))
    if score < E2E_MIN:
        alerts.append(f"Bout en bout : {score:.1f} % (moins de {E2E_MIN:.0f} %). Regarder le rapport e2e.")
    ok, total = summary.get("orientation_succes_auto", 0), summary.get("orientation_n", 0)
    if ok != total:
        alerts.append(f"Hors périmètre : {ok}/{total} seulement (attendu : {total}/{total}).")
    return alerts


def size_level(size_mb: float) -> tuple[str, str | None]:
    """Niveau de la taille Neon : ``ok``, ``avertissement`` (700 Mo) ou ``alerte`` (850 Mo), avec message."""
    if size_mb >= SIZE_ALERT_MB:
        return "alerte", (f"Base Neon : {size_mb:.0f} Mo sur {NEON_LIMIT_MB:.0f} Mo. Décider du passage à "
                          "halfvec (spec dédiée) avant d'atteindre la limite.")
    if size_mb >= SIZE_WARNING_MB:
        return "avertissement", f"Base Neon : {size_mb:.0f} Mo sur {NEON_LIMIT_MB:.0f} Mo (avertissement à 700 Mo)."
    return "ok", None
