from flask import Blueprint, current_app, redirect, render_template, request, send_from_directory, url_for
from flask.typing import ResponseReturnValue

from app.music import MIXES, TAGS

bp = Blueprint("main", __name__)

MAX_TAGS = 2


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


@bp.get("/geo")
def geo() -> ResponseReturnValue:
    return redirect(current_app.config["GEO_URL"], code=302)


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
