import json
import re
from pathlib import Path
from urllib.parse import quote

import requests

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "AIContentFactory/1.0 (documentary video; contact: repository owner)"}
ALLOWED_LICENSES = {"cc0", "public domain", "cc by", "cc by-sa", "cc-by", "cc-by-sa"}


def _clean(value):
    return re.sub(r"<[^>]+>", " ", str(value or "")).strip()


def search_commons(query, output_dir, limit=3):
    """Find and download reusable Wikimedia Commons images with explicit license metadata."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6,
        "gsrlimit": limit * 3, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 1600
    }
    try:
        response = requests.get(API, params=params, headers=HEADERS, timeout=25)
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {})
    except Exception as exc:
        print(f"Aviso: Wikimedia Commons indisponível para '{query}': {exc}")
        return []

    found = []
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = _clean(meta.get("LicenseShortName", {}).get("value"))
        usage = _clean(meta.get("UsageTerms", {}).get("value"))
        license_url = _clean(meta.get("LicenseUrl", {}).get("value"))
        if license_name.lower().strip() not in ALLOWED_LICENSES and usage.lower().strip() not in ALLOWED_LICENSES:
            continue
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        suffix = Path(url.split("?")[0]).suffix.lower()
        if suffix not in (".jpg", ".jpeg", ".png", ".webp"):
            suffix = ".jpg"
        target = output_dir / f"commons_{len(found):02d}{suffix}"
        try:
            data = requests.get(url, headers=HEADERS, timeout=35)
            data.raise_for_status()
            if len(data.content) > 18_000_000 or len(data.content) < 10_000:
                continue
            target.write_bytes(data.content)
        except Exception:
            continue
        found.append({
            "path": str(target),
            "title": page.get("title", ""),
            "page_url": "https://commons.wikimedia.org/wiki/" + quote(page.get("title", "").replace(" ", "_")),
            "license": license_name or usage,
            "license_url": license_url,
            "artist": _clean(meta.get("Artist", {}).get("value")),
            "credit": _clean(meta.get("Credit", {}).get("value"))
        })
        if len(found) >= limit:
            break
    return found


def find_scene_images(visuals, output_dir):
    assets, credits = [], []
    for index, visual in enumerate(visuals):
        query = re.sub(r"^(cena|scene)\s*\d+\s*[:.-]?\s*", "", str(visual), flags=re.I)
        matches = search_commons(query[:160], Path(output_dir) / f"scene_{index:02d}", limit=1)
        if matches:
            assets.append(matches[0])
            credits.append(matches[0])
        else:
            assets.append(None)
    return assets, credits
