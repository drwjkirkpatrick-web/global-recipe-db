#!/usr/bin/env python3
"""
Import recipes from the blood-type-diet database into the global recipe database.
Maps cuisine_type to country_id, deduplicates by title+country, imports ingredients.
"""
import sqlite3
import json
import re
from datetime import datetime

BTD_DB = '/home/walker/.hermes/skills/blood-type-diet/data/btdiet.db'
GLOBAL_DB = '/home/walker/projects/global-recipe-db/recipes.db'

# Cuisine type to country name mapping
CUISINE_MAP = {
    'Algerian': 'Algeria',
    'Argentina': 'Argentina',
    'Australian': 'Australia',
    'British': 'United Kingdom',
    'Canadian': 'Canada',
    'Chinese': 'China',
    'Croatian': 'Croatia',
    'Egyptian': 'Egypt',
    'Filipino': 'Philippines',
    'France': 'France',
    'Greek': 'Greece',
    'India': 'India',
    'Irish': 'Ireland',
    'Italian': 'Italy',
    'Jamaican': 'Jamaica',
    'Japanese': 'Japan',
    'Kenyan': 'Kenya',
    'Korean': 'Korea, Republic of',
    'Malaysian': 'Malaysia',
    'Mexican': 'Mexico',
    'Moroccan': 'Morocco',
    'Netherlands': 'Netherlands',
    'Norway': 'Norway',
    'Polish': 'Poland',
    'Portuguese': 'Portugal',
    'Russian': 'Russian Federation',
    'Saudi Arabian': 'Saudi Arabia',
    'Slovakia': 'Slovakia',
    'Spanish': 'Spain',
    'Syrian': 'Syrian Arab Republic',
    'Thai': 'Thailand',
    'Tunisian': 'Tunisia',
    'Turkish': 'Turkey',
    'Ukrainian': 'Ukraine',
    'United States': 'United States of America',
    'Uruguayan': 'Uruguay',
    'Venezuela': 'Venezuela',
    'Vietnamese': 'Viet Nam',
}

# Tag-based inference for recipes missing cuisine_type
TAG_KEYWORDS = {
    'mexican': 'Mexico', 'thai': 'Thailand', 'japanese': 'Japan',
    'chinese': 'China', 'italian': 'Italy', 'indian': 'India',
    'french': 'France', 'german': 'Germany', 'spanish': 'Spain',
    'greek': 'Greece', 'korean': 'Korea, Republic of', 'vietnamese': 'Viet Nam',
    'british': 'United Kingdom', 'irish': 'Ireland', 'polish': 'Poland',
    'russian': 'Russian Federation', 'turkish': 'Turkey', 'moroccan': 'Morocco',
    'jamaican': 'Jamaica', 'filipino': 'Philippines', 'peruvian': 'Peru',
    'brazilian': 'Brazil', 'argentinian': 'Argentina', 'lebanese': 'Lebanon',
    'ethiopian': 'Ethiopia', 'nigerian': 'Nigeria', 'kenyan': 'Kenya',
    'egyptian': 'Egypt', 'syrian': 'Syrian Arab Republic', 'saudi': 'Saudi Arabia',
    'malaysian': 'Malaysia', 'indonesian': 'Indonesia', 'australian': 'Australia',
    'canadian': 'Canada', 'american': 'United States of America',
    'portuguese': 'Portugal', 'dutch': 'Netherlands', 'swedish': 'Sweden',
    'norwegian': 'Norway', 'danish': 'Denmark', 'finnish': 'Finland',
    'hungarian': 'Hungary', 'czech': 'Czechia', 'austrian': 'Austria',
    'swiss': 'Switzerland', 'belgian': 'Belgium', 'croatian': 'Croatia',
    'serbian': 'Serbia', 'romanian': 'Romania', 'bulgarian': 'Bulgaria',
    'ukrainian': 'Ukraine', 'lithuanian': 'Lithuania', 'latvian': 'Latvia',
    'estonian': 'Estonia', 'slovak': 'Slovakia', 'slovenian': 'Slovenia',
    'bosnian': 'Bosnia and Herzegovina', 'albanian': 'Albania',
    'macedonian': 'North Macedonia', 'montenegrin': 'Montenegro',
    'georgian': 'Georgia', 'armenian': 'Armenia', 'azerbaijani': 'Azerbaijan',
    'iranian': 'Iran', 'iraqi': 'Iraq', 'afghan': 'Afghanistan',
    'pakistani': 'Pakistan', 'bangladeshi': 'Bangladesh', 'sri lankan': 'Sri Lanka',
    'nepalese': 'Nepal', 'bhutanese': 'Bhutan', 'maldivian': 'Maldives',
    'myanmar': 'Myanmar', 'cambodian': 'Cambodia', 'laotian': "Lao People's Democratic Republic",
    'singaporean': 'Singapore', 'bruneian': 'Brunei Darussalam',
    'mongolian': 'Mongolia', 'taiwanese': 'Taiwan, Province of China',
    'hong kong': 'Hong Kong', 'macanese': 'Macao',
    'chilean': 'Chile', 'colombian': 'Colombia', 'venezuelan': 'Venezuela',
    'ecuadorian': 'Ecuador', 'bolivian': 'Bolivia', 'paraguayan': 'Paraguay',
    'uruguayan': 'Uruguay', 'guyanese': 'Guyana', 'surinamese': 'Suriname',
    'peruvian': 'Peru', 'cuban': 'Cuba', 'dominican': 'Dominican Republic',
    'haitian': 'Haiti', 'puerto rican': 'Puerto Rico', 'jamaican': 'Jamaica',
    'trinidadian': 'Trinidad and Tobago', 'barbadian': 'Barbados',
    'bahamian': 'Bahamas', 'cayman': 'Cayman Islands',
    'belizean': 'Belize', 'guatemalan': 'Guatemala', 'salvadoran': 'El Salvador',
    'honduran': 'Honduras', 'nicaraguan': 'Nicaragua', 'costa rican': 'Costa Rica',
    'panamanian': 'Panama', 'tico': 'Costa Rica',
}

