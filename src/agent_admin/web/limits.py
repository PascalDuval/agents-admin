"""Protections de l'API web (J16) : limite de débit par adresse IP et garde-fou de budget, en mémoire."""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import date

from starlette.requests import HTTPConnection

from agent_admin import config

RATE_MINUTE_MESSAGE = "Vous avez posé beaucoup de questions en peu de temps. Attendez une minute, puis réessayez."
RATE_DAY_MESSAGE = ("Vous avez atteint le nombre de questions possible pour aujourd'hui. Revenez demain, ou "
                    "rendez-vous dans une France Services.")
BUDGET_MESSAGE = ("Le service a atteint sa limite du jour, revenez demain ou rendez-vous dans une France "
                  "Services.")


def client_ip(request: HTTPConnection, trust_proxy: bool = config.TRUST_PROXY_HEADERS) -> str:
    """Adresse IP du visiteur, pour les limites seulement (gardée en mémoire, jamais journalisée).

    En local (``trust_proxy`` faux) : l'adresse de la connexion ; tout ``X-Forwarded-For`` est ignoré, un client
    peut l'inventer. Sur Koyeb (``TRUST_PROXY_HEADERS=1``) : le proxy **ajoute** l'IP qui s'est connectée à lui
    **à la fin** de ``X-Forwarded-For`` (doc Koyeb, « Edge network », lue le 15/12/2026) : seule la dernière
    entrée est sûre ; les précédentes peuvent venir du client.
    """
    if trust_proxy:
        forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
        last = forwarded.split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else "inconnu"


class RateLimiter:
    """Au plus ``per_minute`` questions sur 60 s glissantes et ``per_day`` par jour, par clé (adresse IP)."""

    def __init__(self, per_minute: int = config.WEB_RATE_PER_MINUTE, per_day: int = config.WEB_RATE_PER_DAY,
                 clock: Callable[[], float] = time.monotonic, today: Callable[[], date] = date.today) -> None:
        self.per_minute = per_minute
        self.per_day = per_day
        self.clock = clock
        self.today = today
        self._recent: dict[str, deque[float]] = {}
        self._daily: dict[str, int] = {}
        self._day = today()
        self._lock = threading.Lock()

    def check(self, key: str) -> str | None:
        """Compte la question et renvoie None si elle est acceptée, sinon le message à afficher."""
        with self._lock:
            now, day = self.clock(), self.today()
            if day != self._day:  # nouveau jour : compteurs remis à zéro
                self._day, self._daily = day, {}
            recent = self._recent.setdefault(key, deque())
            while recent and now - recent[0] >= 60:
                recent.popleft()
            if self._daily.get(key, 0) >= self.per_day:
                return RATE_DAY_MESSAGE
            if len(recent) >= self.per_minute:
                return RATE_MINUTE_MESSAGE
            recent.append(now)
            self._daily[key] = self._daily.get(key, 0) + 1
            return None


class BudgetGuard:
    """Coût estimé cumulé du jour ; au-delà de ``limit`` dollars, l'agent n'appelle plus Mistral."""

    def __init__(self, limit: float = config.BUDGET_JOUR_DOLLARS, today: Callable[[], date] = date.today) -> None:
        self.limit = limit
        self.today = today
        self._day = today()
        self._spent = 0.0
        self._lock = threading.Lock()

    def _roll(self) -> None:
        if self.today() != self._day:  # minuit passé : remise à zéro
            self._day, self._spent = self.today(), 0.0

    @property
    def spent(self) -> float:
        with self._lock:
            self._roll()
            return self._spent

    def exceeded(self) -> bool:
        with self._lock:
            self._roll()
            return self._spent >= self.limit

    def add(self, cost: float) -> None:
        with self._lock:
            self._roll()
            self._spent += max(cost, 0.0)
