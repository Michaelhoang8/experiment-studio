"""Bind actual browser captures and repository files without rewriting execution claims.

Requires Pillow only for this optional documentation-maintenance command.
The browser review record is supplied after actual QA; this script never
turns authored checks into executed checks or invents screenshots.
"""

import hashlib
import json
import subprocess
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BINARY = {".gz", ".png", ".jpg", ".jpeg", ".webm", ".mp4", ".ttf"}


def hash_file(path):
    raw = path.read_bytes()
    exact = (
        path.suffix.lower() in BINARY
        or path.name.endswith("-OFL.txt")
        or path.name == "LICENSE-CC-BY-4.0.txt"
    )
    value = raw if exact else raw.replace(b"\r\n", b"\n")
    return {
        "sha256": hashlib.sha256(value).hexdigest(),
        "bytes": len(value),
        "hash_mode": "exact bytes" if exact else "UTF-8 text with LF line endings",
    }


def main():
    review = json.loads(
        (ROOT / "evidence/browser-review.json").read_text(encoding="utf-8")
    )
    captures = []
    for item in review["screenshots"]:
        path = ROOT / item["file"]
        with Image.open(path) as image:
            width, height = image.size
            image.verify()
        if "sha256" in item:
            assert (
                item["sha256"] == hash_file(path)["sha256"]
            ), f"Capture changed after review: {path}"
        captures.append({**item, "width": width, "height": height, **hash_file(path)})
    manifest = {
        "capture_method": "Actual running app in a local browser; no image generation",
        "review_record": "evidence/browser-review.json",
        "review_sha256_lf": hash_file(ROOT / "evidence/browser-review.json")["sha256"],
        "screenshots": captures,
    }
    (ROOT / "docs/screenshots/manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    paths = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
    ).splitlines()
    files = {}
    for name in sorted(set(paths)):
        if name == "evidence/file-inventory.json" or not (ROOT / name).is_file():
            continue
        files[name] = hash_file(ROOT / name)
    output = {
        "scope": "All tracked and unignored repository files except this inventory; canonical LF for project text, exact publisher license/font/media bytes",
        "files": files,
    }
    (ROOT / "evidence/file-inventory.json").write_text(
        json.dumps(output, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps({"screenshots": len(captures), "files": len(files)}))


if __name__ == "__main__":
    main()
