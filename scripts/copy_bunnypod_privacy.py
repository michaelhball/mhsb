# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown"]
# ///
"""Copy bunnypod's privacy policy from the bunnypod repository into the site's /pods/privacy page.

Run from the repository root:

    uv run scripts/copy_bunnypod_privacy.py

The script reads PRIVACY.md from the main branch of github.com/michaelhball/bunny-pod and writes the policy as
HTML to app/templates/pods_privacy_policy.html, which the page template pods_privacy.html includes. The page
template carries its own heading, so the script leaves out the policy's title line. Google Play links to
PRIVACY.md on GitHub, so PRIVACY.md stays the source: change the policy there, then run this script so the
site shows the same text.
"""

import urllib.request
from pathlib import Path

import markdown

SOURCE = "https://raw.githubusercontent.com/michaelhball/bunny-pod/main/PRIVACY.md"
TARGET = Path(__file__).resolve().parent.parent / "app" / "templates" / "pods_privacy_policy.html"
TITLE = "# bunnypod Privacy Policy"


def main() -> None:
    with urllib.request.urlopen(SOURCE, timeout=30) as response:
        text = response.read().decode("utf-8")
    title, _, body = text.partition("\n")
    if title.strip() != TITLE:
        raise SystemExit(f"PRIVACY.md starts with {title!r}, but this script expects {TITLE!r}")
    html = markdown.markdown(body, extensions=["tables"])
    # The raw block stops Jinja from reading any braces in the policy as template code.
    TARGET.write_text(
        f"{{# Written by scripts/copy_bunnypod_privacy.py from {SOURCE}. #}}\n"
        "{# Change the policy in PRIVACY.md, then run the script again. #}\n"
        f"{{% raw %}}\n{html}\n{{% endraw %}}\n"
    )
    print(f"wrote app/templates/{TARGET.name} ({TARGET.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
