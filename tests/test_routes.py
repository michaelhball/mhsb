import re
from xml.etree import ElementTree

import pytest

from app.routes import INDEXED_ENDPOINTS


def test_home(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Michael Ball" in r.data


def test_music_lists_all_mixes(client):
    r = client.get("/mixes")
    assert r.status_code == 200
    assert b"spooky town III" in r.data


def test_music_filters_by_tag(client):
    r = client.get("/mixes?tags=halloween")
    assert r.status_code == 200
    assert b"spooky town III" in r.data  # has the halloween tag
    assert b"bavarian bluebird" not in r.data  # does not


def test_music_two_tags_disables_further_tags(client):
    r = client.get("/mixes?tags=house,techno")
    assert r.status_code == 200
    assert b"tag disabled" in r.data
    # With the tag limit reached, no tag on a mix links to a third tag.
    assert not re.search(rb'href="/mixes\?tags=[^"]*,[^"]*,', r.data)


def test_music_tag_links_add_the_tag_to_the_selection(client):
    html = client.get("/mixes?tags=house").get_data(as_text=True)
    assert 'href="/mixes?tags=house,techno"' in html


def test_music_selected_tag_links_remove_the_tag(client):
    html = client.get("/mixes?tags=house,techno").get_data(as_text=True)
    assert "href=\"/mixes?tags=techno\" class='tag'>#house" in html
    assert "href=\"/mixes?tags=house\" class='tag'>#techno" in html


def test_music_last_selected_tag_links_back_to_all_mixes(client):
    html = client.get("/mixes?tags=house").get_data(as_text=True)
    assert "href=\"/mixes\" class='tag'>#house" in html


def test_music_ignores_unknown_tags(client):
    r = client.get("/mixes?tags=<script>alert(1)</script>,not-a-tag")
    assert r.status_code == 200
    assert b"alert(1)" not in r.data
    assert b"not-a-tag" not in r.data
    assert b"spooky town III" in r.data  # no known tag was given, so every mix is listed


def test_music_ignores_tags_beyond_the_limit(client):
    html = client.get("/mixes?tags=house,techno,spooky").get_data(as_text=True)
    assert "#spooky</a>" not in html.split("page-line")[0]  # the selected-tags row holds two tags


def test_work_links_to_cv_thesis_and_paper(client):
    r = client.get("/work")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert 'href="/cv"' in html
    assert 'href="/thesis"' in html
    assert 'href="https://doi.org/10.1016/S2589-7500(24)00173-0"' in html


def test_nav_links_to_work_and_not_to_the_pdfs(client):
    nav = client.get("/mixes").get_data(as_text=True).split("</nav>")[0]
    assert 'href="/work"' in nav
    assert 'href="/cv"' not in nav
    assert 'href="/thesis"' not in nav


def test_nav_has_no_projects_entry(client):
    assert b"projects" not in client.get("/").data


@pytest.mark.parametrize(
    ("path", "title"),
    [
        ("/", "a giant bunny"),
        ("/mixes", "a giant bunny"),
        ("/work", "a giant bunny"),
        ("/discogs-alert", "discogs alert"),
        ("/pods", "bunnypod"),
        ("/pods/privacy", "bunnypod privacy policy"),
        ("/lost", "a giant bunny"),
    ],
)
def test_browser_tab_title(client, path, title):
    assert re.findall(r"<title>([^<]*)</title>", client.get(path).get_data(as_text=True)) == [title]


def test_discogs_alert_page_links_to_the_repository(client):
    r = client.get("/discogs-alert")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "discogs alert</h1>" in html
    assert 'href="https://github.com/michaelhball/discogs_alert"' in html


def test_nav_links_to_discogs_alert(client):
    assert b'href="/discogs-alert"' in client.get("/").data


def test_pods_page_links_to_the_repository_and_its_latest_release(client):
    r = client.get("/pods")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "bunnypod</h1>" in html
    assert 'href="https://github.com/michaelhball/bunny-pod"' in html
    assert 'href="https://github.com/michaelhball/bunny-pod/releases/latest"' in html
    assert 'src="/static/images/bunnypod-icon.svg"' in html
    assert '<a href="/pods/privacy">privacy policy</a>' in html


def test_pods_privacy_page_shows_the_policy(client):
    r = client.get("/pods/privacy")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "bunnypod privacy policy</h1>" in html
    assert "<p>Effective " in html
    assert "<h2>Crash reports</h2>" in html
    assert "<th>Who receives the request</th>" in html  # the markdown table became an HTML table
    assert "Privacy Policy" not in html  # the page heading replaces the policy's own title
    assert "{%" not in html


def test_nav_links_to_pods(client):
    nav = client.get("/").get_data(as_text=True).split("</nav>")[0]
    assert '<a href="/pods" class="nav-link">' in nav


def test_old_music_address_redirects_to_mixes(client):
    r = client.get("/music?tags=house,not-a-tag")
    assert r.status_code == 302
    assert r.headers["Location"] == "/mixes?tags=house"
    assert client.get("/music").headers["Location"] == "/mixes"


def test_footer_links_to_letterboxd_and_not_to_linkedin(client):
    footer = client.get("/").get_data(as_text=True).split("<footer>")[1]
    assert 'href="https://letterboxd.com/miggleball/"' in footer
    assert "linkedin" not in footer.lower()
    assert 'href="https://soundcloud.com/agiantbunny"' in footer


def test_work_page_links_to_linkedin(client):
    main = client.get("/work").get_data(as_text=True).split("<footer>")[0]
    assert 'href="https://www.linkedin.com/in/michaelhsball"' in main


def test_geo_address_redirects_to_the_geo_site(client):
    r = client.get("/geo")
    assert r.status_code == 302
    assert r.headers["Location"] == "https://geo.agiantbunny.com"


def test_nav_links_to_the_geo_site(client):
    html = client.get("/").get_data(as_text=True)
    entry = re.search(r"<li class='([^']*)'>\s*<a href=\"https://geo\.agiantbunny\.com\"", html)
    assert entry
    assert "disabled" not in entry.group(1)


def test_cv_is_pdf(client):
    r = client.get("/cv")
    assert r.status_code == 200
    assert r.headers["Content-Type"] == "application/pdf"


def test_thesis_is_pdf(client):
    r = client.get("/thesis")
    assert r.status_code == 200
    assert r.headers["Content-Type"] == "application/pdf"


def test_unknown_path_renders_branded_404(client):
    r = client.get("/no-such-page")
    assert r.status_code == 404
    assert b"Head home" in r.data


def test_lost_shows_the_404_page_with_its_status(client):
    r = client.get("/lost")
    assert r.status_code == 404
    assert b"This page doesn't exist." in r.data


def test_404_page_shows_the_mark(client):
    html = client.get("/lost").get_data(as_text=True)
    assert re.search(r'<svg class="mark" [^>]*aria-hidden="true"[^>]*><path fill-rule="evenodd" d="M', html)


def test_server_error_renders_branded_500_with_the_mark(app):
    # Tests let errors reach pytest by default; turning that off makes the app answer with its 500 page.
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/fail")
    def fail():
        raise RuntimeError("a deliberate failure")

    r = app.test_client().get("/fail")
    assert r.status_code == 500
    html = r.get_data(as_text=True)
    assert "Something went wrong on my end" in html
    assert '<svg class="mark"' in html


def test_post_is_rejected(client):
    assert client.post("/").status_code == 405


def test_favicon_is_served_at_the_root(client):
    assert client.get("/favicon.ico").status_code == 200


def test_pages_link_the_three_icons(client):
    html = client.get("/").get_data(as_text=True)
    assert '<link rel="icon" href="/static/favicon.ico" sizes="32x32">' in html
    assert '<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">' in html
    assert '<link rel="apple-touch-icon" href="/static/apple-touch-icon.png">' in html


@pytest.mark.parametrize(
    ("path", "content_types"),
    [
        ("/static/favicon.svg", {"image/svg+xml"}),
        # Python takes file types from the system's list, which names the ICO type differently on macOS and Linux.
        ("/static/favicon.ico", {"image/x-icon", "image/vnd.microsoft.icon"}),
        ("/static/apple-touch-icon.png", {"image/png"}),
    ],
)
def test_icons_are_served_as_images(client, path, content_types):
    r = client.get(path)
    assert r.status_code == 200
    assert r.mimetype in content_types


@pytest.mark.parametrize(
    ("path", "address"),
    [
        ("/", "https://agiantbunny.com/"),
        ("/mixes", "https://agiantbunny.com/mixes"),
        ("/mixes?tags=house", "https://agiantbunny.com/mixes"),
        ("/work", "https://agiantbunny.com/work"),
        ("/discogs-alert", "https://agiantbunny.com/discogs-alert"),
        ("/pods", "https://agiantbunny.com/pods"),
        ("/pods/privacy", "https://agiantbunny.com/pods/privacy"),
    ],
)
def test_pages_carry_a_canonical_link_to_the_main_address(client, path, address):
    html = client.get(path).get_data(as_text=True)
    assert re.findall(r'<link rel="canonical" href="([^"]*)">', html) == [address]


def test_error_page_carries_no_canonical_link(client):
    r = client.get("/lost")
    assert r.status_code == 404
    assert b"canonical" not in r.data


def test_robots_file_allows_every_page_and_names_the_sitemap(client):
    r = client.get("/robots.txt")
    assert r.status_code == 200
    assert r.mimetype == "text/plain"
    assert r.get_data(as_text=True) == "User-agent: *\nAllow: /\nSitemap: https://agiantbunny.com/sitemap.xml\n"


def test_sitemap_lists_the_indexed_pages_on_the_main_address(client):
    r = client.get("/sitemap.xml")
    assert r.status_code == 200
    assert r.mimetype == "application/xml"
    assert re.findall(r"<loc>([^<]*)</loc>", r.get_data(as_text=True)) == [
        "https://agiantbunny.com/",
        "https://agiantbunny.com/mixes",
        "https://agiantbunny.com/work",
        "https://agiantbunny.com/discogs-alert",
        "https://agiantbunny.com/pods",
        "https://agiantbunny.com/pods/privacy",
    ]


def test_sitemap_is_well_formed_xml(client):
    root = ElementTree.fromstring(client.get("/sitemap.xml").data)
    assert root.tag == "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset"
    assert len(root) == len(INDEXED_ENDPOINTS)
