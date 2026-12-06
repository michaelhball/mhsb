# CLAUDE.md

Guidance for AI agents (and humans) working in this repo. For full setup and
deployment, see [DEVELOPMENT.md](DEVELOPMENT.md).

## What this is

A small, server-rendered Flask personal site (agiantbunny.com) — no database, no JS
framework. `create_app()` in `app/__init__.py` builds the app; routes are in a
single `main` blueprint (`app/routes.py`); page content (the SoundCloud mixes)
is a Python list in `app/music.py`; views are Jinja templates in
`app/templates/`; styling is SCSS compiled to CSS by Dart Sass. The site ships
no JavaScript.

## Commands

```bash
uv sync                                    # install deps (Python 3.15)
uv run flask --app mhsb run --debug        # dev server (http://127.0.0.1:5000)
./scripts/build_css.sh                     # compile SCSS -> compiled.css (needs Node)
uv run pytest                              # tests
uv run ruff check . && uv run ruff format  # lint + format
uv run zizmor .github/                     # audit the GitHub Actions workflows
docker build -t mhsb:local .               # the production image
./scripts/smoke_test.sh <base-url>         # status and header checks against a running site
```

## Key files

| Path | Role |
|------|------|
| `mhsb.py` | WSGI entry: `app = create_app()` (`gunicorn mhsb:app`) |
| `app/__init__.py` | `create_app()` factory; error handlers; security headers and the Content-Security-Policy |
| `app/routes.py` | the `main` blueprint with all routes |
| `app/music.py` | `MIXES` (site content) and `TAGS` (the tags `/mixes` accepts) |
| `app/config.py` | config; `SECRET_KEY` from env, no default; the main address and the addresses that redirect to it |
| `app/static/scss/` | `@use` modules + `main.scss` entry |
| `package.json`, `package-lock.json` | lock the Dart Sass version; `npm run build:css` |
| `Dockerfile`, `gunicorn.conf.py` | production image (multi-stage, runs as a non-root user) and server settings |
| `scripts/smoke_test.sh` | status and header checks; CI runs it against the container and the live site |
| `scripts/make_favicon.py` | draws the site's mark (a bunny's head, one ear standing, one folded) and writes the icon files in `app/static/` and the inline `app/templates/mark.svg` |
| `scripts/copy_bunnypod_privacy.py` | copies bunnypod's `PRIVACY.md` from GitHub into `app/templates/pods_privacy_policy.html` (generated; never edit by hand) |
| `scripts/setup_infra.sh` | creates or repairs every Google Cloud resource; documents who may do what |
| `.github/workflows/ci.yml` | jobs `check`, `image`, `deploy` (deploy on `main` only, plus a weekly rebuild) |
| `.github/dependabot.yml` | weekly grouped update PRs for uv, Actions, Docker, npm, pre-commit |

## Conventions

- **uv** for everything; `uv.lock` is committed. Runtime deps are Flask and
  gunicorn only; dev tools live in the `dev` group.
- **ruff** lints and formats. Line length 120; rules `E,F,I,W,TID,UP,B`;
  **absolute imports only** (relative imports are banned); target `py315`.
- Tests are Flask test-client tests in `tests/` (run via `uv run pytest`).
- **Content-Security-Policy:** pages may not use `style="..."` attributes,
  inline `<style>` without `nonce="{{ g.csp_nonce }}"`, scripts, or resources
  from other origins. A feature that needs one of these extends
  `_content_security_policy()` in `app/__init__.py` and its tests in
  `tests/test_security_headers.py` in the same commit. See DEVELOPMENT.md §6.
- **Search engines:** a page that should appear in search results goes in
  `INDEXED_ENDPOINTS` in `app/routes.py`, which feeds `/sitemap.xml` and the
  canonical link in `base.html`.
- **Query parameters** are validated against known values before use
  (`_parse_tags` keeps only tags in `TAGS`).
- **GitHub Actions** are pinned to full commit SHAs with the version in a
  comment; the repository rejects unpinned actions. Workflows start from
  `permissions: {}` and grant per job.
- **Commits:** no AI/assistant self-attribution — omit `Co-Authored-By` and
  "Generated with …" trailers from commit messages and PRs.
- **After every push, monitor CI in the background.** Launch a non-blocking
  background watcher of the triggered run (e.g. `gh run watch <id>
  --exit-status`) so it never blocks other open work. If the run fails, diagnose
  from the logs and push a minimal fix commit right away, then re-watch — repeat
  until green. A push isn't "done" until CI passes; failures get fixed
  proactively, not left for the user.

## Gotchas

- **`app/static/styles/compiled.css` is generated and gitignored.** Never edit
  or commit it. Rebuild from SCSS with `./scripts/build_css.sh` (or
  `npm run watch:css`). A fresh clone has no CSS until built; Node must be
  installed.
- Run locally with `flask --app mhsb run --debug`. `.flaskenv` is gitignored.
- Footer icons are **inline SVGs** (Font Awesome Free); there is no Font Awesome
  dependency. `app/static/styles/home.css` is a separate hand-written file.
- **movies / blog** nav items are intentionally disabled and have no routes.
- The **geo** nav item links to `https://geo.agiantbunny.com` (`GEO_URL` in
  `app/config.py`), a separate project that this repo does not deploy. `/geo`
  redirects to the same address.
- `SECRET_KEY` has no default. No page uses sessions; Cloud Run supplies the key
  from the Secret Manager secret `flask-secret-key`.
- The GitHub repo is `michaelhball/mhsb`.
- **Deployed on Google Cloud Run** (project `mhsb-prod`, region `europe-west1`,
  service `mhsb`, runtime service account `mhsb-run`). Pushes to `main` deploy
  through the `deploy` job in `.github/workflows/ci.yml`: the job pushes the
  image that the `image` job tested to Artifact Registry and deploys it by
  digest, authenticating with Workload Identity Federation (no stored key).
  Redeploy by hand with `gh workflow run ci.yml --ref main`; roll back with
  `gcloud run services update-traffic`. See [DEVELOPMENT.md](DEVELOPMENT.md) §8.
- **gcloud:** the active gcloud configuration on this machine is a work one.
  The configuration `mhsb` holds the personal account and project `mhsb-prod`.
  Pass `--configuration=mhsb` on every command for this project; never activate
  it and never run `gcloud config set` without `--configuration=mhsb`.
- The service has no `*.run.app` address (`--no-default-url`); test against
  `https://agiantbunny.com`.
- **Addresses:** `agiantbunny.com` is the main address (`CANONICAL_HOST` in
  `app/config.py`). `www.agiantbunny.com`, `agiantbunny.me`,
  `www.agiantbunny.me`, `mhsb.me` and `www.mhsb.me` redirect to it
  (`REDIRECT_HOSTS`). Each of the six is a Cloud Run domain mapping. The
  `agiantbunny` domains are registered at Spaceship, `mhsb.me` at GoDaddy.
- The project `mhsb-prod` also hosts an unrelated private app,
  `family-documents` (own service account, bucket, Firestore database, image
  repo). Leave its resources alone.
- Port 8080 on this machine is taken by another program; map the container to
  another host port when testing locally.
