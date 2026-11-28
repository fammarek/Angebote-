"""Produkte per Stichwort einer Kategorie zuordnen.

Die Reihenfolge zählt: Die erste Kategorie mit einem Treffer gewinnt.
Neue Stichwörter einfach in die Listen eintragen.
"""
import re

CATEGORIES = [
    ("Drogerie & Haushalt", [
        "waschmittel", "pods", "spülmittel", "toilettenpapier", "küchenrolle", "taschentücher",
        "windel", "pampers", "shampoo", "duschgel", "creme", "zahnpasta", "deo", "rasier",
        "weichspüler", "reiniger", "müllbeutel", "ariel", "persil", "zewa", "nivea", "spülmaschinen",
    ]),
    ("Kaffee & Tee", ["kaffee", "espresso", "café", "cappuccino", "tee ", "teebeutel", "lavazza", "tchibo", "jacobs", "dallmayr"]),
    ("Getränke", [
        "bier", "pils", "wein", "sekt", "prosecco", "wasser", "cola", "limonade", "saft", "schorle",
        "spirituose", "whisky", "wodka", "gin", "radler", "energy", "eistee", "tannenzäpfle",
    ]),
    ("Fisch", ["lachs", "fisch", "thunfisch", "garnelen", "forelle", "hering", "seelachs", "kabeljau"]),
    ("Fleisch & Wurst", [
        "hackfleisch", "hähnchen", "huhn", "pute", "rind", "schwein", "steak", "schnitzel", "braten",
        "wurst", "würstchen", "schinken", "salami", "speck", "gulasch", "filet", "nacken", "leberkäse",
    ]),
    ("Milch & Käse", [
        "milch", "joghurt", "quark", "butter", "käse", "sahne", "schmand", "mozzarella", "gouda",
        "dessert", "pudding", "skyr", "frischkäse", "ei ", "eier",
    ]),
    ("Obst & Gemüse", [
        "apfel", "äpfel", "banane", "erdbeere", "traube", "orange", "mandarine", "zitrone", "birne",
        "tomate", "gurke", "paprika", "salat", "kartoffel", "zwiebel", "karotte", "möhre", "avocado",
        "brokkoli", "zucchini", "pilze", "champignon", "beeren", "kiwi", "mango", "ananas", "melone",
    ]),
    ("Brot & Backwaren", ["brot", "brötchen", "toast", "brezel", "croissant", "kuchen", "baguette", "semmel"]),
    ("Süßes & Snacks", [
        "schokolade", "milka", "ritter sport", "chips", "gummibär", "haribo", "keks", "riegel",
        "pralinen", "eis ", "eiscreme", "nüsse", "chipsfrisch", "lindt",
    ]),
    ("Tiefkühl", ["tk ", "tiefkühl", "pizza", "pommes", "fischstäbchen"]),
    ("Vorrat", [
        "nudeln", "spaghetti", "pasta", "reis", "mehl", "zucker", "öl", "essig", "nutella", "honig",
        "marmelade", "konserve", "sauce", "soße", "ketchup", "senf", "müsli", "cornflakes", "suppe",
    ]),
]

ORDER = [
    "Obst & Gemüse", "Fleisch & Wurst", "Fisch", "Milch & Käse", "Brot & Backwaren", "Vorrat",
    "Tiefkühl", "Kaffee & Tee", "Getränke", "Süßes & Snacks", "Drogerie & Haushalt", "Sonstiges",
]


def categorize(name):
    n = " " + re.sub(r"\s+", " ", name.lower()) + " "
    for cat, words in CATEGORIES:
        if any(w in n for w in words):
            return cat
    return "Sonstiges"
