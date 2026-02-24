#!/usr/bin/env bash
# =============================================================================
# WBCSD Wayback Machine → quanteda corpus pipeline
#
# Usage:
#   ./scripts/run_pipeline.sh          # full run
#   ./scripts/run_pipeline.sh --test   # smoke-test with synthetic data
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

log() { echo "[$(date '+%H:%M:%S')] $*"; }

# ── Dependency check ──────────────────────────────────────────────────────────
log "Checking dependencies …"
python3 -c "import trafilatura" 2>/dev/null || { log "Installing trafilatura …"; pip3 install -q trafilatura; }
python3 -c "import pdfminer"    2>/dev/null || { log "Installing pdfminer.six …"; pip3 install -q pdfminer.six; }
Rscript -e "library(quanteda)" 2>/dev/null  || {
  log "Installing R packages …"
  Rscript -e "
    Sys.setenv(https_proxy = Sys.getenv('https_proxy'))
    if (!requireNamespace('remotes', quietly=TRUE)) install.packages('remotes')
    if (!requireNamespace('quanteda', quietly=TRUE))
      remotes::install_github('quanteda/quanteda', dependencies=FALSE, quiet=TRUE)
    for (p in c('jsonlite','data.table','readr')) {
      if (!requireNamespace(p, quietly=TRUE)) install.packages(p)
    }
  "
}

if [[ "${1:-}" == "--test" ]]; then
  log "Running smoke test with synthetic data …"
  python3 "${SCRIPT_DIR}/test_pipeline.py"
  Rscript  "${SCRIPT_DIR}/04_build_corpus.R"
  log "Smoke test passed."
  exit 0
fi

# ── Full pipeline ─────────────────────────────────────────────────────────────
log "Step 1 – Fetching CDX index from Wayback Machine …"
python3 "${SCRIPT_DIR}/01_fetch_cdx_index.py"

log "Step 2 – Downloading archived pages …"
python3 "${SCRIPT_DIR}/02_download_pages.py"

log "Step 3 – Extracting text …"
python3 "${SCRIPT_DIR}/03_extract_text.py"

log "Step 4 – Building quanteda corpus …"
Rscript "${SCRIPT_DIR}/04_build_corpus.R"

log "Pipeline complete. Corpus saved to ${REPO_DIR}/data/corpus/"
