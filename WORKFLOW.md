# Global Recipe Database — Build Workflow

## Project Overview
**Goal**: Compile open recipe data for every country in the world, starting with a pilot of 7 countries.
**Database**: SQLite at `recipes.db`
**Schema**: `countries`, `recipes`, `ingredients`, `recipe_ingredients`, `data_sources`, `import_logs`

---

## Phase 0: Infrastructure (Completed)

1. **Directory structure**
   ```
   ~/projects/global-recipe-db/
   ├── recipes.db              # SQLite database
   ├── raw_data/               # Downloaded datasets
   ├── scripts/                # Import & filter scripts
   ├── exports/                # Future exports
   └── WORKFLOW.md             # This file
   ```

2. **Database schema created** with tables:
   - `countries` — 199 sovereign states with ISO codes, regions, and cuisine keywords
   - `recipes` — title, instructions, ingredients (raw JSON), source URL, cuisine tag, raw JSON blob
   - `ingredients` — normalized ingredient names
   - `recipe_ingredients` — junction table with quantity/unit/raw text
   - `data_sources` — provenance tracking (name, URL, license)
   - `import_logs` — per-run record counts and errors

3. **Country list seeded** — 199 entries including UN member states + observers (Palestine, Vatican, Taiwan, Hong Kong, Macao, Kosovo).

---

## Phase 1: Source Discovery (Completed)

### Sources Evaluated
| Source | License | Size | Notes |
|--------|---------|------|-------|
| **dpapathanasiou/recipes** (GitHub) | MIT | ~78K JSON | Scraped from Allrecipes, Epicurious, FoodNetwork. Has title, ingredients, directions, source, tags. |
| RecipeNLG | Academic | 2.2M | No explicit cuisine tags; 2.3 GB CSV. Deferred for now. |
| Recipe1M+ | Academic | ~1M | Images + recipes. No cuisine tags. Deferred. |
| Wikibooks Cookbook | CC BY-SA | Several thousand | Organized by cuisine. Good candidate for Phase 2 scraping. |
| World Wide Dishes (oxai) | Open | 765 rows | Dish names by country, not full recipes. Limited overlap with pilot countries. |
| Food.com (Kaggle) | Kaggle | 180K+ | Requires Kaggle CLI + auth. Identified for Phase 2. |

### Selected Primary Source
**dpapathanasiou/recipes** was chosen for Phase 1 because:
- MIT license (permissive)
- No API key or auth required
- JSON format with structured ingredients & directions
- Alphabetic/component indexes that allowed cuisine-keyword matching

---

## Phase 2: Country-by-Country Import (Completed)

### Workflow per country
1. Parse the index `.md` file for the cuisine keyword (e.g., `index/t/thai.md`)
2. Extract all linked JSON recipe paths
3. Read each JSON file
4. Map to `country_id` via `cuisine_keywords` lookup
5. Insert into `recipes` table with `source_id` pointing to dpapathanasiou/recipes
6. Log import counts to `import_logs`

### Script
`scripts/import_dpapathanasiou.py`
- Accepts a cuisine keyword as CLI argument
- Idempotent (can re-run; no unique constraint collisions because we don’t enforce uniqueness on title)

### Raw Import Results
| Country | Recipes Imported |
|---------|-----------------|
| Mexico | 488 |
| Thailand | 401 |
| France | 510 |
| Germany | 173 |
| Spain | 129 |
| Japan | 126 |
| Peru | 34 |
| **Total** | **1,861** |

---

## Phase 3: Quality Filtering (Completed)

### Problem Discovered
The dpapathanasiou index files are **alphabetical**, not cuisine-curated. For example:
- `french.md` caught every recipe starting with "French" → 510 recipes, most were **French toast** and **French fries** (American dishes)
- `german.md` caught **German chocolate cake** (an American invention)
- `spanish.md` caught **Spanish rice** (Mexican-American, not Spanish)

