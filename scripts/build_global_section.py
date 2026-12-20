#!/usr/bin/env python3
from __future__ import annotations
import argparse, re, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

BASE = "https://www.kovcareeragency.org"
NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source-root",type=Path,required=True)
    ap.add_argument("--output-root",type=Path,required=True)
    args=ap.parse_args()
    source_root=args.source_root.resolve()
    output_root=args.output_root.resolve()
    root=ET.parse(source_root/"sitemaps"/"global-talent.xml").getroot()
    routes=[]
    for node in root.iter():
        if node.tag.rsplit("}",1)[-1]=="loc" and node.text:
            route=urlsplit(node.text.strip()).path
            if not route.startswith("/global/"):
                raise SystemExit("Global sitemap route outside /global/: "+route)
            routes.append(route)
    if not routes or "/global/" not in routes or len(routes)!=len(set(routes)):
        raise SystemExit("Global sitemap must contain unique /global/ routes including /global/.")
    mappings=[]
    for route in routes:
        suffix=route.removeprefix("/global/").strip("/")
        legacy="/global-talent-sourcer" if not suffix else "/"+suffix
        mappings.append((legacy,route))
    for route in routes:
        suffix=route.removeprefix("/global/").strip("/")
        legacy="/global-talent-sourcer" if not suffix else "/"+suffix
        source=source_root/"global-talent-sourcer.html" if not suffix else source_root/(suffix+".html")
        if not source.is_file():
            raise SystemExit("Missing Global source page: "+str(source))
        document=source.read_text(encoding="utf-8")
        canonical=BASE+route
        # Repoint Global-only URLs, navigation, JSON-LD and canonical references.
        for mapped_legacy,mapped_route in sorted(mappings,key=lambda item:len(item[0]),reverse=True):
            for old in sorted(dict.fromkeys((mapped_legacy,mapped_legacy+".html",mapped_legacy+"/")),key=len,reverse=True):
                for original in (BASE+old,"https://kovcareeragency.org"+old,old):
                    pattern=re.escape(original)+r"""(?=$|[/?#'"\s>])"""
                    replacement=BASE+mapped_route if original.startswith("http") else mapped_route
                    document=re.sub(pattern,lambda _m:replacement,document)
        canonical_re=re.compile(r'(<link\b[^>]*rel=["\']canonical["\'][^>]*href=["\'])[^"\']+(["\'][^>]*>)',re.I)
        if canonical_re.search(document):
            document=canonical_re.sub(lambda m:m.group(1)+canonical+m.group(2),document,count=1)
        else:
            document=re.sub(r"</head\s*>",f'<link rel="canonical" href="{canonical}">\n</head>',document,count=1,flags=re.I)
        for tag in re.findall(r"<meta\b[^>]*>",document,re.I):
            attrs=dict((k.lower(),v) for k,v in re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""",tag))
            if attrs.get("name","").lower()=="robots" and "noindex" in attrs.get("content","").lower():
                raise SystemExit("Global page is noindex: "+route)
        if not re.search(r"<h1\b",document,re.I) or canonical not in document:
            raise SystemExit("Global page failed H1/canonical validation: "+route)
        destination=output_root/"global"/("index.html" if not suffix else suffix+"/index.html")
        destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_text(document,encoding="utf-8")
        # The old flat HTML is now served through a permanent redirect.
        legacy_output = output_root / source.relative_to(source_root)
        if legacy_output.exists() and legacy_output != destination:
            legacy_output.unlink()
    # Separate Global sitemap; the main candidate sitemap remains untouched.
    ET.register_namespace("",NS)
    out_xml=ET.Element("{%s}urlset"%NS)
    today=datetime.now(timezone.utc).date().isoformat()
    for route in routes:
        entry=ET.SubElement(out_xml,"{%s}url"%NS)
        ET.SubElement(entry,"{%s}loc"%NS).text=BASE+route
        ET.SubElement(entry,"{%s}lastmod"%NS).text=today
    sitemap=output_root/"sitemaps"/"global-talent.xml"
    sitemap.parent.mkdir(parents=True,exist_ok=True)
    ET.ElementTree(out_xml).write(sitemap,encoding="UTF-8",xml_declaration=True)
    # All previous public URLs get permanent redirects to their new /global/ URLs.
    redirect_file=output_root/"_redirects"
    existing=redirect_file.read_text(encoding="utf-8") if redirect_file.exists() else ""
    additions=[]
    for old,route in mappings:
        for path in dict.fromkeys((old,old+".html",old+"/")):
            additions.append(f"{path} {route} 301")
    sources={line.split()[0] for line in additions}
    kept=[]
    for line in existing.splitlines():
        stripped=line.strip()
        if not stripped or stripped.startswith("#") or stripped.split()[0] not in sources:
            kept.append(line)
    content="\n".join(kept).rstrip()+"\n\n# Employer-side Global Talent pages permanently moved under /global/.\n"+"\n".join(additions)+"\n"
    redirect_file.write_text(content,encoding="utf-8")
    print(f"Built {len(routes)} indexable Global pages under /global/ and {len(additions)} legacy redirects.")

if __name__=="__main__":
    main()
