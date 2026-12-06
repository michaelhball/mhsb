from typing import NoReturn

from flask import (
    abort,
    Blueprint,
    current_app,
    redirect,
    render_template,
    request,
    Response,
    send_from_directory,
    url_for,
)
from flask.typing import ResponseReturnValue

from app.music import MIXES, TAGS

bp = Blueprint("main", __name__)

MAX_TAGS = 2

# Pages that search engines should list. The sitemap names each one, and each one carries a canonical link
# (a tag that tells a search engine which address to list the page under).
INDEXED_ENDPOINTS = ("main.home", "main.mixes", "main.work", "main.discogs_alert", "main.pods", "main.pods_privacy")


def _parse_tags(raw: str | None) -> list[str]:
    """Return the tags named in a comma-separated query value.

    The result keeps only tags that a mix carries, drops repeats, and holds at most ``MAX_TAGS`` tags, so
    no text from the URL reaches the page except a known tag.
    """
    tags: list[str] = []
    for tag in (raw or "").split(","):
        if tag in TAGS and tag not in tags:
            tags.append(tag)
    return tags[:MAX_TAGS]


def _main_address(endpoint: str) -> str:
    """Return the address of a route on the main host, whichever host the request arrived on."""
    return f"https://{current_app.config['CANONICAL_HOST']}{url_for(endpoint)}"


@bp.app_context_processor
def canonical_url() -> dict[str, str | None]:
    # base.html writes a canonical link when this value is set. The address leaves out the query string, so
    # a filtered mixes page points at the full mixes page. Error pages and redirects get no canonical link.
    endpoint = request.endpoint
    return {"canonical_url": _main_address(endpoint) if endpoint in INDEXED_ENDPOINTS else None}


@bp.get("/")
def home() -> str:
    return render_template("home.html")


@bp.get("/mixes")
def mixes() -> str:
    tags = _parse_tags(request.args.get("tags"))
    mixes = [mix for mix in MIXES if all(tag in mix["tags"] for tag in tags)]
    return render_template("mixes.html", mixes=mixes, tags=tags, no_more_tags=len(tags) >= MAX_TAGS)


@bp.get("/music")
def music() -> ResponseReturnValue:
    # The mixes page answered at this address. A temporary redirect keeps the address free for a music page.
    tags = _parse_tags(request.args.get("tags"))
    return redirect(url_for("main.mixes", tags=",".join(tags) or None), code=302)


@bp.get("/work")
def work() -> str:
    return render_template("work.html")


@bp.get("/discogs-alert")
def discogs_alert() -> str:
    return render_template("discogs_alert.html")


@bp.get("/pods")
def pods() -> str:
    return render_template("pods.html")


@bp.get("/pods/privacy")
def pods_privacy() -> str:
    return render_template("pods_privacy.html")


@bp.get("/geo")
def geo() -> ResponseReturnValue:
    return redirect(current_app.config["GEO_URL"], code=302)


@bp.get("/lost")
def lost() -> NoReturn:
    # An address to share the 404 page under. Every unknown address shows the same page; this route keeps "lost"
    # from ever becoming a real page. The status stays 404, so search engines do not list the address.
    abort(404)


@bp.get("/robots.txt")
def robots() -> Response:
    # Search engines may read every page, and this file tells them where the sitemap is.
    lines = ["User-agent: *", "Allow: /", f"Sitemap: {_main_address('main.sitemap')}"]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@bp.get("/sitemap.xml")
def sitemap() -> Response:
    urls = "".join(f"  <url><loc>{_main_address(endpoint)}</loc></url>\n" for endpoint in INDEXED_ENDPOINTS)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}"
        "</urlset>\n"
    )
    return Response(xml, mimetype="application/xml")


@bp.get("/favicon.ico")
def favicon() -> ResponseReturnValue:
    # Browsers ask for this path on pages that carry no icon link, such as the PDFs.
    return send_from_directory(current_app.static_folder, "favicon.ico")


@bp.get("/cv")
def cv() -> ResponseReturnValue:
    return send_from_directory(current_app.static_folder, "documents/michael_ball_CV.pdf")


@bp.get("/thesis")
def thesis() -> ResponseReturnValue:
    return send_from_directory(current_app.static_folder, "documents/michael_ball_thesis.pdf")
