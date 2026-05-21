# Global Recipe Database — Shareable Prompt Workflow

This document contains **5 natural-language prompts** that reproduce the entire `global-recipe-db` stack from scratch, including the photo-to-recipe OCR pipeline. Copy-paste each prompt into an AI assistant (ChatGPT, Claude, Hermes, etc.).

---

## Prompt 1 — Scaffold the Database & Seed Countries

> Create a SQLite database at `~/projects/global-recipe-db/recipes.db` with this schema:
>
> 1. **countries** — `id`, `iso_code` (UNIQUE), `name`, `region`, `cuisine_keywords` (comma-separated), `status`, `notes`
> 2. **recipes** — `id`, `country_id` (FK), `source_id` (FK), `title`, `instructions`, `ingredients_raw` (JSON array), `source_url`, `source_name`, `license`, `language`, `cuisine_tag`, `raw_data_json`, `imported_at`
> 3. **ingredients** — `id`, `name`, `normalized_name` (UNIQUE)
> 4. **recipe_ingredients** — `recipe_id` + `ingredient_id` + `raw_text` (composite PK), plus `quantity`, `unit`
> 5. **data_sources** — `id`, `name`, `url`, `license`, `description`, `total_records`, `format`
> 6. **import_logs** — `id`, `source_id`, `country_id`, `records_imported`, `records_skipped`, `errors`, `run_at`
>
> Then seed the **countries** table with **199 sovereign states** (UN members + observers: Palestine, Vatican, Taiwan, Hong Kong, Macao, Kosovo). Include ISO-3166 codes, region, and cuisine keywords (e.g., "Thai, Thailand" for Thailand). After seeding, print a confirmation count.

**What this produces:** The empty database shell with full country coverage so every recipe can map to an origin country.

---

## Prompt 2 — Bulk Import from Open Sources with Country Mapping

> Build a Python script `~/projects/global-recipe-db/scripts/import_bulk.py` that imports recipes from these open sources into the existing SQLite database:
>
> **Source A — dpapathanasiou/recipes (GitHub, MIT)**
> - Clone or download the repo into `raw_data/dpapathanasiou-recipes/`
> - The repo has alphabet index `.md` files (e.g., `index/t/thai.md`) that link to JSON recipe files
> - Parse each index, read the JSONs, and insert into `recipes` with the correct `country_id` by matching the cuisine keyword against the `countries.cuisine_keywords` column
> - Insert `source_url`, `source_name`, `license`, and store the full JSON blob in `raw_data_json`
>
> **Source B — Wikibooks Cookbook (CC BY-SA)**
> - Scrape cuisine hub pages (e.g., `Cookbook:Cuisine_of_Peru`) to discover recipe links
> - Fetch each recipe page and extract `title`, `ingredients` (bulleted list), and `instructions` (numbered/bulleted steps)
> - **Critical:** Wikibooks uses full parenthetical titles in URLs. The short title often 404s. Extract the real URL from the hub page link text.
> - Store the same fields and map to `country_id`
>
> For both sources:
> - Log every run to `import_logs`
> - Make the script idempotent-safe (skip or upsert on unique constraints if you add them later)
> - Support CLI argument `--country-keyword` to import just one cuisine at a time
>
> After the script runs, print a summary table of recipes per country.

**What this produces:** ~1,500–8,000 raw recipes with provenance tracking and country linkage.

---

## Prompt 3 — Quality Filtering, Deduplication & Ingredient Normalization

> Build two scripts for `~/projects/global-recipe-db/scripts/`:
>
> **1. `quality_filter.py`**
> Remove false positives where alphabetical index matching grabbed the wrong dishes. Implement per-country block-lists using regex on `recipes.title`:
> - France: delete "French Toast", "French Fries", "French 75", "French Bread Pizza/Pudding"
> - Germany: delete "German Chocolate Cake/Cookies/Cupcakes/Frosting"
> - Spain: delete "Spanish Rice"
> - Turkey: delete recipes about the bird ("roast turkey", "turkey sandwich") unless they explicitly mention the country
> - Chile: delete recipes about chili peppers, not Chilean cuisine
> - Add any other wrong-country patterns you discover
>
> **2. `normalize_ingredients.py`**
> Populate the `ingredients` and `recipe_ingredients` tables from existing `recipes.ingredients_raw` JSON:
> - Parse each raw ingredient string heuristically to extract `quantity`, `unit`, and `normalized_name`
> - Store `normalized_name` lowercase with plurals singularized (e.g., "tomatoes" → "tomato")
> - Handle common units: tsp, tbsp, cup, oz, lb, g, kg, ml, l, pinch, dash, can, clove, head, bunch
> - Skip records that already exist to avoid duplicates
>
> **3. Data-quality audit SQL** 
> Include a shell command block users can run to verify integrity:
> - Dangling `recipe_ingredients` (missing recipe)
> - Empty recipes (no instructions + no ingredients)
> - Duplicate titles within the same country (keep the longest instructions variant)
>
> Print before/after counts.

