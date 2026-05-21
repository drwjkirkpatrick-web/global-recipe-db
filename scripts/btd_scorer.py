#!/usr/bin/env python3
"""
btd_scorer.py
Blood Type Diet compatibility scorer for the global recipe database.

Connects to the global recipes.db and the BTD btdiet.db, parses raw ingredient
strings, matches each to canonical foods in the BTD database, and writes
per-recipe, per-blood-type compatibility scores into recipe_btd_scores.

Usage:
    python3 btd_scorer.py --init          # Add recipe_btd_scores table
    python3 btd_scorer.py --batch 1000    # Score first 1000 unprocessed recipes
    python3 btd_scorer.py --recipe 42 --bt O  # Score single recipe for single blood type
    python3 btd_scorer.py --backfill      # Score ALL unprocessed recipes (may take hours)
    python3 btd_scorer.py --stats         # Show scoring coverage stats
"""
import sqlite3
import os
import re
import json
import argparse
from pathlib import Path

GR_DB = Path("~/projects/global-recipe-db/recipes.db").expanduser()
BTD_DB = Path("~/.hermes/skills/blood-type-diet/data/btdiet.db").expanduser()

STOPWORDS = {
    "and", "the", "with", "finely", "chopped", "minced", "sliced", "diced",
    "fresh", "dried", "canned", "ground", "powdered", "whole", "small",
    "large", "medium", "pound", "pounds", "ounce", "ounces", "cup", "cups",
    "tablespoon", "tablespoons", "teaspoon", "teaspoons", "ml", "g", "kg",
    "pieces", "sticks", "cloves", "sprigs", "leaves", "bunch", "optional",
    "garnish", "to", "taste", "or", "as", "needed", "about", "approximately",
    "plus", "more", "thinly", "thickly", "roughly", "coarsely", "drained",
    "rinsed", "peeled", "seeded", "cored", "boneless", "skinless",
    "cooked", "raw", "frozen", "thawed", "pitted", "halved", "quartered",
}

EXTRACT_RE = re.compile(
    r'(?i)\b(\d+\/\d+|\d+\.\d+|\d+\s*[½¼¾⅓⅔⅛⅜⅝⅞])?\s*'
    r'(oz\b|ounces?|ounces|pounds?|lb\b|cups?|tbsps?|tablespoons?|tsps?|teaspoons?|ml|g|kg|kg)\.?\s*'
    r'(.+)'
)


def _canonicalize(name: str) -> str:
    """Lowercase, strip quantities/units, collapse whitespace."""
    name = name.strip().lower()
    # Strip leading numbers / fractions
    name = re.sub(r'^[\d\s½¼¾⅓⅔⅛⅜⅝⅞\u00bd\u00bc\u00be\u2153\u2154\u215b\u215c\u215d\u215e./-]+', '', name)
    # Strip common units
    name = re.sub(r'^(oz|ounces?|pounds?|lbs?|cups?|tbsps?|tablespoons?|tsps?|teaspoons?|ml|g|kg|pkg|pkgs|packages?|cans?|bottles?|jars?)s?\b\.?\s*', '', name)
    # Remove parenthetical descriptions
    name = re.sub(r'\([^)]*\)', '', name)
    # Collapse whitespace
    name = re.sub(r'\s+', ' ', name).strip()
    return name


def _extract_food_candidates(raw: str) -> list[str]:
    """Generate ordered candidate food names from a raw ingredient string."""
    clean = _canonicalize(raw)
    words = [w for w in clean.split() if w and w not in STOPWORDS]
    candidates = []
    # Longest phrases first
    for wlen in range(len(words), 0, -1):
        for start in range(len(words) - wlen + 1):
            phrase = " ".join(words[start:start + wlen])
            if len(phrase) >= 2:
                candidates.append(phrase)
    # Also add original cleaned text
    if clean:
        candidates.append(clean)
    return candidates


