# Global Recipe Database

[![license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![recipes](https://img.shields.io/badge/recipes-2%2C828%2C602-1565c0)
![countries](https://img.shields.io/badge/countries-137%20of%20200-2f86d6)
![sources](https://img.shields.io/badge/sources-17%20recipe%20sources-2f86d6)
![food.com ratings](https://img.shields.io/badge/food.com%20ratings-489%2C698%20rated-7fb4e3)
![BTD](https://img.shields.io/badge/BTD%20scores-301%2C281-7fb4e3)

An open-source recipe database with **2,828,602 recipes** spanning **137 countries**, normalized ingredients, food.com ratings backfill (489,698 rated recipes), Blood Type Diet compatibility scoring, and grounded source citations for every recipe.

## What's Inside

| Feature | Details |
|---------|---------|
| Recipes | 2,828,602 from 17 recipe sources (75,321 pre-2026-12 + 2,753,281 from the Kaggle bulk import) |
| Country coverage | 137 of 200 seeded countries |
| Source URL coverage | 97.4% (2,754,928 recipes cite their original URL) |
| Ratings | 489,698 recipes carry food.com ratings (avg 4.63) + review counts, backfilled from [irkaal/foodcom-recipes-and-reviews](https://www.kaggle.com/datasets/irkaal/foodcom-recipes-and-reviews) |
| BTD scoring | 301,281 scores (legacy 75K subset — backfill pending for new Kaggle recipes) |
| Citations | Inline `[n]` citations + `## Sources` block via [grounded-citations](https://github.com/drwjkirkpatrick-web) skill |

## Data Sources

| Source | Recipes | License |
|--------|---------|---------|
| [RecipeNLG (Kaggle)](https://www.kaggle.com/datasets/paultimothymooney/recipenlg) | 2,231,142 | Research use (derived from Food.com) |
| [Food.com Recipes (Kaggle)](https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions) | 231,623 | Public / scraped (Food.com) |
| [Recipe Dataset over 2M (Kaggle)](https://www.kaggle.com/datasets/wilmerarltstrmberg/recipe-dataset-over-2m) | 201,953 | Unknown |
| [Recipe Ingredients Dataset (Kaggle)](https://www.kaggle.com/datasets/kaggle/recipe-ingredients-dataset) | 39,774 | Unknown |
| [Epicurious Recipes w/ Ratings (Kaggle)](https://www.kaggle.com/datasets/hugodarwood/epirecipes) | 20,109 | Unknown |
| [Indonesian Food Recipes (Kaggle)](https://www.kaggle.com/datasets/canggih/indonesian-food-recipes) | 14,992 | Unknown |
| [Food Ingredients & Recipes w/Images (Kaggle)](https://www.kaggle.com/datasets/pes12017000148/food-ingredients-and-recipe-dataset-with-images) | 13,495 | Unknown |
| [German Recipes Dataset (Kaggle)](https://www.kaggle.com/datasets/sterby/german-recipes-dataset) | 193 | Unknown |
| [Food.com Ratings — irkaal (Kaggle)](https://www.kaggle.com/datasets/irkaal/foodcom-recipes-and-reviews) | 0 new recipes — 489,698 ratings backfilled | CC0-1.0 |
| [dpapathanasiou/recipes](https://github.com/dpapathanasiou/recipes) | 73,284 | MIT |
| [world-wide-dishes](https://github.com/shawngraham/world-wide-dishes) | 750 | Unknown / CC |
| [blood-type-diet](https://github.com/drwjkirkpatrick-web) internal DB | 674 | — |
| [TheMealDB](https://www.themealdb.com) | 472 | CC BY-SA-like |
| [Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook) | 83 | CC BY-SA |
| Scraped web sources | 29 | Fair use |
| INLUS / Food.com | 20 | Fair use |
| [Hawaiʻi Nutrition Center](https://nutritioncenter.ctahr.hawaii.edu) | 8 | — |
| Photo imports | 1 | — |

## Kaggle Datasets — Acquisition & Import

**One-time setup**

```bash
pip install --user kaggle          # CLI lands at ~/.local/bin/kaggle
# API token: kaggle.com → Settings → Create New Token
mkdir -p ~/.kaggle && mv ~/Downloads/kaggle.json ~/.kaggle/
chmod 600 ~/.kaggle/kaggle.json
```

**Per dataset**

1. **List before downloading.** `kaggle datasets files OWNER/SLUG` shows exact
   file names + byte sizes — fetch the smallest format that has the needed
   columns (recipes.parquet was 178 MB vs a 704 MB CSV for the same rows).
2. **Download single files with `-f`** into `raw_data/kaggle/OWNER_SLUG`
   (slash → underscore: the import adapters resolve that dirname exactly):
   ```bash
   kaggle datasets download -d OWNER/SLUG -f FILE -p raw_data/kaggle/OWNER_SLUG --unzip
   ```
   ⚠️ Single-file downloads arrive **wrapped in a zip regardless of extension**,
   and `--unzip` can leave the wrapper in place, named exactly like the file
   you wanted. After every download run `file <name>` — if it reports "Zip
   archive", extract with Python `zipfile` (`testzip()` first) and delete the
   wrapper. A "corrupt" download whose extracted size is *larger* than the
   listed size is this wrapper trap, not truncation.
3. **Back up the DB before any bulk write** (~3.5 GB, ~15 s) — Python's
   sqlite3 backup API, never a bare file copy while WAL is active:
   ```bash
   /usr/bin/python3.10 - <<'PY'
   import datetime, os, sqlite3
   db = os.path.expanduser('~/projects/global-recipe-db/recipes.db')
   src, dst = sqlite3.connect(db), sqlite3.connect(
       db + '.bak-' + datetime.date.today().strftime('%Y%m%d'))
   src.backup(dst); src.close(); dst.close()
   PY
   ```
4. **Import: dry-run → limit → full.** `import_kaggle.py` streams the source
   (never loads multi-GB files whole), writes ~50K batches in one transaction
   per batch, dedupes on normalized `source_url`, and logs every run to
   `import_logs` + `data_sources`:
   ```bash
   /usr/bin/python3.10 import_kaggle.py recipenlg --dry-run     # 3 parsed samples, writes nothing
   /usr/bin/python3.10 import_kaggle.py recipenlg --limit 5000  # capped run
   /usr/bin/python3.10 import_kaggle.py recipenlg               # full import
   ```
   Adapters: `recipenlg`, `over2m`, `foodcom`, `foodimg`, `recipe_ingredients`,
   `epicurious`, `german`, `indonesian`.
5. **Verify before reporting.** Read back the new `import_logs` /
   `data_sources` rows and re-run a sample query — the logs carry
   imported/deduped/skipped counts (e.g. the over-2m run: 201,953 imported,
   2,029,188 deduped against RecipeNLG URLs; the full 2026-12 bulk import
   landed 2,753,281 Kaggle recipes).

**Ratings backfill** — adds `rating` + `rating_count` onto existing food.com
recipes by the trailing recipe id in `source_url` (`.../beef-pinwheels-128775`
→ 128775); idempotent, never creates rows:

```bash
kaggle datasets download -d irkaal/foodcom-recipes-and-reviews \
    -f recipes.parquet -p raw_data/kaggle/irkaal_foodcom-recipes-and-reviews
/usr/bin/python3.10 scripts/backfill_ratings.py --dry-run
/usr/bin/python3.10 scripts/backfill_ratings.py   # 489,698 rated, 241,557 not in dataset
```

## Scripts

### Importers

| Script | Description |
|--------|-------------|
| `import_kaggle.py` | Bulk Kaggle importer — 8 adapters (recipenlg, over2m, foodcom, foodimg, recipe_ingredients, epicurious, german, indonesian) with URL-based dedupe |
| `import_dpapathanasiou_bulk.py` | Bulk importer for ~73K untagged recipes with keyword-based country inference + USA fallback |
| `import_dpapathanasiou.py` | Original single-batch importer for dpapathanasiou/recipes |
| `import_wikibooks.py` | Full Wikibooks Cookbook scraper with recipe extraction |
| `import_wikibooks_bulk.py` | Batch Wikibooks importer using `hermes_tools.web_extract` |
| `import_wikibooks_direct.py` | Standalone Wikibooks importer using `urllib.request` |
| `import_themealdb_all.py` | Full TheMealDB area-by-area fetcher with adjective→country mapping |
| `import_themealdb.py` | Single-area TheMealDB importer |
| `import_blood_type_diet.py` | Imports recipes from the BTD internal database |
| `photo_to_recipe.py` | Photo-to-recipe OCR pipeline (pytesseract / easyocr / OpenAI Vision) |
| `scripts/backfill_ratings.py` | Ratings backfill — `rating` + `rating_count` from the irkaal foodcom-recipes-and-reviews Kaggle parquet onto existing food.com recipes (489,698 rated; idempotent, never creates rows; requires `pyarrow`) |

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

# The database is NOT in git (~3.5 GB). Rebuild from sources or request a copy.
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
recipes                title, instructions, ingredients_raw (JSON), source_url, license, cuisine_tag, rating, rating_count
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