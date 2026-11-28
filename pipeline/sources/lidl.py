"""Lidl: Aktionsprospekte über den offiziellen Prospekt-Server (endpoints.leaflets.schwarz).

Achtung: Der Server liefert strukturierte Produktdaten (Name, Preis) nur für Artikel, die
auch im Onlineshop stehen – vor allem Non-Food, Wein und Spirituosen. Frische Lebensmittel
stehen nur als Bild im Prospekt und fehlen daher hier.
"""
import json
import re
from datetime import date, timedelta
from html import unescape

from .http import get_text

OVERVIEW = "https://www.lidl.de/c/online-prospekte/s10005610"
FLYER_API = "https://endpoints.leaflets.schwarz/v4/flyer?flyer_identifier={}&region_id=0"
_SLUG = re.compile(r"/l/prospekte/(aktionsprospekt-(\d\d)-(\d\d)-(\d{4})-(\d\d)-(\d\d)-(\d{4})-[0-9a-f]+)/")


def _category(won):
    parts = (won or "").split("/")
    top = parts[1] if len(parts) > 1 else ""
    sub = parts[2] if len(parts) > 2 else ""
    if top.startswith("Wein, Bier"):
        return "Getränke"
    if "Food" in top or top.startswith("Essen"):
        return None  # Stichwortregeln
    if top.startswith("Drogerie"):
        return "Drogerie & Haushalt"
    return "Non-Food"


def current_flyers(html, today):
    """Slugs der Aktionsprospekte, die zwischen heute und heute+6 gültig sind."""
    horizon = today + timedelta(days=6)
    out = []
    for m in _SLUG.finditer(html):
        slug = m.group(1)
        d1, m1, y1, d2, m2, y2 = (int(x) for x in m.groups()[1:])
        start, end = date(y1, m1, d1), date(y2, m2, d2)
        if start <= horizon and end >= today and slug not in [s for s, *_ in out]:
            out.append((slug, start, end))
    return out


def parse_flyer(data, start, end):
    offers = []
    for p in (data.get("flyer", {}).get("products") or {}).values():
        try:
            price = float(p["price"])
        except (KeyError, TypeError, ValueError):
            continue
        offers.append({
            "markt": "Lidl",
            "id": p.get("productId"),
            "name": unescape(p.get("title", "")).strip(),
            "beschreibung": unescape(re.sub(r"<[^>]+>", " ", p.get("description") or "")).strip()[:200],
            "preis": price,
            "regulaer": None,
            "menge_text": p.get("title", ""),
            "gueltig_von": start.isoformat(),
            "gueltig_bis": end.isoformat(),
            "kategorie": _category(p.get("wonCategoryPrimary")),
            "bild": p.get("image"),
        })
    return offers


def fetch(today=None):
    today = today or date.today()
    offers = []
    for slug, start, end in current_flyers(get_text(OVERVIEW), today):
        offers.extend(parse_flyer(json.loads(get_text(FLYER_API.format(slug))), start, end))
    return offers