**What this produces:** A clean, normalized dataset with parsed ingredients and no "French Toast" masquerading as French cuisine.

---

## Prompt 4 — Photo-to-Recipe OCR Import Pipeline

> Build a Python script `~/projects/global-recipe-db/scripts/photo_to_recipe.py` that turns a photo of a recipe card into a structured database record. Requirements:
>
> **OCR backends** (auto-detect in this priority):
> 1. `pytesseract` — local, requires `tesseract-ocr` system package + `pip install pytesseract Pillow`
> 2. `easyocr` — local, requires `pip install easyocr`
> 3. `openai` vision API — remote, requires `OPENAI_API_KEY` env var
> 4. `manual` — accept raw text via `--text` flag (no OCR install needed)
>
> **Parsing backends:**
> - `heuristic` (default): regex-based extraction of title, ingredients list, instructions list, and country hint. Look for headers like "Ingredients", "Instructions", "Directions", "Method". Preserve quantities in ingredient lines. Strip only bullet markers.
> - `llm` (optional): use OpenAI JSON mode to parse messy OCR text into `{title, ingredients[], instructions[], notes, country_hint}`
>
> **Country inference:**
> - If the parsed text contains a country name or cuisine keyword, look up `countries.name` and `countries.cuisine_keywords` to set `country_id`
> - Allow override with `--country "Country Name"`
> - If unresolved, insert with `NULL` country_id and warn the user
>
> **Database insert:**
> - Insert into `recipes` with `source_id` pointing to a new `data_sources` row called `"photo_import"`
> - Populate `recipe_ingredients` + `ingredients` by reusing the normalization logic from Prompt 3
> - Log the import to `import_logs`
>
> **CLI interface:**
> ```
> python photo_to_recipe.py recipe_card.jpg
> python photo_to_recipe.py recipe_card.jpg --ocr openai --parse llm
> python photo_to_recipe.py --text "Paste OCR text here..." --country "Mexico"
> python photo_to_recipe.py recipe_card.jpg --dry-run
> ```
>
> Test the script with a sample recipe text and confirm it inserts correctly.

**What this produces:** A working pipeline where users snap a photo of grandma’s recipe card and it becomes a searchable, country-tagged database record.

---

## Prompt 5 — Query Interface, Exports & PDF Recipe Books

> Build a Python script `~/projects/global-recipe-db/scripts/query_export.py` with these capabilities:
>
> **Search / Query**
> - `--country "Thailand"` — list all recipes for a country
> - `--ingredient "lemongrass"` — find recipes containing a normalized ingredient
> - `--match-all "lemongrass,fish sauce"` — recipes that contain ALL listed ingredients
> - `--random` — return one random recipe
> - `--id 42` — show full recipe details with formatted ingredients and instructions
>
> **Export**
> - `--export-csv country_name` — write `exports/<country>_recipes.csv` with columns: title, ingredients (semicolon-separated), instructions, source_url
> - `--export-json country_name` — write `exports/<country>_recipes.json` as an array of full recipe objects
>
> **PDF Recipe Book** (optional but recommended)
> - `--pdf-book country_name` — generate a simple PDF using `fpdf2` or `reportlab` with:
>   - Title page: "Recipes from [Country]"
>   - One recipe per page: title, bulleted ingredients, numbered instructions
>   - A shopping-list appendix that deduplicates and alphabetizes all ingredients across the book
> - If PDF libraries aren’t installed, gracefully fall back to markdown output that the user can print
>
> All outputs should be human-readable and suitable for sharing.

**What this produces:** The user-facing layer — search, export, and printable recipe books by country.

---

## Quick-Start Cheat Sheet

```bash
# 1. Scaffold
cd ~/projects/global-recipe-db
# (run Prompt 1)

# 2. Bulk import
python scripts/import_bulk.py --country-keyword thai

# 3. Clean & normalize
python scripts/quality_filter.py
python scripts/normalize_ingredients.py

# 4. Snap a photo
python scripts/photo_to_recipe.py ~/photos/grandmas_tacos.jpg --country "Mexico"

# 5. Query or export
python scripts/query_export.py --country "Mexico" --pdf-book Mexico
```

---

## Architecture Reminder

```
global-recipe-db/
├── recipes.db
├── raw_data/
│   ├── dpapathanasiou-recipes/
│   └── wikibooks/
├── scripts/
│   ├── import_bulk.py
│   ├── quality_filter.py
│   ├── normalize_ingredients.py
│   ├── photo_to_recipe.py
│   └── query_export.py
├── exports/
├── WORKFLOW.md
└── PROMPTS.md   # this file
```

**License note:** dpapathanasiou/recipes is MIT. Wikibooks is CC BY-SA. Always verify provenance before commercial redistribution.
