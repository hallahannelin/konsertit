"""Fail (exit 1) if a source has been broken for several runs in a row.

A failed GitHub Actions run makes GitHub email the repository owner
automatically - that is how YOU (not your mom) hear that something needs fixing.
"""
import json
import sys
from pathlib import Path

import config

status = json.loads((Path(__file__).parent / "data" / "status.json").read_text())
broken = {n: s for n, s in status.items() if s.get("failures", 0) >= config.FAIL_ALERT_DAYS}

for name, s in status.items():
    print(f"{name:14} failures in a row: {s.get('failures', 0)}  last ok: {s.get('last_ok', '-')}"
          f"  last count: {s.get('last_count')}  error: {s.get('last_error') or '-'}")

if broken:
    print("\nNEEDS FIXING (the app keeps showing these sources' last known concerts meanwhile):")
    for name, s in broken.items():
        print(f"  - {name}: {s.get('last_error')}")
    sys.exit(1)