### Filter Applied
`scripts/quality_filter.py` + manual second pass:
- **France**: Blocked `French Toast`, `French Fries`, `French 75 cocktail`, `French Bread Pizza/Pudding`
- **Germany**: Blocked `German Chocolate Cake/Cookies/Cupcakes/Frosting`
- **Spain**: Blocked `Spanish Rice`
- **Second pass**: Removed `French Fried Potatoes`, `Chicken French`, `French Quarter Bread Pudding`, remaining `German Chocolate` variants

### Final Clean Counts
| Country | Recipes |
|---------|---------|
| Mexico | 488 |
| Thailand | 401 |
| France | 258 |
| Germany | 132 |
| Japan | 126 |
| Spain | 100 |
| Peru | 34 |
| **Total** | **1,539** |

---

## Phase 4: Analysis (Completed)

### Top Ingredients (raw strings, across all 7 countries)
1. `1 teaspoon salt` — 122 occurrences
2. `1 teaspoon vanilla extract` — 118
3. `1/2 teaspoon salt` — 98
4. `1 tablespoon vegetable oil` — 80
5. `salt and ground black pepper to taste` — 71
6. `1 tablespoon olive oil` — 70
7. `2 eggs` — 69

### Observations
- **Mexico** and **Thailand** have the strongest representation from this source.
- **Peru** is underrepresented (34 recipes) — needs supplemental sources.
- **Japan** has 126 but could benefit from more authentic sources (many are fusion or Americanized).
- Ingredient lists are English-language and quantity-inclusive, requiring further parsing if normalized ingredient extraction is desired.

---

## Next Steps / Phase 5 Plan

1. **Supplement Peru & Japan**
   - Scrape Wikibooks Cookbook (`Cookbook:Cuisine_of_Peru`, `Cookbook:Cuisine_of_Japan`) for additional recipes
   - Search for dedicated Kaggle datasets with explicit cuisine tags

2. **Add Food.com dataset**
   - Install Kaggle CLI: `pip install kaggle`
   - Configure API credentials (`~/.kaggle/kaggle.json`)
   - Download `food-com-recipes-and-user-interactions`
   - Filter by cuisine tags and merge into DB

3. **Normalize Ingredients**
   - Parse quantity/unit from raw ingredient strings (e.g., `1 1/2 pounds cubed beef stew meat`)
   - Populate `ingredients` and `recipe_ingredients` tables
   - Enable queries like "show all Thai recipes with lemongrass"

4. **Expand to remaining 192 countries**
   - Repeat source discovery → download → filter → import per country
   - Prioritize by data availability (Mediterranean, East Asian, and Indian cuisines have richer open datasets)

5. **Build Exports**
   - Country-specific CSV/JSON dumps
   - PDF recipe books (aligned with user preference for PDF delivery)

---

## Files You Can Inspect

```bash
cd ~/projects/global-recipe-db

# Database schema
sqlite3 recipes.db ".schema"

# Recipe counts by country
sqlite3 recipes.db "SELECT c.name, COUNT(r.id) FROM countries c LEFT JOIN recipes r ON c.id = r.country_id WHERE c.name IN ('Thailand','Japan','Spain','Mexico','Peru','France','Germany') GROUP BY c.name;"

# Sample Thai recipes
sqlite3 recipes.db "SELECT title FROM recipes WHERE country_id = (SELECT id FROM countries WHERE name='Thailand') LIMIT 10;"

# Import logs
sqlite3 recipes.db "SELECT c.name, i.records_imported, i.records_skipped, i.run_at FROM import_logs i JOIN countries c ON i.country_id = c.id;"
```

---

## License Notes
- **dpapathanasiou/recipes**: MIT License — attribution required if redistributed.
- **Wikibooks Cookbook**: CC BY-SA — share-alike if used in future.
- **Database content**: Mixed provenance; verify license before commercial use.
