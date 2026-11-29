#!/usr/bin/env python3
"""Regression checks for page-specific KOV commercial journeys."""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build-commercial-ecosystem.py"
spec = importlib.util.spec_from_file_location("kov_commercial_ecosystem", SCRIPT)
assert spec and spec.loader
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)

role_row = {
    "page_family": "Role/occupation subject",
    "title": "Chief Executive Officer Career Representation in Energy, Mining and Oil and Gas | KOV",
    "path": "roles/ceo/energy-mining-oil-gas.html",
}
role_html = "<main><h1>Chief Executive Officer career representation in Energy, Mining and Oil and Gas</h1></main>"
role = builder.page_journey("/roles/ceo/energy-mining-oil-gas.html", role_row, role_html)
check(role is not None, "CEO role page must receive an individual journey")
check("Chief Executive Officer" in role["heading"] and "Energy, Mining and Oil and Gas" in role["heading"], "Role journey must use its actual role and industry")
check("decision authority" in role["problem"], "Role journey must describe the role-specific evidence problem")
check("positioning" in role["keys"] and "resume" in role["keys"], "Role journey must connect to relevant existing services")

board_row = {
    "page_family": "Role/occupation subject",
    "title": "Board Director Career Representation in Finance and Insurance | KOV",
    "path": "roles/board-director/finance-insurance.html",
}
board = builder.page_journey("/roles/board-director/finance-insurance.html", board_row,
    "<main><h1>Board Director career representation in Finance and Insurance</h1></main>")
check(board is not None and "documents" in board["keys"], "Board journeys should connect to career documents")
check(any("governance" in item.lower() for item in board["checks"]), "Board journey must foreground governance evidence")

industry_row = {
    "page_family": "Industry subject",
    "title": "Energy, Mining, Oil and Gas Careers and Representation | KOV",
    "path": "industries/energy-mining-oil-gas/index.html",
}
industry = builder.page_journey("/industries/energy-mining-oil-gas/", industry_row,
    "<main><h1>Career representation across Energy, Mining, Oil and Gas</h1></main>")
check(industry is not None and "Energy, Mining, Oil and Gas" in industry["problem"], "Industry journey must be sector-specific")

market_row = {
    "page_family": "Geography/market subject",
    "title": "Executive Career Support in Saudi Arabia | KOV",
    "path": "markets/executive-career-support-saudi-arabia.html",
}
market = builder.page_journey("/markets/executive-career-support-saudi-arabia.html", market_row,
    "<main><h1>Approach a Saudi Arabia career move with a plan.</h1></main>")
check(market is not None and "Saudi Arabia" in market["problem"], "Market journey must name the relevant destination")
check(any("immigration or legal advice" in item for item in market["checks"]), "Market journey must preserve the advice boundary")

resume_row = {
    "page_family": "Career resource/research",
    "title": "Board CV and Director Biography | KOV",
    "path": "directory/resources/board-cv-and-director-biography/index.html",
}
resume = builder.page_journey("/directory/resources/board-cv-and-director-biography/", resume_row,
    "<main><h1>Board CV and Director Biography</h1></main>")
check(resume is not None and resume["primary"] == "resume", "CV resource should connect to the existing CV service")
resource_generic = builder.page_journey("/resources/kov-founder-profile.html", {
    "page_family": "Career resource/research",
    "title": "KOV Founder Profile | Daniel Ade",
    "path": "resources/kov-founder-profile.html",
}, "<main><h1>KOV Founder Profile | Daniel Ade</h1></main>")
check(resource_generic is None, "Generic profile pages must not receive an unrelated sales CTA")

topic_link = builder.enquiry_href("positioning", "CEO career positioning in Energy")
check("service=positioning" in topic_link and "topic=" in topic_link, "Enquiry route must preselect service and carry topic")
section = builder.build_section(
    "/roles/ceo/energy-mining-oil-gas.html",
    role_row,
    [("/roles/ceo/", "Role hub"), ("/industries/energy-mining-oil-gas/", "Industry guide"),
     ("/career-positioning-optimization.html", "Career positioning")],
    {"/roles/ceo/": {"title": "CEO roles | KOV"},
     "/industries/energy-mining-oil-gas/": {"title": "Energy, Mining, Oil and Gas | KOV"}},
    role_html,
)
check("data-kov-journey-family=" in section and "Before you choose your next step" in section, "Generated page block must contain a real decision journey")
check("contact.html?service=positioning&amp;topic=" in section, "Generated page block must include a contextual contact CTA")
check("career-positioning-optimization.html" in section and "resume-cv-writing.html" in section, "Generated page block must link the mapped existing services")
check("Related Career Pathways" not in section, "Subject pages must not rely on the old generic family-only panel")

# Build search data from final staged pages, including generated journey content.
search_index_script = ROOT / "scripts" / "build-site-search-index.py"
with tempfile.TemporaryDirectory(prefix="kov-search-index-") as temporary:
    staged = Path(temporary)
    (staged / "assets").mkdir(parents=True)
    (staged / "roles" / "ceo").mkdir(parents=True)
    (staged / "sitemap.xml").write_text(
        '<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        '<url><loc>https://www.kovcareeragency.org/roles/ceo/</loc></url></urlset>',
        encoding="utf-8",
    )
    updated_lastmod = builder.update_sitemap_lastmod(staged / "sitemap.xml", {"/roles/ceo/"})
    staged_sitemap = (staged / "sitemap.xml").read_text(encoding="utf-8")
    check(updated_lastmod == 1 and "<lastmod>2026-11-29</lastmod>" in staged_sitemap,
          "Changed commercial pages must receive an accurate sitemap lastmod.")
    (staged / "roles" / "ceo" / "index.html").write_text(
        '<html><head><title>CEO Career Positioning | KOV</title>'
        '<meta name="description" content="Career positioning for CEOs."></head>'
        '<body><main><h1>CEO career direction</h1>'
        '<section data-kov-ecosystem="v1"><h2>Executive leadership evidence</h2>'
        '<p>Show verified enterprise leadership, governance responsibility and transformation outcomes.</p>'
        '</section></main></body></html>',
        encoding="utf-8",
    )
    subprocess.run(
        [sys.executable, str(search_index_script), "--root", str(staged)],
        check=True,
        capture_output=True,
        text=True,
    )
    indexed_content = (staged / "assets" / "site-search-content.js").read_text(encoding="utf-8")
    indexed_catalog = (staged / "assets" / "site-search-index.js").read_text(encoding="utf-8")
    check("verified enterprise leadership" in indexed_content.lower(),
          "Published search data must include the generated staged journey content.")
    check("CEO Career Positioning" in indexed_catalog,
          "SEO page catalogue must be generated from the staged page.")

print("KOV page-specific commercial journeys and final-stage search-index regression checks passed.")
