#!/usr/bin/env python3
"""Kaggle bulk recipe importer for global-recipe-db.

Streams each Kaggle dataset CSV/JSON into recipes.db, matching the
existing schema conventions: data_sources provenance, ingredients_raw as
JSON list, source_url (normalized + deduped) when provided, import_logs.

Usage: python3 import_kaggle.py <adapter> [--limit N] [--dry-run]
Adapters: recipenlg, over2m, foodcom, foodimg, recipe_ingredients, epicurious, german, indonesian
"""
import ast
import csv
import glob
import json
import os
import sqlite3
import sys
import time
from datetime import datetime

DB_PATH = os.environ.get('OPEN_GLOBAL_RECIPES_DB', os.path.expanduser('~/projects/global-recipe-db/recipes.db'))
RAW_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raw_data', 'kaggle')

# adapter -> (data_sources name, url, license, description), language
SOURCES = {
    'recipenlg': (('RecipeNLG (Kaggle)', 'https://www.kaggle.com/datasets/paultimothymooney/recipenlg',
                   'Research use (derived from Food.com)', '2.27M recipes with instructions + source links'), 'en'),
    'over2m': (('Recipe Dataset over 2M (Kaggle)', 'https://www.kaggle.com/datasets/wilmerarltstrmberg/recipe-dataset-over-2m',
                'Unknown', '2M recipes from food domain sites'), 'en'),
    'foodcom': (('Food.com Recipes (Kaggle)', 'https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions',
                 'Public / scraped (Food.com)', '522K Food.com recipes with tags + nutrition'), 'en'),
    'foodimg': (('Food Ingredients and Recipes w/Images (Kaggle)', 'https://www.kaggle.com/datasets/pes12017000148/food-ingredients-and-recipe-dataset-with-images',
                 'Unknown', '13K recipes with instructions (NYT Cooking style)'), 'en'),
    'recipe_ingredients': (('Recipe Ingredients Dataset (Kaggle)', 'https://www.kaggle.com/datasets/kaggle/recipe-ingredients-dataset',
                            'Unknown', '40K cuisine-labeled recipes (ingredients only)'), 'en'),
    'epicurious': (('Epicurious Recipes with Ratings (Kaggle)', 'https://www.kaggle.com/datasets/hugodarwood/epirecipes',
                    'Unknown', 'Epicurious recipes with rating + nutrition'), 'en'),
    'german': (('German Recipes Dataset (Kaggle)', 'https://www.kaggle.com/datasets/sterby/german-recipes-dataset',
                'Unknown', 'German-language recipes (chefkoch)'), 'de'),
    'indonesian': (('Indonesian Food Recipes (Kaggle)', 'https://www.kaggle.com/datasets/canggih/indonesian-food-recipes',
                    'Unknown', 'Indonesian-language recipes, by protein category'), 'id'),
}


def get_source_id(con, adapter):
    name, url, license_, desc = SOURCES[adapter][0]
    row = con.execute('SELECT id FROM data_sources WHERE name=?', (name,)).fetchone()
    if row:
        return row[0]
    cur = con.execute('INSERT INTO data_sources (name, url, license, description, discovered_at) VALUES (?,?,?,?,?)',
                      (name, url, license_, desc, datetime.now().isoformat()))
    con.commit()
    return cur.lastrowid


def slugify(name):
    keep = ''.join(c.lower() if c.isalnum() else '-' for c in (name or ''))
    return '-'.join(p for p in keep.split('-') if p)[:60]


def norm_url(u):
    if not u:
        return None
    u = u.strip()
    for p in ('http://', 'https://'):
        if u.startswith(p):
            u = u[len(p):]
    return u.rstrip('/') or None


def parse_listish(s):
    """Parse JSON or python-literal list columns; fall back to plain string."""
    if not s:
        return None
    s = s.strip()
    if s.startswith('[') or s.startswith('('):
        try:
            v = json.loads(s)
            if isinstance(v, (list, tuple)):
                out = [str(x) for x in v if x]
                return out or None
            return None
        except Exception:
            pass
        try:
            v = ast.literal_eval(s)
            if isinstance(v, (list, tuple)):
                out = [str(x) for x in v if x]
                return out or None
            return None
        except Exception:
            return None
    return None


def largest_csv(dirname):
    files = [f for f in glob.glob(os.path.join(RAW_DIR, dirname, '*.csv'))
             if 'interactions' not in os.path.basename(f).lower()]
    if not files:
        raise FileNotFoundError(f'no recipe CSV in {dirname}')
    return max(files, key=os.path.getsize)


def open_csv(path):
    print(f'  reading {path} ({os.path.getsize(path)//2**20}MB)')
    fh = open(path, newline='', encoding='utf-8', errors='replace')
    return fh, csv.DictReader(fh)


