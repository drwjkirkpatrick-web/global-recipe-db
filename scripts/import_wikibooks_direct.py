#!/usr/bin/env python3
"""
Bulk import Wikibooks recipes into global-recipe-db.
Uses direct HTTP requests (urllib) instead of hermes_tools so it runs standalone.
"""
import sqlite3
import json
import urllib.request
import time
import re

DB_PATH = "/home/walker/projects/global-recipe-db/recipes.db"

def wikibooks_url(title):
    import urllib.parse
    safe = title.replace(' ', '_')
    safe = safe.replace("'", '%27')
    return f"https://en.wikibooks.org/wiki/Cookbook:{safe}"

def fetch_page(url, retries=2):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; recipe-bot/1.0)'})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode('utf-8')
        except Exception as e:
            if attempt == retries:
                return None
            time.sleep(2)
    return None

def html_to_text(html):
    """Basic HTML to markdown-like text extraction."""
    text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.S)
    text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.S)
    # Decode common entities
    text = text.replace('&nbsp;', ' ').replace('&mdash;', '—').replace('&ndash;', '–')
    text = text.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
    text = text.replace('&#39;', "'").replace('&#8217;', "'").replace('&#8220;', '"').replace('&#8221;', '"')
    # Strip tags
    text = re.sub(r'<[^>]+>', '', text)
    # Collapse whitespace
    lines = [l.strip() for l in text.split('\n')]
    return '\n'.join(line for line in lines if line)

def parse_recipe(html_text, url):
    md = html_to_text(html_text)
    lines = md.split('\n')
    title = "Unknown"
    ingredients = []
    instructions = []
    
    in_ingredients = False
    in_procedure = False
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Detect title from # header (or page title from <h1>)
        if line.startswith('# '):
            title = line[2:].strip()
            continue
        if line.startswith('## '):
            section = line[3:].lower()
            if 'ingredient' in section:
                in_ingredients = True
                in_procedure = False
                continue
            if any(x in section for x in ['procedure', 'preparation', 'instructions', 'directions', 'method']):
                in_procedure = True
                in_ingredients = False
                continue
            in_ingredients = False
            in_procedure = False
            continue
        
        if in_ingredients:
            clean = line.lstrip('-*•\t ')
            clean = clean.replace('**', '').replace('*', '')
            if clean and len(clean) > 2:
                ingredients.append(clean)
            continue
        
        if in_procedure:
            clean = line.lstrip('-*•\t ')
            clean = clean.replace('**', '').replace('*', '')
            if clean and len(clean) > 2:
                instructions.append(clean)
            continue
    
    if not instructions:
        # Look for numbered steps
        steps = re.findall(r'\n?\d+\.[\s\t]+(.+)', md)
        if steps:
            instructions = steps
    
    # Try to extract title from page if we haven't
    if title == "Unknown":
        for line in lines:
            if 'cookbook' in line.lower() and ':' in line:
                title = line.split(':')[-1].strip()
                break
            if len(line) < 100 and line and not line.startswith('#'):
                title = line
                break
    
    if not instructions and not ingredients:
        return None
    
    return {
        'title': title,
        'ingredients_raw': json.dumps(ingredients),
        'instructions': '\n'.join(instructions) if instructions else '',
        'source_url': url,
        'source_name': 'Wikibooks Cookbook',
        'license': 'CC BY-SA',
        'language': 'en'
    }

def import_recipe(conn, recipe_data, country_id, source_id=2):
    c = conn.cursor()
    c.execute("""
        INSERT INTO recipes (country_id, source_id, title, instructions, ingredients_raw, source_url, source_name, license, language, imported_at, raw_data_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), ?)
    """, (
        country_id, source_id, recipe_data['title'], recipe_data['instructions'],
        recipe_data['ingredients_raw'], recipe_data['source_url'], recipe_data['source_name'],
        recipe_data['license'], recipe_data['language'],
        json.dumps(recipe_data)
    ))
    return c.lastrowid

