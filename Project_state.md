# Global Recipe Database — Project State

> **Last updated:** 2026-08-13
> **Current phase:** operational (BTD + grounded-citations integration live)
> **Overall health:** green

---

## 1. Goal
Curate a large, diverse, open-source recipe database with normalized ingredients, country provenance, and per-recipe Blood Type Diet (BTD) compatibility scoring for personalized meal planning.

## 2. Current Status
### Done
- [x] 75,321 recipes imported from multiple open sources across 199 countries
- [x] Ingredient normalization: `ingredients` + `recipe_ingredients` tables + `ingredients_raw` JSON fallback
- [x] BTD scoring bridge (`btd_scorer.py`) — parses ingredients, fuzzy-matches to canonical BTD foods, computes weighted scores per blood type
- [x] Full backfill complete — 301,281 `recipe_btd_scores` rows (all 4 blood types × all recipes)
- [x] Type B distribution: 4,336 green (5.8%), 20,718 yellow (27.5%), 50,218 red (66.7%), 48 unscored (0.1%)
- [x] BTD query CLI (`btd_query.py`) — green/yellow/red filtering, random selection, verbose recipe output
- [x] Daily Type B Recipe Trio cron job (`daily_recipe_curator.py`) updated to pull only green/yellow Type B recipes from global DB
- [x] Skill docs (`open-recipe-curation/SKILL.md`) updated with §12 Blood Type Diet Scoring
- [x] Grounded-citations integration: `recipe_citations.py` bridge + `query_export.py --cited` flag
- [x] 99.6% source URL coverage (75,025 of 75,321 recipes have citeable source URLs)
- [x] Cited markdown exports with inline `[n]` citations + `## Sources` block rendered from the citation ledger

### In Progress
- [ ] None

### Not Started
- [ ] Re-score on new recipe imports (btd_scorer.py is idempotent — `--backfill` handles new recipes automatically)
- [ ] Expand BTD alias coverage for under-represented cuisines (e.g., African, Central Asian, Pacific Island)
- [ ] Add gluten-free / dairy-free toggle filtering to daily curator
- [ ] Meal-plan generator (7-day Type B plan PDF)

## 3. Architecture & Key Decisions
| Decision | Rationale | Date |
|---|---|---|
| Global DB over BTD internal DB for curation | Global DB has 75K recipes vs. BTD internal ~2,050; far greater diversity | 2026-05-21 |
| Country-based trio selection | Global `recipes` table lacks clean `cuisine_type`; `country_id` → `countries.name` is reliable and maps to flags | 2026-05-21 |
| Weighted BTD scoring (not simple counts) | Recipes with many ingredients get fair representation; beneficial/avoid counts are weighted by match confidence | 2026-05-21 |
| `ingredients_raw` JSON as fallback | Many recipes lack normalized ingredient rows; raw JSON preserves source data for scoring | 2026-05-21 |
| Idempotent scorer | `--init` creates table; `--backfill` only scores recipes missing `recipe_btd_scores` rows | 2026-05-21 |
| Zero red/avoid for daily report | Curator SQL explicitly `verdict IN ('green', 'yellow')` so Type B patients never see avoid recipes | 2026-05-21 |

## 4. Blockers & Risks
- **Risk:** BTD alias coverage gaps for non-Western cuisines → *Mitigation:* add aliases to `btdiet.db` as they are discovered; scorer logs untagged ingredients for review
- **Risk:** Daily curator may eventually exhaust diverse high-scoring Type B recipes for some countries → *Mitigation:* the DB contains 25K+ eligible recipes; also consider lowering score threshold or re-running imports

## 5. Next Step
> **Next:** Add a `--country` filter flag to `btd_query.py` so Walker can browse Type B recipes by region (e.g., "show me green Type B recipes from Southeast Asia"). Also: add cited PDF output (currently `--cited` produces markdown only).

## 6. Environment & Tooling Notes
- **Runtime:** Python 3.10+, SQLite3
- **Key dependencies:** `weasyprint` (PDF generation), `fuzzywuzzy` / `python-Levenshtein` (scorer optional)
- **BTD canonical DB:** `~/.hermes/skills/blood-type-diet/data/btdiet.db`
- **Global recipe DB:** `~/projects/global-recipe-db/recipes.db` (276 MB, not in git)
- **Grounded-citations skill:** `~/.hermes/skills/research/grounded-citations/` (provides `sources.py` ledger)
- **Citation ledger:** `~/.hermes/cache/citations/ledger.json` (auto-managed by `sources.py`)
- **Hermes skill:** `open-recipe-curation` (§12 BTD, §19 Grounded Citations)
- **Cron job:** `04c4d3f702ad` — Daily Type B Recipe Trio, 08:00 PT, delivers PDF + summary to Telegram

## 7. Recent Session Log
- **2026-08-13:** Built `recipe_citations.py` bridge script connecting recipes.db to the grounded-citations ledger; added `--cited` flag to `query_export.py` for markdown exports with inline `[n]` citations and `## Sources` block; tested with Bulgaria (4 recipes) and Nepal (5 recipes); verified with `sources.py verify`; updated skill docs §19
- **2026-05-21:** Built `btd_scorer.py` bridge; ran full backfill (74,820 recipes, 299,280 score rows); patched matching logic to fix false positives (pepper, chile); added BTD aliases; updated daily curator to filter Type B green/yellow only; tested PDF generation; updated cron job and skill docs
- **2026-05-17:** Added Hawaii (8 recipes from CTAHR) + 1 Iceland recipe from Wikibooks; bulk re-imports from TheMealDB and dpapathanasiou pushed total to 75,321
- **2026-05-16:** Initial schema design + dpapathanasiou bulk import (~4,600 recipes)

## 8. References
- **BTD Scorer:** `scripts/btd_scorer.py`
- **BTD Query CLI:** `scripts/btd_query.py`
- **Citation Bridge:** `scripts/recipe_citations.py`
- **Daily Curator:** `~/.hermes/scripts/daily_recipe_curator.py`
- **Skill Docs:** `~/.hermes/skills/data-science/open-recipe-curation/SKILL.md` (§12 BTD, §19 Grounded Citations)
- **Cron Job:** `04c4d3f702ad` (view with `hermes cronjob list`)
