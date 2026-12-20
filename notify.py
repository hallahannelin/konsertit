"""Send the push reminder to the app ("Konsertit Hämeenlinnassa: 12 tulevaa, 3 uutta").

Runs weekly on GitHub Actions; only sends every config.NOTIFY_EVERY_WEEKS weeks
unless FORCE=1. Needs secrets VAPID_PRIVATE_KEY and PUSH_SUBSCRIPTIONS.
"""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

from pywebpush import WebPushException, webpush

import config

ROOT = Path(__file__).parent
today = dt.date.today()

if os.environ.get("FORCE") != "1" and today.isocalendar().week % config.NOTIFY_EVERY_WEEKS:
    print("Not a reminder week - skipping.")
    sys.exit(0)

data = json.loads((ROOT / "docs" / "concerts.json").read_text())
upcoming = [c for c in data["concerts"] if c["date"] >= today.isoformat()]
new_since = (today - dt.timedelta(days=config.NEW_DAYS)).isoformat()
new = [c for c in upcoming if c.get("first_seen", "") >= new_since]

if not upcoming:
    body = "Lista on juuri nyt tyhjä – katsotaan taas pian!"
elif new:
    body = f"{len(upcoming)} tulevaa konserttia, joista {len(new)} uutta. Katso lista!"
else:
    body = f"{len(upcoming)} tulevaa konserttia. Katso lista!"
payload = json.dumps({"title": f"Konsertit {config.TOWN}ssa 🎵", "body": body})

# PUSH_SUBSCRIPTIONS: one or more phone codes, pasted one after another in any
# form (with or without [ ], commas, line breaks or extra text around them).
raw = os.environ["PUSH_SUBSCRIPTIONS"]
subs, seen, pos = [], set(), 0
while (pos := raw.find('{"endpoint"', pos)) != -1:
    obj, end = json.JSONDecoder().raw_decode(raw, pos)
    if obj["endpoint"] not in seen:
        seen.add(obj["endpoint"])
        subs.append(obj)
    pos = end
print(f"{len(subs)} phone(s)")

with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as f:
    f.write(os.environ["VAPID_PRIVATE_KEY"].replace("\\n", "\n").strip() + "\n")
    key_file = f.name

failed = 0
for sub in subs:
    try:
        webpush(subscription_info=sub, data=payload, vapid_private_key=key_file,
                vapid_claims={"sub": "mailto:" + os.environ.get("CONTACT_EMAIL", "noreply@example.com")},
                ttl=24 * 3600)
        print("Sent:", body)
    except WebPushException as e:
        failed += 1
        code = getattr(e.response, "status_code", "?")
        print(f"Push FAILED ({code}): {e}")
        if code in (404, 410):
            print("The phone's subscription has expired. Ask your mom to open the app and tap "
                  "'Salli muistutukset' again, then update the PUSH_SUBSCRIPTIONS secret.")

sys.exit(1 if failed else 0)
