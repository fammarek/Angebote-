"""Angebots-Newsletter aus einem eigenen E-Mail-Postfach (IMAP) auslesen.

Zugangsdaten kommen aus Umgebungsvariablen (in GitHub als Secrets hinterlegt):
    MAIL_IMAP_HOST   z. B. imap.gmail.com
    MAIL_USER        Adresse des Postfachs
    MAIL_PASSWORD    App-Passwort (nicht das normale Passwort)

Fehlen sie, liefert die Quelle einfach nichts.

Ausgelesen werden die Mails der letzten 8 Tage; pro Händler zählt der neueste Newsletter.
Der Leser ist allgemein gehalten: Er zerlegt die Mail in Textblöcke, sucht Preise und
nimmt den Text davor als Produktnamen. Zur Feinabstimmung pro Händler wird eine
bereinigte Fassung (nur Textblöcke, keine Links, keine Adressen) unter
data/newsletter-debug/ abgelegt; sie wird nicht committet.
"""
import email
import email.header
import email.utils
import imaplib
import json
import os
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path

DEBUG_DIR = Path(__file__).resolve().parents[2] / "data" / "newsletter-debug"

SENDERS = {  # Teil der Absender-Domain → Markt
    "aldi-sued": "Aldi", "aldi-nord": "Aldi", "aldi": "Aldi",
    "lidl": "Lidl", "rewe": "Rewe", "edeka": "Edeka",  # Kaufland: schon vollständig über die Webseite
    "metro": "Metro", "dm.de": "DM", "dm-drogeriemarkt": "DM", "dm-newsletter": "DM",
}

