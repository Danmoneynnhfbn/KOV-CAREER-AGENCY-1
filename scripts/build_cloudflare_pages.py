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
    expected_part_hashes = [
        "4b2e33255af5ed36c65c45d02257379a4b533d450a6a78988c8a302191795da3",
        "05585a7e22ad668f0cf4f99a025122fda7228e055fa3822d506283ec4c15f522",
        "5d97c17372ce2cc67bb83aaab651327a25867ce50ce068d82d4b9e88568b0b93",
        "d00552ec3fab62bbe0f77f4b57ce8846e7244922eb55970e9f11f0c19b576804",
        "1287c7cd6e16867b3f7c324aa8ffe21eaa5b88767ce7f0cadf40599baa57d11c",
        "fba440db6444402375cb103ddb36f0457b5f34eca9874876a8dc67f7f394fb0b",
        "17815bdfad43b276d8f8b8251a01a26c3a183f96fd0b5ffbb6024e1a5757ffad",
        "edd00b1d128bed0a9e19de953a5d93a335bdd541ddaea3b34da5016347452d1e",
        "3070cd1c7a911a94c92ba1cb0b1fee5dafb85cea45d6e9a9053859f11749cf84",
        "05096c348d49425cd1485fe34b1d7c88f0e269f1796ee5167866ed8ca5223276",
        "b69e710868e69b24e9fd098b22e60d8ff8ce673a485e790a9aeef3e73dc9db73",
        "dd5dea2e3f540ac78f961460fc804286ce91bd66b76bcbf2b3126cbcb32ca554",
        "96920a39c6bd053306578078e146aa0dea5cc677f01ec0cf900fa5ae958b66b7",
        "55c4527d3c91247df6c1fbf9cbbeb467fdd64bd8c0a5a42455a66f098bf41146",
        "5631c0ed0ea7a585e83772d19efc0d5de25a8f4173e5af209475001f8730c1a0",
        "010414073c5df24b0eaf1fc4ba6c6b761e85a4c904cba6c6fdc16801c7dff662",
        "89a95f364b16a3a941f7b7c32cf29837f59ea04d3a5c12af484454ff76997e07",
        "8f01a2f04e75e2d667f11c526782802c64457ca1cfa4621fdc3f5013b2fbc309",
        "e1651e9dfa685b0294a895ceec03b26a38a5ad3a7081f9bf70aaf21c93a17ccd",
        "3f6ad44c4c8c827a62440720f8baedd02b1c46c55bb69db3a17255ea87250560",
        "49d0f959f7a83989fc11738ea905a72002ed8242ff614b42b3a1ae27126a7b4a",
        "7feb21bdbad1b48970a3fdfcc3738736a2058fca377e6806898fbb4a411c738c",
    ]
    encoded_parts = [path.read_text(encoding="ascii").strip() for path in parts]
    for index, (part_value, expected_hash) in enumerate(zip(encoded_parts, expected_part_hashes)):
        expected_length = 1300 if index == 21 else 2500
        if len(part_value) != expected_length or hashlib.sha256(part_value.encode("ascii")).hexdigest() != expected_hash:
            raise SystemExit(f"KOV service bundle part {index:02d} failed length or SHA-256 integrity validation.")
    encoded = "".join(encoded_parts)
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
