#!/usr/bin/env python3
"""Add static, context-aware links between KOV's existing public pages.

The builder changes only the Cloudflare Pages staging directory. It does not
rewrite source HTML, canonicals, robots directives, titles, descriptions or
structured-data source files. Routes must already exist in the public sitemap.
"""
from __future__ import annotations

import argparse
import csv
import html
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from urllib.parse import quote_plus, urljoin, urlsplit

BASE_URL = "https://www.kovcareeragency.org"
MARKER = 'data-kov-ecosystem="v1"'
STYLE_MARKER = 'data-kov-ecosystem-style'
SERVICE_URLS = {
    "representation": "/services.html",
    "positioning": "/career-positioning-optimization.html",
    "resume": "/resume-cv-writing.html",
    "linkedin": "/linkedin-profile-optimization.html",
    "documents": "/career-documents.html",
    "portfolio": "/career-portfolio-development.html",
    "website": "/personal-career-website.html",
    "coaching": "/career-coaching.html",
}
SERVICE_COPY = {
    "/services.html": ("Private Career Representation",
        "For a focused, candidate-side search with agreed research, positioning and approved outreach."),
    "/career-positioning-optimization.html": ("Career Positioning & Optimization",
        "For clarifying target roles, transferable evidence, positioning gaps and practical next steps."),
    "/resume-cv-writing.html": ("Resume and CV Services",
        "For a clearer, accurate career document aligned with the roles you intend to pursue."),
    "/linkedin-profile-optimization.html": ("LinkedIn Profile Optimization",
        "For a coherent professional profile that reflects your verified experience and direction."),
    "/career-documents.html": ("Career Documents",
        "For a defined biography, leadership summary, cover letter or other agreed professional document."),
    "/career-portfolio-development.html": ("Career Portfolio Development",
        "For organizing selected projects and evidence so readers can understand your contribution."),
    "/personal-career-website.html": ("Personal Career Website",
        "For a professional online destination built around your audience, content and agreed scope."),
    "/career-coaching.html": ("Career Coaching",
        "For structured preparation around a career decision, transition, interview or offer discussion."),
}
FAMILY_COPY = {
    "Role/occupation subject": (
        "Continue exploring this career path",
        "Connect the role with its industry context and the type of career support that may help with your next decision."
    ),
    "Industry subject": (
        "Explore the roles and decisions within this sector",
        "Move between sector context, relevant leadership roles and the career support that fits the work you are considering."
    ),
    "Geography/market subject": (
        "Connect market research to your next move",
        "Compare relevant markets and review how a focused, candidate-side search can be scoped around your location priorities."
    ),
    "Career resource/research": (
        "Put this guidance into context",
        "Continue into the relevant topic collection or the specific service that addresses the career task discussed here."
    ),
    "FAQ": (
        "Explore the practical next step",
        "Move from an answer to the service or reference material that is most relevant to the question you are working through."
    ),
    "Directory/reference subject": (
        "Keep exploring the KOV professional library",
        "Use the related category and reference routes to continue your lookup without leaving the subject area."
    ),
    "Individual service": (
        "See how this service fits the wider offer",
        "Individual Career Services can be requested separately; managed representation is a distinct engagement with its own agreed scope."
    ),
    "Managed/specialist service": (
        "See how this work fits into KOV representation",
        "Specialist pages explain a particular part of the work and lead back to the main service and agreed engagement process."
    ),
}

def norm_route(value: str) -> str:
    route = urlsplit(value).path or "/"
    if not route.startswith("/"):
        route = "/" + route
    if route != "/" and not route.lower().endswith(".html") and not route.endswith("/"):
        route += "/"
    return route

def load_sitemap(path: Path) -> set[str]:
    root = ET.parse(path).getroot()
    routes = set()
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "loc" and node.text:
            routes.add(norm_route(node.text.strip()))
    if not routes:
        raise SystemExit("The sitemap contained no public URLs.")
    return routes

def update_sitemap_lastmod(path: Path, changed_routes: set[str]) -> int:
    """Set lastmod on only the routes whose staged HTML was changed in this build."""
    if not changed_routes:
        return 0
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", namespace)
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    tree = ET.parse(path, parser=parser)
    root = tree.getroot()
    updated = 0
    for url_node in root.findall(f"{{{namespace}}}url"):
        loc = url_node.find(f"{{{namespace}}}loc")
        if loc is None or not loc.text:
            continue
        route = norm_route(urlsplit(loc.text.strip()).path)
        if route not in changed_routes:
            continue
        lastmod = url_node.find(f"{{{namespace}}}lastmod")
        if lastmod is None:
            lastmod = ET.SubElement(url_node, f"{{{namespace}}}lastmod")
        lastmod.text = "2026-11-29"
        updated += 1
    if updated != len(changed_routes):
        raise SystemExit(
            f"Sitemap lastmod reconciliation failed: updated {updated} of {len(changed_routes)} changed routes."
        )
    tree.write(path, encoding="UTF-8", xml_declaration=True)
    return updated