TITLE_KEYWORDS = {
    'tacos': 'Mexico', 'mole': 'Mexico', 'enchilada': 'Mexico', 'burrito': 'Mexico',
    'paella': 'Spain', 'tapas': 'Spain', 'gazpacho': 'Spain', 'tortilla española': 'Spain',
    'sushi': 'Japan', 'ramen': 'Japan', 'tempura': 'Japan', 'miso': 'Japan',
    'teriyaki': 'Japan', 'udon': 'Japan', 'tonkatsu': 'Japan', 'gyoza': 'Japan',
    'pad thai': 'Thailand', 'tom yum': 'Thailand', 'green curry': 'Thailand',
    'massaman': 'Thailand', 'panang': 'Thailand', 'larb': 'Thailand',
    'ceviche': 'Peru', 'lomo saltado': 'Peru', 'aji de gallina': 'Peru',
    'anticuchos': 'Peru', 'causa': 'Peru', 'papa a la huancaina': 'Peru',
    'coq au vin': 'France', 'ratatouille': 'France', 'bouillabaisse': 'France',
    'cassoulet': 'France', 'quiche': 'France', 'croissant': 'France',
    'sauerbraten': 'Germany', 'schnitzel': 'Germany', 'bratwurst': 'Germany',
    'spätzle': 'Germany', 'kartoffelsalat': 'Germany', 'strudel': 'Germany',
    'bruschetta': 'Italy', 'risotto': 'Italy', 'osso buco': 'Italy',
    'carbonara': 'Italy', 'bolognese': 'Italy', 'parmigiana': 'Italy',
    'goulash': 'Hungary', 'kimchi': 'Korea, Republic of', 'bibimbap': 'Korea, Republic of',
    'pho': 'Viet Nam', 'banh mi': 'Viet Nam', 'goi cuon': 'Viet Nam',
    'biryani': 'India', 'tandoori': 'India', 'masala': 'India',
    'vindaloo': 'India', 'samosa': 'India', 'dal': 'India',
    'falafel': 'Lebanon', 'hummus': 'Lebanon', 'tabbouleh': 'Lebanon',
    'shawarma': 'Lebanon', 'kebab': 'Turkey', 'doner': 'Turkey',
    'baklava': 'Turkey', 'moussaka': 'Greece', 'souvlaki': 'Greece',
    'tzatziki': 'Greece', 'dolma': 'Greece', 'spanakopita': 'Greece',
    'feijoada': 'Brazil', 'moqueca': 'Brazil', 'acarajé': 'Brazil',
    'asado': 'Argentina', 'empanada': 'Argentina', 'mate': 'Argentina',
    'tagine': 'Morocco', 'couscous': 'Morocco', 'harira': 'Morocco',
    'injera': 'Ethiopia', 'doro wat': 'Ethiopia', 'bobotie': 'South Africa',
    'poutine': 'Canada', 'butter tart': 'Canada', 'nanaimo': 'Canada',
    'meat pie': 'Australia', 'lamington': 'Australia', 'pavlova': 'Australia',
}


