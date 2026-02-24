#!/usr/bin/env python3
"""
Smoke-test: generate synthetic WBCSD-like text data so that
04_build_corpus.R can be tested end-to-end without real downloads.

Creates:
  data/raw/cdx_index.jsonl          (synthetic CDX records)
  data/raw/download_log.jsonl       (synthetic download log)
  data/raw/pages/<year>/*.html      (synthetic HTML pages)
  data/text/metadata.jsonl          (extracted text metadata)
  data/text/<year>/*.txt            (extracted plain text)
"""

import json
import os
import re
from pathlib import Path
from datetime import datetime, timedelta
import random

BASE_DIR = Path(__file__).parent.parent

random.seed(42)

# ── Synthetic content ──────────────────────────────────────────────────────────

TOPICS_BY_YEAR = {
    2006: ["sustainable development", "corporate responsibility", "climate change", "business solutions"],
    2007: ["carbon footprint", "energy efficiency", "stakeholder engagement", "eco-innovation"],
    2008: ["green economy", "water management", "biodiversity", "sustainable supply chains"],
    2009: ["low-carbon economy", "renewable energy", "circular economy", "ESG"],
    2010: ["climate policy", "carbon markets", "sustainable consumption", "global governance"],
    2011: ["green growth", "natural capital", "SDGs", "sustainable finance"],
    2012: ["Rio+20", "sustainable urban development", "green jobs", "lifecycle assessment"],
    2013: ["post-2015 agenda", "climate resilience", "inclusive business", "value chain"],
    2014: ["business and SDGs", "redefining value", "carbon pricing", "transparency"],
    2015: ["Paris Agreement", "SDG adoption", "net-zero", "science-based targets"],
    2016: ["COP21 implementation", "sustainable development goals", "decarbonization", "circular economy"],
    2017: ["TCFD", "climate risk", "natural capital accounting", "SDG business integration"],
    2018: ["net zero emissions", "sustainable trade", "innovation for sustainability", "plastics"],
    2019: ["1.5°C pathway", "nature-based solutions", "responsible business", "CEO leadership"],
    2020: ["COVID-19 recovery", "build back better", "green recovery", "systemic change"],
    2021: ["COP26", "net zero commitment", "biodiversity targets", "just transition"],
    2022: ["voluntary carbon markets", "scope 3 emissions", "value chain decarbonization", "water stewardship"],
    2023: ["nature positive", "social equity", "climate adaptation", "food systems"],
    2024: ["AI and sustainability", "CSRD", "transition planning", "circular economy scale-up"],
    2025: ["global stocktake", "loss and damage", "just transition finance", "nature markets"],
    2026: ["Paris Agreement progress", "SDG acceleration", "sustainable innovation", "climate finance"],
}

PAGE_TEMPLATES = [
    "WBCSD Report {year}: {topic}\n\nThe World Business Council for Sustainable Development (WBCSD) "
    "published its annual report on {topic} in {year}. This report outlines the key findings and "
    "recommendations for businesses worldwide.\n\nKey findings:\n- Business can play a critical role in "
    "addressing {topic}.\n- Collaboration between government, business, and civil society is essential.\n"
    "- Innovation and technology offer new solutions for sustainable development.\n\n"
    "The report calls on companies to integrate {topic} into their core business strategies and "
    "report transparently on progress. WBCSD members have committed to ambitious targets aligned with "
    "the Paris Agreement and the UN Sustainable Development Goals.",

    "WBCSD {year} Initiative: {topic}\n\nWBCSD launched a new initiative focused on {topic} as part of "
    "its {year} work program. The initiative brings together leading companies from across sectors to "
    "develop practical solutions and business models.\n\n"
    "Background:\nThe urgency of {topic} has never been greater. Science shows that business must act "
    "now to prevent the worst impacts of climate change and environmental degradation.\n\n"
    "Our approach:\nWBCSD works with member companies to identify barriers, develop tools, and "
    "scale solutions related to {topic}. We engage policymakers to create enabling conditions "
    "and partner with other organizations to amplify impact.",

    "Business Case for {topic} – WBCSD {year}\n\n"
    "This WBCSD publication presents the business case for action on {topic}. "
    "Drawing on case studies from member companies, it demonstrates how addressing "
    "{topic} can create value, reduce risk, and drive innovation.\n\n"
    "Executive Summary:\nLeading companies are finding that proactive engagement with "
    "{topic} delivers competitive advantage. Early movers benefit from reputational gains, "
    "operational efficiencies, and access to new markets.\n\n"
    "Recommendations for business:\n"
    "1. Set ambitious targets aligned with science\n"
    "2. Engage suppliers and customers across the value chain\n"
    "3. Invest in innovation and new business models\n"
    "4. Report transparently on progress and challenges\n"
    "5. Collaborate with peers through platforms like WBCSD",
]

