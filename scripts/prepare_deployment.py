#!/usr/bin/env python3
"""Prepare a deployment-only copy: lossless PNG optimization and content hashes."""
import hashlib
import io
import re
import shutil
import sys
from pathlib import Path
from PIL import Image

def prepare(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError("Build destination must be separate from source")
    shutil.copytree(source, destination, dirs_exist_ok=True)
    for path in (destination / "assets").glob("*.png"):
        original = path.read_bytes()
        with Image.open(io.BytesIO(original)) as image:
            output = io.BytesIO()
            image.save(output, format="PNG", optimize=True)
            candidate = output.getvalue()
            with Image.open(io.BytesIO(candidate)) as check:
                if image.size != check.size or image.convert("RGBA").tobytes() != check.convert("RGBA").tobytes():
                    raise ValueError("Image optimization changed pixels: " + path.name)
        if len(candidate) < len(original):
            path.write_bytes(candidate)
        print(f"{path.name}: {len(original)} -> {path.stat().st_size} bytes")
    index = destination / "index.html"
    html = index.read_text(encoding="utf-8")
    def version(match):
        asset = match.group(1)
        path = destination / asset
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        return asset + "?v=" + digest
    html = re.sub(r'(assets/[\w.-]+\.(?:css|js|png))(?:\?v=[\w.-]+)?(?=["\'])', version, html)
    index.write_text(html, encoding="utf-8")
    print("Deployment assets versioned by content")

if __name__ == "__main__":
    prepare(sys.argv[1], sys.argv[2])
