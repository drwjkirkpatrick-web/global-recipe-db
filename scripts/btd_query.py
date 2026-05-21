#!/usr/bin/env python3
"""
btd_query.py
Query the global recipe DB for BTD-scored recipes.

Usage:
    python3 btd_query.py green O --limit 20              # Green/good for Type O
    python3 btd_query.py red O --limit 20                # Red/avoid for Type O
    python3 btd_query.py yellow O --limit 20             # Yellow/neutral for Type O
    python3 btd_query.py any O --limit 20                # Any verdict, sorted by score
    python3 btd_query.py top O --limit 5 --with-recipe   # Top 5 greens with full recipe
    python3 btd_query.py any B --random --limit 3        # 3 random for Type B
"""
import sqlite3
import json
import argparse
from pathlib import Path

GR_DB = Path("~/projects/global-recipe-db/recipes.db").expanduser()


def query_recipes(bt, verdict, limit, random=False, with_recipe=False):
    conn = sqlite3.connect(GR_DB)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    base_sql = """
        SELECT r.id, r.title, r.instructions, r.ingredients_raw, r.cuisine_tag,
               rc.score, rc.beneficial_count, rc.neutral_count, rc.avoid_count,
               rc.untagged_count, rc.gluten_conflict, rc.dairy_conflict, rc.verdict
        FROM recipes r
        JOIN recipe_btd_scores rc ON r.id = rc.recipe_id
        WHERE rc.blood_type = ?
    """
    params = [bt]
    filters = []
    if verdict != "any":
        filters.append("rc.verdict = ?")
        params.append(verdict)

    if filters:
        base_sql += " AND " + " AND ".join(filters)

    base_sql += " ORDER BY " + ("RANDOM()" if random else "rc.score DESC")
    base_sql += " LIMIT ?"
    params.append(limit)

    c.execute(base_sql, tuple(params))
    rows = c.fetchall()

    for row in rows:
        print(f"\n{'='*50}")
        print(f"📋 {row['title']}")
        print(f"   Blood Type {bt} | Score: {row['score']}/100 | Verdict: {row['verdict'].upper()}")
        print(f"   ✅ Beneficial: {row['beneficial_count']} | 🟡 Neutral: {row['neutral_count']} | 🔴 Avoid: {row['avoid_count']} | ❓ Untagged: {row['untagged_count']}")
        if row['gluten_conflict']:
            print(f"   ⚠️ Contains gluten")
        if row['dairy_conflict']:
            print(f"   ⚠️ Contains dairy")
        if row['cuisine_tag']:
            print(f"   🌍 Cuisine: {row['cuisine_tag']}")

        if with_recipe:
            print("\n Ingredients:")
            try:
                ings = json.loads(row['ingredients_raw'] or '[]')
                for i, ing in enumerate(ings):
                    if isinstance(ing, str):
                        print(f"   - {ing}")
                    else:
                        print(f"   - {ing.get('name', ing.get('raw', str(ing)))}")
            except json.JSONDecodeError:
                print(f"   (Could not parse: {row['ingredients_raw'][:80]})")
            print(f"\n Instructions:\n{row['instructions'][:800] if row['instructions'] else '(none)'}")

    conn.close()
    if not rows:
        print(f"No recipes found matching {verdict} for Type {bt}.")


def main():
    parser = argparse.ArgumentParser(description="Query BTD-scored global recipes")
    parser.add_argument("verdict", choices=["green", "yellow", "red", "mixed", "any"],
                        help="Filter by verdict (or any)")
    parser.add_argument("blood_type", choices=["A", "B", "AB", "O"],
                        help="ABO blood type")
    parser.add_argument("--limit", type=int, default=10, help="Limit results (default 10)")
    parser.add_argument("--random", action="store_true", help="Random order instead of by score")
    parser.add_argument("--with-recipe", action="store_true", help="Show full ingredients + instructions")
    args = parser.parse_args()
    query_recipes(args.blood_type, args.verdict, args.limit, args.random, args.with_recipe)


if __name__ == "__main__":
    main()
