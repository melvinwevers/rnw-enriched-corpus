#!/usr/bin/env Rscript
#
# Example: Loading RNW Enriched Corpus in R
#
# This script demonstrates how to load and explore the RNW datasets
# using arrow (Parquet) and dplyr for data manipulation.
#
# Install required packages:
#   install.packages(c("arrow", "dplyr", "ggplot2", "jsonlite"))

library(arrow)
library(dplyr)
library(jsonlite)

# File paths (adjust to your location)
PAGES_FILE <- "rnw_pages_enriched_v1.0.0.parquet"
MUSIC_FILE <- "rnw_music_references_v1.0.0.parquet"

# ===================================================================
# EXAMPLE 1: Load and explore page corpus
# ===================================================================

cat("=" %R% rep("=", 60) %R% "\n")
cat("EXAMPLE 1: Basic Statistics\n")
cat("=" %R% rep("=", 60) %R% "\n\n")

# Load page corpus
cat("Loading page corpus...\n")
df_pages <- read_parquet(PAGES_FILE)
cat(sprintf("✓ Loaded %s pages\n\n", format(nrow(df_pages), big.mark=",")))

# Basic statistics
cat(sprintf("Date range: %d–%d\n", min(df_pages$year, na.rm=TRUE), max(df_pages$year, na.rm=TRUE)))
cat(sprintf("Average text length: %.0f characters\n\n", mean(df_pages$text_length, na.rm=TRUE)))

# Pages by category
cat("Pages by category:\n")
df_pages %>%
  count(category, sort = TRUE) %>%
  print()

# Pages by language
cat("\nPages by primary language:\n")
df_pages %>%
  count(language_primary, sort = TRUE) %>%
  print()

# ===================================================================
# EXAMPLE 2: Temporal analysis
# ===================================================================

cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
cat("EXAMPLE 2: Temporal Analysis\n")
cat("=" %R% rep("=", 60) %R% "\n\n")

# Pages per year
cat("Pages per year:\n")
pages_by_year <- df_pages %>%
  filter(!is.na(year)) %>%
  count(year) %>%
  arrange(year)
print(pages_by_year)

# Music programs over time
cat("\nMusic programs per year:\n")
music_by_year <- df_pages %>%
  filter(category == "muziekprogramma", !is.na(year)) %>%
  count(year) %>%
  arrange(year)
print(music_by_year)

# ===================================================================
# EXAMPLE 3: Text search
# ===================================================================

cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
cat("EXAMPLE 3: Text Search\n")
cat("=" %R% rep("=", 60) %R% "\n\n")

# Search for keyword
keyword <- "jazz"
matches <- df_pages %>%
  filter(grepl(keyword, text, ignore.case = TRUE))

cat(sprintf("Pages mentioning '%s': %s\n\n", keyword, format(nrow(matches), big.mark=",")))

# Show first match
if (nrow(matches) > 0) {
  first_match <- matches[1, ]
  cat(sprintf("Example page: %s\n", first_match$filename))
  cat(sprintf("Category: %s\n", first_match$category))
  cat(sprintf("Year: %s\n", first_match$year))
  cat(sprintf("Text preview: %s...\n", substr(first_match$text, 1, 200)))
}

# ===================================================================
# EXAMPLE 4: Music analysis
# ===================================================================

if (file.exists(MUSIC_FILE)) {
  cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
  cat("EXAMPLE 4: Music Analysis\n")
  cat("=" %R% rep("=", 60) %R% "\n\n")

  # Load music corpus
  cat("Loading music references...\n")
  df_music <- read_parquet(MUSIC_FILE)
  cat(sprintf("✓ Loaded %s tracks\n\n", format(nrow(df_music), big.mark=",")))

  # Discogs match rate
  matched <- sum(!is.na(df_music$discogs_release_id))
  match_rate <- matched / nrow(df_music) * 100
  cat(sprintf("Matched to Discogs: %s (%.1f%%)\n\n",
              format(matched, big.mark=","), match_rate))

  # Parse JSON genres
  df_music <- df_music %>%
    mutate(
      discogs_genres_parsed = lapply(discogs_genres, function(x) {
        if (is.na(x)) return(character(0))
        fromJSON(x)
      })
    )

  # Top genres
  cat("Top 10 genres:\n")
  genres <- df_music %>%
    filter(!is.na(discogs_genres)) %>%
    pull(discogs_genres_parsed) %>%
    unlist() %>%
    table() %>%
    sort(decreasing = TRUE) %>%
    head(10)
  print(genres)

  # Top artists
  cat("\nTop 10 artists:\n")
  artists <- df_music %>%
    count(artists, sort = TRUE) %>%
    head(10)
  print(artists)

  # ===================================================================
  # EXAMPLE 5: Join datasets
  # ===================================================================

  cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
  cat("EXAMPLE 5: Join Datasets\n")
  cat("=" %R% rep("=", 60) %R% "\n\n")

  # Join music with page metadata
  merged <- df_music %>%
    left_join(
      df_pages %>% select(filename, year, category, language_primary),
      by = c("source_file" = "filename")
    )

  cat(sprintf("Merged records: %s\n\n", format(nrow(merged), big.mark=",")))

  # Music references by language
  cat("Music references by language:\n")
  merged %>%
    count(language_primary, sort = TRUE) %>%
    print()
}

# ===================================================================
# EXAMPLE 6: Visualization (if ggplot2 available)
# ===================================================================

if (requireNamespace("ggplot2", quietly = TRUE)) {
  library(ggplot2)

  cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
  cat("EXAMPLE 6: Visualization\n")
  cat("=" %R% rep("=", 60) %R% "\n\n")

  # Plot pages per year
  p <- pages_by_year %>%
    ggplot(aes(x = year, y = n)) +
    geom_line(size = 1, color = "steelblue") +
    geom_point(size = 2, color = "steelblue") +
    labs(
      title = "RNW Archive Pages per Year",
      x = "Year",
      y = "Number of Pages"
    ) +
    theme_minimal()

  ggsave("rnw_pages_by_year.png", p, width = 10, height = 6, dpi = 300)
  cat("✓ Saved plot: rnw_pages_by_year.png\n")
}

# ===================================================================
# EXAMPLE 7: Efficient querying with arrow (without loading full data)
# ===================================================================

cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
cat("EXAMPLE 7: Efficient Querying (arrow)\n")
cat("=" %R% rep("=", 60) %R% "\n\n")

# Open dataset without loading into memory
ds <- open_dataset(PAGES_FILE)

# Query without loading full dataset
result <- ds %>%
  filter(year == 1960, category == "muziekprogramma") %>%
  select(filename, text_length, language_primary) %>%
  collect()  # Only collect filtered results

cat(sprintf("Music programs from 1960: %s\n", nrow(result)))
cat(sprintf("Average text length: %.0f characters\n", mean(result$text_length)))

cat("\n" %R% "=" %R% rep("=", 60) %R% "\n")
cat("✅ All examples completed!\n")
cat("=" %R% rep("=", 60) %R% "\n")
