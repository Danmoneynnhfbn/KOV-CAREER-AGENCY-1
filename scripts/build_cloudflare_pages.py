#!/usr/bin/env python3
"""Prepare the public KOV site for Cloudflare Pages Free.

The production Pages build excludes backend-only and private administration files.

Copies public website files without changing their contents. Large JSON catalogues
are delivered as verified gzip representations at their original public URLs.
"""
from __future__ import annotations
import base64
import gzip
import hashlib
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from optimize_head_metadata import optimize_tree
OUT = ROOT / "dist"
MAX_FILE = 25 * 1024 * 1024
SKIP_DIRS = {
    ".git", ".github", ".private_admin", ".vscode", "__pycache__", "node_modules",
    "cloudflare-api", "development", "design-reference", "research", "mobile",
    "tests", "github", "vscode", "supabase", "config", "scripts", "dist",
}
SKIP_ROOT_FILES = {
    "Dockerfile", "wrangler.jsonc", "requirements.txt", "pyproject.toml",
    "server.py", "backend_api.py", "cloudflare_worker.py",
    "cloudflare_private_pages.py", "CLOUDFLARE_CONTAINER_DEPLOYMENT.md",
    "CLOUDFLARE_PYTHON_WORKER.md", "BLOCKERS.md",
    "toba.html", "blogpostcheck.html", "blogpostcheck.html.bak",
}
PUBLIC_STAGING_MANIFEST = ROOT / "scripts" / "staging-public-pages.txt"
PUBLIC_STAGING_PAGES = {
    line.strip() for line in PUBLIC_STAGING_MANIFEST.read_text(encoding="utf-8").splitlines()
    if line.strip()
} if PUBLIC_STAGING_MANIFEST.exists() else set()

COMPRESS_AS = {
    Path("data/kov-discovery-catalog.jsonld"),
    Path("data/taxonomy/verified-expanded-taxonomy.json"),
}


def install_kov_individual_service_system() -> None:
    parts_dir = ROOT / "scripts" / "service-bundle-parts"
    parts = sorted(parts_dir.glob("part-*.txt")) if parts_dir.is_dir() else []
    if len(parts) != 22:
        raise SystemExit(f"Expected 22 verified service bundle parts; found {len(parts)}.")
    encoded = "".join(path.read_text(encoding="ascii").strip() for path in parts)

    expected_encoded_sha256 = "9fb38e368833f748495fb55d3a18f39df1f4f677bc4c06eb41a6066eeb6d9d00"
    if len(encoded) != 53800 or hashlib.sha256(encoded.encode("ascii")).hexdigest() != expected_encoded_sha256:
        raise SystemExit("KOV service bundle parts failed length or SHA-256 integrity validation.")
    try:
        bundle_bytes = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise SystemExit(f"KOV service bundle is not valid base64: {exc}") from exc
    expected_bundle_sha256 = "b55f8ac63d98022909eae8da78e2133e33e8c8ceff698ed550d2e51d452bd352"
    if hashlib.sha256(bundle_bytes).hexdigest() != expected_bundle_sha256:
        raise SystemExit("Decoded KOV service bundle failed SHA-256 integrity validation.")
    bundle = ROOT / "scripts" / "kov-service-system.bundle.tar.xz"
    bundle.write_bytes(bundle_bytes)
    allowed = {
        "scripts/build-individual-services.py",
        "scripts/apply-kov-service-pathways.py",
        "scripts/validate-individual-services.py",
        "scripts/kov-individual-services.json.gz",
        "assets/kov-service-catalogue.js",
        "assets/kov-service-enquiry.js",
        "css/kov-service-opportunity.css",
    }
    with tarfile.open(bundle, "r:xz") as archive:
        members = archive.getmembers()
        names = {member.name for member in members if member.isfile()}
        if names != allowed or any(not member.isfile() for member in members):
            raise SystemExit(f"Unexpected files in KOV service-system bundle: {sorted(names)}")
        for member in members:
            member_path = Path(member.name)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise SystemExit(f"Unsafe path in KOV service-system bundle: {member.name}")
        archive.extractall(path=ROOT, members=members, filter="data")