def load_country_map(conn):
    c = conn.cursor()
    c.execute("SELECT id, name FROM countries")
    country_by_name = {}
    for cid, name in c.fetchall():
        country_by_name[name.lower()] = cid
    return country_by_name


def resolve_country_id(cuisine_type, tags, title, country_by_name):
    """Try multiple strategies to map a recipe to a country_id."""
    # 1. Direct cuisine_type mapping
    if cuisine_type and cuisine_type in CUISINE_MAP:
        target = CUISINE_MAP[cuisine_type].lower()
        return country_by_name.get(target)

    # 2. Tags inference
    if tags:
        try:
            tag_list = json.loads(tags) if tags.startswith('[') else [tags]
            if isinstance(tag_list, list):
                for tag in tag_list:
                    tlow = tag.lower()
                    for kw, country in TAG_KEYWORDS.items():
                        if kw in tlow:
                            return country_by_name.get(country.lower())
        except json.JSONDecodeError:
            pass

    # 3. Title keyword inference
    if title:
        tlow = title.lower()
        for kw, country in TITLE_KEYWORDS.items():
            if kw in tlow:
                return country_by_name.get(country.lower())

    return None


def get_ingredients_for_recipe(conn_btd, recipe_id):
    c = conn_btd.cursor()
    c.execute("""
        SELECT ri.raw_text, ri.quantity, ri.unit, ri.preparation_note,
               ri.is_optional, ri.is_garnish, f.canonical_name
        FROM recipe_ingredients ri
        LEFT JOIN foods f ON ri.food_id = f.id
        WHERE ri.recipe_id = ?
        ORDER BY ri.order_index
    """, (recipe_id,))
    ingredients = []
    for row in c.fetchall():
        raw_text, qty, unit, prep, opt, garnish, canonical = row
        ing = {
            'raw': raw_text,
            'quantity': qty,
            'unit': unit,
            'preparation': prep,
            'optional': bool(opt),
            'garnish': bool(garnish),
            'name': canonical or raw_text,
        }
        ingredients.append(ing)
    return ingredients


def dedup_exists(conn_global, title, country_id):
    c = conn_global.cursor()
    c.execute("SELECT 1 FROM recipes WHERE title = ? AND country_id = ? LIMIT 1", (title, country_id))
    return c.fetchone() is not None


def normalize_ingredient_name(name):
    if not name:
        return None
    name = name.lower().strip()
    name = re.sub(r'\s+', ' ', name)
    return name


def get_or_create_ingredient(conn_global, name):
    c = conn_global.cursor()
    norm = normalize_ingredient_name(name)
    if not norm:
        return None
    c.execute("SELECT id FROM ingredients WHERE normalized_name = ?", (norm,))
    row = c.fetchone()
    if row:
        return row[0]
    c.execute("INSERT INTO ingredients (name, normalized_name) VALUES (?, ?)", (name, norm))
    return c.lastrowid