_BLOCK_TAGS = {"td", "th", "tr", "p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "span"}
_PRICE_ONLY = re.compile(r"^\s*(?:nur\s+|jetzt\s+|je\s+)?(\d{1,3})?\s*[,.]\s*(\d{2}|-{1,2})\s*(?:€|eur)?\s*\*?\s*$", re.I)
_REGULAR = re.compile(r"(?:statt|uvp|bisher|vorher|zuvor|normalpreis|regulär|ursprünglich|niedrigster preis)"
                      r"[^\d]{0,30}(\d{1,3})\s*[,.]\s*(\d{2})", re.I)
_QTY = re.compile(r"\d+(?:[,.]\d+)?\s*(?:x\s*\d+(?:[,.]\d+)?\s*)?-?\s*(?:kg|g|l|ml|cl|stück|stk|rollen|wl)\b", re.I)
_BASE = re.compile(r"(\d+(?:[,.]\d+)?)\s*(kg|g|l|ml)\s*=\s*(?:€\s*)?(\d+[,.]\d{2})", re.I)
_VALID = re.compile(r"(\d{1,2})\.(\d{1,2})\.(?:\d{2,4})?\s*(?:-|–|bis)\s*(?:[A-Za-zäöü]+\.?,?\s*)?(\d{1,2})\.(\d{1,2})\.")
_NOISE = re.compile(r"abmelden|datenschutz|impressum|newsletter|online ansehen|browser|app\b|herunterladen|"
                    r"kontakt|copyright|©|gutschein|coupon|punkte|versand|filiale finden|hallo|liebe|@|http",
                    re.I)


class _Blocks(HTMLParser):
    """HTML → Liste von Textblöcken; Bilder werden mit Alt-Text und Adresse vermerkt."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.cur, self.skip = [], [], 0

    def _flush(self):
        text = re.sub(r"\s+", " ", " ".join(self.cur)).strip()
        if text:
            self.blocks.append({"text": text})
        self.cur = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self.skip += 1
        if tag in _BLOCK_TAGS:
            self._flush()
        if tag == "img":
            a = dict(attrs)
            src = a.get("src") or ""
            if src.startswith("http") and not any(x in src for x in ("track", "pixel", "open.", "spacer")):
                self._flush()
                self.blocks.append({"img": src, "text": (a.get("alt") or "").strip()})

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head"):
            self.skip = max(0, self.skip - 1)
        if tag in _BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if not self.skip:
            self.cur.append(data)


def html_blocks(html):
    p = _Blocks()
    p.feed(html)
    p._flush()
    return p.blocks


def _price(m):
    euro = int(m.group(1) or 0)
    cents = m.group(2)
    return round(euro + (0 if cents.startswith("-") else int(cents) / 100), 2)


def _validity(text, year):
    m = _VALID.search(text)
    if not m:
        return None, None
    d1, m1, d2, m2 = (int(x) for x in m.groups())
    try:
        start = date(year, m1, d1)
        end = date(year + (1 if m2 < m1 else 0), m2, d2)
        return start.isoformat(), end.isoformat()
    except ValueError:
        return None, None


def _is_name(t):
    t = t.strip()
    if len(t) < 3 or len(t) > 90 or _NOISE.search(t) or _REGULAR.search(t) or _BASE.search(t):
        return False
    if t.startswith("(") or t.lower().startswith(("je ", "ab ", "gültig", "nur ")):
        return False
    if re.fullmatch(r"[-–]?\s*\d+\s*%.*", t) or (_QTY.match(t) and len(t) < 30):
        return False
    return bool(re.search(r"[A-Za-zÄÖÜäöü]{3}", t))


def parse_blocks(blocks, markt, mail_date):
    """Allgemeiner Leser: Preisblock → Produktname aus den Blöcken davor."""
    full = " ".join(b["text"] for b in blocks)
    von, bis = _validity(full, mail_date.year)
    if not von:  # Standard: kommende Angebotswoche Mo–Sa
        monday = mail_date + timedelta(days=(7 - mail_date.weekday()) % 7)
        von, bis = monday.isoformat(), (monday + timedelta(days=5)).isoformat()

    offers, used = [], set()
    for i, b in enumerate(blocks):
        m = _PRICE_ONLY.match(b["text"]) if "img" not in b else None
        if not m:
            continue
        preis = _price(m)
        if not 0.1 <= preis <= 500:
            continue
        # Produktname: nächster brauchbarer Textblock davor; ein anderer Preis ist die Grenze
        name_idx = None
        for j in range(i - 1, max(-1, i - 7), -1):
            t = blocks[j]["text"]
            if "img" not in blocks[j] and _PRICE_ONLY.match(t):
                break
            if j in used or "img" in blocks[j] or not _is_name(t):
                continue
            name_idx = j
            break
        if name_idx is None or (name_idx < i - 1 and _NOISE.search(" ".join(x["text"] for x in blocks[name_idx + 1:i]))):
            continue
        used.add(name_idx)
        name = blocks[name_idx]["text"]
        # Angaben zwischen Name und Preis (+ ein Block danach, falls kein neuer Preis)
        window = blocks[name_idx:i + 1]
        if i + 1 < len(blocks) and not _PRICE_ONLY.match(blocks[i + 1]["text"]):
            window = window + [blocks[i + 1]]
        img = next((blocks[k]["img"] for k in range(name_idx - 1, max(-1, name_idx - 3), -1)
                    if blocks[k].get("img")), None) or next((w["img"] for w in window if w.get("img")), None)
        regulaer = menge = packung = None
        for w in window:
            t = w["text"]
            r = _REGULAR.search(t)
            if r and not regulaer:
                regulaer = round(int(r.group(1)) + int(r.group(2)) / 100, 2)
            base = _BASE.search(t)
            if base and not menge:
                amount, unit = float(base.group(1).replace(",", ".")), base.group(2)
                bp = float(base.group(3).replace(",", "."))
                if bp:
                    menge = f"{preis / bp * amount:.4f} {unit}"
            elif not packung and w is not blocks[name_idx] and (_QTY.search(t) or t.lower().startswith("je ")):
                packung = t[:40]
        if regulaer and regulaer <= preis:
            regulaer = None
        offers.append({
            "markt": markt, "name": name, "preis": preis, "regulaer": regulaer,
            "menge_text": menge or packung or name, "packung": packung,
            "gueltig_von": von, "gueltig_bis": bis, "bild": img, "quelle": "newsletter",
        })
    return offers


def _decode(h):
    return str(email.header.make_header(email.header.decode_header(h or "")))


def _html_part(msg):
    for part in msg.walk():
        if part.get_content_type() == "text/html":
            raw = part.get_payload(decode=True) or b""
            return raw.decode(part.get_content_charset() or "utf-8", errors="replace")
    return None


def _markt(sender):
    s = sender.lower()
    for key, markt in SENDERS.items():
        if key in s.split("@")[-1]:
            return markt
    return None


def fetch(today=None):
    host, user, pw = (os.environ.get(k) for k in ("MAIL_IMAP_HOST", "MAIL_USER", "MAIL_PASSWORD"))
    if not (host and user and pw):
        print("newsletter: keine Zugangsdaten (MAIL_IMAP_HOST/MAIL_USER/MAIL_PASSWORD) – übersprungen")
        return []
    today = today or date.today()
    since = (today - timedelta(days=8)).strftime("%d-%b-%Y")
    newest = {}  # markt → (datum, blocks)
    with imaplib.IMAP4_SSL(host) as imap:
        imap.login(user, pw)
        imap.select("INBOX", readonly=True)
        _, ids = imap.search(None, "SINCE", since)
        for mid in ids[0].split():
            _, data = imap.fetch(mid, "(RFC822)")
            msg = email.message_from_bytes(data[0][1])
            markt = _markt(email.utils.parseaddr(msg.get("From"))[1])
            html = _html_part(msg)
            if not markt or not html:
                continue
            when = email.utils.parsedate_to_datetime(msg.get("Date")) if msg.get("Date") else datetime.now()
            blocks = html_blocks(html)
            if markt not in newest or when > newest[markt][0]:
                newest[markt] = (when, blocks, _decode(msg.get("Subject")))

    offers = []
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    for markt, (when, blocks, subject) in newest.items():
        got = parse_blocks(blocks, markt, when.date())
        print(f"newsletter {markt}: {len(got)} Angebote aus „{subject}“ vom {when:%d.%m.}")
        offers.extend(got)
        clean = [{**b, "img": b["img"].split("?")[0]} if b.get("img") else b
                 for b in blocks if not _NOISE.search(b["text"]) or b.get("img")]
        (DEBUG_DIR / f"{markt.lower()}.json").write_text(
            json.dumps({"betreff": subject, "datum": when.isoformat(), "bloecke": clean, "angebote": got},
                       ensure_ascii=False, indent=1), encoding="utf-8")
    return offers