def rowgen_recipenlg(limit):
    fh, rd = open_csv(largest_csv('paultimothymooney_recipenlg'))
    with fh:
        for i, row in enumerate(rd):
            if limit and i >= limit:
                break
            steps = parse_listish(row.get('directions', ''))
            steps = '\n'.join(steps) if steps else (row.get('directions') or None)
            yield {
                'title': row.get('title'),
                'instructions': steps,
                'ingredients': parse_listish(row.get('ingredients', '')),
                'source_url': norm_url(row.get('link')),
                'language': 'en',
            }


def rowgen_over2m(limit):
    fh, rd = open_csv(largest_csv('wilmerarltstrmberg_recipe-dataset-over-2m'))
    with fh:
        for i, row in enumerate(rd):
            if limit and i >= limit:
                break
            steps = parse_listish(row.get('directions', ''))
            steps = '\n'.join(steps) if steps else (row.get('directions') or None)
            yield {
                'title': row.get('title'),
                'instructions': steps,
                'ingredients': parse_listish(row.get('ingredients', '')) or parse_listish(row.get('NER', '')),
                'source_url': norm_url(row.get('link')),
                'language': 'en',
            }


def rowgen_foodcom(limit):
    fh, rd = open_csv(largest_csv('shuyangli94_food-com-recipes-and-user-interactions'))
    with fh:
        for i, row in enumerate(rd):
            if limit and i >= limit:
                break
            rid = row.get('id')
            name = row.get('name')
            url = f'https://www.food.com/recipe/{slugify(name)}-{rid}' if rid else None
            steps = parse_listish(row.get('steps', ''))
            steps = '\n'.join(steps) if steps else None
            tags = parse_listish(row.get('tags', ''))
            extra = {}
            if tags:
                extra['tags'] = tags
            if row.get('nutrition'):
                extra['nutrition'] = row['nutrition']
            if row.get('minutes'):
                extra['minutes'] = row['minutes']
            yield {
                'title': name,
                'instructions': steps,
                'ingredients': parse_listish(row.get('ingredients', '')),
                'source_url': url,
                'language': 'en',
                'raw_data_json': json.dumps(extra, ensure_ascii=False) if extra else None,
            }


def rowgen_foodimg(limit):
    path = None
    for f in glob.glob(os.path.join(RAW_DIR, 'pes12017000148_food-ingredients-and-recipe-dataset-with-images', '*.csv')):
        path = f
    fh, rd = open_csv(path)
    with fh:
        for i, row in enumerate(rd):
            if limit and i >= limit:
                break
            steps = (row.get('Instructions') or '').strip()
            yield {
                'title': row.get('Title'),
                'instructions': steps or None,
                'ingredients': parse_listish(row.get('Cleaned_Ingredients', '')) or parse_listish(row.get('Ingredients', '')),
                'source_url': None,
                'language': 'en',
                'raw_data_json': json.dumps({'image_name': row.get('Image_Name')}, ensure_ascii=False)
                    if row.get('Image_Name') else None,
            }


def rowgen_recipe_ingredients(limit):
    path = os.path.join(RAW_DIR, 'kaggle_recipe-ingredients-dataset', 'train.json')
    with open(path) as fh:
        data = json.load(fh)
        for i, rec in enumerate(data):
            if limit and i >= limit:
                break
            yield {
                'title': f"{(rec.get('cuisine') or 'unknown').title()} recipe #{rec.get('id')} (ingredients only)",
                'instructions': None,
                'ingredients': rec.get('ingredients'),
                'source_url': None,
                'language': 'en',
                'cuisine_tag': rec.get('cuisine'),
                'raw_data_json': json.dumps({'kaggle_id': rec.get('id')}),
            }


def rowgen_epicurious(limit):
    path = os.path.join(RAW_DIR, 'hugodarwood_epirecipes', 'full_format_recipes.json')
    with open(path) as fh:
        data = json.load(fh)
        for i, rec in enumerate(data):
            if limit and i >= limit:
                break
            if not isinstance(rec, dict):
                continue
            extr = {k: rec[k] for k in ('rating', 'calories', 'protein', 'fat', 'sodium', 'categories')
                    if rec.get(k) not in (None, 0, [])}
            yield {
                'title': rec.get('title'),
                'instructions': '\n'.join(rec.get('directions') or []) or None,
                'ingredients': rec.get('ingredients') or None,
                'source_url': None,
                'language': 'en',
                'cuisine_tag': None,
                'raw_data_json': json.dumps(extr, ensure_ascii=False) if extr else None,
            }


