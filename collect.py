"""Collect upcoming concerts in Hämeenlinna into docs/concerts.json.

Runs daily on GitHub Actions. Sources:
  * Ticketmaster Discovery API (official, needs TICKETMASTER_API_KEY)
  * Web pages read by an AI (needs ANTHROPIC_API_KEY) - see config.AI_SOURCES

Each source is independent: if one fails, the others still update the list.
Source health is written to data/status.json (checked by health.py).
"""
import datetime as dt
import difflib
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

import requests

import config

ROOT = Path(__file__).parent
CONCERTS_FILE = ROOT / "docs" / "concerts.json"
STATUS_FILE = ROOT / "data" / "status.json"
TODAY = dt.date.today()


# ---------------------------------------------------------------- helpers

def norm(text: str) -> str:
    """Lowercase, strip accents and punctuation - for duplicate detection."""
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def valid_date(value) -> bool:
    try:
        return dt.date.fromisoformat(str(value)) >= TODAY
    except ValueError:
        return False


def clean_time(value) -> str:
    m = re.match(r"^(\d{1,2})[:.](\d{2})", str(value or ""))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


def make_event(title, date, time, venue, url, source):
    return {
        "title": (title or "").strip(),
        "date": str(date),
        "time": clean_time(time),
        "venue": (venue or "").strip(),
        "url": (url or "").strip(),
        "source": source,
    }


def geohash(lat, lon, precision=7):
    base32 = "0123456789bcdefghjkmnpqrstuvwxyz"
    lat_rng, lon_rng, bits, out, even, bit, ch = [-90, 90], [-180, 180], [16, 8, 4, 2, 1], "", True, 0, 0
    while len(out) < precision:
        rng, val = (lon_rng, lon) if even else (lat_rng, lat)
        mid = (rng[0] + rng[1]) / 2
        if val > mid:
            ch |= bits[bit]
            rng[0] = mid
        else:
            rng[1] = mid
        even = not even
        if bit < 4:
            bit += 1
        else:
            out, bit, ch = out + base32[ch], 0, 0
    return out


# ---------------------------------------------------------------- sources

def fetch_ticketmaster():
    key = os.environ.get("TICKETMASTER_API_KEY")
    if not key:
        raise RuntimeError("TICKETMASTER_API_KEY puuttuu / missing")
    events, page = [], 0
    while page < 5:
        r = requests.get(
            "https://app.ticketmaster.com/discovery/v2/events.json",
            params={
                "apikey": key, "countryCode": "FI", "classificationName": "music",
                "geoPoint": geohash(config.LAT, config.LON), "radius": config.RADIUS_KM,
                "unit": "km", "size": 100, "page": page, "sort": "date,asc",
            },
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        for e in data.get("_embedded", {}).get("events", []):
            start = e.get("dates", {}).get("start", {})
            venues = e.get("_embedded", {}).get("venues", [{}])
            v = venues[0] if venues else {}
            venue = ", ".join(x for x in [v.get("name"), v.get("city", {}).get("name")] if x)
            events.append(make_event(e.get("name"), start.get("localDate"), start.get("localTime"),
                                     venue, e.get("url"), "Ticketmaster"))
        if page + 1 >= data.get("page", {}).get("totalPages", 0):
            break
        page += 1
    return events


def read_page(browser, url):
    """Open a page in headless Chromium and return visible text + its links."""
    page = browser.new_page(locale="fi-FI")
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
        for _ in range(4):  # scroll so lazy-loaded listings appear
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1200)
        for _ in range(15):  # press "Näytä enemmän" (show more) to load more events
            clicked = page.evaluate("""() => {
                const b = [...document.querySelectorAll('button, a')]
                    .find(x => /^(näytä enemmän|lataa lisää)$/i.test(x.innerText.trim()));
                if (!b) return false;
                b.scrollIntoView(); b.click(); return true;
            }""")
            if not clicked:
                break
            page.wait_for_timeout(2000)
        text = page.inner_text("body")
        links = page.eval_on_selector_all(
            "a[href]", "els => els.map(a => (a.innerText.trim().slice(0,80)) + ' -> ' + a.href)")
    finally:
        page.close()
    link_text = "\n".join(l for l in links if len(l) > 6)
    return (text + "\n\nLINKIT:\n" + link_text)[: config.MAX_PAGE_CHARS]


PROMPT = """Alla on verkkosivun teksti ja linkit. Poimi siitä kaikki tulevat MUSIIKKITAPAHTUMAT \
(konsertit, keikat, musiikkifestivaalit, kuoro- ja kirkkokonsertit), jotka pidetään \
{town}ssa (myös Hauho, Lammi, Tuulos, Kalvola, Renko, Tyrväntö ja muut {town}n alueet).
Ohita teatteri, näyttelyt, urheilu ja muut ei-musiikkitapahtumat. Tänään on {today}.

Palauta VAIN JSON-taulukko, ei muuta tekstiä:
[{{"title": "...", "date": "YYYY-MM-DD", "time": "HH:MM tai tyhjä", "venue": "paikka", "url": "linkki tapahtumaan"}}]
- Jos tapahtumalla on useita päiviä, tee jokaisesta päivästä oma rivi.
- url: tapahtuman oma linkki LINKIT-listasta; jos sitä ei ole, käytä sivun osoitetta {page_url}.
- Jos vuotta ei mainita, päättele lähin tuleva päivämäärä.
- Jos musiikkitapahtumia ei ole, palauta [].

SIVU:
{content}"""


