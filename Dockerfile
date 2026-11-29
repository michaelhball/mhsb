# syntax=docker/dockerfile:1

# Stage "assets" compiles the SCSS. Only compiled.css leaves this stage, so Node and the npm packages
# never reach the image that serves the site.
FROM node:26-slim AS assets
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --omit=optional --no-audit --no-fund
COPY app/static/scss ./app/static/scss
RUN mkdir -p app/static/styles && npm run --silent build:css

# Stage "uv" holds the uv binary under a FROM line, where Dependabot keeps the version current.
FROM ghcr.io/astral-sh/uv:0.13 AS uv

# Stage "deps" installs the locked runtime dependencies into /app/.venv. uv stays in this stage.
FROM python:3.15-slim-trixie AS deps
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

# Stage "runtime" is the image Cloud Run serves: Python, the dependencies, the app and the compiled CSS.
FROM python:3.15-slim-trixie AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY --from=deps /app/.venv ./.venv
COPY gunicorn.conf.py mhsb.py ./
COPY app ./app
COPY --from=assets /build/app/static/styles/compiled.css app/static/styles/compiled.css

# Root owns every file above. The server runs as an unprivileged user that can read the files and cannot
# change them.
USER 65532:65532

EXPOSE 8080

# gunicorn.conf.py sets the port, the worker count and the timeout.
CMD ["gunicorn", "mhsb:app"]