def rowgen_german(limit):
    path = os.path.join(RAW_DIR, 'sterby_german-recipes-dataset', 'recipes.json')
    with open(path) as fh:
        data = json.load(fh)
        print(f'  sample keys: {list(data[0].keys()) if isinstance(data, list) and data else type(data)}')
        if isinstance(data, dict):
            data = next(iter(data.values()))
        for i, rec in enumerate(data):
            if limit and i >= limit:
                break
            if not isinstance(rec, dict):
                continue
            ing = rec.get('Ingredients')
            if isinstance(ing, str):
                ing = [x.strip() for x in ing.split('\n') if x.strip()]
            yield {
                'title': rec.get('Name') or rec.get('title'),
                'instructions': rec.get('Instructions') or rec.get('instructions') or rec.get('preparation'),
                'ingredients': ing or None,
                'source_url': norm_url(rec.get('Url') or rec.get('url') or rec.get('link') or (f'https://www.chefkoch.de/rezepte/{rec.get("id")}' if rec.get('id') else None)),
                'language': 'de',
            }


def rowgen_indonesian(limit):
    n = 0
    for path in sorted(glob.glob(os.path.join(RAW_DIR, 'canggih_indonesian-food-recipes', 'dataset-*.csv'))):
        fh, rd = open_csv(path)
        with fh:
            for rec in rd:
                if limit and n >= limit:
                    return
                n += 1
                steps = (rec.get('Steps') or '').split('--')
                steps = [s.strip() for s in steps if s.strip()]
                ings = (rec.get('Ingredients') or '').split('--')
                ings = [s.strip() for s in ings if s.strip()]
                extra = {'loves': rec.get('Loves'), 'category': os.path.basename(path)[8:-4]}
                yield {
                    'title': rec.get('Title'),
                    'instructions': '\n'.join(steps) or None,
                    'ingredients': ings or None,
                    'source_url': norm_url(rec.get('URL')),
                    'language': 'id',
                    'cuisine_tag': 'Indonesian',
                    'raw_data_json': json.dumps(extra, ensure_ascii=False),
                }


def run(adapter, limit=None, dry=False):
    con = sqlite3.connect(DB_PATH)
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA synchronous=NORMAL')
    con.execute('CREATE INDEX IF NOT EXISTS idx_recipes_source_url ON recipes(source_url, source_id)')
    source_id = get_source_id(con, adapter)
    print(f'Adapter {adapter} -> source_id {source_id}')
    imported, skipped, deduped = 0, 0, 0
    t0 = time.time()
    fn = globals()[f'rowgen_{adapter}']
    pending = []
    batch = 5000
    name, lic, *_ = SOURCES[adapter][0]
    lang = SOURCES[adapter][1]

    def flush():
        nonlocal imported, skipped, deduped
        for rec in pending:
            if not (rec.get('ingredients') or rec.get('instructions')):
                skipped += 1
                continue
            u = rec.get('source_url')
            if u and con.execute('SELECT 1 FROM recipes WHERE source_url=? LIMIT 1', (u,)).fetchone():
                deduped += 1
                continue
            con.execute(
                'INSERT INTO recipes (source_id, title, instructions, ingredients_raw, source_url, '
                'source_name, license, language, cuisine_tag, raw_data_json, imported_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                (source_id, rec.get('title') or '(untitled)', rec.get('instructions') or None,
                 json.dumps(rec['ingredients'], ensure_ascii=False) if rec.get('ingredients') else None,
                 u, name, lic, rec.get('language') or lang, rec.get('cuisine_tag') or None,
                 rec.get('raw_data_json') or None, datetime.now().isoformat()))
            imported += 1
        pending.clear()

    for rec in fn(limit):
        if dry:
            print('SAMPLE:', json.dumps(rec, ensure_ascii=False)[:700])
            imported += 1
            if imported >= 3:
                break
            continue
        pending.append(rec)
        if len(pending) >= batch:
            flush()
            con.commit()
            print(f'  ... {imported} imported, {deduped} dupes, {skipped} skipped ({time.time()-t0:.0f}s)', flush=True)
    flush()
    con.commit()
    con.execute('UPDATE data_sources SET total_records=? WHERE id=?', (imported, source_id))
    con.execute('INSERT INTO import_logs (source_id, records_imported, records_skipped, errors) VALUES (?,?,?,?)',
                (source_id, imported, skipped, f'deduped={deduped}' if deduped else ''))
    con.commit()
    con.close()
    print(f'=== DONE {adapter}: imported={imported} deduped={deduped} skipped={skipped} ({time.time()-t0:.0f}s)', flush=True)


if __name__ == '__main__':
    args = sys.argv[1:]
    lim = None
    if '--limit' in args:
        i = args.index('--limit')
        lim = int(args[i + 1])
        del args[i:i + 2]
    run(args[0], limit=lim, dry='--dry-run' in args)
