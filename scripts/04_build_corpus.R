#!/usr/bin/env Rscript
# =============================================================================
# Step 4: Build a quanteda corpus from extracted WBCSD web-archive texts
#
# Reads:   data/text/metadata.jsonl  (produced by 03_extract_text.py)
#          data/text/<year>/*.txt     (plain-text documents)
# Writes:  data/corpus/wbcsd_corpus.rds   – quanteda corpus object
#          data/corpus/wbcsd_dfm.rds      – document-feature matrix
#          data/corpus/wbcsd_meta.csv     – metadata table (CSV)
#
# Dependencies:
#   install.packages(c("quanteda", "jsonlite", "data.table", "readr"))
# =============================================================================

suppressPackageStartupMessages({
  library(quanteda)
  library(jsonlite)
  library(data.table)
  library(readr)
})

# ── Paths ────────────────────────────────────────────────────────────────────
# Determine base directory (works with Rscript and interactively)
get_base_dir <- function() {
  args     <- commandArgs(trailingOnly = FALSE)
  file_arg <- grep("^--file=", args, value = TRUE)
  if (length(file_arg)) {
    script_path <- sub("^--file=", "", file_arg[1])
    return(normalizePath(file.path(dirname(script_path), ".."), mustWork = FALSE))
  }
  # Fallback: look for data directory relative to working directory
  wd <- normalizePath(getwd(), mustWork = FALSE)
  if (file.exists(file.path(wd, "data", "text", "metadata.jsonl"))) return(wd)
  parent <- normalizePath(file.path(wd, ".."), mustWork = FALSE)
  if (file.exists(file.path(parent, "data", "text", "metadata.jsonl"))) return(parent)
  return(wd)
}
base_dir <- get_base_dir()

meta_file   <- file.path(base_dir, "data", "text",   "metadata.jsonl")
corpus_dir  <- file.path(base_dir, "data", "corpus")
dir.create(corpus_dir, showWarnings = FALSE, recursive = TRUE)

# ── Load metadata ─────────────────────────────────────────────────────────────
message("Reading metadata …")
if (!file.exists(meta_file)) {
  stop("metadata.jsonl not found at ", meta_file,
       "\nRun 03_extract_text.py first.")
}

lines <- readLines(meta_file, warn = FALSE)
meta  <- rbindlist(lapply(lines, function(l) {
  tryCatch(as.data.table(fromJSON(l)), error = function(e) NULL)
}), fill = TRUE)
message(sprintf("  %d document records loaded.", nrow(meta)))

# Coerce year to integer
meta[, year := as.integer(year)]

# ── Read text files ───────────────────────────────────────────────────────────
message("Reading text files …")
texts <- character(nrow(meta))
ok    <- logical(nrow(meta))

for (i in seq_len(nrow(meta))) {
  txt_path <- file.path(base_dir, meta$text_path[i])
  if (file.exists(txt_path)) {
    texts[i] <- paste(readLines(txt_path, warn = FALSE), collapse = "\n")
    ok[i]    <- TRUE
  } else {
    message("  Missing: ", meta$text_path[i])
  }
}

# Keep only documents whose text files are present
meta  <- meta[ok]
texts <- texts[ok]
message(sprintf("  %d documents with text loaded.", length(texts)))

if (length(texts) == 0L) {
  stop("No text documents found. Have you run all prior steps?")
}

# ── Build corpus ──────────────────────────────────────────────────────────────
message("Building quanteda corpus …")

corp <- corpus(
  texts,
  docnames = meta$timestamp,
  docvars  = data.frame(
    year       = meta$year,
    url        = meta$url,
    title      = meta$title,
    mimetype   = meta$mimetype,
    char_count = meta$char_count,
    stringsAsFactors = FALSE
  )
)

message(sprintf("  Corpus: %d documents, %d tokens (approx).",
                ndoc(corp), sum(ntoken(corp))))

# ── Summary stats ─────────────────────────────────────────────────────────────
year_counts <- table(docvars(corp, "year"))
message("\nDocuments per year:")
print(year_counts)

# ── Build DFM ────────────────────────────────────────────────────────────────
message("\nBuilding document-feature matrix …")

toks <- corp |>
  tokens(
    remove_punct  = TRUE,
    remove_symbols = TRUE,
    remove_numbers = TRUE,
    remove_url     = TRUE
  ) |>
  tokens_tolower() |>
  tokens_remove(pattern = stopwords("en"))

dfm_obj <- dfm(toks)
message(sprintf("  DFM: %d docs × %d features.", ndoc(dfm_obj), nfeat(dfm_obj)))

# ── Save outputs ──────────────────────────────────────────────────────────────
message("\nSaving outputs …")

# Corpus RDS
saveRDS(corp,    file.path(corpus_dir, "wbcsd_corpus.rds"))
message("  Saved: wbcsd_corpus.rds")

# DFM RDS
saveRDS(dfm_obj, file.path(corpus_dir, "wbcsd_dfm.rds"))
message("  Saved: wbcsd_dfm.rds")

# Metadata CSV
write_csv(
  as.data.frame(docvars(corp)),
  file.path(corpus_dir, "wbcsd_meta.csv")
)
message("  Saved: wbcsd_meta.csv")

# Human-readable summary
summary_df <- as.data.frame(year_counts)
colnames(summary_df) <- c("year", "n_docs")
write_csv(summary_df, file.path(corpus_dir, "wbcsd_docs_per_year.csv"))
message("  Saved: wbcsd_docs_per_year.csv")

message("\nCorpus build complete.")
message(sprintf("  Output directory: %s", corpus_dir))
