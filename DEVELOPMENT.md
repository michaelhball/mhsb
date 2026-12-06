# Development & deployment

How to work on this project from a fresh machine, how the site reaches production, and how the
production setup is secured.

## 1. Prerequisites

| Tool | Why | Install |
|------|-----|---------|
| [git](https://git-scm.com/) | clone the repo | per-OS installer |
| [uv](https://docs.astral.sh/uv/) | Python, virtual environment and dependencies | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| [Node](https://nodejs.org/) | runs Dart Sass, which compiles the SCSS to CSS | `brew install node` |
| [Docker](https://www.docker.com/) | builds and runs the production image locally (optional) | Docker Desktop |
| [`gcloud`](https://cloud.google.com/sdk/docs/install) | inspects or repairs the Google Cloud setup (optional) | per-OS installer |

uv installs the right Python (3.15, pinned in `.python-version`), so no system Python is needed.

## 2. Clone & install

```bash
git clone git@github.com:michaelhball/mhsb.git    # or: https://github.com/michaelhball/mhsb.git
cd mhsb
uv sync                   # creates .venv and installs everything from uv.lock
./scripts/build_css.sh    # installs the locked Dart Sass and compiles the CSS
```

## 3. Run locally

```bash
uv run flask --app mhsb run --debug            # http://127.0.0.1:5000
uv run flask --app mhsb run --debug -p 5001    # another port
npm run watch:css                              # in a second terminal: recompile the CSS on every change
```

Local development needs no environment variables. `SECRET_KEY` (the key Flask signs session cookies
with) is unset locally: no page uses sessions, and Flask raises an error if code starts using sessions
without a key.

To run the production image instead, the way Cloud Run runs it:

```bash
docker build -t mhsb:local .
docker run --rm -p 127.0.0.1:8080:8080 --read-only --tmpfs /tmp --cap-drop=ALL mhsb:local
./scripts/smoke_test.sh http://127.0.0.1:8080
```

## 4. How styling works

- SCSS lives in `app/static/scss/`. `main.scss` is the entry point and `@use`s the partials.
- `npm run build:css` compiles `main.scss` to `app/static/styles/compiled.css`, which `base.html`
  links. `compiled.css` is generated and gitignored. `package-lock.json` locks the Dart Sass version
  for local builds and for the Docker build.
- `app/static/styles/home.css` is a separate, hand-written stylesheet that only `home.html` links.
- Footer icons are inline SVGs (Font Awesome Free). The site loads no icon font.
- The page background looks like paper: a warm off-white (`$background` in `_vars.scss`) under two
  repeating, mostly transparent images, `paper-grain.png` (fine grain) and `paper-flecks.png` (sparse
  darker flecks) in `app/static/images/`. The `paper` mixin in `_vars.scss` applies all three.
  `uv run scripts/make_paper_texture.py` writes the two images; the constants at the top of the script
  set how strong the grain and the flecks are.
- The site's mark is a bunny's head with one ear standing and one ear folded over at the top edge.
  `uv run scripts/make_favicon.py` draws it and writes the three icon files in `app/static/`:
  `favicon.svg` (black, or white when the browser shows a dark theme), `favicon.ico` (black on white,
  for browsers that cannot show the SVG), and `apple-touch-icon.png` (black on white, for the home
  screen of Apple devices). The script also writes `app/templates/mark.svg`, the mark as an inline SVG
  in the colour of the text around it. A page shows it with `{% include 'mark.svg' %}` and sizes it
  through the class `mark`; the 404 page does this.

## 5. Editing content

- **Add a mix:** add an entry to `MIXES` in `app/music.py`, newest first:
  - `id`: the SoundCloud track id, from the track's *Share → Embed* code (the number in
    `api.soundcloud.com/tracks/<id>`).
  - `color`: six lowercase hex digits without `#`, used for the player and the mix's tags.
  - `image_url`: add the artwork to `app/static/images/` and point to it.
  - `tags`: a few lowercase tags. The mixes page filters by up to two.
- **Search engines:** `INDEXED_ENDPOINTS` in `app/routes.py` names the pages that search engines should
  list. `/sitemap.xml` lists each one, and each one carries a canonical link (a tag that tells a search
  engine which address to list the page under) to its address on `agiantbunny.com`. A new page that
  should appear in search results goes in `INDEXED_ENDPOINTS`. `/robots.txt` allows every page and names
  the sitemap.
- **Menu order:** entries in `app/templates/nav.html` run from the widest word to the narrowest, so
  the right-aligned menu forms a staircase. A new entry goes where its width fits.
- The **movies / blog** nav items are disabled on purpose: greyed out and not clickable. Neither has a route.
- The **geo** nav item links to `https://geo.agiantbunny.com` (`GEO_URL` in `app/config.py`), a separate
  project with its own deployment. `/geo` redirects to the same address.
- The **Discogs Alert** page (`app/templates/discogs_alert.html`, styles in `_project.scss`) describes
  the discogs_alert project. `.project .screenshots` styles a list of `<figure>` elements for screenshots;
  the image files go in `app/static/images/` because the Content-Security-Policy allows images from
  this site only.
- The **pods** page (`app/templates/pods.html`, styles in `_project.scss`) describes bunnypod, a podcast
  player for Android. It links to the GitHub repository and its latest release, whose APK installs the
  app. A Google Play link joins them once the app is public there.
- The **bunnypod privacy policy** at `/pods/privacy` is a copy of `PRIVACY.md` in the bunnypod
  repository, which Google Play links to. Change the policy there, then run
  `uv run scripts/copy_bunnypod_privacy.py`: the script reads `PRIVACY.md` from GitHub and writes it as
  HTML to `app/templates/pods_privacy_policy.html`. Never edit that file by hand.
- **Tab titles:** a page sets its browser tab title with `{% block title %}` and falls back to
  "a giant bunny".
- **Error pages:** every unknown address shows the 404 page. `/lost` shows it on purpose, as an address
  to share it under, and keeps the status 404 so search engines do not list it.
- The **work** page (`app/templates/work.html`) lists the CV, the thesis and the published paper.

## 6. Security rules for new pages

`create_app()` in `app/__init__.py` adds security headers to every response. The
Content-Security-Policy (the header that tells the browser which resources a page may load) blocks
everything except what the templates use today. A new page has to stay inside these rules or extend
the policy in `_content_security_policy()`:

- **Styles** come from files under `/static/`, or from a `<style nonce="{{ g.csp_nonce }}">` block.
  The browser ignores `style="..."` attributes and `<style>` blocks without the nonce.
- **Scripts** are blocked entirely. A page that needs JavaScript needs a `script-src` entry first.
- **Images and fonts** load from this site only. **Frames** load from `w.soundcloud.com` only.
- **Query parameters** never reach the page as free text. `/mixes` keeps only tags that a mix carries. `/music` redirects to `/mixes` with a temporary
  redirect, which leaves the address free for a music page.

`tests/test_security_headers.py` checks these rules on every page.

## 7. Quality checks

```bash
uv run ruff check .          # lint
uv run ruff format .         # format
uv run pytest                # tests
uv run zizmor .github/       # audits the GitHub Actions workflows
uv run pre-commit install    # enable the git hooks (run once)
```

CI (`.github/workflows/ci.yml`) runs the same checks on every push and pull request, and also
builds the Docker image and smoke-tests the running container.

## 8. Deployment

The site runs on Google Cloud Run: project `mhsb-prod`, region `europe-west1`, service `mhsb`. The
service starts no instance while idle and at most two under load. Six custom addresses map to
the service (see "Custom domains" below), and the service's `*.run.app` address is switched off, so those
addresses are the only way in.
A budget on the billing account emails at 50%, 90% and 100% of 5 EUR per month.

### How a change reaches production

Every push to `main` runs three jobs in `.github/workflows/ci.yml`:

1. **Lint and tests** runs ruff, pytest and zizmor.
2. **Build and test the image** builds the Dockerfile, starts the container with a read-only
   filesystem and no privileges, and runs `scripts/smoke_test.sh` against the container.
3. **Deploy to Cloud Run** runs only on `main` after both jobs pass. The job pushes the image that
   job 2 tested to Artifact Registry, deploys that image by its digest, and runs the smoke test
   against `https://agiantbunny.com`, including the redirects from the other addresses.

The same workflow runs every Monday, so the site picks up operating-system and Python patches from
the base images without a commit. GitHub turns scheduled runs off in a public repository after 60
days without repository activity. Re-enable them on the repository's Actions page.

Deploy the current `main` by hand, or roll back:

```bash
gh workflow run ci.yml --ref main                       # rebuild and deploy main
gcloud run revisions list --service=mhsb --region=europe-west1 --project=mhsb-prod
gcloud run services update-traffic mhsb --region=europe-west1 --project=mhsb-prod \
  --to-revisions=<revision-name>=100                    # send all traffic to an older revision
gcloud run services update-traffic mhsb --region=europe-west1 --project=mhsb-prod --to-latest
```

### Who may do what

| Identity | May do | May not do |
|----------|--------|------------|
| `gh-deploy@mhsb-prod` (GitHub Actions deploys as this service account) | push images to the `mhsb` Artifact Registry repo, update the `mhsb` service, attach `mhsb-run` to the service | touch any other service, bucket, secret or project setting |
| `mhsb-run@mhsb-prod` (the site runs as this service account) | read the secret `flask-secret-key` | anything else in the project |

GitHub Actions holds no Google key. The deploy job sends Google a short-lived identity token, and
Google's workload identity provider accepts the token only when the token comes from this repository
(matched by its numeric id), from the `main` branch, and from `ci.yml`.

[`scripts/setup_infra.sh`](scripts/setup_infra.sh) creates or repairs all of the above. The script
is safe to re-run and never changes a gcloud configuration:

```bash
ACCOUNT=<personal-account>@gmail.com ./scripts/setup_infra.sh
```

For one-off `gcloud` commands, use the personal gcloud configuration `mhsb` without activating it:
`gcloud --configuration=mhsb run services describe mhsb --region=europe-west1`.

### Dependency updates

Dependabot (`.github/dependabot.yml`) opens one grouped pull request per week for each of: Python
packages, GitHub Actions, Docker base images, npm packages and pre-commit hooks. Each update waits
seven days after its release. Security fixes arrive as separate pull requests without the wait. CI
builds and smoke-tests the image on every pull request, so a green pull request is safe to merge,
and merging deploys.

### Repository settings

These settings live on GitHub, not in the repo:

- Actions may only use GitHub's own actions plus `astral-sh/setup-uv` and `google-github-actions/*`,
  and every action must be pinned to a full commit SHA.
- A ruleset on `main` blocks force pushes and deleting the branch.
- Dependabot alerts, Dependabot security updates, secret scanning and push protection are on.
- Workflows from forks need approval before they run.

### Custom domains

`agiantbunny.com` is the main address. The app redirects five other addresses to the same path on it:
`www.agiantbunny.com`, `agiantbunny.me`, `www.agiantbunny.me`, `mhsb.me` and `www.mhsb.me`.
`CANONICAL_HOST` and `REDIRECT_HOSTS` in `app/config.py` hold the names.

Each of the six addresses is a Cloud Run domain mapping. Google issues and renews the TLS certificates.
Google creates a mapping only for a domain that the project owner has verified in Google Search
Console, which takes a `TXT` record with a `google-site-verification=` value on the domain.

DNS records live at Spaceship for the `agiantbunny` domains and at GoDaddy for `mhsb.me`. Each domain has:

- `@`: four `A` and four `AAAA` records pointing at Google, and the `TXT` verification record.
- `www`: a `CNAME` to `ghs.googlehosted.com.`

GoDaddy domain forwarding stays off, because forwarding overrides the records.

A new address needs a verified domain, a domain mapping (`gcloud beta run domain-mappings create
--service=mhsb --domain=<name>`), the DNS records above, an entry in `REDIRECT_HOSTS`, and its URL in the
live smoke test in `.github/workflows/ci.yml`.

```bash
gcloud beta run domain-mappings list --region=europe-west1 --project=mhsb-prod
gcloud beta run domain-mappings describe --domain=agiantbunny.com --region=europe-west1 --project=mhsb-prod \
  --format='value(status.resourceRecords)'               # the exact records Google expects
```
