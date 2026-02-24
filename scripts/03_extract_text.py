#!/usr/bin/env python3
"""
Step 3: Extract clean text from downloaded HTML/PDF files.

Reads  data/raw/download_log.jsonl (from step 2).
Writes data/text/<year>/<timestamp>_<slug>.txt  – plain text, one file per page.
Writes data/text/metadata.jsonl                  – per-document metadata record.

Dependencies:
    pip install trafilatura pdfminer.six
"""

import json
import re
import sys
import time
from pathlib import Path

try:
    import trafilatura
except ImportError:
    sys.exit("Install trafilatura:  pip install trafilatura")

# Optional PDF support
try:
    from pdfminer.high_level import extract_text as pdf_extract_text
    HAS_PDFMINER = True
except ImportError:
    HAS_PDFMINER = False
    print("Warning: pdfminer.six not installed – PDF files will be skipped.")

BASE_DIR   = Path(__file__).parent.parent
LOG_FILE   = BASE_DIR / "data" / "raw" / "download_log.jsonl"
PAGES_DIR  = BASE_DIR / "data" / "raw" / "pages"
TEXT_DIR   = BASE_DIR / "data" / "text"
META_FILE  = TEXT_DIR / "metadata.jsonl"

MIN_CHARS  = 200   # discard near-empty extractions


def extract_html(path: Path) -> str | None:
    """Extract main body text from an HTML file using trafilatura."""
    try:
        raw = path.read_bytes()
        text = trafilatura.extract(raw, include_comments=False, include_tables=True,
                                   no_fallback=False)
        return text
    except Exception as e:
        print(f"  HTML extraction error ({path.name}): {e}", flush=True)
        return None


def extract_pdf(path: Path) -> str | None:
    """Extract text from a PDF file using pdfminer."""
    if not HAS_PDFMINER:
        return None
    try:
        text = pdf_extract_text(str(path))
        return text
    except Exception as e:
        print(f"  PDF extraction error ({path.name}): {e}", flush=True)
        return None


def clean_text(text: str) -> str:
    """Normalize whitespace."""
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def main():
    TEXT_DIR.mkdir(parents=True, exist_ok=True)

    # Load already-processed entries
    done = set()
    if META_FILE.exists():
        with open(META_FILE) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                    done.add(rec["timestamp"])
                except Exception:
                    pass
    print(f"Resuming: {len(done)} records already extracted.", flush=True)

    if not LOG_FILE.exists():
        sys.exit(f"Download log not found: {LOG_FILE}\nRun 02_download_pages.py first.")

    records = []
    with open(LOG_FILE) as f:
        for line in f:
            try:
                rec = json.loads(line)
                if rec.get("status") == "ok" and rec.get("path"):
                    records.append(rec)
            except Exception:
                pass
    print(f"Successfully downloaded pages to process: {len(records)}", flush=True)

    n_ok = n_skip = n_fail = 0

    with open(META_FILE, "a") as meta_out:
        for i, rec in enumerate(records, 1):
            ts   = rec["timestamp"]
            year = int(str(rec.get("year", ts[:4])))
            url  = rec["original"]
            mime = rec.get("mimetype", "text/html")
            path = BASE_DIR / rec["path"] if not Path(rec["path"]).is_absolute() else Path(rec["path"])

            if ts in done:
                continue
            if not path.exists():
                n_fail += 1
                continue

            # Extract text
            if "pdf" in mime:
                text = extract_pdf(path)
            else:
                text = extract_html(path)

            if not text or len(text.strip()) < MIN_CHARS:
                n_skip += 1
                continue

            text = clean_text(text)

            # Save text file
            year_dir = TEXT_DIR / str(year)
            year_dir.mkdir(parents=True, exist_ok=True)
            slug = re.sub(r"[^a-zA-Z0-9._-]", "_", url)[:80]
            txt_path = year_dir / f"{ts}_{slug}.txt"
            txt_path.write_text(text, encoding="utf-8")

            # Try to extract title from trafilatura metadata
            title = ""
            if "pdf" not in mime:
                try:
                    raw = path.read_bytes()
                    meta = trafilatura.extract_metadata(raw)
                    if meta and meta.title:
                        title = meta.title
                except Exception:
                    pass

            meta_rec = {
                "timestamp":  ts,
                "year":       year,
                "url":        url,
                "title":      title,
                "mimetype":   mime,
                "text_path":  str(txt_path.relative_to(BASE_DIR)),
                "char_count": len(text),
            }
            meta_out.write(json.dumps(meta_rec) + "\n")
            meta_out.flush()

            done.add(ts)
            n_ok += 1

            if i % 50 == 0 or i == len(records):
                pct = 100 * i / len(records)
                print(f"  [{i}/{len(records)} {pct:.1f}%] ok={n_ok} skipped={n_skip} fail={n_fail}", flush=True)

    print(f"\nDone. Extracted {n_ok} texts, skipped {n_skip} (too short/empty), {n_fail} missing files.", flush=True)


if __name__ == "__main__":
    main()
