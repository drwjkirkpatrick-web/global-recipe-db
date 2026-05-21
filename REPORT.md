# Global Recipe Database — Project Report

**Generated:** May 17, 2025
**Database:** `/home/walker/projects/global-recipe-db/recipes.db`

## Scorecard

| Metric | Count |
|--------|-------|
| Total recipes | 75,321 |
| Countries with ≥5 recipes | 100 |
| Countries with <5 recipes (sparse) | 37 |
| Countries with 0 recipes (empty) | 63 |
| Countries covered (any) | 137/200 |

## Source Breakdown

| Source | Recipes | Notes |
|--------|---------|-------|
| dpapathanasiou/recipes | 73,284 | MIT-licensed GitHub dump. ~92% untagged → USA by default. Reassigned 2,557 after keyword audit. |
| world-wide-dishes | 750 | Explicit country mappings. Heavy African coverage. |
| blood-type-diet | 674 | Blood-type-aligned recipes. |
| TheMealDB | 472 | Area-tagged. Only ~30 areas have actual data. |
| Wikibooks Cookbook | 83 | CC BY-SA. Well-structured but thin coverage. |
| Scraped Web Sources | 29 | Wikibooks, Serious Eats, and other open-web targets. |
| INLUS / Food.com (scraped) | 20 | Iceland recipes. Target met: 30 Iceland total. |
| Hawaii Nutrition Center | 8 | Filtered to "Recipes" type only. |
| photo_import | 1 | OCR pipeline test. |

## Top Countries by Volume

1. United States of America — 61,036
2. Italy — 4,078
3. Turkey — 1,113
4. Mexico — 913
5. France — 593
6. Japan — 531
7. Chile — 494
8. Greece — 463
9. Thailand — 431
10. India — 376

## Recent Milestones

- **May 17:** Bulk-imported remaining ~68K dpapathanasiou JSONs via batch executemany (15 min on Jetson)
- **May 17:** TheMealDB import — 472 recipes across ~30 areas
- **May 17:** Reassigned 2,557 USA-tagged recipes to inferred countries via title-keyword scan
- **May 17:** world-wide-dishes.csv imported — +750 recipes, heavy African coverage
- **May 17:** Iceland target achieved — exactly **30 recipes** (20 scraped + 10 from other sources)
- **May 17:** Sparse-country top-up — Dominica, Guatemala, Jordan, Kazakhstan, Nepal, Niger, Romania each pushed from 4→5
- **May 17:** Afghanistan, El Salvador, Bolivia, Samoa, Zambia pushed to 5+

## Remaining Gaps

### Sparse (< 5 recipes each, 37 countries)
Tanzania 2, Somalia 2, Nicaragua 2, Mozambique 2, Monaco 2, Malta 2, Laos 2, Guyana 2, Costa Rica 2, Burkina Faso 2, Bosnia and Herzegovina 2, Benin 2, Bangladesh 2, Angola 2, Yemen 1, Uzbekistan 1, Turkmenistan 1, Tajikistan 1, Senegal 1, Rwanda 1, Paraguay 1, Namibia 1, Marshall Islands 1, Mali 1, Malawi 1, Liberia 1, Latvia 1, Kuwait 1, Honduras 1, Grenada 1, Gambia 1, Fiji 1, Ecuador 1, Cyprus 1, Chad 1, Burundi 1, Brunei 1

### Empty (0 recipes, 63 countries)
Albania, Andorra, Antigua and Barbuda, Azerbaijan, Bahrain, Belarus, Bhutan, Botswana, Cabo Verde, Central African Republic, Comoros, Congo DRC, Cote d'Ivoire, Djibouti, Equatorial Guinea, Eritrea, Estonia, Eswatini, Gabon, Guinea-Bissau, Holy See, Iraq, Kiribati, North Korea, Kosovo, Kyrgyzstan, Lesotho, Libya, Liechtenstein, Luxembourg, Macao, Madagascar, Maldives, Mauritania, Mauritius, Micronesia, Moldova, Montenegro, Nauru, North Macedonia, Oman, Palau, Palestine, Panama, Papua New Guinea, Qatar, Saint Kitts and Nevis, Saint Lucia, Saint Vincent and the Grenadines, San Marino, Sao Tome and Principe, Seychelles, Sierra Leone, Slovenia, Solomon Islands, South Sudan, Suriname, Timor-Leste, Togo, Tonga, and 3 others.

## Key Scripts

| Script | Purpose |
|--------|---------|
| `scripts/import_dpapathanasiou_bulk.py` | Bulk import ~78K MIT dump with keyword inference + USA fallback |
| `scripts/import_themealdb_all.py` | Area-by-area TheMealDB fetcher with adjective→country mapping |
| `scripts/reassign_usa_recipes.py` | Post-import title-keyword reassignment for mislabeled USA recipes |
| `scripts/import_wikibooks_bulk.py` | Batch Wikibooks import via `web_extract` |
| `scripts/photo_to_recipe.py` | OCR pipeline (tesseract/easyocr/OpenAI) with heuristic + LLM parse |
| `scripts/query_export.py` | Query, spotlight, and PDF export interface |

## Next Steps (When Ready)

1. **Kaggle Food.com** — 180K+ recipes with tags; requires `~/.kaggle/kaggle.json`
2. **Ingredient normalization pipeline** — parse quantities/units from `ingredients_raw` into `recipe_ingredients`
3. **Cross-source deduplication** — fuzzy-match titles across sources, keep longest variant
4. **Wrong-country audit** — flag "French Toast" in France, "Spanish Rice" in Spain, etc.
5. **PDF generation** — country spotlight books; watch fpdf2 unicode limitation
6. **Regional cuisines** — seed Hawaii, Puerto Rico, Catalonia as new `countries` rows if desired
7. **Cron monitoring** — set up weekly gap-fill attempts against TheMealDB + Wikibooks

## License Summary

- dpapathanasiou/recipes: MIT
- Wikibooks: CC BY-SA
- TheMealDB: Free / CC BY-SA-like
- world-wide-dishes: Unknown / assumed CC
- blood-type-diet: Unknown
- Scraped open-web: Fair use / personal use only

All data imported for **personal use only**. No commercial redistribution of raw recipe text.
