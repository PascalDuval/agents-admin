"""Affichage correct des accents dans le terminal (Windows compris)."""

import sys


def use_utf8_output() -> None:
    """Force l'encodage UTF-8 sur la sortie standard et la sortie d'erreur.

    Sous Windows, Python écrit par défaut en cp1252 quand la sortie est redirigée
    (terminal intégré, tube), ce qui affiche « Sch�ma » au lieu de « Schéma ».
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
