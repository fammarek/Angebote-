"""Angebote aus CSV-Dateien in data/import/ lesen (Trennzeichen ';', Dezimalkomma erlaubt).

Spalten: markt;name;preis;regulaer;menge;gueltig_von;gueltig_bis
"""
import csv
from pathlib import Path

IMPORT_DIR = Path(__file__).resolve().parents[2] / "data" / "import"


def _price(s):
    s = (s or "").strip().replace("€", "").replace(",", ".")
    return float(s) if s else None


def fetch():
    offers = []
    for path in sorted(IMPORT_DIR.glob("*.csv")):
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f, delimiter=";"):
                if not row.get("name") or not row.get("preis"):
                    continue
                offers.append({
                    "markt": row["markt"].strip(),
                    "name": row["name"].strip(),
                    "preis": _price(row["preis"]),
                    "regulaer": _price(row.get("regulaer")),
                    "menge_text": row.get("menge", ""),
                    "gueltig_von": row.get("gueltig_von") or None,
                    "gueltig_bis": row.get("gueltig_bis") or None,
                    "quelle": f"import/{path.name}",
                })
    return offers
