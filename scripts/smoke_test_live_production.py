#!/usr/bin/env python3
"""Verify the deployed KOV production site over HTTP after Cloudflare Pages publishes master."""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://www.kovcareeragency.org"
TIMEOUT = 25
USER_AGENT = "KOV-Production-Smoke-Test/1.0"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def request(path: str, follow: bool = True):
    url = urllib.parse.urljoin(BASE + "/", path.lstrip("/"))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(req, timeout=TIMEOUT) as response:
            return response.status, response.headers, response.read(), response.geturl()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read(), error.geturl()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def read_text(path: str, follow: bool = True):
    status, headers, body, final_url = request(path, follow=follow)
    return status, headers, body.decode("utf-8", errors="replace"), final_url


def xml_locations(document: str) -> list[str]:
    root = ET.fromstring(document)
    return [
        (node.text or "").strip()
        for node in root.iter()
        if node.tag.rsplit("}", 1)[-1] == "loc" and (node.text or "").strip()
    ]


def canonical_url(document: str) -> str | None:
    match = re.search(
        r"""<link\b(?=[^>]*\brel\s*=\s*(["'])canonical\1)[^>]*\bhref\s*=\s*(["'])(.*?)\2""",
        document,
        re.I,
    )
    return match.group(3) if match else None


def verify_indexable_html(path: str, expected_canonical: str) -> str:
    status, _headers, document, final_url = read_text(path)
    require(status == 200, f"{path}: expected HTTP 200, received {status} ({final_url})")
    require(re.search(r"<title\b[^>]*>[\s\S]*?</title>", document, re.I) is not None,
            f"{path}: missing title")
    require(canonical_url(document) == expected_canonical,
            f"{path}: canonical mismatch; expected {expected_canonical}, got {canonical_url(document)}")
    require(re.search(r"<h1\b", document, re.I) is not None, f"{path}: missing H1")
    robots = re.search(
        r"""<meta\b(?=[^>]*\bname\s*=\s*["']robots["'])(?=[^>]*\bcontent\s*=\s*["']([^"']*)["'])[^>]*>""",
        document,
        re.I,
    )
    require(not robots or "noindex" not in robots.group(1).lower(),
            f"{path}: page must remain indexable")
    return document


def wait_for_release() -> tuple[str, str, list[dict]]:
    service_marker = "What work can Private Career Representation include?"
    about_marker = "Who founded KOV Career Agency?"
    last_error = "The expected release markers have not appeared yet."
    for attempt in range(1, 25):
        try:
            service_status, _h, service, _u = read_text("/services.html")
            about_status, _h, about, _u = read_text("/about.html")
            data_status, _h, data_text, _u = read_text("/data/blog-posts.json")
            posts = json.loads(data_text) if data_status == 200 else []
            footer_status, _footer_headers, footer_script, _footer_url = read_text("/assets/uniform-footer.js?v=16")
            ready = (
                service_status == 200
                and about_status == 200
                and service_marker in service
                and about_marker in about
                and "uniform-footer.js?v=16" in service
                and "uniform-footer.js?v=16" in about
                and footer_status == 200
                and "MAX_VISIBLE_FAQ_ITEMS = 8" in footer_script
                and data_status == 200
                and isinstance(posts, list)
                and len(posts) == 4
            )
            if ready:
                return service, about, posts
            last_error = (
                f"services={service_status}, about={about_status}, blog-data={data_status}, "
                f"posts={len(posts) if isinstance(posts, list) else 'invalid'}, "
                f"service_marker={service_marker in service}, about_marker={about_marker in about}, "
                f"service_v16={'uniform-footer.js?v=16' in service}, about_v16={'uniform-footer.js?v=16' in about}, "
                f"footer_status={footer_status}, faq_cap={'MAX_VISIBLE_FAQ_ITEMS = 8' in footer_script}"
            )
        except Exception as error:  # Retry while the production deployment is propagating.
            last_error = str(error)
        print(f"Waiting for the deployed release (attempt {attempt}/24): {last_error}", flush=True)
        time.sleep(15)
    raise RuntimeError("The expected release content did not become available: " + last_error)


