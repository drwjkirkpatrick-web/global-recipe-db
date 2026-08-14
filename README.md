# Global Recipe Database

An open-source recipe database with **75,321 recipes** spanning **137 countries**, normalized ingredients, Blood Type Diet compatibility scoring, and grounded source citations for every recipe.

## What's Inside

| Feature | Details |
|---------|---------|
| Recipes | 75,321 from 10 open sources |
| Country coverage | 137 of 199 seeded countries |
| Source URL coverage | 99.6% (75,025 recipes cite their original URL) |
| BTD scoring | 301,281 scores across all 4 blood types × all recipes |
| Citations | Inline `[n]` citations + `## Sources` block via [grounded-citations](https://github.com/drwjkirkpatrick-web) skill |

## Data Sources

| Source | Recipes | License |
|--------|---------|---------|
| [dpapathanasiou/recipes](https://github.com/dpapathanasiou/recipes) | 73,284 | MIT |
| [world-wide-dishes](https://github.com/shawngraham/world-wide-dishes) | 750 | Unknown / CC |
| [blood-type-diet](https://github.com/drwjkirkpatrick-web) internal DB | 674 | — |
| [TheMealDB](https://www.themealdb.com) | 472 | CC BY-SA-like |
| [Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook) | 83 | CC BY-SA |
| Scraped web sources | 29 | Fair use |
| INLUS / Food.com | 20 | Fair use |
| [Hawaiʻi Nutrition Center](https://nutritioncenter.ctahr.hawaii.edu) | 8 | — |
| Photo imports | 1 | — |

## Scripts

### Importers

| Script | Description |
|--------|-------------|
| `import_dpapathanasiou_bulk.py` | Bulk importer for ~73K untagged recipes with keyword-based country inference + USA fallback |
| `import_dpapathanasiou.py` | Original single-batch importer for dpapathanasiou/recipes |
| `import_wikibooks.py` | Full Wikibooks Cookbook scraper with recipe extraction |
| `import_wikibooks_bulk.py` | Batch Wikibooks importer using `hermes_tools.web_extract` |
| `import_wikibooks_direct.py` | Standalone Wikibooks importer using `urllib.request` |
| `import_themealdb_all.py` | Full TheMealDB area-by-area fetcher with adjective→country mapping |
| `import_themealdb.py` | Single-area TheMealDB importer |
| `import_blood_type_diet.py` | Imports recipes from the BTD internal database |
| `photo_to_recipe.py` | Photo-to-recipe OCR pipeline (pytesseract / easyocr / OpenAI Vision) |

### Scoring & Queries

| Script | Description |
|--------|-------------|
| `btd_scorer.py` | Blood Type Diet compatibility scorer — bridges `recipes.db` to `btdiet.db` |
| `btd_query.py` | CLI for querying BTD-scored recipes (green/yellow/red by blood type) |
| `query_export.py` | Search, export (CSV/JSON), and PDF/markdown recipe book generator |
| `recipe_citations.py` | Bridge script — loads recipe source URLs into the grounded-citations ledger |
| `quality_filter.py` | Post-import quality checks and wrong-country detection |
| `reassign_usa_recipes.py` | Re-classifies USA-tagged recipes with international keywords |

## Quick Start

```bash
# Clone
git clone https://github.com/drwjkirkpatrick-web/global-recipe-db.git
cd global-recipe-db

# The database is NOT in git (276 MB). Rebuild from sources or request a copy.
# See WORKFLOW.md for the full rebuild pipeline.

# Query recipes by country
python3 scripts/query_export.py --country "Thailand" --limit 10

# Find recipes by ingredient
python3 scripts/query_export.py --ingredient "lemongrass" --limit 20

# Get a random recipe
python3 scripts/query_export.py --random

# Export a country's recipes to CSV
python3 scripts/query_export.py --export-csv "Japan"

# Generate a PDF recipe book (falls back to markdown if fpdf2 unavailable)
python3 scripts/query_export.py --pdf-book "Greece"
```

### Grounded Citation Exports

Generate recipe books with inline `[n]` citations and a `## Sources` block:

```bash
# One command — auto-generates the citation map and exports
python3 scripts/query_export.py --pdf-book "Bulgaria" --cited

# Two-step — reuse the citation map for multiple exports
python3 scripts/recipe_citations.py --country "Greece" --reset-ledger -o exports/greek_citations.json
python3 scripts/query_export.py --pdf-book "Greece" --cited --citation-map exports/greek_citations.json
```

Each recipe in the output gets:
- An inline `[n]` citation linking to its original source URL
- A `[unverified]` marker if no source URL exists
- A `## Sources` block at the end with the full URL→citation mapping

### Blood Type Diet Scoring

```bash
# Initialize the BTD score table
python3 scripts/btd_scorer.py --init

# Score a single recipe for Type O (verbose)
python3 scripts/btd_scorer.py --recipe 42 --bt O --verbose

# Batch score 1000 unprocessed recipes
python3 scripts/btd_scorer.py --batch 1000

# Backfill ALL unprocessed recipes
python3 scripts/btd_scorer.py --backfill

# Show coverage stats
python3 scripts/btd_scorer.py --stats

# Query green recipes for Type B
python3 scripts/btd_query.py --bt B --verdict green --limit 10
```

## Database Schema

```
countries              199 sovereign states with ISO codes + cuisine keywords
recipes                title, instructions, ingredients_raw (JSON), source_url, license, cuisine_tag
ingredients            normalized ingredient names
recipe_ingredients     junction table with quantity/unit/raw_text
data_sources           provenance tracking (name, url, license, total_records)
import_logs            per-run counts and errors
recipe_btd_scores      per-recipe, per-blood-type compatibility scores
```

See `WORKFLOW.md` for the full build pipeline and `Project_state.md` for current status.

## Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `OPEN_GLOBAL_RECIPES_DB` | `~/projects/global-recipe-db/recipes.db` | Path to the recipe database |
| `BTD_DIET_DB` | `~/.hermes/skills/blood-type-diet/data/btdiet.db` | Path to the BTD canonical database |
| `HERMES_CITATION_LEDGER` | `$HERMES_HOME/cache/citations/ledger.json` | Path to the citation ledger |
| `GROUNDED_CITATIONS_SOURCES_PY` | auto-detected | Override path to `sources.py` |

## Requirements

- Python 3.10+
- SQLite3
- Optional: `fpdf2` (PDF generation), `weasyprint` (styled PDFs), `fuzzywuzzy` + `python-Levenshtein` (BTD scorer), `pytesseract` + `Pillow` (photo-to-recipe OCR)

## License

Scripts: MIT. Recipe data retains the license of each source (see `data_sources.license` in the database).

## Documentation

- `WORKFLOW.md` — Full build pipeline
- `Project_state.md` — Current project status and decision log
- `REPORT.md` — Import history and quality audit results
- `PROMPTS.md` — Shareable 5-prompt workflow for reproducing the entire stack