"""Mengenangaben wie "500 g", "6 x 1,5 l" oder "10 Stück" in (Menge, Einheit) umrechnen.

Einheiten werden auf kg, l oder stk normiert, damit Grundpreise vergleichbar sind.
"""
import re

_FACTORS = {
    "kg": ("kg", 1.0), "g": ("kg", 0.001), "gr": ("kg", 0.001),
    "l": ("l", 1.0), "ltr": ("l", 1.0), "liter": ("l", 1.0),
    "ml": ("l", 0.001), "cl": ("l", 0.01),
    "stk": ("stk", 1.0), "stück": ("stk", 1.0), "st": ("stk", 1.0),
    "rollen": ("stk", 1.0), "wl": ("stk", 1.0), "tabs": ("stk", 1.0),
    "pods": ("stk", 1.0), "beutel": ("stk", 1.0), "dose": ("stk", 1.0),
}

_NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = r"(kg|gr|g|ltr|liter|l|ml|cl|stück|stk|st|rollen|wl|tabs|pods|beutel|dose)\b"
_MULTI = re.compile(_NUM + r"\s*[x×]\s*" + _NUM + r"\s*" + _UNIT, re.I)
_SINGLE = re.compile(_NUM + r"\s*-?\s*" + _UNIT, re.I)
_PER = re.compile(r"\bje\s+(kg|l|liter|stück|stk)\b", re.I)


def _num(s):
    return float(s.replace(",", "."))


def parse_quantity(text):
    """Gibt (menge, einheit) zurück oder None, wenn nichts erkannt wurde.

    >>> parse_quantity("6 x 1,5 l")
    (9.0, 'l')
    >>> parse_quantity("500 g")
    (0.5, 'kg')
    """
    if not text:
        return None
    t = text.lower().replace(" ", " ")
    m = _MULTI.search(t)
    if m:
        count, size, unit = _num(m.group(1)), _num(m.group(2)), m.group(3)
        base, factor = _FACTORS[unit]
        return round(count * size * factor, 6), base
    m = _SINGLE.search(t)
    if m:
        base, factor = _FACTORS[m.group(2)]
        return round(_num(m.group(1)) * factor, 6), base
    m = _PER.search(t)
    if m:
        return 1.0, _FACTORS[m.group(1)][0]
    return None
