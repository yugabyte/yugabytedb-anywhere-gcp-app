#!/usr/bin/env python3
"""Validate documentation in this repository.

Checks that every local asset/link referenced from a Markdown file actually
exists on disk. This is the closest thing to a "test suite" for a docs-only
repository and is safe to run offline (it never touches the network).

Usage:
    python3 scripts/validate_docs.py [--root DIR]

Exit code is non-zero when any referenced local file is missing.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

# Markdown image:  ![alt](path)   and inline HTML <img src="path">
MD_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_SRC_RE = re.compile(r"""<img[^>]*\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)


def is_external(ref: str) -> bool:
    ref = ref.strip()
    return (
        ref.startswith("http://")
        or ref.startswith("https://")
        or ref.startswith("mailto:")
        or ref.startswith("#")
        or ref.startswith("//")
    )


def local_target(ref: str) -> str:
    # Drop any in-page anchor / query string from a local reference.
    return ref.split("#", 1)[0].split("?", 1)[0].strip()


def collect_refs(text: str) -> list[str]:
    refs: list[str] = []
    refs += MD_IMAGE_RE.findall(text)
    refs += MD_LINK_RE.findall(text)
    refs += HTML_SRC_RE.findall(text)
    return refs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parent.parent),
        help="Repository root to scan (defaults to the repo containing this script).",
    )
    args = parser.parse_args()

    root = Path(args.root).resolve()
    md_files = sorted(p for p in root.rglob("*.md") if ".git" not in p.parts)

    if not md_files:
        print(f"No Markdown files found under {root}", file=sys.stderr)
        return 1

    referenced: set[Path] = set()
    missing: list[tuple[Path, str]] = []
    total_refs = 0

    for md in md_files:
        text = md.read_text(encoding="utf-8", errors="replace")
        for ref in collect_refs(text):
            if is_external(ref):
                continue
            target = local_target(ref)
            if not target:
                continue
            total_refs += 1
            resolved = (md.parent / target).resolve()
            referenced.add(resolved)
            if not resolved.exists():
                missing.append((md, ref))

    rel = lambda p: os.path.relpath(p, root)

    print(f"Scanned {len(md_files)} Markdown file(s), {total_refs} local reference(s).")

    # Report assets that exist in the repo but are never referenced (warning only).
    assets_dir = root / "assets"
    if assets_dir.is_dir():
        for asset in sorted(assets_dir.rglob("*")):
            if asset.is_file() and asset.resolve() not in referenced:
                print(f"  warning: unreferenced asset: {rel(asset)}")

    if missing:
        print("\nBROKEN local references:", file=sys.stderr)
        for md, ref in missing:
            print(f"  {rel(md)} -> {ref}", file=sys.stderr)
        print(f"\nFAILED: {len(missing)} broken reference(s).", file=sys.stderr)
        return 1

    print("OK: all local references resolve.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
