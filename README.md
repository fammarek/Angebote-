# Angebots-Check 70734

Wöchentliche Supermarkt-Angebote (Aldi, Lidl, Kaufland, Rewe, Edeka, Metro, DM) für PLZ 70734,
nach Kategorie sortiert und bewertet: Ist der Preis wirklich gut?

## Aufbau

| Teil | Aufgabe |
|---|---|
| `pipeline/sources/` | Datenquellen. Jede liefert Rohangebote (Markt, Name, Preis, Normalpreis, Menge). |
| `pipeline/units.py` | Mengen wie „6 x 1,5 l“ → 9 l, für den Grundpreis pro kg/l/Stück. |
| `pipeline/categories.py` | Stichwortregeln für die Kategorien. |
| `pipeline/build.py` | Führt alles zusammen, schreibt die Preisgeschichte `data/history.json` fort und erzeugt `data/offers.json`. |
| `index.html` | Die Webseite. Lädt `data/offers.json` (oder solange es die nicht gibt, `data/demo-offers.json`). |
| `.github/workflows/update.yml` | Läuft jeden Montag automatisch und committet die neuen Daten. |

## Datenquellen

| Markt | Stand | Quelle |
|---|---|---|
| Kaufland | ✅ vollständig | Öffentliche Angebotsseite, gefiltert auf Filiale Fellbach (DE4510). Mit Normalpreis, Grundpreis und Kategorie. |
| Lidl | ⚠️ teilweise | Offizieller Prospekt-Server. Strukturiert nur Non-Food, Wein und Spirituosen, keine frischen Lebensmittel. |
| Aldi Süd, Rewe, Edeka, Metro | ❌ blockiert | Die Webseiten sperren automatische Abrufe mit einem Bot-Schutz. Wird nicht umgangen. |
| DM | ❌ offen | Kein wöchentlicher Prospekt mit strukturierten Daten gefunden. |

Hinweis zu Kaufland: Der „alte Preis“ ist teils der niedrigste Preis der letzten 30 Tage (gesetzliche Angabe), teils der vorherige Preis.

## Bewertung

- 🟢 **Top-Preis**: mindestens 8 % unter Normalpreis und auf/unter dem Tiefstpreis der letzten 90 Tage
- 🟡 **Normales Angebot**: günstiger als üblich, aber nicht am Tiefstpreis
- 🔴 **Kein Schnäppchen**: unter 8 % Ersparnis oder teurer als sonst im Angebot
- ⚪ **Neu**: noch kein Vergleichspreis

Ohne Preisgeschichte zählt nur die Ersparnis zum Normalpreis (ab 30 % Top, ab 10 % normal).

## Lokal ausprobieren

```bash
python -m unittest discover -s tests -t .
python -m pipeline.build          # echte Quellen
python -m pipeline.demo           # erfundene Demo-Daten neu erzeugen
python -m http.server             # dann http://localhost:8000 öffnen
```

Angebote lassen sich auch von Hand ergänzen: CSV-Datei nach `data/import/` legen
(Spalten `markt;name;preis;regulaer;menge;gueltig_von;gueltig_bis`).
