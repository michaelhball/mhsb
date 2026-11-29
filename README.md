# mhsb

My personal website & portfolio — live at **[agiantbunny.com](https://agiantbunny.com)**.

A small, server-rendered [Flask](https://flask.palletsprojects.com/) app: no
database, no JavaScript framework. Pages are Jinja templates; styling is SCSS
compiled to CSS with [Dart Sass](https://sass-lang.com/dart-sass/); the Python
environment and dependencies are managed with [uv](https://docs.astral.sh/uv/).
The site runs as a container on Google Cloud Run. Every push to `main` is tested,
built and deployed by GitHub Actions (see [DEVELOPMENT.md](DEVELOPMENT.md)).

## Quick start

```bash
uv sync                 # create .venv and install dependencies (Python 3.15)
./scripts/build_css.sh  # compile SCSS -> app/static/styles/compiled.css (needs Node)
uv run flask --app mhsb run --debug
```

Then open <http://127.0.0.1:5000>. While editing styles, run Dart Sass in watch
mode in another terminal:

```bash
npm run watch:css
```

See **[DEVELOPMENT.md](DEVELOPMENT.md)** for setup from a fresh machine, the
content workflow, the security rules for new pages, and how deployment works.

## Layout

| Path | What |
|------|------|
| `mhsb.py` | WSGI entry point (`gunicorn mhsb:app`) |
| `app/__init__.py` | `create_app()` application factory |
| `app/routes.py` | the `main` blueprint (all routes) |
| `app/music.py` | the list of SoundCloud mixes (site content) |
| `app/config.py` | configuration (`SECRET_KEY` from the environment) |
| `app/templates/` | Jinja templates |
| `app/static/scss/` | SCSS partials + `main.scss` entry point |
| `tests/` | pytest tests |
| `Dockerfile`, `gunicorn.conf.py` | the production image and its server settings |
| `scripts/` | CSS build, smoke test, Google Cloud setup |
| `.github/` | CI and deploy workflow, Dependabot config |

## Checks

```bash
uv run pytest          # tests
uv run ruff check .    # lint
uv run ruff format .   # format
```

## License

[MIT](LICENSE)
