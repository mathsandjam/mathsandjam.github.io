#!/usr/bin/env python3
"""Generate photos.json from JPGs, including macOS Finder comments."""
from pathlib import Path
from PIL import Image
import datetime
import json
import re
import subprocess

ROOT = Path(__file__).resolve().parent
PHOTO_DIR = ROOT / "photos"

def finder_comment(path):
    result = subprocess.run(["mdls", "-raw", "-name", "kMDItemFinderComment", str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        return ""
    raw = result.stdout.strip()
    if not raw or raw == "(null)":
        return ""
    if raw.startswith('"') and raw.endswith('"'):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw[1:-1]
    return raw

def split_comment(comment):
    # Works whether Tags: is inline or on a separate line.
    match = re.search(r"\bTags\s*:\s*", comment, flags=re.IGNORECASE)
    if not match:
        return comment.strip(), []
    description = comment[:match.start()].strip()
    tag_text = comment[match.end():].strip()
    tags = list(dict.fromkeys(t.strip() for t in tag_text.split(",") if t.strip()))
    return description, tags

def get_date(path):
    with Image.open(path) as image:
        exif = image.getexif()
        raw = exif.get(36867) or exif.get(36868) or exif.get(306) or ""
        if isinstance(raw, bytes):
            raw = raw.decode("ascii", errors="replace")
        match = re.match(r"^(\d{4}):(\d{2}):(\d{2})", str(raw))
        if match:
            candidate = "-".join(match.groups())
            try:
                datetime.date.fromisoformat(candidate)
                return candidate
            except ValueError:
                pass
    return ""

def main():
    if not PHOTO_DIR.is_dir():
        raise SystemExit("No photos folder found beside this script.")
    records = []
    missing = []
    for path in sorted(PHOTO_DIR.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".jpg", ".jpeg"):
            continue
        try:
            date = get_date(path)
            raw_comment = finder_comment(path)
            description, tags = split_comment(raw_comment)
            if not raw_comment:
                missing.append(path.name)
            records.append({
                "src": path.relative_to(ROOT).as_posix(),
                "title": path.stem.replace("_", " ").replace("-", " "),
                "date": date,
                "comment": description,
                "tags": tags
            })
        except Exception as error:
            print(f"Skipped {path.name}: {error}")
    (ROOT / "photos.json").write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Created photos.json for {len(records)} photographs.")
    print(f"Finder comments found for {len(records) - len(missing)} photographs.")
    if missing:
        print("No Finder comment found for:")
        for name in missing[:15]:
            print("  " + name)
        if len(missing) > 15:
            print(f"  ...and {len(missing) - 15} more")

if __name__ == "__main__":
    main()
