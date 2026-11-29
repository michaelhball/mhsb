"""Flask configuration.

``SECRET_KEY`` is the key Flask signs session cookies with. No page uses sessions, so the site runs without
a key, and Flask raises an error if code starts using sessions while the key is missing. Cloud Run supplies
the key from Secret Manager. The repository holds no fallback value.
"""

import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
