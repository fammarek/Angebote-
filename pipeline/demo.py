"""Erzeugt data/demo-offers.json mit ERFUNDENEN Beispieldaten.

Simuliert mehrere Wochen, damit die Preisgeschichte und die Bewertung sichtbar werden.
Die Webseite zeigt diese Datei nur, solange es noch keine echte data/offers.json gibt.

Aufruf:  python -m pipeline.demo
"""
import random
import tempfile
from datetime import date, timedelta
from pathlib import Path

from .build import DATA, build

# markt, name, menge, normalpreis
PRODUKTE = [
    ("Aldi", "Rinderhackfleisch", "500 g", 5.49), ("Lidl", "Hähnchenbrustfilet", "1 kg", 10.99),
    ("Rewe", "Schwarzwälder Schinken", "100 g", 2.29), ("Kaufland", "Schweinenackensteaks", "1 kg", 7.99),
    ("Edeka", "Wiener Würstchen", "400 g", 3.79), ("Metro", "Lachsfilet TK", "1 kg", 19.99),
    ("Lidl", "Räucherlachs", "200 g", 3.99), ("Aldi", "Äpfel Elstar", "2 kg", 3.29),
    ("Rewe", "Erdbeeren", "500 g", 3.49), ("Kaufland", "Bananen", "1 kg", 1.39),
    ("Edeka", "Strauchtomaten", "500 g", 1.99), ("Rewe", "Weihenstephan H-Milch 3,5 %", "1 l", 1.69),
    ("Aldi", "Butter", "250 g", 2.39), ("Edeka", "Bergader Bergbauern Käse", "160 g", 2.49),
    ("Kaufland", "Ehrmann Grand Dessert", "200 g", 0.79), ("Aldi", "Vollkorntoast", "500 g", 1.29),
    ("Rewe", "Barilla Spaghetti", "500 g", 2.29), ("Edeka", "Nutella", "450 g", 4.49),
    ("Metro", "Olivenöl extra vergine", "5 l", 49.90), ("Aldi", "Kaffee ganze Bohne", "1 kg", 14.99),
    ("Rewe", "Tchibo Feine Milde Kaffee", "500 g", 7.99), ("Kaufland", "Lavazza Crema e Gusto Kaffee", "1 kg", 16.99),
    ("Edeka", "Coca-Cola", "6 x 1,5 l", 9.54), ("Kaufland", "Rothaus Tannenzäpfle Bier", "24 x 0,33 l", 19.99),
    ("Aldi", "Milka Alpenmilch Schokolade", "100 g", 1.49), ("Rewe", "Funny-frisch Chipsfrisch", "150 g", 2.29),
    ("Edeka", "Haribo Goldbären", "175 g", 1.29), ("DM", "Ariel Pods", "40 Stück", 15.95),
    ("DM", "Pampers Baby-Dry Windeln Gr. 4", "40 Stück", 14.95), ("Kaufland", "Zewa Toilettenpapier", "16 Rollen", 9.99),
    ("DM", "Nivea Creme", "400 ml", 5.45), ("Lidl", "Fairy Spülmittel", "900 ml", 2.99),
]


class _Week:
    __name__ = "demo"

    def __init__(self, week, rng):
        self.week, self.rng = week, rng

    def fetch(self):
        out = []
        for markt, name, menge, normal in PRODUKTE:
            if self.rng.random() < 0.35 and self.week < 3:
                continue  # nicht jede Woche im Angebot
            rabatt = self.rng.choice([0.0, 0.05, 0.12, 0.2, 0.25, 0.3, 0.4])
            out.append({"markt": markt, "name": name, "menge_text": menge, "regulaer": normal,
                        "preis": round(normal * (1 - rabatt) - 0.01 * self.rng.randint(0, 1), 2)})
        return out


def main():
    rng = random.Random(70734)
    start = date.today() - timedelta(weeks=3)
    with tempfile.TemporaryDirectory() as tmp:
        hist = Path(tmp) / "history.json"
        for w in range(4):
            out = DATA / "demo-offers.json" if w == 3 else Path(tmp) / "out.json"
            build(start + timedelta(weeks=w), sources=[_Week(w, rng)], history_file=hist, out_file=out)


if __name__ == "__main__":
    main()
