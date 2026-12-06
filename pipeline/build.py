"""Angebote einsammeln, Preisgeschichte fortschreiben, bewerten und data/offers.json schreiben.

Aufruf:  python -m pipeline.build [--datum JJJJ-MM-TT]
"""
import argparse
import json
import re
import statistics
import sys
from datetime import date, timedelta
from pathlib import Path

from . import openprices
from .categories import ORDER, categorize
from .sources import SOURCES
from .units import parse_quantity

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
HISTORY_FILE = DATA / "history.json"
OUT_FILE = DATA / "offers.json"
OPENPRICES_FILE = DATA / "openprices.json"
PLZ = "70734"
MAERKTE = ["Aldi", "Lidl", "Kaufland", "Rewe", "Edeka", "Metro", "DM"]
WINDOW_DAYS = 90


def product_key(markt, name):
    n = re.sub(r"[^a-z0-9äöüß]+", " ", name.lower()).strip()
    return f"{markt.lower()}|{n}"


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def evaluate(offer, prior):
    """Bewertung eines Angebots anhand früherer Beobachtungen (ohne den aktuellen Lauf)."""
    preis = offer["preis"]
    prior_prices = [p["preis"] for p in prior]
    prior_regular = [p["regulaer"] for p in prior if p.get("regulaer")]

    normal = offer.get("regulaer") or (max(prior_regular) if prior_regular else None)
    if normal is None and len(prior_prices) >= 3:
        normal = statistics.median(prior_prices)

    tief = min(prior_prices) if prior_prices else None
    hoch = max(prior_prices + prior_regular) if prior_prices else None
    saving = (1 - preis / normal) if normal else None

    if prior_prices:
        if saving is not None and saving < 0.08:
            rating, reason = "bad", "kaum günstiger als üblich"
        elif preis < tief * 0.95:
            rating = "good"
            reason = f"−{round((1 - preis / tief) * 100)} % unter dem bisher günstigsten Preis ({tief:.2f} €)".replace(".", ",")
        elif preis <= tief + 0.001 and saving is not None:
            rating, reason = "good", f"Tiefstpreis der letzten {WINDOW_DAYS} Tage"
        elif preis <= tief + 0.001:
            # Kein Normalpreis bekannt und nie billiger gesehen: gleicher Preis ist kein Schnäppchen
            rating = "neu"
            reason = ("immer derselbe Preis, kein Normalpreis bekannt" if max(prior_prices) <= preis + 0.001
                      else "so günstig wie bisher am günstigsten, kein Normalpreis bekannt")
        elif preis > statistics.median(prior_prices) + 0.001:
            rating, reason = "bad", "teurer als sonst im Angebot"
        else:
            rating, reason = "ok", "unter Normalpreis, aber nicht am Tiefstpreis"
    elif saving is not None:
        if saving >= 0.30:
            rating = "good"
        elif saving >= 0.10:
            rating = "ok"
        else:
            rating = "bad"
        reason = f"−{round(saving * 100)} % zum Normalpreis (noch keine Preisgeschichte)"
    else:
        rating, reason = "neu", "noch kein Vergleichspreis vorhanden"

    zuletzt = prior[-1]["preis"] if prior else None
    return {"normal": normal, "tief": tief, "hoch": hoch, "ersparnis": saving, "zuletzt": zuletzt,
            "rating": rating, "grund": reason, "beobachtungen": len(prior_prices)}


