#!/usr/bin/env python3
"""Convert published manual page images to WebP and rewrite their references.

The digitised manuals store one image per source page. Those scans were
written as PNG, which made the published site grow past the size that GitHub
Pages can deploy. Converting the page images to WebP keeps the same pixels at a
fraction of the bytes and keeps the manual pages loading quickly.

Usage:
    python3 scripts/optimise-manual-figures.py [--dry-run] [--quality 80]
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover - Pillow is required for the conversion
    Image = None

ROOT = Path(__file__).resolve().parent.parent
MANUALS = ROOT / "manuals"
FIGURE_RE = re.compile(r'(assets/figures/[^"\'?\s]+)\.png', re.IGNORECASE)


def convert_one(job: tuple[str, int]) -> tuple[str, int, int]:
    """Convert one PNG to WebP and delete the PNG. Returns (path, new, old)."""
    source, quality = job
    path = Path(source)
    original = path.stat().st_size
    target = path.with_suffix(".webp")
    try:
        with Image.open(path) as image:
            image.load()
            if image.mode not in {"RGB", "RGBA"}:
                image = image.convert("RGBA" if "A" in image.mode else "RGB")
            image.save(target, "WEBP", quality=quality, method=4)
        size = target.stat().st_size
        path.unlink()
    except Exception:  # noqa: BLE001 - keep going and report failures
        return source, 0, original
    return source, size, original


def rewrite_references(root: Path) -> int:
    """Point every manual document at the converted figure."""
    changed = 0
    for path in sorted(root.glob("*/content.html")):
        text = path.read_text(encoding="utf-8")
        updated = FIGURE_RE.sub(lambda match: match.group(1) + ".webp", text)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--quality", type=int, default=80)
    parser.add_argument("--workers", type=int, default=max(2, (os.cpu_count() or 2)))
    args = parser.parse_args()
    if Image is None:
        print("Pillow is required: pip install pillow", file=sys.stderr)
        return 1

    figures = sorted(MANUALS.glob("*/assets/figures/*.png"))
    if not figures:
        print("No PNG figures found; nothing to do.")
        return 0
    total_before = sum(path.stat().st_size for path in figures)
    print(f"Found {len(figures)} PNG figures ({total_before / 1073741824:.2f} GB).", flush=True)
    if args.dry_run:
        return 0

    jobs = [(str(path), args.quality) for path in figures]
    failures = []
    written = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for index, (source, size, original) in enumerate(pool.map(convert_one, jobs, chunksize=64), 1):
            if not size:
                failures.append(source)
            else:
                written += size
            if index % 10000 == 0:
                print(f"  {index}/{len(figures)} converted", flush=True)
    if failures:
        print(f"Failed to convert {len(failures)} files, for example: {failures[:3]}", file=sys.stderr)
        return 1

    documents = rewrite_references(MANUALS)
    total_after = sum(path.stat().st_size for path in MANUALS.glob("*/assets/figures/*.webp"))
    print(
        f"Converted {len(figures)} figures to WebP ({written / 1073741824:.2f} GB), "
        f"rewrote {documents} manual documents. Figures now {total_after / 1073741824:.2f} GB "
        f"(saved {(total_before - total_after) / 1073741824:.2f} GB)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