PAGES_PER_YEAR = 5


def make_timestamp(year: int, idx: int) -> str:
    base = datetime(year, 1, 1) + timedelta(days=idx * 30)
    return base.strftime("%Y%m%d%H%M%S")


def slug(url: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]", "_", url)[:80]


def main():
    cdx_path = BASE_DIR / "data" / "raw" / "cdx_index.jsonl"
    log_path = BASE_DIR / "data" / "raw" / "download_log.jsonl"
    text_meta = BASE_DIR / "data" / "text" / "metadata.jsonl"

    for d in [cdx_path.parent, log_path.parent, text_meta.parent]:
        d.mkdir(parents=True, exist_ok=True)

    cdx_records = []
    download_records = []
    text_records = []

    for year in range(2006, 2027):
        topics = TOPICS_BY_YEAR.get(year, ["sustainability"])
        for idx in range(PAGES_PER_YEAR):
            topic = topics[idx % len(topics)]
            ts = make_timestamp(year, idx)
            url = f"https://www.wbcsd.org/Programs/{topic.replace(' ', '-')}-{year}-{idx}"
            mime = "text/html"

            # CDX record
            cdx_records.append({
                "timestamp": ts,
                "original": url,
                "statuscode": "200",
                "mimetype": mime,
                "digest": f"FAKE{ts}",
                "year": year,
            })

            # Raw HTML file
            html_content = f"""<!DOCTYPE html>
<html>
<head><title>WBCSD {year}: {topic}</title></head>
<body>
<h1>WBCSD {year}: {topic}</h1>
<article>
{random.choice(PAGE_TEMPLATES).format(year=year, topic=topic)}
</article>
</body>
</html>"""
            pages_dir = BASE_DIR / "data" / "raw" / "pages" / str(year)
            pages_dir.mkdir(parents=True, exist_ok=True)
            html_path = pages_dir / f"{ts}_{slug(url)}.html"
            html_path.write_text(html_content, encoding="utf-8")

            rel_html = str(html_path.relative_to(BASE_DIR))

            # Download log
            download_records.append({
                "timestamp": ts,
                "year": year,
                "original": url,
                "mimetype": mime,
                "status": "ok",
                "path": rel_html,
            })

            # Extract text (simplified – just strip HTML tags)
            text = re.sub(r"<[^>]+>", " ", html_content)
            text = re.sub(r"\s{2,}", " ", text).strip()
            text = f"WBCSD {year}: {topic}\n\n" + re.sub(r"[^\w\s.,;:!?-]", "", text)

            text_dir = BASE_DIR / "data" / "text" / str(year)
            text_dir.mkdir(parents=True, exist_ok=True)
            txt_path = text_dir / f"{ts}_{slug(url)}.txt"
            txt_path.write_text(text, encoding="utf-8")

            text_records.append({
                "timestamp": ts,
                "year": year,
                "url": url,
                "title": f"WBCSD {year}: {topic}",
                "mimetype": mime,
                "text_path": str(txt_path.relative_to(BASE_DIR)),
                "char_count": len(text),
            })

    # Write CDX index
    with open(cdx_path, "w") as f:
        for rec in cdx_records:
            f.write(json.dumps(rec) + "\n")
    print(f"Written {len(cdx_records)} CDX records → {cdx_path}", flush=True)

    # Write download log
    with open(log_path, "w") as f:
        for rec in download_records:
            f.write(json.dumps(rec) + "\n")
    print(f"Written {len(download_records)} download records → {log_path}", flush=True)

    # Write text metadata
    with open(text_meta, "w") as f:
        for rec in text_records:
            f.write(json.dumps(rec) + "\n")
    print(f"Written {len(text_records)} text metadata records → {text_meta}", flush=True)
    print(f"Written {len(text_records)} .txt files under data/text/", flush=True)


if __name__ == "__main__":
    main()
