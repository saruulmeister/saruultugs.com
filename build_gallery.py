#!/usr/bin/env python3
"""Regenerate gallery.html's image grid from everything in images/.

Every image file in images/ is included automatically. To set a proper
alt text for an image, add an entry to images/images.json:
    { "file": "photo.jpg", "alt": "Description of the photo" }
Images without an entry get an alt text guessed from the filename (and
a warning is printed so you can add a real one).

Run this after adding, removing, or renaming a file in images/:
    python3 build_gallery.py
"""
import json
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES_DIR = ROOT / "images"
MANIFEST = IMAGES_DIR / "images.json"
GALLERY_HTML = ROOT / "gallery.html"
GRID_MARK_RE = re.compile(r"(<!-- GALLERY:START -->)(.*?)(<!-- GALLERY:END -->)", re.S)
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}


def guess_alt(filename):
    name = Path(filename).stem
    name = re.sub(r"[-_]+", " ", name).strip()
    return name[:1].upper() + name[1:] if name else filename


def main():
    manifest = []
    if MANIFEST.exists():
        with MANIFEST.open(encoding="utf-8") as f:
            manifest = json.load(f)
    alt_by_file = {entry["file"]: entry.get("alt", "") for entry in manifest}

    files = sorted(
        p.name for p in IMAGES_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )

    if not files:
        print("No images found in images/.", file=sys.stderr)

    items = []
    for filename in files:
        alt = alt_by_file.get(filename)
        if not alt:
            alt = guess_alt(filename)
            print(f"Note: {filename} has no entry in images/images.json, "
                  f"using guessed alt text: \"{alt}\"", file=sys.stderr)
        items.append(
            '        <a class="gallery-item" href="images/{0}" target="_blank" rel="noopener">\n'
            '          <img src="images/{0}" alt="{1}" loading="lazy">\n'
            "        </a>"
            .format(escape(filename), escape(alt))
        )

    block = "\n" + "\n".join(items) + "\n      " if items else "\n      "
    html = GALLERY_HTML.read_text(encoding="utf-8")
    new_html, count = GRID_MARK_RE.subn(r"\1" + block + r"\3", html)
    if count == 0:
        print("Warning: GALLERY:START/END markers not found in gallery.html.", file=sys.stderr)
        return
    GALLERY_HTML.write_text(new_html, encoding="utf-8")
    print(f"Done. {len(files)} image(s) in the gallery.")


if __name__ == "__main__":
    main()
