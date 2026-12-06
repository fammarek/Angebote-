"""Datenquellen. Jede Quelle liefert eine Liste von Rohangeboten (dict) mit:

    markt          z. B. "Aldi"
    name           Produktname inkl. Marke
    preis          Angebotspreis in Euro (float)
    regulaer       durchgestrichener/üblicher Preis (float) oder None
    menge_text     z. B. "500 g" oder "6 x 1,5 l" (wird geparst)
    gueltig_von    ISO-Datum oder None
    gueltig_bis    ISO-Datum oder None

Neue Quellen in SOURCES eintragen.
"""
from . import csv_import, kaufland, lidl, newsletter

SOURCES = [kaufland, lidl, newsletter, csv_import]