def load_openprices(run_date, path=OPENPRICES_FILE, refresh=True):
    """Open-Prices-Daten holen (einmal pro Lauf) und zwischenspeichern; bei Fehler Cache nutzen."""
    if refresh:
        try:
            prices = openprices.fetch_prices(run_date)
            path.write_text(json.dumps(prices, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            print(f"openprices: {len(prices)} Preise")
            return prices
        except Exception as e:
            print(f"WARNUNG openprices: {e} – nutze Zwischenspeicher", file=sys.stderr)
    return load_json(path, [])


def apply_openprices(offer, index):
    """Vergleich mit Open Prices anhängen; hilft bei Angeboten ohne Normalpreis/Geschichte."""
    if offer["kategorie"] == "Non-Food" or not offer["grundpreis"]:
        return
    v = openprices.summarize(index.match(offer), offer["grundpreis"])
    if not v:
        return
    offer["vergleich"] = v
    if offer["rating"] == "neu":
        diff = offer["grundpreis"] / v["median"] - 1
        if diff <= -0.10:
            offer["rating"], offer["grund"] = "ok", f"{round(-diff * 100)} % günstiger als anderswo gemeldet"
        elif diff > 0.05:
            offer["rating"], offer["grund"] = "bad", f"{round(diff * 100)} % teurer als anderswo gemeldet"
        else:
            offer["grund"] = "etwa so teuer wie anderswo gemeldet"


def build(run_date, sources=None, history_file=HISTORY_FILE, out_file=OUT_FILE, prices=None):
    raw = []
    for src in (SOURCES if sources is None else sources):
        try:
            got = src.fetch()
            print(f"{src.__name__}: {len(got)} Angebote")
            raw.extend(got)
        except Exception as e:  # eine kaputte Quelle soll den Rest nicht stoppen
            print(f"WARNUNG {src.__name__}: {e}", file=sys.stderr)

    history = load_json(history_file, {})
    today = run_date.isoformat()
    cutoff = (run_date - timedelta(days=WINDOW_DAYS)).isoformat()

    # Neueste Angebotswoche zuerst, damit sie bei Dubletten gewinnt; Abgelaufenes weglassen
    raw = [o for o in raw if not o.get("gueltig_bis") or o["gueltig_bis"] >= today]
    raw.sort(key=lambda o: o.get("gueltig_von") or "", reverse=True)

    offers, seen = [], set()
    for o in raw:
        if not o.get("preis") or o["markt"] not in MAERKTE:
            continue
        key = product_key(o["markt"], str(o["id"])) if o.get("id") else product_key(o["markt"], o["name"])
        same = (o["markt"], o["name"].lower(), o["preis"], o.get("packung"))
        if key in seen or same in seen:
            continue
        seen.update((key, same))

        qty = parse_quantity(o.get("menge_text") or o["name"])
        menge, einheit = qty if qty else (None, None)
        # frühere Beobachtungen, aber nicht dasselbe Angebot (gleicher Gültigkeitsbeginn) noch einmal
        prior = [h for h in history.get(key, []) if cutoff <= h["datum"] < today
                 and not (o.get("gueltig_von") and h.get("von") == o.get("gueltig_von"))]
        ev = evaluate(o, prior)

        offers.append({
            "markt": o["markt"], "name": o["name"], "kategorie": o.get("kategorie") or categorize(o["name"], o.get("beschreibung")),
            "preis": o["preis"], "menge": menge, "einheit": einheit, "menge_text": o.get("menge_text"),
            "grundpreis": round(o["preis"] / menge, 2) if menge else None,
            "gueltig_von": o.get("gueltig_von"), "gueltig_bis": o.get("gueltig_bis"),
            "packung": o.get("packung"), "beschreibung": o.get("beschreibung"),
            "hinweis": o.get("hinweis"), "bild": o.get("bild"),
            **ev,
        })

        entries = [h for h in history.get(key, []) if h["datum"] != today]
        entries.append({"datum": today, "preis": o["preis"], "regulaer": o.get("regulaer"),
                        "von": o.get("gueltig_von")})
        history[key] = entries[-200:]

    if prices:
        index = openprices.Index(prices)
        for offer in offers:
            apply_openprices(offer, index)

    offers.sort(key=lambda x: (ORDER.index(x["kategorie"]), x["markt"], x["name"]))
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps({"stand": today, "plz": PLZ, "maerkte": MAERKTE,
                                    "kategorien": ORDER, "angebote": offers},
                                   ensure_ascii=False, indent=1), encoding="utf-8")
    history_file.write_text(json.dumps(history, ensure_ascii=False, indent=0, sort_keys=True),
                            encoding="utf-8")
    print(f"{len(offers)} Angebote → {out_file}")
    return offers


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datum", help="Stichtag (Standard: heute)")
    ap.add_argument("--ohne-openprices", action="store_true", help="Open Prices nicht neu laden (Zwischenspeicher nutzen)")
    args = ap.parse_args()
    ap_date = date.fromisoformat(args.datum) if args.datum else date.today()
    build(ap_date, prices=load_openprices(ap_date, refresh=not args.ohne_openprices))


if __name__ == "__main__":
    main()
