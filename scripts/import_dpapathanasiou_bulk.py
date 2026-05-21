#!/usr/bin/env python3
"""
Bulk import remaining dpapathanasiou recipes with keyword-based country inference.
"""

import sqlite3, json, os, re
from datetime import datetime
from collections import defaultdict

DB = "/home/walker/projects/global-recipe-db/recipes.db"
RAW = "/home/walker/projects/global-recipe-db/raw_data/dpapathanasiou-recipes"

def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # 1. Load countries
    c.execute("SELECT id, name, cuisine_keywords FROM countries")
    countries = {}
    keyword_map = {}
    for r in c.fetchall():
        countries[r["id"]] = {"name": r["name"], "keywords": []}
        kws = r["cuisine_keywords"] or ""
        keywords = [k.strip().lower() for k in kws.split(",") if k.strip()]
        keywords.append(r["name"].lower())
        countries[r["id"]]["keywords"] = keywords
        for kw in keywords:
            keyword_map.setdefault(kw, set()).add(r["id"])

    # Add manual aliases
    aliases = {
        "united states of america": ["american", "cajun", "southern", "tex-mex"],
        "russian federation": ["russian"],
        "korea, republic of": ["korean", "south korean"],
        "viet nam": ["vietnamese"],
        "cote d'ivoire": ["ivorian"],
        "lao people's democratic republic": ["laotian", "laos"],
        "syrian arab republic": ["syrian"],
        "cabo verde": ["cape verde", "cape verdean"],
        "burkina faso": ["burkinabe"],
        "north macedonia": ["macedonian"],
        "iran": ["persian", "iranian"],
        "china": ["chinese", "sichuan", "cantonese", "hunan"],
        "india": ["indian", "punjabi", "bengali", "tamil", "gujarati"],
        "japan": ["japanese", "sushi", "ramen"],
        "thailand": ["thai", "pad thai"],
        "mexico": ["mexican", "tex-mex", "enchilada", "taco", "burrito"],
        "greece": ["greek", "mediterranean"],
        "italy": ["italian", "pasta", "risotto", "tuscan", "sicilian"],
        "france": ["french"],
        "spain": ["spanish", "paella", "tapas"],
        "germany": ["german"],
        "morocco": ["moroccan", "tagine"],
        "lebanon": ["lebanese", "mezze"],
        "ethiopia": ["ethiopian", "injera"],
        "turkey": ["turkish", "kebab", "ottoman"],
        "brazil": ["brazilian"],
        "argentina": ["argentinian", "argentine"],
        "peru": ["peruvian"],
        "colombia": ["colombian"],
        "cuba": ["cuban"],
        "jamaica": ["jamaican", "jerk"],
        "nigeria": ["nigerian", "jollof"],
        "south africa": ["south african", "bobotie"],
        "egypt": ["egyptian"],
        "israel": ["israeli", "jewish"],
        "pakistan": ["pakistani", "karahi"],
        "bangladesh": ["bangladeshi", "bengali"],
        "sri lanka": ["sri lankan"],
        "nepal": ["nepalese", "nepali"],
        "myanmar": ["burmese", "myanmar"],
        "malaysia": ["malaysian"],
        "singapore": ["singaporean"],
        "indonesia": ["indonesian"],
        "philippines": ["filipino"],
        "viet nam": ["vietnamese", "pho", "banh mi"],
        "mongolia": ["mongolian"],
        "kazakhstan": ["kazakh"],
        "uzbekistan": ["uzbek"],
    }
    for country_name, extra_kws in aliases.items():
        for n, cid in [(r["name"].lower(), r["id"]) for r in c.execute("SELECT name, id FROM countries").fetchall()]:
            if country_name.lower() in n or n in country_name.lower():
                for kw in extra_kws:
                    keyword_map.setdefault(kw, set()).add(cid)
                break

    # Build keyword → cid mapping (single best match per keyword)
    keyword_to_cid = {}
    for kw, cids in keyword_map.items():
        if len(cids) == 1:
            keyword_to_cid[kw] = list(cids)[0]
        else:
            # Prefer exact country name match
            for cid in cids:
                if countries[cid]["name"].lower() == kw:
                    keyword_to_cid[kw] = cid
                    break
            else:
                # Arbitrary: pick first
                keyword_to_cid[kw] = list(cids)[0]

    # Pre-compile regexes
    patterns = {}
    for kw, cid in keyword_to_cid.items():
        if len(kw) >= 3:
            patterns.setdefault(cid, []).append(re.compile(r'\b' + re.escape(kw) + r'\b', re.I))

    # 2. Existing dedup set
    c.execute("SELECT title, source_url FROM recipes WHERE source_id = (SELECT id FROM data_sources WHERE name = 'dpapathanasiou/recipes')")
    existing = {(r["title"].lower().strip(), r["source_url"]) for r in c.fetchall()}
    print(f"Existing dpapathanasiou recipes: {len(existing)}")

    # 3. Get source_id
    c.execute("SELECT id FROM data_sources WHERE name = 'dpapathanasiou/recipes'")
    source_id = c.fetchone()["id"]

    # 4. Walk JSONs
    json_files = []
    for root, dirs, files in os.walk(RAW):
        for f in files:
            if f.endswith(".json"):
                json_files.append(os.path.join(root, f))
    print(f"Total JSON files: {len(json_files)}")

    # Default country: USA (most Allrecipes/Epicurious recipes are American)
    c.execute("SELECT id FROM countries WHERE name = 'United States of America'")
    usa_id = c.fetchone()["id"]

    imported = 0
    skipped = 0
    no_match = 0
    errors = []
    country_imports = defaultdict(int)
    batch = []

    BATCH_SIZE = 500

    def flush():
        nonlocal batch
        if not batch:
            return
        c.executemany("""
            INSERT INTO recipes (country_id, source_id, title, instructions, ingredients_raw,
                source_url, source_name, license, language, cuisine_tag, raw_data_json, imported_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
        batch = []

    processed = 0
    for jf in json_files:
        processed += 1
        try:
            with open(jf, 'r', encoding='utf-8') as fh:
                data = json.load(fh)
        except Exception as e:
            errors.append(f"JSON error: {jf}: {e}")
            continue

        title = data.get("title", "").strip()
        url = data.get("url", "").strip()
        if not title:
            continue
        if (title.lower(), url) in existing:
            skipped += 1
            continue

        # Country inference
        text = f"{title} {', '.join(data.get('tags', []))}"
        cid = None
        best_score = 0
        for country_id, pats in patterns.items():
            score = sum(1 for p in pats if p.search(text))
            if score > best_score:
                best_score = score
                cid = country_id

        if cid is None:
            cid = usa_id  # fallback
            no_match += 1

        ingredients = data.get("ingredients", [])
        directions = data.get("directions", [])
        instructions = "\n\n".join(directions) if isinstance(directions, list) else str(directions)

        if not ingredients or not instructions:
            skipped += 1
            continue

        raw_json = json.dumps(data)
        batch.append((
            cid, source_id, title, instructions, json.dumps(ingredients),
            url, data.get("source", "dpapathanasiou/recipes"), "MIT", "en", "",
            raw_json, datetime.now().isoformat()
        ))

        existing.add((title.lower(), url))
        imported += 1
        country_imports[cid] += 1

        if len(batch) >= BATCH_SIZE:
            flush()
            print(f"  Processed {processed}, imported {imported}, skipped {skipped}, no_match {no_match}")

    flush()

    # Update source count
    c.execute("SELECT COUNT(*) FROM recipes WHERE source_id = ?", (source_id,))
    total_records = c.fetchone()[0]
    c.execute("UPDATE data_sources SET total_records = ? WHERE id = ?", (total_records, source_id))

    # Log
    c.execute("""
        INSERT INTO import_logs (source_id, run_at, records_imported, records_skipped, errors)
        VALUES (?, ?, ?, ?, ?)
    """, (source_id, datetime.now().isoformat(), imported, skipped,
          json.dumps(errors[:50]) if errors else None))

    conn.commit()
    conn.close()

    print(f"\n=== DONE ===")
    print(f"Imported: {imported}")
    print(f"Skipped (dup/empty): {skipped}")
    print(f"Fallback to USA: {no_match}")
    print(f"Errors: {len(errors)}")
    print(f"\nTop 20 countries by new imports:")
    for cid, cnt in sorted(country_imports.items(), key=lambda x: -x[1])[:20]:
        print(f"  {countries[cid]['name']}: {cnt}")

if __name__ == "__main__":
    main()
