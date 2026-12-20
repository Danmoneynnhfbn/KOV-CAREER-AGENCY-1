#!/usr/bin/env python3
from __future__ import annotations
import argparse, html, json, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

BASE="https://www.kovcareeragency.org"
NS="http://www.sitemaps.org/schemas/sitemap/0.9"
PUBLISHED="2026-12-20T00:00:00+00:00"
ARTICLES=[
{"slug":"private-career-representation-explained","title":"Private Career Representation: What It Is and How It Works","category":"Career Strategy","excerpt":"Understand candidate-side career representation, how it differs from recruitment and coaching, and what should be agreed before work begins.","sections":[
("Start with the side the service represents","Private Career Representation is a candidate-side service. A professional engages an independent adviser to help plan and coordinate agreed parts of a career search. The professional is the client. It is not an employer recruitment mandate, a vacancy feed or a promise that a particular employer will respond."),
("What the work may include","The scope may cover a career brief, role and market priorities, target-organisation research, relevant stakeholder mapping, positioning coordination, outreach preparation, approved contact, follow-up and progress review. Resume writing, LinkedIn rewriting, biographies, portfolios and coaching can be scoped separately unless the agreement expressly includes them."),
("Approvals and responsibilities","Before external contact begins, both sides should understand what information can be shared, who may be approached, what requires approval and how responses will be handled. A useful written agreement also sets out deliverables, communication, review points, fees, payment stages and exclusions."),
("What the service cannot promise","Research and outreach can create a more organised search, but cannot control employer decisions. Candidate interest, vacancy timing, interviews, offers, compensation and employment outcomes remain outside the agency's control. No responsible provider should guarantee a job, fixed interview count or hiring timeline."),
("Questions to ask before engaging","Ask who the client is, which activities are included, what requires approval, how progress is reported, what the full fee covers and which outcomes are not guaranteed. A clear scope makes suitability easier to assess.")
]},
{"slug":"executive-resume-writing-evidence-led","title":"How to Build an Executive Resume Around Evidence, Scope and Results","category":"Resume and CV","excerpt":"A practical way to present leadership scope, decisions and verifiable achievements without inflated claims or generic executive language.","sections":[
("Make the reader understand the work you led","An executive resume should explain the operating context, scale of the remit, decisions the professional owned and contribution they can substantiate. A board, chief executive, functional leader and recruiter may look for different evidence, so the document should make relevant experience easy to find without changing the facts."),
("Explain scope before selecting achievements","For each role, clarify the organisation, function, reporting line, geography, team or budget responsibility where relevant, and business or technical environment. Scope gives the reader a frame for interpreting the work. Do not add confidential information or figures that cannot be shared."),
("Turn responsibilities into evidence","A useful achievement structure is context, action, scale and outcome. Explain the challenge, what the professional personally decided or delivered, the size or complexity involved and the result that can be supported. A specific qualitative result is stronger than an invented percentage. Distinguish personal ownership from team contribution."),
("Use terminology accurately","Role descriptions can help identify relevant terms, but include a keyword only when it accurately describes the person's experience. Tailoring should change emphasis and selection, not create a different career history."),
("Format for people and common systems","Use readable text, conventional headings, a logical chronology and a sensible reading order. Avoid placing essential information only in images, charts, text boxes or decorative headers and footers. No writer can guarantee how every employer's system will parse, score or rank a document."),
("Check the facts before sharing","Review dates, qualifications, role scope, metrics, awards and project claims carefully. Keep confidential employer or client information out unless disclosure is authorised. The professional remains responsible for confirming the final document.")
]},
{"slug":"confidential-executive-job-search","title":"How to Manage a Confidential Job Search While You Are Still Employed","category":"Career Strategy","excerpt":"Practical steps for protecting privacy during a career move while remaining accurate, professional and respectful of current obligations.","sections":[
("Define what needs to remain private","Identify current-employer restrictions, client confidentiality obligations, reference sensitivities and contacts who should not be approached. A confidential search requires decisions about which information can be shared, with whom, through which channels and at what stage."),
("Use personal communication channels","Use a personal email address and personal device for career correspondence. Avoid storing resumes, recruiter messages or interview notes on employer-owned systems. Keep account access secure and use unique passwords and multi-factor authentication where available."),
("Review public profile settings carefully","Check the visibility of profile updates, activity and contact details before making changes. Platform settings can change, so review the controls directly rather than assuming a change is invisible to every connection or employer. Keep public career information truthful."),
("Control disclosure and references","Before a conversation, clarify whether the recruiter or prospective employer will keep it confidential and when your identity or resume may be shared. Ask for approval before references are contacted. Do not assume an informal conversation is confidential unless the other party agrees."),
("Know where professional advice is needed","Employment contracts, restrictive covenants, non-disclosure obligations and local employment laws vary. A career adviser cannot replace legal advice. Ask a qualified adviser about contractual or legal questions before acting.")
]},
{"slug":"international-executive-job-search-planning","title":"Planning an International Executive Job Search: Questions to Resolve First","category":"International Markets","excerpt":"How to turn a broad interest in working abroad into a realistic role, employer and market brief before investing in applications or outreach.","sections":[
("Do not treat a country as a strategy","Wanting to work in another country is a starting point, not yet a target. Markets contain different employers, sectors, role structures, compensation practices and work requirements. A useful brief narrows location to opportunities that fit the professional's experience and circumstances."),
("Define the role before building a country list","Start with the function, level of authority, reporting relationship and type of organisation. Describe the decisions you have led, the scale of the work, the environments in which you have operated and the capabilities you can evidence. Compare roles by substance rather than title alone."),
("Choose markets using practical criteria","For each location, consider employer demand, industry fit, language, work pattern, travel, relocation, family circumstances and timing. An organisation's presence in a country does not prove it has a relevant vacancy or can sponsor a particular candidate."),
("Resolve work-authorisation questions through official sources","Work eligibility, visas and recognition of qualifications are country-specific and can change. Use official government sources or a qualified immigration adviser for personal advice. A career service should not promise a visa or make legal determinations."),
("Set clear approvals and expectations","Agree what may be shared, which organisations are excluded, who approves each approach and how progress will be reviewed. Employers decide whether to respond, interview or make an offer; no search provider controls those decisions.")
]}
]