def load_btd_index(bt_conn):
    """Load a fast lookup index from the BTD database."""
    cur = bt_conn.cursor()
    cur.execute("""
        SELECT f.id, f.canonical_name, f.contains_gluten, f.contains_oats, f.is_dairy,
               r.blood_type, r.secretor_status, r.rating, r.frequency
        FROM foods f
        JOIN ratings r ON f.id = r.food_id
    """)
    rows = cur.fetchall()
    food_meta = {}      # food_id -> dict
    ratings_lookup = {} # (food_id, bt, sec) -> dict
    for row in rows:
        fid, cname, gl, oats, dairy, bt, sec, rating, freq = row
        if fid not in food_meta:
            food_meta[fid] = {
                "canonical_name": cname,
                "gluten": bool(gl),
                "oats": bool(oats),
                "dairy": bool(dairy),
            }
        food_meta[fid].setdefault(bt, {})[sec] = {"rating": rating, "frequency": freq}
        ratings_lookup[(fid, bt, sec)] = {"rating": rating, "frequency": freq}

    # Alias index
    cur.execute("SELECT food_id, alias FROM food_aliases")
    alias_lookup = {}   # alias -> food_id
    for food_id, alias in cur.fetchall():
        alias_lower = alias.lower()
        alias_lookup[alias_lower] = food_id
        # Also index without commas
        alias_lookup[alias_lower.replace(',', '')] = food_id

    # Canonical name index
    canonical_lookup = {}
    for fid, meta in food_meta.items():
        cname = meta["canonical_name"].lower()
        canonical_lookup[cname] = fid
        canonical_lookup[cname.replace(',', '')] = fid

    return food_meta, canonical_lookup, alias_lookup, ratings_lookup


def match_ingredient(raw: str, canonical_lookup: dict, alias_lookup: dict, fid_to_name: dict) -> tuple[int | None, str]:
    """
    Match an ingredient string to a BTD food_id.
    Returns (food_id, matched_name) or (None, None) on no match.
    """
    candidates = _extract_food_candidates(raw)

    # Pass 1: exact alias match (highest confidence)
    for cand in candidates:
        if cand in alias_lookup:
            fid = alias_lookup[cand]
            return fid, fid_to_name.get(fid, cand)

    # Pass 2: exact canonical match
    for cand in candidates:
        if cand in canonical_lookup:
            fid = canonical_lookup[cand]
            return fid, fid_to_name.get(fid, cand)

    # Pass 3: token overlap scoring with length bonus
    best_fid = None
    best_score = 0
    # Build token set from ALL candidate phrases (aggregate)
    all_tokens = set()
    for cand in candidates:
        all_tokens |= set(cand.split())

    for cname, fid in canonical_lookup.items():
        c_tokens = set(cname.split())
        overlap = len(all_tokens & c_tokens)
        # Length bonus: prefer longer matched canonical names
        length_bonus = len(c_tokens) * 0.1
        # Require at least 1 token overlap
        if overlap == 0:
            continue
        score = overlap + length_bonus
        # Penalize if the match is only a substring but shares no full words
        substring_only = True
        for ct in c_tokens:
            if ct in all_tokens:
                substring_only = False
                break
        if substring_only:
            score -= 2.0
        if score > best_score:
            best_score = score
            best_fid = fid

    if best_fid and best_score >= 1:
        cname = fid_to_name.get(best_fid, "?")
        return best_fid, cname

    return None, None


def compute_score(beneficial: int, neutral: int, avoid: int, untagged: int) -> dict:
    """Same scoring algorithm as BTD skill."""
    total = beneficial + neutral + avoid + untagged
    if total == 0:
        return {"score": 0, "verdict": "unscored"}
    score = int(((beneficial * 2 + neutral * 1 + avoid * -2 + untagged * 0) / max(total, 1) + 2) / 4 * 100)
    score = max(0, min(100, score))

    if avoid > 0:
        verdict = "red"
    elif beneficial >= neutral and untagged <= 1:
        verdict = "green"
    elif avoid == 0:
        verdict = "yellow"
    else:
        verdict = "mixed"

    return {"score": score, "verdict": verdict}