def load_page_map(path: Path) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        result = {}
        for row in rows:
            canonical = row.get("canonical", "").strip()
            file_path = row.get("path", "").strip().replace("\\", "/").lstrip("/")
            if not canonical or not file_path:
                continue
            route = norm_route(canonical)
            result[route] = {key: (value or "").strip() for key, value in row.items()}
            result[route]["_file_path"] = file_path
        return result

def service_for(row: dict[str, str]) -> str | None:
    text = " ".join((row.get("path", ""), row.get("title", ""),
                     row.get("customer_need_to_answer", ""))).lower()
    rules = [
        (r"linkedin", SERVICE_URLS["linkedin"]),
        (r"resume|\bcv\b|curriculum vitae", SERVICE_URLS["resume"]),
        (r"portfolio|work sample|case stud", SERVICE_URLS["portfolio"]),
        (r"personal career website|professional website|career website", SERVICE_URLS["website"]),
        (r"interview|offer|negotiat|coaching", SERVICE_URLS["coaching"]),
        (r"biograph|cover letter|leadership summary|career document", SERVICE_URLS["documents"]),
        (r"transition|positioning|transferable|career direction|role change", SERVICE_URLS["positioning"]),
    ]
    for pattern, route in rules:
        if re.search(pattern, text):
            return route
    family = row.get("page_family", "")
    if family in {"Role/occupation subject", "Industry subject", "Geography/market subject",
                  "Managed/specialist service"}:
        return SERVICE_URLS["representation"]
    return None

