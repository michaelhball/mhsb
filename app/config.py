"""Flask configuration.

``SECRET_KEY`` is the key Flask signs session cookies with. No page uses sessions, so the site runs without
a key, and Flask raises an error if code starts using sessions while the key is missing. Cloud Run supplies
the key from Secret Manager. The repository holds no fallback value.
"""

import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")

    # Visitors see the site at CANONICAL_HOST. A request that arrives on one of REDIRECT_HOSTS gets a
    # permanent redirect to the same path on CANONICAL_HOST. A request on any other host, such as
    # 127.0.0.1 during development, is served as it is.
    CANONICAL_HOST = "agiantbunny.com"
    REDIRECT_HOSTS = frozenset(
        {
            "www.agiantbunny.com",
            "agiantbunny.me",
            "www.agiantbunny.me",
            "mhsb.me",
            "www.mhsb.me",
        }
    )

    # The geo project is a separate site. The menu entry "geo" links to it, and /geo redirects to it.
    GEO_URL = "https://geo.agiantbunny.com"
