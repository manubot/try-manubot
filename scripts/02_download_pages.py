#!/usr/bin/env python3
"""
Step 2: Download archived pages from the Wayback Machine.

Reads data/raw/cdx_index.jsonl produced by 01_fetch_cdx_index.py.
For each record, fetches the archived snapshot and saves the raw content.

Outputs:
  data/raw/pages/<year>/<timestamp>_<url_slug>.<ext>   – raw HTML / PDF
  data/raw/download_log.jsonl                            – status per record
"""

import hashlib
import json
import os
import re
import time
import urllib.request
import urllib.error
from pathlib import Path

CDX_INDEX  = Path(__file__).parent.parent / "data" / "raw" / "cdx_index.jsonl"
PAGES_DIR  = Path(__file__).parent.parent / "data" / "raw" / "pages"
LOG_FILE   = Path(__file__).parent.parent / "data" / "raw" / "download_log.jsonl"

WB_BASE    = "https://web.archive.org/web"
MAX_SIZE   = 5 * 1024 * 1024   # 5 MB – skip very large pages
SLEEP_BASE = 0.5               # seconds between requests
MAX_RETRIES = 4


def wayback_url(timestamp: str, original: str) -> str:
    return f"{WB_BASE}/{timestamp}if_/{original}"


def safe_slug(url: str, max_len: int = 80) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]", "_", url)
    return slug[:max_len]


def ext_for_mime(mime: str) -> str:
    if "pdf" in mime:
        return ".pdf"
    return ".html"


def download(url: str, dest: Path, timeout: int = 30) -> bool:
    """Fetch url to dest with retries. Returns True on success."""
    for attempt in range(MAX_RETRIES):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "research-bot/1.0 (wbcsd-corpus-builder)"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                # Check content-length before reading
                cl = resp.headers.get("Content-Length")
                if cl and int(cl) > MAX_SIZE:
                    return False
                data = resp.read(MAX_SIZE + 1)
                if len(data) > MAX_SIZE:
                    return False
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                return True
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return False          # page gone, don't retry
            if e.code == 429:
                time.sleep(2 ** attempt * 10)
                continue
            time.sleep(2 ** attempt * 2)
        except Exception:
            time.sleep(2 ** attempt * 2)
    return False


def main():
    PAGES_DIR.mkdir(parents=True, exist_ok=True)

    # Load download log for resuming
    done = {}
    if LOG_FILE.exists():
        with open(LOG_FILE) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                    done[rec["timestamp"]] = rec["status"]
                except Exception:
                    pass
    print(f"Resuming: {len(done)} records already processed.", flush=True)

    # Read the CDX index
    if not CDX_INDEX.exists():
        sys.exit(f"CDX index not found: {CDX_INDEX}\nRun 01_fetch_cdx_index.py first.")

    records = []
    with open(CDX_INDEX) as f:
        for line in f:
            try:
                records.append(json.loads(line))
            except Exception:
                pass
    print(f"Total CDX records: {len(records)}", flush=True)

    new_ok = 0
    new_fail = 0

    with open(LOG_FILE, "a") as log:
        for i, rec in enumerate(records, 1):
            ts   = rec["timestamp"]
            year = rec.get("year", ts[:4])
            orig = rec["original"]
            mime = rec.get("mimetype", "text/html")

            if ts in done:
                continue

            ext      = ext_for_mime(mime)
            slug     = safe_slug(orig)
            filename = f"{ts}_{slug}{ext}"
            dest     = PAGES_DIR / str(year) / filename
            wb_url   = wayback_url(ts, orig)

            ok = download(wb_url, dest)
            status = "ok" if ok else "fail"
            if ok:
                new_ok += 1
            else:
                new_fail += 1

            log_entry = {
                "timestamp": ts,
                "year":      year,
                "original":  orig,
                "mimetype":  mime,
                "status":    status,
                "path":      str(dest.relative_to(dest.parent.parent.parent.parent)) if ok else None,
            }
            log.write(json.dumps(log_entry) + "\n")
            log.flush()

            if i % 100 == 0 or i == len(records):
                pct = 100 * i / len(records)
                print(f"  [{i}/{len(records)} {pct:.1f}%] ok={new_ok} fail={new_fail}", flush=True)

            time.sleep(SLEEP_BASE)

    print(f"\nDone. {new_ok} downloaded, {new_fail} failed.", flush=True)


if __name__ == "__main__":
    import sys
    main()
