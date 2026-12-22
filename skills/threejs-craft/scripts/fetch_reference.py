#!/usr/bin/env python3
"""
Zero-key real-world reference photo fetcher for 3D Craft Skills.
Queries the public Openverse Creative Commons API (with Wikipedia PageImages fallback)
for real photographs matching a subject, downloads up to 2 distinct photos, and stitches
them into a labeled ref_sheet.jpg for Stage-0 inspection and side-by-side Blind Vision Review.
"""
import argparse
import io
import json
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

UA = "3d-craft-skills/1.0 (https://github.com/giBiLatoR/3d-craft-skills; local 3D reference lookup)"


def http_get_bytes(url: str, timeout: int = 20) -> bytes:
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if curl:
        proc = subprocess.run(
            [curl, "-sSL", "--max-time", str(timeout), "-A", UA, url],
            capture_output=True,
            timeout=timeout + 5,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def search_openverse(query: str, limit: int = 12) -> list[dict]:
    params = urllib.parse.urlencode({
        "q": query,
        "page_size": str(limit),
        "category": "photograph",
        "aspect_ratio": "wide,square",
    })
    raw = http_get_bytes(f"https://api.openverse.org/v1/images/?{params}")
    data = json.loads(raw.decode("utf-8-sig"))
    out = []
    skip_words = ("diagram", "map", "logo", "icon", "svg", "drawing", "sketch", "stamp", "coin", "flag", "statue", "toy", "plush", "cartoon")
    for r in data.get("results") or []:
        title = (r.get("title") or "").lower()
        if any(w in title for w in skip_words):
            continue
        url = r.get("thumbnail") or r.get("url")
        if not url:
            continue
        out.append({"title": r.get("title") or query, "url": url})
    return out


def search_wikipedia(query: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": "6",
        "prop": "pageimages",
        "pithumbsize": "640",
        "format": "json",
    })
    raw = http_get_bytes(f"https://en.wikipedia.org/w/api.php?{params}")
    data = json.loads(raw.decode("utf-8-sig"))
    pages = (data.get("query") or {}).get("pages") or {}
    out = []
    for p in sorted(pages.values(), key=lambda x: x.get("index", 999)):
        src = (p.get("thumbnail") or {}).get("source")
        if src:
            out.append({"title": p.get("title") or query, "url": src})
    return out


def fetch_candidates(query: str) -> list[dict]:
    for fn in (search_openverse, search_wikipedia):
        try:
            res = fn(query)
            if res:
                return res
        except Exception:
            continue
    return []


def fit_tile(im: Image.Image, tw: int, th: int) -> Image.Image:
    im = im.copy()
    im.thumbnail((tw, th), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (tw, th), (24, 26, 30))
    canvas.paste(im, ((tw - im.width) // 2, (th - im.height) // 2))
    return canvas


def main():
    ap = argparse.ArgumentParser(description="Fetch real reference photos into a 2-up ref_sheet.jpg")
    ap.add_argument("query", help="Primary subject search query, e.g. 'rhesus macaque monkey'")
    ap.add_argument("out_path", help="Output image path, e.g. ref_sheet.jpg")
    ap.add_argument("--query2", default="", help="Optional second query for face/close-up view")
    args = ap.parse_args()

    out_path = Path(args.out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    c1 = fetch_candidates(args.query)
    c2 = fetch_candidates(args.query2) if args.query2 else []
    seen = set()
    candidates = []
    for lst in (c1[:1], c2[:3], c1[1:]):
        for item in lst:
            if item["url"] not in seen:
                seen.add(item["url"])
                candidates.append(item)

    picked = []
    for item in candidates:
        if len(picked) >= 2:
            break
        try:
            raw = http_get_bytes(item["url"], timeout=18)
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            if im.width < 180 or im.height < 140:
                continue
            picked.append((item["title"], item["url"], im))
        except Exception:
            continue

    if not picked:
        print(json.dumps({"ok": False, "error": f"No reference photos found for query: {args.query}"}))
        sys.exit(1)

    tw, th = 512, 448
    sheet = Image.new("RGB", (tw * len(picked), th), (18, 20, 24))
    for i, (title, _url, im) in enumerate(picked):
        tile = fit_tile(im, tw, th)
        draw = ImageDraw.Draw(tile)
        draw.rectangle([8, 8, 224, 30], fill=(16, 20, 26))
        draw.text((14, 13), f"REAL REFERENCE PHOTO {i + 1}", fill=(245, 220, 140))
        sheet.paste(tile, (i * tw, 0))

    sheet.save(out_path, quality=88)
    print(json.dumps({
        "ok": True,
        "out_path": str(out_path),
        "count": len(picked),
        "sources": [{"title": t, "url": u} for t, u, _ in picked],
    }, indent=2))


if __name__ == "__main__":
    main()