def main() -> None:
    service, about, posts = wait_for_release()
    print("Release markers: services FAQ and About FAQ are live; local article JSON is served.", flush=True)

    main_pages = [
        "/",
        "/about.html",
        "/services.html",
        "/pricing.html",
        "/candidate-services.html",
        "/resume-cv-writing.html",
        "/blog.html",
    ]
    for path in main_pages:
        expected = BASE + ("/" if path == "/" else path)
        document = verify_indexable_html(path, expected)
        if path in {"/services.html", "/about.html"}:
            faq_start = document.find('<section id="faq"')
            require(faq_start >= 0, f"{path}: FAQ section is missing.")
            faq_end = document.find("</section>", faq_start)
            require(faq_end >= 0, f"{path}: FAQ section is not closed.")
            faq_html = document[faq_start:faq_end + len("</section>")]
            require(faq_html.count("<section") == 1 and faq_html.count("</section>") == 1,
                    f"{path}: FAQ section has unbalanced section markup.")
            faq_count = len(re.findall(r"<details\b", faq_html, re.I))
            expected_count = 7 if path == "/services.html" else 8
            require(faq_count == expected_count,
                    f"{path}: expected {expected_count} source FAQ items, found {faq_count}.")
            require("uniform-footer.js?v=16" in document,
                    f"{path}: updated FAQ enhancement script was not cache-busted.")
            if path == "/services.html":
                require("What work can Private Career Representation include?" in faq_html,
                        "The live representation FAQ was not updated.")
            if path == "/about.html":
                require("Who founded KOV Career Agency?" in faq_html,
                        "The live About FAQ was not updated.")
        if path == "/blog.html":
            require("/data/blog-posts.json" in document or "blog-cms.js" in document,
                    "The blog page is not wired to its published article feed.")
        print(f"HTTP 200 and canonical verified: {path}", flush=True)

    # Verify the shared FAQ script itself is the new cached asset, not a stale v15 browser copy.
    footer_status, _footer_headers, footer_script, _footer_url = read_text("/assets/uniform-footer.js?v=16")
    require(footer_status == 200, f"Updated FAQ enhancement script returned HTTP {footer_status}")
    require("MAX_VISIBLE_FAQ_ITEMS = 8" in footer_script,
            "The live FAQ enhancement script does not retain up to eight questions.")
    print("FAQ content and enhancement script: 7 representation questions and 8 About questions.", flush=True)

    robots_status, _h, robots, _u = read_text("/robots.txt")
    require(robots_status == 200, f"robots.txt returned HTTP {robots_status}")
    for sitemap_path in (
        "/sitemap.xml",
        "/sitemaps/global-talent.xml",
        "/sitemaps/blog.xml",
    ):
        require((BASE + sitemap_path) in robots,
                f"robots.txt is missing sitemap reference: {sitemap_path}")

    main_map_status, _h, main_map, _u = read_text("/sitemap.xml")
    global_status, _h, global_map, _u = read_text("/sitemaps/global-talent.xml")
    blog_status, _h, blog_map, _u = read_text("/sitemaps/blog.xml")
    require(main_map_status == 200, f"Main sitemap returned HTTP {main_map_status}")
    require(global_status == 200, f"Global sitemap returned HTTP {global_status}")
    require(blog_status == 200, f"Blog sitemap returned HTTP {blog_status}")
    main_urls = xml_locations(main_map)
    global_urls = xml_locations(global_map)
    blog_urls = xml_locations(blog_map)
    require(len(main_urls) == 1424, f"Expected 1,424 candidate sitemap entries; found {len(main_urls)}")
    require(len(global_urls) == 28, f"Expected 28 Global sitemap entries; found {len(global_urls)}")
    require(len(blog_urls) == 4, f"Expected 4 blog sitemap entries; found {len(blog_urls)}")
    require(not any("/global/" in url for url in main_urls),
            "Global routes have leaked into the main candidate sitemap.")
    require(not any(re.search(r"/blog/[^/]+/", url) for url in main_urls),
            "Editorial article routes have leaked into the main candidate sitemap.")
    print("Sitemaps: 1,424 candidate URLs, 28 Global URLs, 4 editorial articles.", flush=True)

    # Every page in both independent sitemaps must resolve, be canonical and indexable.
    for absolute_url in global_urls + blog_urls:
        parsed = urllib.parse.urlparse(absolute_url)
        require(parsed.netloc == "www.kovcareeragency.org",
                f"Unexpected independent-sitemap host: {absolute_url}")
        verify_indexable_html(parsed.path, absolute_url)
    print("All 32 independently indexed Global and blog pages return 200 with correct canonicals.", flush=True)

    data_status, _h, data_text, _u = read_text("/data/blog-posts.json")
    require(data_status == 200, f"Blog article JSON returned HTTP {data_status}")
    live_posts = json.loads(data_text)
    require(len(live_posts) == 4, f"Expected 4 editorial articles, found {len(live_posts)}")
    require(all(post.get("status") == "published" and post.get("type") == "editorial" for post in live_posts),
            "Blog feed contains an unpublished or non-editorial record.")

    # Confirm that every pre-migration Global route permanently redirects to its /global/ equivalent.
    for absolute_url in global_urls:
        route = urllib.parse.urlparse(absolute_url).path
        suffix = route.removeprefix("/global/").strip("/")
        old_path = "/global-talent-sourcer" if not suffix else "/" + suffix
        for legacy_path in (old_path, old_path + ".html"):
            status, headers, _body, _url = request(legacy_path, follow=False)
            location = headers.get("Location", "")
            location_path = urllib.parse.urlparse(location).path if location else ""
            require(status == 301, f"Legacy Global URL {legacy_path} should return 301, received {status}")
            require(location_path == route,
                    f"Legacy Global URL {legacy_path} points to {location_path}, expected {route}")
    print("All 56 legacy Global URL variants tested: permanent redirects point into /global/.", flush=True)

    # Main site navigation must not advertise or link to the employer-side Global section.
    homepage = verify_indexable_html("/", BASE + "/")
    nav_blocks = re.findall(r"<nav\b[\s\S]*?</nav\s*>", homepage, re.I)
    nav_text = "\n".join(nav_blocks)
    require("/global/" not in nav_text and "Global Talent" not in nav_text,
            "The main candidate navigation is linking to or advertising Global Talent.")
    print("Main navigation remains separate from the public Global section.", flush=True)
    print("PRODUCTION SMOKE TEST PASSED.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("PRODUCTION SMOKE TEST FAILED:", error, file=sys.stderr)
        raise
