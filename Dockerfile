# Image de l'appli « Mes démarches » pour Koyeb (J25) : API FastAPI + PWA, un seul processus.
# Construite par Koyeb depuis le dépôt GitHub ; en local : docker build -t mes-demarches .
# Aucun secret ici : MISTRAL_API_KEY et DATABASE_URL viennent des secrets Koyeb, à l'exécution.

# --- Étape 1 : dépendances exactes de uv.lock (sans pytest) -----------------------------------------------------
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

# --- Étape 2 : image finale, sans uv, utilisateur non root --------------------------------------------------------
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
# /app appartient à « app » : le cache de l'Annuaire (data/cache/annuaire) peut y être recréé à tout moment.
COPY --from=build --chown=app:app /app /app
USER app
ENV ENV=production PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000
# Un seul worker : sessions, limites et budget du jour sont en mémoire. PORT est fourni par Koyeb (8000 sinon).
# --no-proxy-headers : l'IP du visiteur est lue par web/limits.py (client_ip), selon TRUST_PROXY_HEADERS.
# --no-access-log : le journal d'accès d'uvicorn contiendrait l'adresse IP.
CMD ["sh", "-c", "exec uvicorn agent_admin.web.app:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-proxy-headers --no-access-log"]