RECIPE_MAP = {
    # NIGERIA (128)
    "Nigerian achi soup": 128,
    "Nigerian Atama Abak soup": 128,
    "Nigerian Ayan Ekpang": 128,
    "Nigerian beans and plantain": 128,
    "Nigerian Boiled plantain and fish sauce": 128,
    "Nigerian Boiled plantain and vegetable sauce": 128,
    "Nigerian Boiled yam and Uyayak pepper soup": 128,
    "Nigerian Dry Atama and okra soup": 128,
    "Nigerian Dry fish stew": 128,
    "Nigerian Editan Soup": 128,
    "Nigerian Efere Nsana": 128,
    "Nigerian Egg and okra soup": 128,
    "Nigerian melon and bitter leaf soup": 128,
    "Nigerian plantain porridge": 128,
    "Nigerian Roasted Yam and red oil sauce": 128,
    "Nigerian waterleaf soup": 128,

    # ETHIOPIA (58)
    "Yataklete Kilkil": 58,
    "Yemiser Selatta": 58,
    "Yetakelt Alicha": 58,
    "Yetsom Beyaynetu": 58,
    "Yetsom Shiro": 58,
    "Zilzil Tibs": 58,

    # KENYA (88)
    "Chapati": 88,
    "Sukuma Wiki": 88,
    "Mishkaki": 88,
    "Sweet Potato Soup": 88,

    # TANZANIA (171)
    "Ugali": 171,
    "East African Beef Pilaf": 171,

    # GHANA (66)
    "Waakyne": 66,

    # SENEGAL (152)
    "Yassa Poulet": 152,
    "Thiebou Yapp": 152,

    # SOUTH AFRICA (161)
    "South African Curry and Rice": 161,
    "Peri-Peri Chicken": 161,

    # ZAMBIA (192)
    "Zambian Beans and Rice": 192,
    "Zambian Tomato and Onion Salad": 192,
    "Zambian Vegetable Stir-Fry": 192,

    # ZIMBABWE (193)
    "Zitumbuwa": 193,

    # MALAWI (106)
    "Vitumbua": 106,
    "Nsima": 106,

    # GAMBIA (65)
    "Wonjo Bissap": 65,

    # EGYPT (57)
    "Umm Ali": 57,

    # COTE D'IVOIRE (47)
    "Kedjenou Chicken": 47,
    "Ivorian Grilled Chicken": 47,
    "Poisson Braise": 47,

    # ANGOLA (5)
    "Moambe": 5,
    "Funje": 5,

    # LIBERIA (100)
    "Damoda": 100,
    "Fumbua": 100,

    # WEST AFRICA / GENERAL
    "African Cabbage Stew": 65,
    "Maffé I": 65,
    "Maffé II": 65,
    "Maffé III": 65,
    "Kanda": 65,
    "N'gakasse": 65,
    "Palaver Sauce": 65,
    "Saka-Saka": 5,
    "Riz Gras": 65,
    "Ogolale": 65,
    "Sauce Feuilles": 5,
    "Sauce Gombo": 5,
    "Ngoundja": 5,
    "Chikwangue": 5,
    "Sosso-Ngondi": 5,
    "Wasawasa": 88,
    "Yam and Egg Sauce": 128,
    "Soup du Pecheur": 5,

    # SOMALIA (160)
    "M'batata": 160,

    # RWANDA (144)
    "Rwandan Pilau": 144,

    # ALGERIA (3)
    "Chorba": 3,

    # CARIBBEAN
    "Sancocho (Dominican Meat and Vegetable Soup)": 50,
    "Arroz con Gandules (Puerto Rican Rice and Pigeon Peas)": 50,
    "Arroz con Maiz (Rice with Corn)": 50,
    "Tembleque (Puerto Rican Coconut Pudding)": 50,
    "Mashed Plantains and Pork Rinds (Mofongo)": 50,
    "Doubles (Trinidadian Bread with Curried Chickpeas)": 176,
    "Kurma (Trinidadian Fried Dough in Syrup)": 176,
    "Macaroni Pie": 176,
    "Potato Samosas (Aloo Pies)": 176,
    "Shrimp Fritters (Accra)": 176,
    "Jamaican Banana Fritters": 84,
    "Callaloo (Caribbean Stewed Greens)": 84,
    "Rice an' Peas": 84,
    "Coconut Chicken": 15,
    "Hot Pepper Sauce": 15,
    "Chinese Chews (Nut and Date Bars)": 15,
    "Chicken and Corn Empanadas": 44,
}

def main():
    conn = sqlite3.connect(DB_PATH)
    imported = 0
    failed = []
    
    total = len(RECIPE_MAP)
    for idx, (title, country_id) in enumerate(RECIPE_MAP.items(), 1):
        url = wikibooks_url(title)
        print(f"[{idx}/{total}] {title} ...", end=' ')
        html = fetch_page(url)
        if html is None:
            print("FETCH FAIL")
            failed.append(f"{title}: fetch failed")
            continue
        
        parsed = parse_recipe(html, url)
        if not parsed or (not parsed['instructions'] and not parsed['ingredients_raw']):
            print("UNPARSEABLE")
            failed.append(f"{title}: unparseable")
            continue
        
        rid = import_recipe(conn, parsed, country_id)
        imported += 1
        print(f"OK (id={rid})")
        time.sleep(1.5)
    
    c = conn.cursor()
    c.execute("""
        INSERT INTO import_logs (source_id, records_imported, records_skipped, errors, run_at)
        VALUES (?, ?, ?, ?, datetime('now'))
    """, (2, imported, len(failed), json.dumps(failed)))
    
    conn.commit()
    conn.close()
    
    print(f"\nDone: {imported} imported, {len(failed)} failed")
    if failed:
        print("Failures:")
        for f in failed:
            print(f"  {f}")

if __name__ == '__main__':
    main()