def ai_extract(client, content, page_url):
    msg = client.messages.create(
        model=config.AI_MODEL,
        max_tokens=16000,
        messages=[{"role": "user", "content": PROMPT.format(
            town=config.TOWN, today=TODAY.isoformat(), page_url=page_url, content=content)}],
    )
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    # Read each {...} concert separately, so a reply that was cut off still
    # gives us every concert that came through complete.
    items = []
    for chunk in re.findall(r"\{[^{}]*\}", text):
        try:
            items.append(json.loads(chunk))
        except ValueError:
            pass
    if not items and "[]" not in text:
        raise RuntimeError("AI ei palauttanut listaa / no JSON list in AI reply")
    return items


def fetch_ai_sources():
    """Returns {source_name: (events or None, error or None)}."""
    results = {}
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return {s["name"]: (None, "ANTHROPIC_API_KEY puuttuu / missing") for s in config.AI_SOURCES}
    import anthropic
    from playwright.sync_api import sync_playwright
    client = anthropic.Anthropic(api_key=key)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for src in config.AI_SOURCES:
            try:
                content = read_page(browser, src["url"])
                items = ai_extract(client, content, src["url"])
                events = [make_event(i.get("title"), i.get("date"), i.get("time"), i.get("venue"),
                                     i.get("url") or src["url"], src["name"]) for i in items]
                results[src["name"]] = (events, None)
            except Exception as e:  # one broken source must not stop the others
                results[src["name"]] = (None, f"{type(e).__name__}: {e}"[:300])
        browser.close()
    return results


# ---------------------------------------------------------------- merging

def merge(old, fresh, ok_sources):
    """Combine fresh events with the existing list.

    * Duplicates (same date + similar title) are merged; Ticketmaster details
      win, and first_seen keeps the earliest date (drives the "UUSI" badge).
    * Events from a source that FAILED today are kept from the old list.
    """
    def same(a, b):
        """Same day and clearly the same title (handles 'Artist' vs 'Artist: Tour name')."""
        if a["date"] != b["date"]:
            return False
        x, y = norm(a["title"]), norm(b["title"])
        short, long_ = sorted((x, y), key=len)
        return (len(short) >= 6 and long_.startswith(short)) or \
            difflib.SequenceMatcher(None, x, y).ratio() >= 0.8

    def find(lst, e):
        return next((c for c in lst if same(c, e)), None)

    merged = []
    # 1) keep old events from failed sources, so a broken source never empties the app
    for e in old:
        if e["source"] not in ok_sources and valid_date(e["date"]):
            merged.append(e)
    # 2) add fresh events, merging duplicates
    for e in fresh:
        if not e["title"] or not valid_date(e["date"]):
            continue
        prev = find(old, e)  # seen before? keep its first_seen and fill gaps from it
        e["first_seen"] = prev.get("first_seen", TODAY.isoformat()) if prev else TODAY.isoformat()
        cur = find(merged, e)
        if cur is None:
            merged.append(e)
            cur = e
        else:
            cur["first_seen"] = min(cur["first_seen"], e["first_seen"])
            if e["source"] == "Ticketmaster":  # official data wins
                for f in ("title", "url", "source"):
                    cur[f] = e[f]
        for src in (e, prev or {}):
            for f in ("time", "venue"):
                if not cur.get(f) and src.get(f):
                    cur[f] = src[f]
    return sorted(merged, key=lambda e: (e["date"], e["time"] or "99", e["title"]))


def update_status(status, name, count, error, may_be_empty=False):
    s = status.setdefault(name, {"failures": 0})
    failed = error is not None or (count == 0 and not may_be_empty)
    s["failures"] = s["failures"] + 1 if failed else 0
    s["last_count"] = count
    s["last_error"] = error or ("0 konserttia / zero concerts" if failed else None)
    if not failed:
        s["last_ok"] = TODAY.isoformat()


def main():
    old = json.loads(CONCERTS_FILE.read_text()) if CONCERTS_FILE.exists() else []
    old = old.get("concerts", []) if isinstance(old, dict) else old
    status = json.loads(STATUS_FILE.read_text()) if STATUS_FILE.exists() else {}

    fresh, ok_sources = [], set()

    # Ticketmaster is optional: it only gives keys to businesses. Its concerts
    # also appear in Menoinfo, so without a key this source is simply skipped.
    try:
        if not os.environ.get("TICKETMASTER_API_KEY"):
            raise LookupError("skipped")
        tm = fetch_ticketmaster()
        fresh += tm
        ok_sources.add("Ticketmaster")
        update_status(status, "Ticketmaster", len(tm), None, may_be_empty=True)
        print(f"Ticketmaster: {len(tm)}")
    except LookupError:
        print("Ticketmaster: skipped (no key)")
    except Exception as e:
        update_status(status, "Ticketmaster", 0, f"{type(e).__name__}: {e}"[:300])
        print(f"Ticketmaster FAILED: {e}")

    empty_ok = {s["name"]: s.get("may_be_empty", False) for s in config.AI_SOURCES}
    for name, (events, err) in fetch_ai_sources().items():
        if events is not None:
            fresh += events
            ok_sources.add(name)
        update_status(status, name, len(events or []), err, empty_ok.get(name, False))
        print(f"{name}: {len(events) if events is not None else 'FAILED - ' + str(err)}")

    concerts = merge(old, fresh, ok_sources)
    CONCERTS_FILE.parent.mkdir(exist_ok=True)
    STATUS_FILE.parent.mkdir(exist_ok=True)
    CONCERTS_FILE.write_text(json.dumps(
        {"updated": dt.datetime.now().isoformat(timespec="minutes"),
         "new_days": config.NEW_DAYS, "concerts": concerts},
        ensure_ascii=False, indent=1))
    STATUS_FILE.write_text(json.dumps(status, ensure_ascii=False, indent=1))
    print(f"Yhteensä / total: {len(concerts)} tulevaa konserttia")


if __name__ == "__main__":
    sys.exit(main())