def import_btd_recipes():
    conn_btd = sqlite3.connect(BTD_DB)
    conn_global = sqlite3.connect(GLOBAL_DB)

    country_by_name = load_country_map(conn_global)

    # Add data source
    c_global = conn_global.cursor()
    c_global.execute("""
        INSERT OR IGNORE INTO data_sources (name, url, license, description, format, discovered_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        'blood-type-diet',
        'file:///home/walker/.hermes/skills/blood-type-diet/data/btdiet.db',
        'Unknown',
        'Recipes from the blood-type-diet skill database (themealdb, dadamo, allrecipes sources)',
        'SQLite',
        datetime.now().isoformat()
    ))
    conn_global.commit()

    c_global.execute("SELECT id FROM data_sources WHERE name = ?", ('blood-type-diet',))
    source_id = c_global.fetchone()[0]
    print(f"Data source ID: {source_id}")

    # Fetch all BTD recipes
    c_btd = conn_btd.cursor()
    c_btd.execute("""
        SELECT id, title, description, instructions, source, source_url,
               cuisine_type, meal_type, tags, prep_time, cook_time, servings, difficulty, notes
        FROM recipes
    """)
    recipes = c_btd.fetchall()
    print(f"Total BTD recipes to process: {len(recipes)}")

    imported_count = 0
    skipped_count = 0
    unmapped_count = 0
    dedup_count = 0
    stats_by_country = {}

    for row in recipes:
        (rid, title, description, instructions, source, source_url,
         cuisine_type, meal_type, tags, prep_time, cook_time, servings, difficulty, notes) = row

        country_id = resolve_country_id(cuisine_type, tags, title, country_by_name)

        if not country_id:
            unmapped_count += 1
            continue

        if dedup_exists(conn_global, title, country_id):
            dedup_count += 1
            continue

        # Gather ingredients
        ingredients = get_ingredients_for_recipe(conn_btd, rid)
        ingredients_raw = json.dumps(ingredients)

        # Build raw_data_json with extra metadata
        raw_data = {
            'btd_recipe_id': rid,
            'meal_type': meal_type,
            'prep_time': prep_time,
            'cook_time': cook_time,
            'servings': servings,
            'difficulty': difficulty,
            'notes': notes,
            'description': description,
        }

        c_global.execute("""
            INSERT INTO recipes
            (country_id, source_id, title, instructions, ingredients_raw, source_url,
             source_name, license, language, cuisine_tag, raw_data_json, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            country_id, source_id, title,
            instructions or description,
            ingredients_raw,
            source_url,
            source,
            'Unknown',
            'en',
            cuisine_type,
            json.dumps(raw_data),
            datetime.now().isoformat()
        ))
        new_recipe_id = c_global.lastrowid
        imported_count += 1

        # Insert normalized ingredients
        seen_ingredients = set()
        for ing in ingredients:
            ing_name = ing.get('name') or ing.get('raw')
            if not ing_name:
                continue
            ingredient_id = get_or_create_ingredient(conn_global, ing_name)
            if not ingredient_id:
                continue
            # Deduplicate by composite key
            key = (new_recipe_id, ingredient_id, ing.get('raw'))
            if key in seen_ingredients:
                continue
            seen_ingredients.add(key)
            c_global.execute("""
                INSERT INTO recipe_ingredients (recipe_id, ingredient_id, quantity, unit, raw_text)
                VALUES (?, ?, ?, ?, ?)
            """, (
                new_recipe_id, ingredient_id,
                ing.get('quantity'), ing.get('unit'), ing.get('raw')
            ))

        # Stats
        c_global.execute("SELECT name FROM countries WHERE id = ?", (country_id,))
        cname = c_global.fetchone()[0]
        stats_by_country[cname] = stats_by_country.get(cname, 0) + 1

        if imported_count % 200 == 0:
            print(f"  ... imported {imported_count} so far")
            conn_global.commit()

    conn_global.commit()

    print(f"\n{'='*60}")
    print(f"Import complete!")
    print(f"  Imported: {imported_count}")
    print(f"  Unmapped (skipped): {unmapped_count}")
    print(f"  Duplicates (skipped): {dedup_count}")
    print(f"  Total processed: {len(recipes)}")
    print(f"\nTop countries:")
    for cname, count in sorted(stats_by_country.items(), key=lambda x: -x[1])[:15]:
        print(f"  {cname}: {count}")

    conn_btd.close()
    conn_global.close()
    return imported_count, unmapped_count, dedup_count


if __name__ == '__main__':
    import_btd_recipes()
