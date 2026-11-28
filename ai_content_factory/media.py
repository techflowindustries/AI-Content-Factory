import re
from pathlib import Path
from urllib.parse import quote

import requests

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "AIContentFactory/2.0 (documentary video; https://github.com/techflowindustries/AI-Content-Factory)"}


def _clean(value):
    return re.sub(r"<[^>]+>", " ", str(value or "")).replace("&nbsp;", " ").strip()


def _license_allowed(short_name, usage):
    text = f"{short_name} {usage}".lower()
    text = re.sub(r"<[^>]+>", " ", text)
    # Reject non-commercial and no-derivatives licenses explicitly.
    if any(term in text for term in ("non-commercial", "noncommercial", " nc ", "no derivatives", "no-derivatives", " nd ")):
        return False
    if "public domain" in text or "cc0" in text or "creative commons zero" in text:
        return True
    return bool(re.search(r"(?:cc|creative commons)\s*(?:by|attribution)(?:\s*[- ]?sa|\s+share[- ]?alike)?(?:\s|\d|$)", text))


def _search_terms(visual):
    text = re.sub(r"^(cena|scene)\s*\d+\s*[:.-]?\s*", "", str(visual), flags=re.I)
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[^\w\s-]", " ", text, flags=re.UNICODE)
    words = [w for w in text.split() if w.lower() not in {
        "imagem", "imagens", "de", "do", "da", "dos", "das", "em", "com",
        "mostrando", "mostra", "b-roll", "cena", "gráfico", "animado",
        "animada", "ilustrando", "ilustrar", "sobre", "para", "documento",
        "documentos", "motion", "graphics"
    }]
    return " ".join(words[:7]).strip() or "economy business"


def search_commons(query, output_dir, limit=1):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6,
        "gsrlimit": 20, "prop": "imageinfo",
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
        short_name = _clean(meta.get("LicenseShortName", {}).get("value"))
        usage = _clean(meta.get("UsageTerms", {}).get("value"))
        if not _license_allowed(short_name, usage):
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
        title = page.get("title", "")
        found.append({
            "path": str(target),
            "title": title,
            "page_url": "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_")),
            "license": short_name or usage,
            "license_url": _clean(meta.get("LicenseUrl", {}).get("value")),
            "artist": _clean(meta.get("Artist", {}).get("value")),
            "credit": _clean(meta.get("Credit", {}).get("value"))
        })
        if len(found) >= limit:
            break
    return found


def find_scene_images(visuals, output_dir):
    assets, credits = [], []
    for index, visual in enumerate(visuals):
        query = _search_terms(visual)
        matches = search_commons(query, Path(output_dir) / f"scene_{index:02d}", limit=1)
        if not matches and len(query.split()) > 3:
            matches = search_commons(" ".join(query.split()[:3]), Path(output_dir) / f"scene_{index:02d}_broad", limit=1)
        if matches:
            assets.append(matches[0])
            credits.append(matches[0])
            print(f"Imagem encontrada para cena {index + 1}: {matches[0]['title']}")
        else:
            assets.append(None)
            print(f"Sem imagem licenciada para cena {index + 1}; será usado fundo gráfico.")
    return assets, credits