def file_for_route(route: str, pages: dict[str, dict[str, str]], output_root: Path) -> Path | None:
    row = pages.get(route)
    if not row:
        return None
    candidate = (output_root / row["_file_path"]).resolve()
    try:
        candidate.relative_to(output_root.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None

def title_for(route: str, pages: dict[str, dict[str, str]]) -> str:
    row = pages.get(route, {})
    title = row.get("title", "").strip()
    if title:
        return re.sub(r"\s*\|\s*KOV.*$", "", title).replace("&amp;", "&")
    return route.rstrip("/").split("/")[-1].replace("-", " ").replace(".html", "").title()

def existing_body_routes(main_html: str, current_route: str) -> set[str]:
    found = set()
    base = urljoin(BASE_URL, current_route)
    for href in re.findall(r"""\bhref\s*=\s*["']([^"'#]+)(?:#[^"']*)?["']""", main_html, flags=re.I):
        absolute = urljoin(base, html.unescape(href.strip()))
        parsed = urlsplit(absolute)
        if parsed.netloc and parsed.netloc not in {"www.kovcareeragency.org", "kovcareeragency.org"}:
            continue
        if parsed.path:
            found.add(norm_route(parsed.path))
    return found

def parent_route(route: str) -> str | None:
    parts = [part for part in route.strip("/").split("/") if part]
    if len(parts) < 2:
        return None
    return "/" + "/".join(parts[:-1]) + "/"

def candidate_links(route: str, row: dict[str, str], pages: dict[str, dict[str, str]],
                    public_routes: set[str]) -> list[tuple[str, str]]:
    family = row.get("page_family", "")
    links: list[tuple[str, str]] = []

    def add(target: str | None, description: str) -> None:
        if not target:
            return
        target = norm_route(target)
        if target == route or target not in public_routes or target not in pages:
            return
        if any(existing == target for existing, _ in links):
            return
        links.append((target, description))

    if family == "Role/occupation subject":
        parts = [p for p in route.strip("/").split("/") if p]
        if len(parts) >= 3 and parts[0] == "roles":
            role_hub = "/" + parts[0] + "/" + parts[1] + "/"
            industry_slug = parts[-1].replace(".html", "")
            add(role_hub, "Return to the broader role guide and compare the mandate, evidence and career questions for this position.")
            add("/industries/" + industry_slug + "/", "Review the operating context and related career paths within this industry.")
        elif len(parts) >= 2 and parts[0] == "roles":
            prefix = route.rstrip("/") + "/"
            pair_routes = sorted(x for x in public_routes if x.startswith(prefix) and x.endswith(".html"))
            for pair in pair_routes[:2]:
                add(pair, "Compare how this role is discussed in a specific industry context.")
        add(SERVICE_URLS["positioning"], SERVICE_COPY[SERVICE_URLS["positioning"]][1])
        add(SERVICE_URLS["representation"], SERVICE_COPY[SERVICE_URLS["representation"]][1])

    elif family == "Industry subject":
        parts = [p for p in route.strip("/").split("/") if p]
        if len(parts) >= 2 and parts[0] == "industries":
            industry_slug = parts[1]
            add("/industries/", "Browse the wider industry library and compare sector contexts.")
            pair_routes = sorted(x for x in public_routes if x.startswith("/roles/") and x.endswith("/" + industry_slug + ".html"))
            for pair in pair_routes[:2]:
                add(pair, "Explore a leadership role in this industry.")
        add(SERVICE_URLS["positioning"], SERVICE_COPY[SERVICE_URLS["positioning"]][1])

    elif family == "Geography/market subject":
        add("/countries-we-serve.html", "Browse the country and market reference pages.")
        lowered = (route + " " + row.get("title", "")).lower()
        if "dubai" in lowered:
            add("/markets/executive-job-search-uae.html", "Compare Dubai with the wider UAE search context.")
        elif "uae" in lowered or "united arab emirates" in lowered:
            add("/markets/executive-job-search-dubai.html", "Review the Dubai-specific market context.")
        elif "saudi" in lowered:
            add("/markets/executive-career-support-saudi-arabia.html", "Review the Saudi Arabia market page and its scope considerations.")
        add(SERVICE_URLS["representation"], SERVICE_COPY[SERVICE_URLS["representation"]][1])

    elif family == "Career resource/research":
        parent = parent_route(route)
        if parent and parent.startswith("/directory/"):
            add(parent, "Return to the related resource collection and explore the surrounding topics.")
        elif parent and parent.startswith("/resources/"):
            add(parent, "Browse the related resource collection.")
        service = service_for(row)
        if service:
            add(service, SERVICE_COPY[service][1])
        if "/roles/" in route or "executive" in row.get("title", "").lower():
            add("/roles/", "Browse the role library and compare leadership paths before deciding which career support is relevant.")

    elif family == "FAQ":
        add("/faq/index.html", "Browse the wider question library.")
        service = service_for(row)
        if service:
            add(service, SERVICE_COPY[service][1])
        else:
            add("/services.html", SERVICE_COPY["/services.html"][1])

    elif family == "Directory/reference subject":
        parent = parent_route(route)
        if parent and parent.startswith("/directory/"):
            add(parent, "Return to the parent collection and browse related reference material.")
        add("/directory/", "Open the KOV professional library index.")
        add("/site-directory.html", "Use the full site directory to find another topic.")

    elif family == "Individual service":
        add("/candidate-services.html", "Compare this service with the other standalone career services.")
        add("/services.html", "Understand the separate managed representation service.")
        service = service_for(row)
        if service and service != route:
            add(service, SERVICE_COPY[service][1])

    elif family == "Managed/specialist service":
        add("/services.html", "Return to the main Private Career Representation service and its agreed scope.")
        add("/how-it-works.html", "Review the stages, approvals and responsibilities in the representation process.")
        service = service_for(row)
        if service and service != SERVICE_URLS["representation"]:
            add(service, SERVICE_COPY[service][1])

    return links[:3]


def plain_text(markup: str) -> str:
    value = re.sub(r"<[^>]+>", " ", markup or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def page_h1(document: str) -> str:
    match = re.search(r"<h1\b[^>]*>(.*?)</h1\s*>", document, flags=re.I | re.S)
    return plain_text(match.group(1)) if match else ""

def clean_topic(value: str, limit: int = 140) -> str:
    value = re.sub(r"[\r\n\t]+", " ", html.unescape(value or ""))
    value = re.sub(r"\s+", " ", value).strip(" .|—-")
    return value[:limit].rstrip(" .|—-")

def slug_label(slug: str) -> str:
    acronyms = {
        "ceo": "CEO", "cfo": "CFO", "cio": "CIO", "ciso": "CISO",
        "cto": "CTO", "cmo": "CMO", "coo": "COO", "chro": "CHRO",
        "vp": "VP", "hr": "HR", "ai": "AI", "it": "IT", "uk": "UK",
        "usa": "U.S.", "us": "U.S.", "uae": "UAE", "eu": "EU",
        "3pl": "3PL",
    }
    words = [word for word in re.split(r"[-_\s]+", re.sub(r"\.html$", "", slug or "")) if word]
    return " ".join(acronyms.get(word.lower(), word.capitalize()) for word in words)

def route_topic(route: str, row: dict[str, str], document: str) -> str:
    h1 = page_h1(document)
    title = clean_topic(row.get("title", ""))
    if h1 and not re.search(r"\b(?:public research draft|staging preview)\b", h1, re.I):
        return clean_topic(h1)
    return title or slug_label(route.strip("/").split("/")[-1])

def role_context(route: str, row: dict[str, str], document: str) -> tuple[str, str]:
    parts = [part for part in route.strip("/").split("/") if part]
    source = page_h1(document) or clean_topic(row.get("title", ""))
    match = re.match(r"(.+?)\s+career representation\s+in\s+(.+?)\s*[.!]?$", source, re.I)
    if not match:
        match = re.match(r"(.+?)\s+career support\s+in\s+(.+?)\s*[.!]?$", source, re.I)
    role, industry = (clean_topic(match.group(1)), clean_topic(match.group(2))) if match else ("", "")
    if len(parts) >= 2 and parts[0] == "roles":
        role = role or slug_label(parts[1])
        if parts[-1] == "index.html" and parts[1] == "index":
            role = clean_topic(source) or "Leadership roles"
        if not industry and len(parts) >= 3 and parts[-1].endswith(".html") and parts[-1] != "index.html":
            industry = slug_label(parts[-1])
    elif len(parts) == 1 or (len(parts) == 2 and parts[-1] == "index.html"):
        role = role or clean_topic(source) or "Career direction"
    return role or "career direction", industry or "the relevant sector"

def role_evidence(role: str) -> list[str]:
    text = role.lower()
    if any(term in text for term in ("board", "non-executive", "chair")):
        return [
            "Separate executive operating responsibility from board or oversight contribution.",
            "Identify governance, committee, risk, strategy and stakeholder evidence you can substantiate.",
            "Clarify the board mandate, organization type and time commitment that would fit.",
        ]
    if any(term in text for term in ("chief executive", "ceo", "managing director", "managing partner", "president")):
        return [
            "Make the enterprise or business-unit mandate, reporting relationship and decision authority clear.",
            "Connect the operating context, leadership scale and transformation work to verifiable outcomes.",
            "Distinguish your own decisions from collective results and organization-wide performance.",
        ]
    if any(term in text for term in ("chief financial", "cfo", "finance", "accounting", "treasury")):
        return [
            "Clarify the financial remit: reporting, planning, controls, capital, investment or business partnering where applicable.",
            "Show the decisions you owned or supported and the stakeholders involved.",
            "Use accurate measures and explain the period, scope and your contribution to each outcome.",
        ]
    if any(term in text for term in ("technology", "cio", "cto", "ciso", "data", "cyber", "product", "engineering")):
        return [
            "Describe the systems, products, platforms or technical remit you actually led.",
            "Show delivery scope, governance, risk ownership and cross-functional decision-making where relevant.",
            "Separate technical depth from management scope and substantiate the outcomes you claim.",
        ]
    if any(term in text for term in ("people", "human resources", "chro", "hr", "talent", "learning")):
        return [
            "Clarify workforce, culture, organization-design or talent responsibilities that formed part of your remit.",
            "Show how your work connected to business priorities and stakeholder decisions.",
            "Distinguish programmes you led from outcomes owned by the wider organization.",
        ]
    if any(term in text for term in ("sales", "revenue", "marketing", "growth", "business development", "commercial")):
        return [
            "Define the customers, markets, channels or commercial responsibilities covered by your role.",
            "Connect strategy and execution to outcomes that can be attributed to your contribution.",
            "Explain the team, budget, partner or regional scope behind the results.",
        ]
    if any(term in text for term in ("operations", "supply chain", "procurement", "logistics", "manufacturing")):
        return [
            "Set out the operational remit, service or delivery model and constraints you were accountable for.",
            "Describe the scale of teams, locations, assets, suppliers or programmes where relevant.",
            "Use verified evidence of quality, reliability, cost, safety or delivery outcomes where applicable.",
        ]
    return [
        "Define the functional remit, decision rights and level of accountability you actually held.",
        "Connect projects, teams, customers, budgets or specialist work to the target role's stated requirements.",
        "Separate direct experience from transferable experience and support both with evidence.",
    ]

def service_specs(keys: list[str]) -> list[str]:
    key_to_route = {
        "representation": SERVICE_URLS["representation"],
        "positioning": SERVICE_URLS["positioning"],
        "resume": SERVICE_URLS["resume"],
        "linkedin": SERVICE_URLS["linkedin"],
        "documents": SERVICE_URLS["documents"],
        "portfolio": SERVICE_URLS["portfolio"],
        "website": SERVICE_URLS["website"],
        "coaching": SERVICE_URLS["coaching"],
    }
    seen = set()
    result = []
    for key in keys:
        target = key_to_route.get(key)
        if target and target not in seen:
            seen.add(target)
            result.append(target)
    return result[:3]

def resource_service(row: dict[str, str], document: str) -> str | None:
    title = " ".join((row.get("path", ""), row.get("title", ""), page_h1(document))).lower()
    rules = [
        (r"linkedin", "linkedin"),
        (r"resume|\bcv\b|curriculum vitae", "resume"),
        (r"portfolio|work sample|project evidence", "portfolio"),
        (r"personal career website|professional website|career website", "website"),
        (r"interview|assessment centre|structured interview|offer discussion|career coaching|salary|compensation|negotiat", "coaching"),
        (r"cover letter|biograph|leadership summary|career document|board cv|director biography", "documents"),
        (r"confidential consultation|request.*representation|career representation|reverse recruit|executive job search|candidate success|private search|case stud|anonymous executive review", "representation"),
        (r"career transition|career change|role change|transferable|market|country|mobility|cross-border|relocation|job search|career direction|positioning|executive career outcome|career readiness", "positioning"),
    ]
    for pattern, key in rules:
        if re.search(pattern, title, re.I):
            return key
    return None

def enquiry_href(service_key: str, topic: str) -> str:
    safe_topic = quote_plus(clean_topic(topic, 120))
    return f"/contact.html?service={service_key}&amp;topic={safe_topic}"

def page_journey(route: str, row: dict[str, str], document: str) -> dict[str, object] | None:
    family = row.get("page_family", "")
    if family == "Role/occupation subject":
        role, industry = role_context(route, row, document)
        role_text = role.lower()
        if any(term in role_text for term in ("board", "non-executive", "chair")):
            keys, primary, focus = ["documents", "resume"], "documents", "governance, oversight and board-facing evidence"
        elif any(term in role_text for term in ("chief", "ceo", "cfo", "cio", "cto", "ciso", "chro", "cmo", "coo", "managing director", "managing partner")):
            keys, primary, focus = ["positioning", "resume", "linkedin"], "positioning", "mandate, decision authority and attributable leadership outcomes"
        else:
            keys, primary, focus = ["positioning", "resume"], "positioning", "functional scope, relevant evidence and the next level of responsibility"
        return {
            "eyebrow": f"ROLE- AND INDUSTRY-SPECIFIC CAREER DECISION · {role} · {industry}",
            "heading": f"Make your {role} experience relevant to {industry} opportunities",
            "problem": (
                f"For a {role} move in {industry}, a title alone does not show the mandate you held. "
                f"A decision-maker needs to understand your {focus}, the context in which you worked and "
                "the outcomes you can support with accurate evidence."
            ),
            "checks": role_evidence(role) + [
                f"Explain how your experience relates to the operating context of {industry}, without assuming every employer has the same structure."
            ],
            "keys": keys, "primary": primary, "topic": f"{role} career positioning in {industry}",
            "cta": f"Discuss your {role} career direction", "managed": True,
        }

    if family == "Industry subject":
        topic = route_topic(route, row, document)
        industry = clean_topic(topic.replace("Careers and Representation", "").replace("Career representation across", ""))
        return {
            "eyebrow": f"INDUSTRY-SPECIFIC CAREER POSITIONING · {industry}",
            "heading": f"Show how your experience fits the work in {industry}",
            "problem": (
                f"The challenge is not simply saying that you have worked in {industry}. "
                "It is showing which parts of your experience match the specific organization's operating model, "
                "role mandate and decision context."
            ),
            "checks": [
                f"Identify the subsector, value-chain area or operating environment within {industry} that you know directly.",
                "Connect your remit to the projects, customers, assets, services, teams or decisions you actually handled.",
                "Separate direct experience from adjacent or transferable experience and support each with evidence.",
            ],
            "keys": ["positioning", "resume"], "primary": "positioning",
            "topic": f"career positioning in {industry}", "cta": f"Discuss your career direction in {industry}",
            "managed": True,
        }

    if family == "Geography/market subject":
        title = clean_topic(row.get("title", ""))
        match = re.search(r"(?:career support|job search|career move|market research guide|career market)\s+(?:in|for|to)\s+(.+?)(?:\s*[|—-]\s*KOV.*)?$", title, re.I)
        topic = route_topic(route, row, document)
        market = clean_topic(match.group(1)) if match else clean_topic(re.sub(r"^(?:Executive\s+)?(?:Career Support|Job Search Support|Job Search)\s+", "", topic, flags=re.I))
        if route.rstrip("/") in {"/countries-we-serve", "/countries-we-serve.html"}:
            market = "the countries and markets you are considering"
        elif not market or market.lower() in {"your market", "countries we serve"}:
            market = "the markets you are considering"
        return {
            "eyebrow": f"MARKET-SPECIFIC CAREER PLANNING · {market}",
            "heading": f"Turn {market} market research into a practical career decision",
            "problem": (
                f"A search involving {market} needs more than a destination name. "
                "Role scope, employer type, location, working arrangements, relocation preferences and timing "
                "can change whether a move is practical for you."
            ),
            "checks": [
                "Define target roles and employer types rather than relying on a country or city name alone.",
                "Separate remote, local and relocation preferences, and identify the practical questions that need confirmation.",
                "Check current employer requirements and work-authorisation rules with the relevant official or qualified sources; KOV does not provide immigration or legal advice.",
            ],
            "keys": ["positioning", "resume"], "primary": "positioning",
            "topic": f"career planning for {market}", "cta": f"Discuss your {market} career plan",
            "managed": True,
        }

    if family == "Career resource/research":
        key = resource_service(row, document)
        if not key:
            return None
        topic = route_topic(route, row, document)
        messages = {
            "resume": (
                "Make the document answer the reader's question",
                f"This topic matters when your resume or CV needs to make the right evidence visible for {topic}. The document should reflect verified facts, the intended reader and the opportunity you are considering.",
                [
                    "Confirm the document's audience and purpose before changing its structure.",
                    "Prioritise responsibilities, decisions and outcomes that you can substantiate.",
                    "Check titles, dates, qualifications and measures for accuracy and consistency.",
                ],
            ),
            "linkedin": (
                "Make your professional profile tell one coherent story",
                f"The issue behind {topic} is whether a reader can understand your professional focus, verified experience and intended direction from the public profile.",
                [
                    "Align the headline and About section with the work you actually do.",
                    "Make selected Experience entries explain scope and contribution rather than repeat a task list.",
                    "Use relevant terminology accurately; do not add skills or claims that are not yours.",
                ],
            ),
            "portfolio": (
                "Show the work and your contribution clearly",
                f"For {topic}, a collection of projects is useful only when a reader can understand the context, your role, the work you can share and the evidence of contribution.",
                [
                    "Select work that is relevant to the intended audience and permitted to be shared.",
                    "Explain the brief, your own contribution and the outcome without exposing confidential material.",
                    "Choose a structure that lets a reader find the strongest evidence quickly.",
                ],
            ),
            "website": (
                "Give your professional story a clear online home",
                f"The {topic} question is not just how a page looks. It is whether the right audience can understand your work, verify the evidence you choose to publish and find a clear next step.",
                [
                    "Set the audience and purpose before choosing pages or visual features.",
                    "Use approved biography, experience, selected work and contact details.",
                    "Agree ownership, domain, hosting, maintenance and content responsibilities before build work.",
                ],
            ),
            "documents": (
                "Prepare a document for its actual reader and use",
                f"For {topic}, a supporting document should answer a specific question for its intended reader, not repeat a long CV or make unsupported claims.",
                [
                    "Clarify the audience, decision and format the document needs to support.",
                    "Use client-confirmed facts, scope and examples.",
                    "Agree the document type, review rounds and final formats before work begins.",
                ],
            ),
            "coaching": (
                "Prepare for the decision or conversation ahead",
                f"The practical value of {topic} is in helping you prepare for a real decision, interview or career conversation using your own evidence rather than memorised claims.",
                [
                    "Define the decision or conversation and what you need to achieve.",
                    "Select examples that show your judgement, actions and attributable outcomes.",
                    "Practise clear, honest responses and identify questions you still need to ask.",
                ],
            ),
            "positioning": (
                "Turn this guidance into a clear next career move",
                f"The question behind {topic} is how to turn information into a decision about your target role, market or direction, and then explain why your experience fits.",
                [
                    "Name the role, market or career direction you are actually considering.",
                    "Map relevant experience and transferable evidence to that objective.",
                    "Identify gaps, assumptions and the next action that can be checked.",
                ],
            ),
            "representation": (
                "Move from research to a properly scoped candidate-side search",
                f"For a professional considering {topic}, the next challenge may be identifying suitable organizations, clarifying fit and deciding whether an agreed, confidential outreach process is appropriate.",
                [
                    "Define the target role, organization type, geography and constraints.",
                    "Check that your experience and supporting documents are ready for the intended audience.",
                    "Agree the target list, outreach permissions, responsibilities and scope before any contact is made.",
                ],
            ),
        }
        heading, problem, checks = messages[key]
        secondary = {
            "resume": ["positioning"], "linkedin": ["positioning"],
            "portfolio": ["website"], "website": ["portfolio"],
            "documents": ["resume"], "coaching": ["positioning"],
            "positioning": ["resume"], "representation": ["positioning"],
        }.get(key, [])
        return {
            "eyebrow": f"APPLY THIS GUIDANCE · {topic}", "heading": heading,
            "problem": problem, "checks": checks, "keys": [key] + secondary,
            "primary": key, "topic": topic, "cta": f"Discuss the next step for {topic}",
            "managed": key == "representation",
        }
    return None

def service_specs(keys: list[str]) -> list[str]:
    key_to_route = {key: route for key, route in SERVICE_URLS.items()}
    seen, result = set(), []
    for key in keys:
        target = key_to_route.get(key)
        if target and target not in seen:
            seen.add(target)
            result.append(target)
    return result[:3]

def enquiry_href(service_key: str, topic: str) -> str:
    return f"/contact.html?service={service_key}&amp;topic={quote_plus(clean_topic(topic, 120))}"

def build_service_card(target: str, topic: str) -> str:
    label, description = SERVICE_COPY[target]
    key = next((name for name, value in SERVICE_URLS.items() if value == target), "positioning")
    return (
        '<li class="kov-ecosystem-service-card"><div class="kov-ecosystem-service-card__body">'
        '<h3><a href="' + html.escape(target, quote=True) + '">' + html.escape(label) + '</a></h3>'
        '<p>' + html.escape(description) + '</p></div>'
        '<a class="kov-ecosystem-service-card__action" href="' + enquiry_href(key, topic) + '">Ask about this service</a></li>'
    )

def build_section(route: str, row: dict[str, str], links: list[tuple[str, str]],
                  pages: dict[str, dict[str, str]], document: str) -> str:
    journey = page_journey(route, row, document)
    if journey:
        topic = clean_topic(str(journey["topic"]), 120)
        cards = "".join(build_service_card(target, topic) for target in service_specs(list(journey["keys"])))
        primary_href = enquiry_href(str(journey["primary"]), topic)
        related = []
        for target, description in links:
            if target in SERVICE_URLS.values():
                continue
            related.append(
                '<li class="kov-ecosystem-related-card"><a href="' + html.escape(target, quote=True) + '">'
                '<span class="kov-ecosystem-related-card__title">' + html.escape(title_for(target, pages)) + '</span>'
                '<span class="kov-ecosystem-related-card__description">' + html.escape(description) + '</span></a></li>'
            )
        managed = '<a class="kov-ecosystem-journey__secondary" href="/services.html">Explore the separate Private Career Representation service</a>' if journey.get("managed") else ""
        checks = "".join('<li>' + html.escape(str(item)) + '</li>' for item in list(journey["checks"]))
        return (
            '<section class="kov-ecosystem-journey kov-ecosystem-journey--problem-led" ' + MARKER
            + ' data-kov-journey-family="' + html.escape(str(row.get("page_family", "")), quote=True)
            + '" aria-labelledby="kov-ecosystem-title">'
            '<div class="kov-ecosystem-journey__intro"><p class="kov-ecosystem-journey__eyebrow">'
            + html.escape(str(journey["eyebrow"])) + '</p><h2 id="kov-ecosystem-title">'
            + html.escape(str(journey["heading"])) + '</h2><p>' + html.escape(str(journey["problem"])) + '</p></div>'
            '<div class="kov-ecosystem-decision"><h3>Before you choose your next step</h3><ul>' + checks + '</ul></div>'
            '<div class="kov-ecosystem-services"><h3>Relevant KOV support</h3>'
            '<p>These are separate services. The right scope depends on your objective and the work agreed with KOV.</p>'
            '<ul class="kov-ecosystem-services__grid">' + cards + '</ul></div>'
            '<div class="kov-ecosystem-journey__cta"><div><h3>' + html.escape(str(journey["cta"])) + '</h3>'
            '<p>Share the role, market or career question you are considering. You do not need to attach a CV or include confidential details for an initial enquiry.</p></div>'
            '<div class="kov-ecosystem-journey__actions"><a class="kov-ecosystem-journey__primary" href="' + primary_href + '">Discuss this with KOV</a>'
            + managed + '</div></div>'
            + ('<nav class="kov-ecosystem-related" aria-label="Related subject guides"><h3>Continue exploring</h3><ul>'
               + "".join(related[:2]) + '</ul></nav>' if related else '')
            + '</section>'
        )

    family = row.get("page_family", "")
    heading, intro = FAMILY_COPY.get(family, ("Related KOV pages", "Continue with related career information and services."))
    cards = []
    for target, description in links:
        label = title_for(target, pages)
        cards.append(
            '<li class="kov-ecosystem-card"><a class="kov-ecosystem-card__link" href="' + html.escape(target, quote=True) + '">'
            '<span class="kov-ecosystem-card__title">' + html.escape(label) + '</span>'
            '<span class="kov-ecosystem-card__description">' + html.escape(description) + '</span>'
            '<span class="kov-ecosystem-card__action">Explore this page</span></a></li>'
        )
    return (
        '<section class="kov-ecosystem-journey" ' + MARKER + ' aria-labelledby="kov-ecosystem-title">'
        '<div class="kov-ecosystem-journey__intro"><p class="kov-ecosystem-journey__eyebrow">RELATED CAREER PATHWAYS</p>'
        '<h2 id="kov-ecosystem-title">' + html.escape(heading) + '</h2><p>' + html.escape(intro) + '</p></div>'
        '<nav aria-label="Related career pathways"><ul class="kov-ecosystem-journey__grid">' + "".join(cards) + '</ul></nav></section>'
    )
def inject_style(html_doc: str) -> str:
    # Keep generated styling in HEAD and mark only this new stylesheet so the
    # preservation check can distinguish it from existing site-wide styles.
    if STYLE_MARKER in html_doc:
        html_doc = re.sub(r'\s*<link\b[^>]*' + STYLE_MARKER + r'[^>]*>', '', html_doc, flags=re.I)
    if re.search(r"</head\s*>", html_doc, flags=re.I):
        link = '<link rel="stylesheet" href="/css/kov-commercial-ecosystem.css?v=2" ' + STYLE_MARKER + '>'
        return re.sub(r"</head\s*>", link + "\n</head>", html_doc, count=1, flags=re.I)
    return html_doc

def inject_section(html_doc: str, section: str) -> str:
    # Replace the generated block on every build so output remains idempotent.
    html_doc = re.sub(
        r'<section\b(?=[^>]*' + MARKER + r')[^>]*>.*?</section>',
        "",
        html_doc,
        count=1,
        flags=re.I | re.S,
    )
    match = re.search(r"</main\s*>", html_doc, flags=re.I)
    if match:
        return html_doc[:match.start()] + section + html_doc[match.start():]
    # A small number of legacy FAQ/resource pages do not yet expose <main>.
    match = re.search(r"<footer\b", html_doc, flags=re.I)
    if match:
        return html_doc[:match.start()] + section + html_doc[match.start():]
    return html_doc

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    source = args.source_root.resolve()
    output = args.output_root.resolve()

    sitemap = source / "sitemap.xml"
    page_map_file = source / "development" / "KOV-COMMERCIAL-PAGE-MAP.csv"
    if not sitemap.is_file() or not page_map_file.is_file():
        raise SystemExit("Commercial ecosystem build requires sitemap.xml and development/KOV-COMMERCIAL-PAGE-MAP.csv.")

    public_routes = load_sitemap(sitemap)
    pages = load_page_map(page_map_file)
    if len(pages) < 1000:
        raise SystemExit("Commercial page map is incomplete; refusing to build generic fallback links.")

    counts = Counter()
    journey_counts = Counter()
    injected = 0
    updated_routes: set[str] = set()
    skipped = Counter()
    for route, row in pages.items():
        if route not in public_routes:
            continue
        family = row.get("page_family", "")
        if family in {"Homepage", "Commercial conversion"}:
            skipped["conversion_page_already_has_primary_journey"] += 1
            continue
        file_path = file_for_route(route, pages, output)
        if not file_path:
            skipped["missing_output_file"] += 1
            continue

        document = file_path.read_text(encoding="utf-8")
        head_match = re.search(r"<head\b[^>]*>([\s\S]*?)</head\s*>", document, re.I)
        head = head_match.group(1) if head_match else ""
        noindex = False
        for meta in re.finditer(r"<meta\b[^>]*>", head, re.I):
            tag = meta.group(0)
            name = re.search(r"""\bname\s*=\s*(['"])(.*?)\1""", tag, re.I)
            content = re.search(r"""\bcontent\s*=\s*(['"])(.*?)\1""", tag, re.I)
            if name and name.group(2).lower() in {"robots", "googlebot", "bingbot"} and content:
                if re.search(r"(?:^|[,\s])noindex(?:$|[,\s])", content.group(2), re.I):
                    noindex = True
                    break
        if noindex:
            skipped["noindex_page"] += 1
            continue
        # Some sitemap-listed source files still expose internal planning and
        # unfinished research disclosures. Never add public conversion links to
        # these routes until their content and publication status are reconciled.
        staging_signals = (
            # Exact marker families used by the repository-wide editorial audit.
            r"research[- ]stage draft",
            r"staged for internal planning",
            r"placeholder route",
            r"route placeholder",
            r"not approved or published",
            r"internal planning aid only",
            r"published, indexable draft",
            r"evidence-gated development",
            # Additional explicit non-public and placeholder indicators.
            r"staged research page",
            r"not approved for public (?:launch|publication)",
            r"not yet approved for public",
            r"staging status:",
            r"candidate route for internal",
            r"working research framework",
            r"this staging page",
            r"local staging[- ]only page",
            r"\bguide\s+0?\d+\b",
            r"\bmarket report\s+0?\d+\b",
            r"\blorem ipsum\b",
            r"\bcoming soon\b",
            r"\bcontent goes here\b",
        )
        staging_smoke_samples = (
            "Guide 01",
            "Market Report 01",
            "Lorem ipsum",
            "Coming soon",
            "Content goes here",
        )
        if any(
            re.search(signal, sample, re.I) is None
            for signal, sample in zip(staging_signals[-5:], staging_smoke_samples)
        ):
            raise SystemExit("Staging-content guard regex smoke test failed.")
        if any(re.search(signal, document, re.I) for signal in staging_signals):
            skipped["staging_or_unapproved_content"] += 1
            continue

        links = candidate_links(route, row, pages, public_routes)
        if not links:
            skipped["no_relevant_public_relationships"] += 1
            continue

        main_match = re.search(r"<main\b[^>]*>(.*?)</main\s*>", document, flags=re.I | re.S)
        body = main_match.group(1) if main_match else document
        existing = existing_body_routes(body, route)
        links = [(target, description) for target, description in links if target not in existing]
        journey = page_journey(route, row, document)
        if not links and not journey:
            skipped["relationships_already_present_in_body"] += 1
            continue

        section = build_section(route, row, links, pages, document)
        document = inject_style(document)
        document = inject_section(document, section)
        file_path.write_text(document, encoding="utf-8")
        updated_routes.add(route)
        injected += 1
        counts[family] += 1
        if journey:
            journey_counts[family] += 1

    sitemap_output = output / "sitemap.xml"
    sitemap_updated = update_sitemap_lastmod(sitemap_output, updated_routes)
    print("Sitemap lastmod refreshed for changed pages:", sitemap_updated)
    print("KOV page-specific commercial journeys built.")
    print("Published sitemap routes:", len(public_routes))
    print("Mapped commercial routes:", len(pages))
    print("Pages connected:", injected)
    print("  Problem-led journeys:", sum(journey_counts.values()))
    for family, total in sorted(journey_counts.items()):
        print("  problem-led / " + family + ": " + str(total))
    for family, total in sorted(counts.items()):
        print("  " + family + ": " + str(total))
    for reason, total in sorted(skipped.items()):
        print("  skipped / " + reason + ": " + str(total))
    required_journey_families = {
        "Role/occupation subject": 500,
        "Industry subject": 18,
        # Only ten currently published market pages pass the staging/disclosure guard.
        # The remainder of the map contains draft or research-only routes.
        "Geography/market subject": 8,
        "Career resource/research": 12,
    }
    for family, minimum in required_journey_families.items():
        actual = journey_counts[family]
        if actual < minimum:
            raise SystemExit(
                f"Insufficient page-specific journeys for {family}: {actual} < {minimum}. "
                "Review source pages, publication exclusions and the page map."
            )
    if injected < 700:
        raise SystemExit("Too few published pages received contextual journeys; inspect sitemap and page-map coverage.")

if __name__ == "__main__":
    main()
