"""Sessions de conversation de l'API web (J16) : en mémoire seulement, jamais écrites sur disque.

Une session = l'historique (``list[Tour]``) et l'heure de la dernière activité. Expiration après une période
sans activité ; nombre de sessions plafonné (les plus anciennes sont supprimées). Un redémarrage efface tout.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from agent_admin import config
from agent_admin.agent.models import Tour


@dataclass
class Session:
    """Historique d'une conversation et dernière activité (horloge monotone, en secondes)."""

    history: list[Tour] = field(default_factory=list)
    last_seen: float = 0.0


class SessionStore:
    """Dictionnaire ``identifiant → Session`` protégé par un verrou (requêtes concurrentes)."""

    def __init__(self, ttl_seconds: float = config.SESSION_TTL_MINUTES * 60, max_sessions: int = config.SESSION_MAX,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.ttl = ttl_seconds
        self.max_sessions = max_sessions
        self.clock = clock
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)

    def _purge(self, now: float) -> None:
        expired = [sid for sid, s in self._sessions.items() if now - s.last_seen > self.ttl]
        for sid in expired:
            del self._sessions[sid]

    def open(self, session_id: str | None) -> tuple[str, list[Tour]]:
        """(identifiant, copie de l'historique). Identifiant absent, inconnu ou expiré : nouvelle session,
        avec un UUID4 créé par le serveur (jamais celui du client)."""
        with self._lock:
            now = self.clock()
            self._purge(now)
            session = self._sessions.get(session_id or "")
            if session is None:
                while len(self._sessions) >= self.max_sessions:  # les plus anciennes d'abord
                    oldest = min(self._sessions, key=lambda sid: self._sessions[sid].last_seen)
                    del self._sessions[oldest]
                session_id = str(uuid.uuid4())
                session = self._sessions[session_id] = Session(last_seen=now)
            session.last_seen = now
            return session_id, list(session.history)

    def save(self, session_id: str, history: list[Tour]) -> None:
        """Enregistre l'historique (si la session existe encore) et repousse son expiration."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session is not None:
                session.history = list(history)
                session.last_seen = self.clock()

    def delete(self, session_id: str) -> None:
        """Efface la session (sans erreur si elle n'existe pas)."""
        with self._lock:
            self._sessions.pop(session_id, None)
