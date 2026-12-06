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
| Aldi Süd, Rewe, Edeka, Metro, DM, Lidl-Lebensmittel | 📧 über Newsletter | Die Webseiten sperren automatische Abrufe. Stattdessen werden die Angebots-Newsletter aus einem eigenen Postfach gelesen (siehe unten). |

Zusätzlich **Open Prices** (prices.openfoodfacts.org, ODbL): in Deutschland gemeldete Preise der letzten
12 Monate als zweiter Vergleichswert („Anderswo gemeldet“). Bei Angeboten ohne Normalpreis entscheidet
dieser Vergleich die Bewertung.

## Newsletter-Postfach einrichten

1. Ein eigenes Postfach nur für Newsletter anlegen, z. B. ein neues Gmail-Konto.
2. Bei Gmail: Bestätigung in zwei Schritten einschalten, dann unter
   Google-Konto → Sicherheit → **App-Passwörter** ein Passwort für „Mail“ erzeugen.
3. Mit dieser Adresse die Angebots-Newsletter abonnieren und, wo möglich, den Markt in
   Fellbach/70734 als Lieblingsmarkt wählen: Aldi Süd, Lidl, Rewe, Edeka, Metro, dm.
4. Im GitHub-Repository unter **Settings → Secrets and variables → Actions → New repository secret**
   drei Secrets anlegen:
   - `MAIL_IMAP_HOST` = `imap.gmail.com`
   - `MAIL_USER` = die Adresse des Postfachs
   - `MAIL_PASSWORD` = das App-Passwort

Der wöchentliche Lauf liest die Mails der letzten 8 Tage, pro Händler den neuesten Newsletter.
Eine bereinigte Fassung (nur Textblöcke, ohne Links und Adressen) wird 14 Tage lang als
Download „newsletter-debug“ am Lauf gespeichert, um den Leser pro Händler zu verbessern.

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
