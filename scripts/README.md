# WBCSD Wayback Machine → quanteda Corpus Pipeline

Downloads 20 years (2006 – 2026) of `www.wbcsd.org` snapshots from the
Internet Archive (Wayback Machine) and transforms them into a
[quanteda](https://quanteda.io) corpus with publication **year** as the
primary metadata variable.

---

## Quick start

```bash
# 1. Install Python dependencies
pip install trafilatura pdfminer.six tqdm

# 2. Install R dependencies  (run once)
Rscript -e "
  Sys.setenv(https_proxy = Sys.getenv('https_proxy'))
  if (!requireNamespace('remotes', quietly=TRUE)) install.packages('remotes')
  if (!requireNamespace('quanteda', quietly=TRUE))
    remotes::install_github('quanteda/quanteda', dependencies=FALSE)
  for (p in c('jsonlite','data.table','readr'))
    if (!requireNamespace(p, quietly=TRUE)) install.packages(p)
"

# 3. Run full pipeline (requires internet access to web.archive.org)
bash scripts/run_pipeline.sh

# --- OR ---

# Smoke-test with synthetic data (no internet required)
bash scripts/run_pipeline.sh --test
```

---

## Pipeline steps

| Script | Input | Output | Description |
|--------|-------|--------|-------------|
| `01_fetch_cdx_index.py` | CDX API | `data/raw/cdx_index.jsonl` | Query Wayback Machine CDX API: 2 000 unique URLs per year × HTML + PDF MIME types |
| `02_download_pages.py` | `cdx_index.jsonl` | `data/raw/pages/<year>/*.html/.pdf` | Download archived snapshots with rate-limiting and resume support |
| `03_extract_text.py` | downloaded pages | `data/text/<year>/*.txt` + `metadata.jsonl` | Extract main text via [trafilatura](https://trafilatura.readthedocs.io) (HTML) and pdfminer (PDF) |
| `04_build_corpus.R` | `metadata.jsonl` + `.txt` files | `data/corpus/wbcsd_corpus.rds`, `wbcsd_dfm.rds`, `wbcsd_meta.csv` | Build quanteda corpus + DFM; `year` is the primary docvar |
| `test_pipeline.py` | — | synthetic data | Generates 105 synthetic documents (5 per year × 21 years) for testing |

---

## Data directory layout

```
data/
├── raw/
│   ├── cdx_index.jsonl          # CDX snapshot index (one JSON per line)
│   ├── download_log.jsonl       # Download status per record
│   └── pages/
│       ├── 2006/
│       │   └── <timestamp>_<slug>.html
│       └── …
├── text/
│   ├── metadata.jsonl           # Per-document metadata (year, url, title, …)
│   ├── 2006/
│   │   └── <timestamp>_<slug>.txt
│   └── …
└── corpus/
    ├── wbcsd_corpus.rds         # quanteda corpus object
    ├── wbcsd_dfm.rds            # Document-feature matrix
    ├── wbcsd_meta.csv           # Document metadata (CSV)
    └── wbcsd_docs_per_year.csv  # Summary: n documents per year
```

---

## Corpus structure

```r
library(quanteda)
corp <- readRDS("data/corpus/wbcsd_corpus.rds")

# Docvars available on every document:
#   year       – integer, e.g. 2015
#   url        – original URL on www.wbcsd.org
#   title      – page title (where extractable)
#   mimetype   – "text/html" or "application/pdf"
#   char_count – number of characters in extracted text

# Examples
ndoc(corp)
table(docvars(corp)$year)
corpus_subset(corp, year == 2015)
```

---

## Resilience features

- **Resumable** – each step checks what has already been done and skips it.
- **Rate-limited** – 0.5 s delay between requests; exponential backoff on
  HTTP 429 / transient errors.
- **Size-capped** – pages > 5 MB are skipped.
- **Deduplication** – CDX query uses `collapse=urlkey` (one snapshot per
  unique URL per year).
- **Minimum quality** – text extractions shorter than 200 characters are
  discarded.

---

## Notes on Wayback Machine access

The Wayback Machine CDX API can be slow during peak hours.  Running all
20 years with 2 000 records/year produces ~40 000 download requests;
budget several hours of wall time and expect some failures (pages that
have been removed from the archive).

The corpus will have fewer than 40 000 documents because:
1. Many CDX records point to the same URL from different years.
2. Some pages return empty or very short text after extraction.
3. PDFs without embedded text are discarded.