def score_recipe(gr_conn, bt_conn, recipe_id: int, bt_data: dict, blood_types=None, secretor="secretor"):
    """
    Score a single recipe for all (or specified) blood types.
    bt_data = (food_meta, canonical_lookup, alias_lookup, ratings_lookup)
    """
    food_meta, canonical_lookup, alias_lookup, ratings_lookup = bt_data
    gr_cur = gr_conn.cursor()
    gr_cur.execute("SELECT ingredients_raw FROM recipes WHERE id=?", (recipe_id,))
    row = gr_cur.fetchone()
    if not row or not row[0]:
        return []

    try:
        raw_ings = json.loads(row[0])
    except json.JSONDecodeError:
        return []

    # Handle both string arrays and object arrays
    ingredient_strings = []
    if raw_ings:
        if isinstance(raw_ings[0], str):
            ingredient_strings = raw_ings
        else:
            ingredient_strings = [item.get("name", item.get("raw", str(item))) for item in raw_ings]

    # Match each ingredient
    matched = []   # list of (raw_text, food_id, matched_name)
    fid_to_name = {fid: meta["canonical_name"] for fid, meta in food_meta.items()}
    for raw in ingredient_strings:
        fid, matched_name = match_ingredient(raw, canonical_lookup, alias_lookup, fid_to_name)
        matched.append((raw, fid, matched_name))

    bts = blood_types or ["A", "B", "AB", "O"]
    results = []

    for bt in bts:
        ben = neutral = avoid = untagged = 0
        gluten_conflict = oat_conflict = dairy_conflict = False
        details = []  # per-ingredient results

        for raw, fid, mname in matched:
            if fid is None:
                untagged += 1
                details.append({"raw": raw, "food": None, "rating": "untagged"})
                continue

            meta = food_meta.get(fid, {})
            rating_info = meta.get(bt, {}).get(secretor, {})
            rating = rating_info.get("rating", "untagged")
            freq = rating_info.get("frequency", "occasional")

            # dietary conflict detection
            if meta.get("gluten"):
                gluten_conflict = True
            if meta.get("oats"):
                oat_conflict = True
            if meta.get("dairy"):
                dairy_conflict = True

            if rating == "beneficial":
                ben += 1
            elif rating == "neutral":
                neutral += 1
            elif rating == "avoid":
                avoid += 1
            else:
                untagged += 1
            details.append({"raw": raw, "food": meta.get("canonical_name", mname), "rating": rating, "freq": freq})

        total = ben + neutral + avoid + untagged
        sc = compute_score(ben, neutral, avoid, untagged)
        score_val = sc["score"]
        verdict = sc["verdict"]

        # Adjust verdict for dietary conflicts
        if gluten_conflict or oat_conflict or dairy_conflict:
            if verdict == "green":
                verdict = "yellow"

        results.append({
            "recipe_id": recipe_id,
            "blood_type": bt,
            "secretor_status": secretor,
            "score": score_val,
            "beneficial_count": ben,
            "neutral_count": neutral,
            "avoid_count": avoid,
            "untagged_count": untagged,
            "gluten_conflict": int(gluten_conflict),
            "oat_conflict": int(oat_conflict),
            "dairy_conflict": int(dairy_conflict),
            "verdict": verdict,
            "details": details,
        })

    return results


def init_table(gr_conn):
    """Add the recipe_btd_scores table if missing."""
    gr_cur = gr_conn.cursor()
    gr_cur.execute("""
        CREATE TABLE IF NOT EXISTS recipe_btd_scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
            blood_type TEXT NOT NULL CHECK(blood_type IN ('A','B','AB','O')),
            secretor_status TEXT DEFAULT 'secretor' CHECK(secretor_status IN ('secretor','non_secretor')),
            score INTEGER,
            beneficial_count INTEGER DEFAULT 0,
            neutral_count INTEGER DEFAULT 0,
            avoid_count INTEGER DEFAULT 0,
            untagged_count INTEGER DEFAULT 0,
            gluten_conflict BOOLEAN DEFAULT 0,
            oat_conflict BOOLEAN DEFAULT 0,
            dairy_conflict BOOLEAN DEFAULT 0,
            verdict TEXT,
            computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(recipe_id, blood_type, secretor_status)
        )
    """)
    gr_cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_btd_scores_recipe ON recipe_btd_scores(recipe_id)
    """)
    gr_cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_btd_scores_query ON recipe_btd_scores(blood_type, verdict, score)
    """)
    gr_conn.commit()
    print("recipe_btd_scores table initialized.")


