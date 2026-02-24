#!/usr/bin/env python3
"""
Step 1: Fetch CDX index from Wayback Machine for www.wbcsd.org
Covers the last 20 years (2006-2026), deduplicating by URL per year.

Output: data/raw/cdx_index.jsonl
Each line: {"timestamp": "20060815123456", "url": "https://www.wbcsd.org/...", "year": 2006, "mimetype": "text/html", "statuscode": "200"}
"""

import json
import os
import sys
import time
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

CDX_API = "https://web.archive.org/cdx/search/cdx"
TARGET_DOMAIN = "www.wbcsd.org"
START_YEAR = 2006
END_YEAR   = 2026          # inclusive
# Limit per (year, mimetype) query to keep the index manageable
RECORDS_PER_YEAR = 2000
OUTPUT_FILE = Path(__file__).parent.parent / "data" / "raw" / "cdx_index.jsonl"

MIMETYPES = [
    "text/html",
    "application/pdf",
    "application/xhtml+xml",
]


def cdx_query(url_pattern: str, from_ts: str, to_ts: str, mimetype: str,
              limit: int = RECORDS_PER_YEAR) -> list[dict]:
    """Query the CDX API and return a list of record dicts."""
    params = {
        "url":       url_pattern,
        "output":    "json",
        "fl":        "timestamp,original,statuscode,mimetype,digest",
        "filter":    [f"statuscode:200", f"mimetype:{mimetype}"],
        "from":      from_ts,
        "to":        to_ts,
        "limit":     str(limit),
        "collapse":  "urlkey",   # one snapshot per unique URL
        "matchType": "prefix",
    }
    # Build query string (handle repeated keys)
    parts = []
    for k, v in params.items():
        if isinstance(v, list):
            for item in v:
                parts.append(f"{k}={urllib.parse.quote(str(item))}")
        else:
            parts.append(f"{k}={urllib.parse.quote(str(v))}")
    query_url = f"{CDX_API}?{'&'.join(parts)}"

    for attempt in range(5):
        try:
            with urllib.request.urlopen(query_url, timeout=60) as resp:
                raw = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 2 ** attempt * 5
                print(f"  Rate limited; sleeping {wait}s …", flush=True)
                time.sleep(wait)
                continue
            raise
        except Exception as e:
            wait = 2 ** attempt * 3
            print(f"  Error ({e}); retrying in {wait}s …", flush=True)
            time.sleep(wait)
            continue

        # First row is the field header
        if not raw or len(raw) < 2:
            return []
        headers = raw[0]
        return [dict(zip(headers, row)) for row in raw[1:]]

    return []


def main():
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Resume: collect already-seen timestamps
    seen = set()
    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                    seen.add(rec["timestamp"])
                except Exception:
                    pass
        print(f"Resuming: {len(seen)} records already in index.", flush=True)

    total_new = 0
    with open(OUTPUT_FILE, "a") as out:
        for year in range(START_YEAR, END_YEAR + 1):
            from_ts = f"{year}0101000000"
            to_ts   = f"{year}1231235959"
            year_new = 0

            for mime in MIMETYPES:
                records = cdx_query(
                    f"{TARGET_DOMAIN}/*",
                    from_ts, to_ts,
                    mimetype=mime,
                )
                for rec in records:
                    if rec["timestamp"] in seen:
                        continue
                    rec["year"] = year
                    out.write(json.dumps(rec) + "\n")
                    seen.add(rec["timestamp"])
                    year_new += 1

                # Be polite to the Wayback Machine
                time.sleep(1)

            total_new += year_new
            print(f"  {year}: +{year_new} records  (total so far: {len(seen)})", flush=True)

    print(f"\nDone. {total_new} new records written to {OUTPUT_FILE}", flush=True)


if __name__ == "__main__":
    main()
