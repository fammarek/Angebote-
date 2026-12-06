"""Vergleichspreise aus Open Prices (prices.openfoodfacts.org, freie Daten, ODbL).

Lädt alle in Deutschland gemeldeten Preise der letzten 12 Monate, rechnet sie auf
€/kg, €/l oder €/Stück um und sucht zu jedem Angebot passende Einträge:
- Markenprodukte: gleiche Marke + mindestens ein gemeinsames Produktwort
- Lose Ware (Obst/Gemüse): über die Open-Food-Facts-Kategorie (z. B. en:tomatoes)
"""
import json
import re
import statistics
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

API = "https://prices.openfoodfacts.org/api/v1/prices"
UA = "angebots-check/1.0 (privates Projekt)"

_UNIT = {"g": ("kg", 0.001), "kg": ("kg", 1), "mg": ("kg", 1e-6), "ml": ("l", 0.001),
         "cl": ("l", 0.01), "l": ("l", 1)}

# Wörter, die nichts über das Produkt aussagen
_STOP = set("""
und oder mit ohne von der die das den dem des ein eine je für aus im in zum zur versch sorten
sorte stück packung pack g kg ml l x original classic bio dtsch dtsch. dt ital span franz
klasse kl gekühlt tiefgefroren frisch neu mini maxi große groß k classic k-classic
fett orig tr. vegan vegane veganer extra style mild pikant zart herzhaft
""".split())

# Kategorie-Stichwörter für lose Ware → Open-Food-Facts-Kategorie
CATEGORY_WORDS = {
    "tomate": "en:tomatoes", "gurke": "en:cucumbers", "apfel": "en:apples", "äpfel": "en:apples",
    "banane": "en:bananas", "kartoffel": "en:potatoes", "zwiebel": "en:onions", "paprika": "en:bell-peppers",
    "karotte": "en:carrots", "möhre": "en:carrots", "orange": "en:oranges", "zitrone": "en:lemons",
    "clementine": "en:clementines", "mandarine": "en:mandarin-oranges", "trauben": "en:grapes",
    "birne": "en:pears", "avocado": "en:avocadoes", "brokkoli": "en:broccoli", "zucchini": "en:zucchini",
    "champignon": "en:mushrooms", "kiwi": "en:kiwifruits", "mango": "en:mangoes", "ananas": "en:pineapples",
    "porree": "en:leeks", "lauch": "en:leeks", "brötchen": "en:bread-rolls", "kürbis": "en:pumpkins",
    "eisbergsalat": "en:iceberg-lettuces", "blumenkohl": "en:cauliflowers", "knoblauch": "en:garlic",
}


# Zusammensetzungen, die NICHT die lose Grundware sind (Granatapfel ≠ Apfel)
_NOT_LOOSE = ("granatapfel", "apfelmus", "apfelsaft", "apfelchips", "kartoffelchips", "kartoffelpuffer",
              "tomatenmark", "tomatensoße", "tomatensauce", "zwiebelringe", "röstzwiebel", "knoblauchsoße",
              "zitronensaft", "orangensaft", "bananenchips", "trockenpflaume", "getrocknet")


def _get(params):
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def _per_unit(price, qty, unit, price_per):
    """Preis → (Preis je Basiseinheit, Basiseinheit)."""
    if price_per == "KILOGRAM":
        return price, "kg"
    if price_per == "UNIT" and not qty:
        return price, "stk"
    if qty and unit in _UNIT:
        base, f = _UNIT[unit]
        amount = qty * f
        if amount > 0:
            return price / amount, base
    return None, None