def main() -> None:
    install_kov_individual_service_system()
    # Generate the 120-service directory, 113 new service pages and 12 hubs,
    # then connect matching existing subject pages to the relevant service.
    for build_script in (
        "build-individual-services.py",
        "apply-kov-service-pathways.py",
        "validate-individual-services.py",
    ):
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / build_script)],
            cwd=str(ROOT),
            check=True,
        )
    subprocess.run([sys.executable, str(ROOT / "scripts" / "validate_sitemap.py")], cwd=str(ROOT), check=True)
    # Build the React homepage/header bundle from source before copying assets.
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("npm is required to build the React homepage and navigation bundle.")
    subprocess.run([npm, "run", "build:react"], cwd=str(ROOT), check=True)

    # Regenerate search content/catalogue from the current sitemap so new public
    # resources appear in site search and the shared footer's expandable directory.
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "build-site-search-index.py")],
        cwd=str(ROOT),
        check=True,
    )

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    copied = 0
    compressed = 0
    skipped = 0
    for source in ROOT.rglob("*"):
        if OUT in source.parents:
            continue
        if not source.is_file():
            continue
        rel = source.relative_to(ROOT)
        if rel.parts[0] == "directory" and rel.as_posix() not in PUBLIC_STAGING_PAGES:
            skipped += 1
            continue
        if any(part in SKIP_DIRS for part in rel.parts):
            skipped += 1
            continue
        if rel.parts[0].startswith(".") or source.name in SKIP_ROOT_FILES:
            skipped += 1
            continue
        if source.suffix in {".pyc", ".pem", ".key", ".env", ".sqlite", ".db"}:
            skipped += 1
            continue
        if source.name.endswith(".bak") or source.name.endswith(".log"):
            skipped += 1
            continue

        destination = OUT / rel
        destination.parent.mkdir(parents=True, exist_ok=True)

        if rel in COMPRESS_AS:
            raw = source.read_bytes()
            packed = gzip.compress(raw, compresslevel=9, mtime=0)
            if gzip.decompress(packed) != raw:
                raise SystemExit(f"Gzip integrity check failed: {rel}")
            if len(packed) > MAX_FILE:
                raise SystemExit(f"Compressed asset exceeds Pages limit: {rel} ({len(packed):,} bytes)")
            destination = destination.with_name(destination.name + ".gz")
            destination.write_bytes(packed)
            compressed += 1
            print(f"Verified {rel}: {len(raw):,} -> {len(packed):,} bytes")
            continue

        size = source.stat().st_size
        if size > MAX_FILE:
            # Large non-public QA archives/data are not required by the website.
            if rel.parts[0] in {"development", "research", "design-reference"}:
                skipped += 1
                continue
            raise SystemExit(f"Uncompressed asset exceeds Pages 25 MiB limit: {rel} ({size:,} bytes)")
        shutil.copy2(source, destination)
        if destination.suffix.lower() in {".html", ".htm"}:
            html = destination.read_text(encoding="utf-8")
            html = re.sub(
                r"(/assets/kov-site-header\.bundle\.js)\?v=\d+",
                r"\1?v=8",
                html,
            )
            html = re.sub(
                r"(/assets/uniform-footer\.js)\?v=\d+",
                r"\1?v=15",
                html,
            )
            html = re.sub(
                r"(/?css/kov-global-redesign\.css)\?v=\d+",
                r"\1?v=31",
                html,
            )
            html = re.sub(
                r"(/?assets/kov-global-interactions\.js)\?v=\d+",
                r"\1?v=11",
                html,
            )
            destination.write_text(html, encoding="utf-8")
        copied += 1

    # Generate the 18-category JSON-LD against the staged Cloudflare output.
    # The generator reads source catalogues from ROOT but writes only into OUT.
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required to generate KOV JSON-LD before HEAD optimization.")
    metadata_builder = ROOT / "scripts" / "build-jsonld.js"
    subprocess.run(
        [node, str(metadata_builder), "--root", str(OUT)],
        cwd=str(ROOT),
        check=True,
    )

    # Optimize every published HTML page, including public noindex pages.
    # The optimizer validates unchanged bodies and preserves all unrelated HEAD content.
    head_report = optimize_tree(OUT)
    print("Verified lossless HEAD/social metadata optimization:", head_report)

    worker_source = ROOT / "scripts" / "cloudflare-pages-worker.js"
    shutil.copy2(worker_source, OUT / "_worker.js")
    (OUT / "_headers").write_text(
        "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n",
        encoding="utf-8",
    )
    print(f"Cloudflare Pages output ready: {copied} files copied, {compressed} catalogues compressed, {skipped} internal files skipped.")

if __name__ == "__main__":
    main()
