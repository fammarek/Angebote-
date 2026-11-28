"""Kaufland: öffentliche Angebotsseite filiale.kaufland.de, gefiltert auf die Filiale Fellbach.

Die Übersichtsseite enthält alle Angebote als JSON (window.SSR ... "OfferTemplate").
Die Filial-Datei .kloffers.storeName=<ID>.json listet, welche Artikel (klNr) es in der
Filiale gibt. Filiale suchen: https://filiale.kaufland.de/.klstorefinder.json
"""
import json
import re
from datetime import date, timedelta

from .http import get_text

STORE_ID = "DE4510"  # Kaufland Fellbach, Stuttgarter Str. (PLZ 70736)
BASE = "https://filiale.kaufland.de"
PAGE = BASE + "/angebote/uebersicht.html?kloffer-week=current"
STORE = BASE + "/.kloffers.storeName={}.json"

CATEGORY_MAP = {
    "Obst, Gemüse, Pflanzen": "Obst & Gemüse",
    "Fleisch, Geflügel, Wurst": "Fleisch & Wurst",
    "Fisch": "Fisch",
    "Molkereiprodukte, Fette": "Milch & Käse",
    "Tiefkühlkost": "Tiefkühl",
    "Feinkost, Konserven": "Vorrat",
    "Grundnahrungsmittel": "Vorrat",
    "Kaffee, Tee, Süßwaren, Knabberartikel": None,  # per Stichwort: Kaffee & Tee oder Süßes
    "Getränke, Spirituosen": "Getränke",
    "Drogerie, Tiernahrung": "Drogerie & Haushalt",
    "Elektro, Büro, Medien": "Non-Food",
    "Heim, Haus": "Non-Food",
    "Bekleidung, Auto, Freizeit, Spiel": "Non-Food",
}

_BASE_RE = re.compile(r"\(\s*(\d+(?:[.,]\d+)?)\s*(kg|g|l|ml|stück|stk)\s*=\s*(\d+(?:[.,]\d+)?)\s*\)", re.I)


def _f(s):
    try:
        return float(str(s).replace(",", "."))
    except (TypeError, ValueError):
        return None


def quantity_from_base_price(price, base_text):
    """'(1 kg = 2.00)' + Preis 2.99 → '1.495 kg'. Bei Spannen ('1.56 - 1.74') → None."""
    m = _BASE_RE.search(base_text or "")
    if not m or not price:
        return None
    amount, unit, base_price = _f(m.group(1)), m.group(2).lower(), _f(m.group(3))
    if not base_price:
        return None
    return f"{price / base_price * amount:.4f} {unit}"


def parse_page(html, store_ids, today):
    start = html.index('{"component":"OfferTemplate"')
    data, _ = json.JSONDecoder().raw_decode(html, start)
    horizon = (today + timedelta(days=6)).isoformat()
    t = today.isoformat()

    found = {}
    for cycle in data["props"]["offerData"]["cycles"]:
        for cat in cycle["categories"]:
            mapped = CATEGORY_MAP.get(cat.get("displayName"))
            for o in cat["offers"]:
                if store_ids and o.get("klNr") not in store_ids:
                    continue
                if not (o.get("salesFrom", "") <= horizon and o.get("salesTo", "9999") >= t):
                    continue
                other = next((k for k, v in found.items() if v["id"] == o.get("klNr") and k != o["offerId"]), None)
                if other:  # gleicher Artikel in zwei Wochen: die spätere Woche behalten
                    if found[other]["gueltig_von"] >= o.get("salesFrom", ""):
                        continue
                    del found[other]
                prev = found.get(o["offerId"])
                if prev and (prev["kategorie"] or not cat.get("main")):
                    continue  # Hauptkategorie hat Vorrang vor Aktionsseiten
                name = " ".join(x.strip() for x in (o.get("title"), o.get("subtitle")) if x and x.strip())
                if not name or not o.get("price"):
                    continue
                hint = None
                if o.get("loyaltyFormattedPrice"):
                    hint = f"mit Kaufland Card: {o['loyaltyFormattedPrice']} €"
                found[o["offerId"]] = {
                    "markt": "Kaufland",
                    "id": o.get("klNr"),
                    "name": re.sub(r"\s+", " ", name),
                    "beschreibung": o.get("detailDescription"),
                    "preis": float(o["price"]),
                    "regulaer": _f(o.get("formattedOldPrice")),
                    "menge_text": quantity_from_base_price(o["price"], o.get("basePrice")) or o.get("unit", ""),
                    "packung": (o.get("unit") or "").strip(),
                    "gueltig_von": o.get("salesFrom"),
                    "gueltig_bis": o.get("salesTo"),
                    "kategorie": mapped if cat.get("main") else (prev or {}).get("kategorie"),
                    "hinweis": hint,
                    "bild": o.get("listImage"),
                }
    return list(found.values())


def fetch(today=None):
    today = today or date.today()
    store_ids = {x["klNr"] for x in json.loads(get_text(STORE.format(STORE_ID)))}
    return parse_page(get_text(PAGE), store_ids, today)
