"""Asetukset / Settings for the Hämeenlinna concert app. Edit freely."""

TOWN = "Hämeenlinna"
LAT, LON = 60.9959, 24.4643   # Hämeenlinna centre
RADIUS_KM = 20                # Ticketmaster search radius

# Pages read by the AI reader. Each is opened in a real (headless) browser,
# so JavaScript sites like Menoinfo work too. Add or remove sources freely.
# may_be_empty: the page can legitimately list zero concerts for a while,
# so an empty result there is not treated as "broken".
AI_SOURCES = [
    # Menoinfo's "Hämeenlinna" page lists every event in town (it also includes
    # Lippu.fi, Tiketti and Ticketmaster events); the AI picks out the music.
    {"name": "Menoinfo",     "url": "https://hame.menoinfo.fi/fi-FI/topic/6760ad334ba1be36f79034b2?mode=event&count=150", "may_be_empty": False},
    {"name": "Visit Häme",   "url": "https://visithame.fi/tapahtumat/",                            "may_be_empty": False},
    {"name": "Jazz Finland", "url": "https://jazzfinland.fi/live/city/h%C3%A4meenlinna",           "may_be_empty": True},
]

AI_MODEL = "claude-haiku-5-5"   # cheap and fast; plenty for reading a listing
MAX_PAGE_CHARS = 90000          # page text sent to the AI per source (keeps cost tiny)

NEW_DAYS = 14                   # concerts first seen this recently get the "UUSI" badge
FAIL_ALERT_DAYS = 3             # warn the owner if a source fails this many runs in a row
NOTIFY_EVERY_WEEKS = 2          # push reminder every N weeks (the schedule runs weekly)