def esc(value): return html.escape(str(value),quote=True)
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--source-root",type=Path,required=True); ap.add_argument("--output-root",type=Path,required=True); args=ap.parse_args()
    out=args.output_root.resolve(); posts=[]
    for article in ARTICLES:
        article["url"]="/blog/"+article["slug"]+"/"
        article["type"]="editorial"; article["status"]="published"
        article["publishedAt"]=PUBLISHED; article["expiresAt"]="2100-01-01T00:00:00+00:00"
        article["content"]="".join("<h2>"+html.escape(h)+"</h2><p>"+html.escape(p)+"</p>" for h,p in article["sections"])
        posts.append(article)
    # Submitted reviews are not editorial articles and are intentionally not included.
    data=out/"data"/"blog-posts.json"; data.parent.mkdir(parents=True,exist_ok=True)
    data.write_text(json.dumps(posts,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
    ET.register_namespace("",NS); sitemap=ET.Element("{%s}urlset"%NS); today=datetime.now(timezone.utc).date().isoformat()
    for article in posts:
        canonical=BASE+article["url"]
        body=article["content"]
        page=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(article['title'])} | KOV Career Agency</title><meta name="description" content="{esc(article['excerpt'])}"><link rel="canonical" href="{canonical}"><meta name="robots" content="index,follow"><meta property="og:type" content="article"><meta property="og:title" content="{esc(article['title'])}"><meta property="og:description" content="{esc(article['excerpt'])}"><meta property="og:url" content="{canonical}"><meta name="twitter:card" content="summary"><link rel="stylesheet" href="/css/kov-global-redesign.css?v=32"><style>.kov-article{{max-width:900px;margin:0 auto;padding:48px 24px 88px}}.kov-article h1{{font-size:clamp(2.1rem,5vw,3.5rem);line-height:1.1;letter-spacing:-.035em}}.kov-article h2{{font-size:1.45rem;margin:2em 0 .5em}}.kov-article p{{line-height:1.85;color:#35404b}}.kov-article-meta{{color:#66717c;font-size:.94rem}}.kov-article-cta{{margin-top:42px;padding:26px;border:1px solid #d8dee4;border-radius:14px}}</style></head><body><header class="kov-react-header"><div class="mx-auto flex h-16 max-w-7xl items-center justify-between px-6 lg:px-10"><a href="/">KOV Career Agency</a><nav aria-label="Primary"><a href="/services.html">Private Career Representation</a> · <a href="/candidate-services.html">Individual Career Services</a> · <a href="/pricing.html">Pricing</a> · <a href="/blog.html">Blog</a></nav></div></header><main class="kov-article"><nav class="kov-article-meta"><a href="/">Home</a> / <a href="/blog.html">Blog</a> / {esc(article['category'])}</nav><p class="kov-article-meta">{esc(article['category'])} · Published {PUBLISHED[:10]}</p><h1>{esc(article['title'])}</h1><p>{esc(article['excerpt'])}</p><article>{body}</article><section class="kov-article-cta"><h2>Explore the next practical step</h2><p>Review the service scope before deciding whether professional support is appropriate for your situation.</p><a href="/services.html">Private Career Representation</a> · <a href="/candidate-services.html">Individual Career Services</a> · <a href="/contact.html">Contact KOV</a></section></main><footer><a href="/blog.html">Back to KOV Blog</a> · <a href="/about.html">About KOV</a></footer></body></html>"""
        target=out/article["url"].strip("/")/"index.html"; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(page,encoding="utf-8")
        entry=ET.SubElement(sitemap,"{%s}url"%NS); ET.SubElement(entry,"{%s}loc"%NS).text=canonical; ET.SubElement(entry,"{%s}lastmod"%NS).text=today
    sm=out/"sitemaps"/"blog.xml"; sm.parent.mkdir(parents=True,exist_ok=True); ET.ElementTree(sitemap).write(sm,encoding="UTF-8",xml_declaration=True)
    print(f"Built {len(posts)} original editorial articles, local JSON feed, permanent article URLs and blog sitemap.")
if __name__=="__main__": main()
