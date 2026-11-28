import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from pipeline.build import build, evaluate
from pipeline.categories import categorize
from pipeline.units import parse_quantity


class Units(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_quantity("500 g"), (0.5, "kg"))
        self.assertEqual(parse_quantity("6 x 1,5 l"), (9.0, "l"))
        self.assertEqual(parse_quantity("24 × 0,33 l"), (7.92, "l"))
        self.assertEqual(parse_quantity("400 ml"), (0.4, "l"))
        self.assertEqual(parse_quantity("16 Rollen"), (16.0, "stk"))
        self.assertEqual(parse_quantity("1-kg-Packung"), (1.0, "kg"))
        self.assertIsNone(parse_quantity("Bananen lose"))
        self.assertEqual(parse_quantity("je kg"), (1.0, "kg"))
        self.assertEqual(parse_quantity("je Stück"), (1.0, "stk"))


class Categories(unittest.TestCase):
    def test_categorize(self):
        self.assertEqual(categorize("Rinderhackfleisch gemischt"), "Fleisch & Wurst")
        self.assertEqual(categorize("Coca-Cola Zero"), "Getränke")
        self.assertEqual(categorize("Lavazza Crema e Gusto Kaffee"), "Kaffee & Tee")
        self.assertEqual(categorize("Räucherlachs"), "Fisch")
        self.assertEqual(categorize("Ariel Pods"), "Drogerie & Haushalt")
        self.assertEqual(categorize("Irgendwas"), "Sonstiges")


class Rating(unittest.TestCase):
    def test_without_history_uses_regular_price(self):
        self.assertEqual(evaluate({"preis": 6.99, "regulaer": 9.99}, [])["rating"], "good")
        self.assertEqual(evaluate({"preis": 8.49, "regulaer": 9.99}, [])["rating"], "ok")
        self.assertEqual(evaluate({"preis": 9.49, "regulaer": 9.99}, [])["rating"], "bad")
        self.assertEqual(evaluate({"preis": 9.49, "regulaer": None}, [])["rating"], "neu")

    def test_with_history(self):
        prior = [{"preis": 3.99, "regulaer": 5.49}, {"preis": 4.49, "regulaer": 5.49}, {"preis": 4.29}]
        self.assertEqual(evaluate({"preis": 3.79, "regulaer": None}, prior)["rating"], "good")
        self.assertEqual(evaluate({"preis": 4.19, "regulaer": None}, prior)["rating"], "ok")
        self.assertEqual(evaluate({"preis": 4.49, "regulaer": None}, prior)["rating"], "bad")
        self.assertEqual(evaluate({"preis": 3.79, "regulaer": None}, prior)["normal"], 5.49)

    def test_regular_price_is_never_a_top_deal(self):
        prior = [{"preis": 5.49, "regulaer": 5.49}]
        self.assertEqual(evaluate({"preis": 5.49, "regulaer": 5.49}, prior)["rating"], "bad")


class Build(unittest.TestCase):
    def test_history_grows_and_same_day_rerun_is_idempotent(self):
        class Src:
            __name__ = "test"
            preis = 4.99

            def fetch(self):
                return [{"markt": "Aldi", "name": "Butter", "preis": self.preis, "regulaer": 5.99,
                         "menge_text": "250 g"},
                        {"markt": "Nirgendwo", "name": "X", "preis": 1.0}]

        src = Src()
        with tempfile.TemporaryDirectory() as tmp:
            hist, out = Path(tmp) / "h.json", Path(tmp) / "o.json"
            build(date(2026, 1, 1), [src], hist, out)
            build(date(2026, 1, 1), [src], hist, out)
            src.preis = 4.49
            offers = build(date(2026, 1, 8), [src], hist, out)
            self.assertEqual(len(offers), 1)
            self.assertEqual(offers[0]["grundpreis"], 17.96)
            self.assertEqual(offers[0]["rating"], "good")
            h = json.loads(hist.read_text())
            self.assertEqual(len(h["aldi|butter"]), 2)


if __name__ == "__main__":
    unittest.main()
