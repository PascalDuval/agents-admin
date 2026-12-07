"""Format des évènements Server-Sent Events (J16) : ``event: nom`` puis ``data: JSON`` et une ligne vide."""

from __future__ import annotations

import json
from typing import Any

SEARCH_STATUS = {"etape": "recherche", "message": "Je cherche dans les fiches officielles…"}
WRITING_STATUS = {"etape": "redaction", "message": "Je rédige la réponse…"}
ERROR_MESSAGE = "Le service est momentanément indisponible. Vous pouvez être aidé dans une France Services."


def event(name: str, data: Any = None) -> str:
    """Un évènement SSE ; le JSON tient sur une ligne (aucun saut de ligne brut dans ``data``)."""
    payload = json.dumps({} if data is None else data, ensure_ascii=False, default=str)
    return f"event: {name}\ndata: {payload}\n\n"


def parse(stream: str) -> list[tuple[str, Any]]:
    """Relit un flux SSE complet : liste de (nom, données). Sert aux tests et aux essais avec curl."""
    events = []
    for block in stream.replace("\r\n", "\n").split("\n\n"):
        name, data = "", ""
        for line in block.split("\n"):
            if line.startswith("event:"):
                name = line[len("event:"):].strip()
            elif line.startswith("data:"):
                data += line[len("data:"):].strip()
        if name:
            events.append((name, json.loads(data) if data else None))
    return events