def fetch_prices(today=None, months=12, sleep=0.5):
    """Alle deutschen Preise der letzten `months` Monate, kompakt."""
    today = today or date.today()
    since = (today - timedelta(days=30 * months)).isoformat()
    out, page = [], 1
    while True:
        d = _get({"location__osm_address_country_code": "DE", "currency": "EUR", "date__gte": since,
                  "size": 100, "page": page, "order_by": "-date"})
        for i in d["items"]:
            p = i.get("product") or {}
            loc = i.get("location") or {}
            price = i.get("price_without_discount") or i.get("price")
            per, base = _per_unit(price, p.get("product_quantity"), p.get("product_quantity_unit"),
                                  i.get("price_per"))
            if per is None:
                continue
            out.append({
                "typ": i.get("type"),
                "code": i.get("product_code"),
                "kategorie": i.get("category_tag"),
                "name": p.get("product_name") or "",
                "marke": (p.get("brands") or "").split(",")[0].strip(),
                "preis": i.get("price"),
                "reduziert": bool(i.get("price_is_discounted")),
                "grundpreis": round(per, 3),
                "einheit": base,
                "laden": loc.get("osm_brand") or loc.get("osm_name"),
                "datum": i.get("date"),
            })
        if page >= d.get("pages", 1):
            break
        page += 1
        time.sleep(sleep)
    return out


def _tokens(text):
    words = re.findall(r"[a-zäöüß]{3,}", (text or "").lower())
    return {w for w in words if w not in _STOP}


def _norm_brand(b):
    return re.sub(r"[^a-z0-9äöüß]", "", (b or "").lower())


class Index:
    def __init__(self, prices):
        self.by_brand, self.by_cat = {}, {}
        for p in prices:
            if p["typ"] == "CATEGORY" and p["kategorie"]:
                self.by_cat.setdefault(p["kategorie"], []).append(p)
            elif p["marke"]:
                self.by_brand.setdefault(_norm_brand(p["marke"]), []).append(p)

    def match(self, offer):
        """Passende Open-Prices-Einträge zu einem Angebot (gleiche Grundeinheit)."""
        unit = offer.get("einheit")
        if not unit:
            return []
        name = offer["name"]
        words = name.split()
        hits = []
        # Marke = erstes Wort in Großbuchstaben (Kaufland) bzw. erstes Wort
        brand = _norm_brand(words[0]) if words else ""
        if brand and brand in self.by_brand:
            want = _tokens(" ".join(words[1:])) or _tokens(name)
            need = min(2, len(want))
            for p in self.by_brand[brand]:
                if p["einheit"] == unit and need and len(want & _tokens(p["name"])) >= need:
                    hits.append(p)
        if not hits and offer.get("kategorie") == "Obst & Gemüse":
            low = name.lower()
            if any(x in low for x in _NOT_LOOSE):
                return []
            for word, cat in CATEGORY_WORDS.items():
                if word in low:
                    hits = [p for p in self.by_cat.get(cat, []) if p["einheit"] == unit]
                    break
        return hits


def _shop(name):
    n = name.strip()
    for key in ("Netto", "Rewe", "Edeka", "Aldi", "Lidl", "Kaufland", "Penny", "dm", "Rossmann", "Globus", "Norma"):
        if n.lower().startswith(key.lower()):
            return key
    return n


def summarize(hits, grundpreis=None):
    """Median der nicht reduzierten Preise (sonst aller) je Grundeinheit.

    Liegt der Median mehr als Faktor 2,5 vom Angebot entfernt, ist es vermutlich ein
    anderes Produkt (andere Sorte/Größe) – dann kein Vergleich.
    """
    regular = [h for h in hits if not h["reduziert"]] or hits
    if not regular:
        return None
    vals = [h["grundpreis"] for h in regular]
    if grundpreis:
        ratio = statistics.median(vals) / grundpreis
        if not 0.4 <= ratio <= 2.5:
            return None
    shops = sorted({_shop(h["laden"]) for h in regular if h["laden"]})
    return {"median": round(statistics.median(vals), 2), "min": round(min(vals), 2),
            "anzahl": len(vals), "laeden": shops[:5],
            "beispiel": max(regular, key=lambda h: h["datum"] or "")["name"]}
