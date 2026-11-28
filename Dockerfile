FROM node:24.22.3-bookworm-slim@sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54 AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.10.9@sha256:10902f58a1606787602f303954cea099626a4adb02acbac4c69920fe9d278f82 AS uv
FROM python:3.13.18-slim@sha256:e48f59cdba69a3cbd9ed2cf0f348d90d45a8d350d98134cf1070bc106ee9ed90 AS python-base
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ ./backend/
COPY shared/ ./shared/
COPY --from=frontend /frontend/dist ./backend/spa/
RUN DJANGO_SECRET_KEY=build-only POSTGRES_DB=unused POSTGRES_USER=unused POSTGRES_PASSWORD=unused uv run --no-sync backend/manage.py collectstatic --noinput
RUN useradd --uid 10001 --create-home notes
USER notes
EXPOSE 8000
CMD ["/app/.venv/bin/python", "/app/backend/start.py"]

FROM python-base AS checks
ENV RUFF_CACHE_DIR=/tmp/ruff_cache
USER root
RUN uv sync --frozen
USER notes

FROM frontend AS browser-checks
# Headless Chromium needs a UTF-8 locale to suggest Unicode download filenames.
ENV LANG=C.UTF-8
RUN node node_modules/playwright/cli.js install --with-deps --only-shell chromium
CMD ["npm", "run", "test:browser"]

FROM python-base AS runtime
