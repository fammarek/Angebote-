"""Produkte per Stichwort einer Kategorie zuordnen.

Die Reihenfolge zählt: Die erste Kategorie mit einem Treffer gewinnt.
Neue Stichwörter einfach in die Listen eintragen.
"""
import re

CATEGORIES = [
    ("Non-Food", ["hundesnack", "hundefutter", "katzen", "katzenfutter", "klumpstreu", "tiernahrung", "vogelfutter", "lichterkette", "anzünd"]),
    ("Drogerie & Haushalt", [
        "lenor", "wäsche", "spülmaschine", "putz", "vileda", "colgate", "dove", "always", "tempo",
        "waschmittel", "pods", "spülmittel", "toilettenpapier", "küchenrolle", "taschentücher",
        "windel", "pampers", "shampoo", "duschgel", "creme", "zahnpasta", "deo", "rasier",
        "weichspüler", "reiniger", "müllbeutel", "ariel", "persil", "zewa", "nivea", "spülmaschinen",
    ]),
    ("Kaffee & Tee", ["kaffee", "espresso", "café", "cappuccino", "tee ", "teebeutel", "lavazza", "tchibo", "jacobs", "dallmayr"]),
    ("Getränke", [
        "bier", "pils", "wein", "sekt", "prosecco", "wasser", "cola", "limonade", "saft", "schorle",
        "spirituose", "whisky", "whiskey", "wodka", "vodka", "gin ", "rum ", "likör", "radler", "energy",
        "eistee", "fuze tea", "erfrischungsgetränk", "tannenzäpfle", "glühwein", "champagner", "weinbrand", "aperitif", "drink", "smoothie",
        "riesling", "trollinger", "merlot", "rotwein", "weißwein", "rosé", "secco", "korn ", "jägermeister",
    ]),
    ("Fisch", ["makrele", "matjes", "lachs", "fisch", "thunfisch", "garnelen", "forelle", "hering", "seelachs", "kabeljau"]),
    ("Fleisch & Wurst", [
        "hackfleisch", "hähnchen", "huhn", "pute", "rind", "schwein", "steak", "schnitzel", "braten",
        "wurst", "würstchen", "schinken", "salami", "speck", "gulasch", "filet", "nacken", "leberkäse", "schäufele", "kassler", "frikadelle", "geflügel", "ente", "gans",
    ]),
    ("Milch & Käse", [
        "milch", "joghurt", "quark", "butter", "käse", "sahne", "schmand", "mozzarella", "gouda",
        "dessert", "pudding", "skyr", "frischkäse", "ei ", "eier", "alpro", "margarine", "camembert",
        "brie", "feta", "parmesan", "cheddar", "emmentaler", "kefir", "buttermilch", "schnittkäse", "weichkäse",
    ]),
    ("Obst & Gemüse", [
        "apfel", "äpfel", "banane", "erdbeere", "traube", "orange", "mandarine", "zitrone", "birne",
        "tomate", "gurke", "paprika", "salat", "kartoffel", "zwiebel", "karotte", "möhre", "avocado",
        "brokkoli", "zucchini", "pilze", "champignon", "beeren", "kiwi", "mango", "ananas", "melone",
    ]),
    ("Brot & Backwaren", ["brot", "brötchen", "toast", "brezel", "croissant", "kuchen", "baguette", "semmel"]),
    ("Süßes & Snacks", [
        "schokolade", "milka", "ritter sport", "chips", "gummibär", "haribo", "keks", "riegel",
        "pralinen", "eis ", "eiscreme", "nüsse", "chipsfrisch", "lindt", "popcorn", "cookies", "keks",
        "prinzen-rolle", "knabber", "ferrero", "hanuta", "kinder bueno", "kinder mix", "kinder überraschung",
        "kinder schokolade", "knoppers", "karamell", "bonbon", "dominosteine", "lebkuchen", "spekulatius",
        "stollen", "cashew", "erdnüsse", "pistazien", "snack", "waffel", "marzipan", "toffifee", "raffaello",
    ]),
    ("Tiefkühl", ["tk ", "tiefkühl", "pizza", "pommes", "fischstäbchen"]),
    ("Vorrat", [
        "nudeln", "spaghetti", "pasta", "reis", "mehl", "zucker", "öl", "essig", "nutella", "honig",
        "marmelade", "konserve", "sauce", "soße", "ketchup", "senf", "müsli", "cornflakes", "suppe",
        "pesto", "teigwaren", "hummus", "mandelmus", "gewürz", "brühe", "linsen", "bohnen", "mais", "oliven", "backmischung", "puderzucker",
        "mandeln", "haselnüsse", "kakao", "aufstrich", "dressing", "mayonnaise", "fertiggericht",
    ]),
    ("Non-Food", [
        "pfanne", "topf", "messer", "besteck", "schneidebrett", "puppe", "spielzeug", "lego", "farbe",
        "mixer", "fritteuse", "toaster", "wasserkocher", "staubsauger", "lampe", "leuchte", "kerze",
        "amaryllis", "weihnachtsstern", "pflanze", "orchidee", "tanne", "baum", "decke", "kissen",
        "handtuch", "socken", "jacke", "shirt", "hose", "schuhe", "geschenkset", "akku", "werkzeug",
        "bohrer", "kabel", "batterie", "deko", "aufhänger", "teller", "tasse", "glas ", "gläser",
        "schüssel", "dose ", "box", "koffer", "rucksack", "tasche", "uhr", "kopfhörer", "lautsprecher",
        "fernseher", "monitor", "drucker", "matratze", "bettwäsche", "teppich", "vorhang", "spiel ",
        "leggings", "bademantel", "pullover", "auto ", "sticker", "strauß", "geschenk", "livarno",
        "esmara", "livergy", "silvercrest", "parkside", "crivit", "lupilu", "pepperts",
    ]),
]

ORDER = [
    "Obst & Gemüse", "Fleisch & Wurst", "Fisch", "Milch & Käse", "Brot & Backwaren", "Vorrat",
    "Tiefkühl", "Kaffee & Tee", "Getränke", "Süßes & Snacks", "Drogerie & Haushalt", "Non-Food", "Sonstiges",
]


def _match(text):
    n = " " + re.sub(r"\s+", " ", (text or "").lower()) + " "
    for cat, words in CATEGORIES:
        if any(w in n for w in words):
            return cat
    return None


def categorize(name, beschreibung=None):
    return _match(name) or _match(beschreibung) or "Sonstiges"
