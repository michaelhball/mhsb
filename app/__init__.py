"""Application factory for the mhsb personal website (agiantbunny.com)."""

import secrets

from flask import Flask, g, redirect, render_template, request, Response
from werkzeug.wrappers import Response as WerkzeugResponse

from app.config import Config
from app.routes import bp

# Browser features that no page on the site uses. The response header turns each one off for the page and for
# every frame inside the page, which includes the SoundCloud players.
_DENIED_BROWSER_FEATURES = (
    "accelerometer",
    "bluetooth",
    "browsing-topics",
    "camera",
    "display-capture",
    "geolocation",
    "gyroscope",
    "hid",
    "magnetometer",
    "microphone",
    "midi",
    "payment",
    "serial",
    "usb",
)
_PERMISSIONS_POLICY = ", ".join(f"{feature}=()" for feature in _DENIED_BROWSER_FEATURES)


def create_app(config: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config)
    app.register_blueprint(bp)
    _register_error_handlers(app)
    _register_security_headers(app)
    # Registered after the security headers: Flask runs before-request functions in registration order,
    # and the header function reads the nonce that the first of them creates.
    _register_canonical_host_redirect(app)
    return app


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(404)
    def not_found(error: Exception) -> tuple[str, int]:
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(error: Exception) -> tuple[str, int]:
        return render_template("500.html"), 500


def _content_security_policy(nonce: str) -> str:
    """Build the Content-Security-Policy header value for one HTML response.

    The policy blocks every resource type by default and then allows what the templates load: stylesheets,
    images and fonts from this site, ``<style>`` blocks that carry this response's nonce, and SoundCloud
    player frames. The site ships no JavaScript, so the policy allows no script source.
    """
    return "; ".join(
        [
            "default-src 'none'",
            f"style-src 'self' 'nonce-{nonce}'",
            "img-src 'self'",
            "font-src 'self'",
            "frame-src https://w.soundcloud.com",
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
        ]
    )


def _register_security_headers(app: Flask) -> None:
    @app.before_request
    def create_csp_nonce() -> None:
        # Templates read this value as ``g.csp_nonce`` and put it on every inline ``<style>`` block.
        g.csp_nonce = secrets.token_urlsafe(16)

    @app.after_request
    def set_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        response.headers.setdefault("Permissions-Policy", _PERMISSIONS_POLICY)
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        # The policy goes on HTML pages only: browsers apply a policy on a PDF response to their own PDF viewer.
        if response.mimetype == "text/html":
            response.headers.setdefault("Content-Security-Policy", _content_security_policy(g.csp_nonce))
        return response


def _register_canonical_host_redirect(app: Flask) -> None:
    @app.before_request
    def redirect_to_canonical_host() -> WerkzeugResponse | None:
        host = request.host.partition(":")[0].lower()
        if host not in app.config["REDIRECT_HOSTS"]:
            return None
        target = f"https://{app.config['CANONICAL_HOST']}{request.path}"
        if request.query_string:
            target += "?" + request.query_string.decode("latin-1")
        return redirect(target, code=301)