def insert_scores(gr_conn, scores: list[dict]):
    """Insert or replace a list of score result dicts into the DB."""
    if not scores:
        return
    gr_cur = gr_conn.cursor()
    rows = []
    for sc in scores:
        rows.append((
            sc["recipe_id"], sc["blood_type"], sc["secretor_status"],
            sc["score"], sc["beneficial_count"], sc["neutral_count"],
            sc["avoid_count"], sc["untagged_count"],
            sc["gluten_conflict"], sc["oat_conflict"], sc["dairy_conflict"],
            sc["verdict"]
        ))
    gr_cur.executemany("""
        INSERT OR REPLACE INTO recipe_btd_scores
        (recipe_id, blood_type, secretor_status, score, beneficial_count, neutral_count,
         avoid_count, untagged_count, gluten_conflict, oat_conflict, dairy_conflict, verdict)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    gr_conn.commit()


def unprocessed_recipes(gr_conn, limit=1000):
    """Return recipe IDs that have no BTD scores yet."""
    gr_cur = gr_conn.cursor()
    gr_cur.execute("""
        SELECT r.id FROM recipes r
        WHERE r.ingredients_raw IS NOT NULL
          AND r.id NOT IN (SELECT DISTINCT recipe_id FROM recipe_btd_scores)
        LIMIT ?
    """, (limit,))
    return [r[0] for r in gr_cur.fetchall()]


def show_stats(gr_conn, bt_conn):
    """Print scoring coverage statistics."""
    gr_cur = gr_conn.cursor()
    gr_cur.execute("SELECT COUNT(*) FROM recipes WHERE ingredients_raw IS NOT NULL")
    total_with_ings = gr_cur.fetchone()[0]
    gr_cur.execute("SELECT COUNT(DISTINCT recipe_id) FROM recipe_btd_scores")
    scored = gr_cur.fetchone()[0]
    gr_cur.execute("""
        SELECT blood_type, verdict, COUNT(*) FROM recipe_btd_scores
        GROUP BY blood_type, verdict
        ORDER BY blood_type, verdict
    """)
    breakdown = gr_cur.fetchall()

    print(f"{'='*50}")
    print(f"Global Recipe DB BTD Scoring Stats")
    print(f"{'='*50}")
    print(f"Recipes with ingredients: {total_with_ings}")
    print(f"Recipes scored (any blood type): {scored}")
    print(f"Coverage: {scored/total_with_ings*100:.1f}%")
    print()
    print("Score breakdown by blood type:")
    for bt, verdict, cnt in breakdown:
        print(f"  {bt}: {verdict} -> {cnt}")


def main():
    parser = argparse.ArgumentParser(description="BTD scorer for global recipe DB")
    parser.add_argument("--init", action="store_true", help="Initialize recipe_btd_scores table")
    parser.add_argument("--batch", type=int, default=0, metavar="N", help="Score N unprocessed recipes")
    parser.add_argument("--backfill", action="store_true", help="Score ALL unprocessed recipes")
    parser.add_argument("--recipe", type=int, metavar="ID", help="Score a single recipe ID")
    parser.add_argument("--bt", nargs="+", choices=["A","B","AB","O"], help="Blood types to score (default all)")
    parser.add_argument("--secretor", default="secretor", choices=["secretor","non_secretor"])
    parser.add_argument("--stats", action="store_true", help="Show coverage stats")
    parser.add_argument("--verbose", action="store_true", help="Show per-ingredient detail")
    args = parser.parse_args()

    gr_conn = sqlite3.connect(GR_DB)
    gr_conn.row_factory = sqlite3.Row

    if args.init:
        init_table(gr_conn)
        gr_conn.close()
        return

    bt_conn = sqlite3.connect(BTD_DB)
    bt_conn.row_factory = sqlite3.Row
    bt_data = load_btd_index(bt_conn)

    if args.stats:
        show_stats(gr_conn, bt_conn)
        gr_conn.close()
        bt_conn.close()
        return

    if args.recipe:
        scores = score_recipe(gr_conn, bt_conn, args.recipe, bt_data, args.bt, args.secretor)
        for sc in scores:
            print(f"\nRecipe {sc['recipe_id']} | Blood Type {sc['blood_type']} | Score: {sc['score']}/100 | Verdict: {sc['verdict']}")
            print(f"  Beneficial: {sc['beneficial_count']} | Neutral: {sc['neutral_count']} | Avoid: {sc['avoid_count']} | Untagged: {sc['untagged_count']}")
            if args.verbose:
                for d in sc["details"]:
                    status = d.get("rating", "untagged")
                    food = d.get("food", "?")
                    print(f"    [{status:10}] {d['raw'][:60]} → {food}")
        insert_scores(gr_conn, scores)
    elif args.batch or args.backfill:
        limit = 1000000 if args.backfill else args.batch
        to_process = unprocessed_recipes(gr_conn, limit)
        if not to_process:
            print("No unprocessed recipes found.")
            gr_conn.close()
            bt_conn.close()
            return

        total = len(to_process)
        processed = 0
        inserted = 0
        for rid in to_process:
            scores = score_recipe(gr_conn, bt_conn, rid, bt_data, args.bt, args.secretor)
            insert_scores(gr_conn, scores)
            processed += 1
            inserted += len(scores)
            if processed % 100 == 0 or processed == total:
                print(f"  Processed {processed}/{total} recipes, inserted {inserted} score rows")
        print(f"\nDone. Processed {processed} recipes, inserted {inserted} rows.")
    else:
        parser.print_help()

    gr_conn.close()
    bt_conn.close()


if __name__ == "__main__":
    main()
