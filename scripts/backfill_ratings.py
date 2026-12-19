#!/usr/bin/env python3
"""Backfill ratings into recipes.db from the irkaal Food.com Recipes and Reviews dataset.

Source: https://www.kaggle.com/datasets/irkaal/foodcom-recipes-and-reviews (CC0-1.0)

Expected on disk (download once, note: the CLI delivers a zip wrapper that must be
unpacked to reveal the real recipes.parquet):
    kaggle datasets download -d irkaal/foodcom-recipes-and-reviews \
        -f recipes.parquet -p raw_data/kaggle/irkaal_foodcom-recipes-and-reviews

What this does:
  * Reads RecipeId -> (AggregatedRating, ReviewCount) from recipes.parquet.
  * Adds `rating REAL` and `rating_count INTEGER` columns to recipes if missing.
  * Matches existing rows whose source_url is a food.com recipe URL by the trailing
    numeric recipe id (e.g. .../beef-pinwheels-128775 -> 128775), then applies
    rating / rating_count.
  * Registers the source in data_sources and logs the run in import_logs.

Idempotent: re-running re-applies current ratings; no duplicate rows are created.
Duplicate DB rows (RecipeNLG / over-2m / foodcom imports of the same underlying
recipe) each get the rating, since they are distinct rows by design.

Requires: pyarrow (parquet reading only).

Usage:
    python3 scripts/backfill_ratings.py [--dry-run] [--db PATH]
"""
import argparse
import os
import re
import sqlite3
import sys

try:
    import pyarrow.parquet as pq
except ImportError:
    sys.exit("pyarrow is required for parquet reading: python3 -m pip install --user pyarrow")

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.environ.get("OPEN_GLOBAL_RECIPES_DB", os.path.join(BASE, "recipes.db"))
PARQUET = os.path.join(
    BASE, "raw_data", "kaggle", "irkaal_foodcom-recipes-and-reviews", "recipes.parquet"
)
SOURCE_NAME = "Food.com Ratings (irkaal foodcom-recipes-and-reviews, Kaggle)"
SOURCE_URL = "https://www.kaggle.com/datasets/irkaal/foodcom-recipes-and-reviews"
SOURCE_LICENSE = "CC0-1.0"

TRAILING_ID = re.compile(r"-(\d+)$")
PURE_ID = re.compile(r"(\d+)$")


def load_ratings(path):
    """Return {recipe_id: (rating, review_count)} for rows that have a rating."""
    ratings = {}
    pf = pq.ParquetFile(path)
    total = 0
    for rg in range(pf.num_row_groups):
        t = pf.read_row_group(rg, columns=["RecipeId", "AggregatedRating", "ReviewCount"])
        for rid, rating, rc in zip(
            t.column("RecipeId").to_pylist(),
            t.column("AggregatedRating").to_pylist(),
            t.column("ReviewCount").to_pylist(),
        ):
            total += 1
            if rid is None or rating is None:
                continue
            ratings[int(rid)] = (float(rating), int(rc) if rc is not None else None)
    print(f"Loaded {len(ratings):,} rated recipes out of {total:,} rows from {os.path.basename(path)}")
    return ratings


def extract_foodcom_id(url):
    """Pull the trailing numeric food.com recipe id out of a recipe URL."""
    if not url or "food.com/recipe/" not in url.lower():
        return None
    path = url.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    m = TRAILING_ID.search(path) or PURE_ID.search(path)
    return int(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="count matches, write nothing")
    ap.add_argument("--db", default=DEFAULT_DB, help="path to recipes.db")
    args = ap.parse_args()

    if not os.path.exists(PARQUET):
        sys.exit(f"Parquet not found: {PARQUET}\nDownload it first (see module docstring).")
    if not os.path.exists(args.db):
        sys.exit(f"Database not found: {args.db}")

    ratings = load_ratings(PARQUET)
    con = sqlite3.connect(args.db)
    con.execute("PRAGMA journal_mode=WAL")

    cols = [r[1] for r in con.execute("PRAGMA table_info(recipes)")]
    if "rating" not in cols or "rating_count" not in cols:
        if args.dry_run:
            print(f"[dry-run] would add columns rating/rating_count to recipes")
        else:
            if "rating" not in cols:
                con.execute("ALTER TABLE recipes ADD COLUMN rating REAL")
            if "rating_count" not in cols:
                con.execute("ALTER TABLE recipes ADD COLUMN rating_count INTEGER")
            con.commit()
            print("Added rating REAL and rating_count INTEGER columns to recipes")

    matched = 0
    unmatched_no_id = 0
    unmatched_not_in_source = 0
    scanned = 0
    samples = []
    updates = []

    cur = con.execute(
        "SELECT id, title, source_url FROM recipes WHERE source_url LIKE '%food.com/recipe/%'"
    )
    while True:
        rows = cur.fetchmany(50_000)
        if not rows:
            break
        batch = []
        for rid, title, url in rows:
            scanned += 1
            fid = extract_foodcom_id(url)
            if fid is None:
                unmatched_no_id += 1
                continue
            hit = ratings.get(fid)
            if hit is None:
                unmatched_not_in_source += 1
                continue
            matched += 1
            batch.append((hit[0], hit[1], rid))
            if len(samples) < 5:
                samples.append(f"  {title!r} <- id {fid}: rating {hit[0]} ({hit[1]} reviews)")
        if batch and not args.dry_run:
            con.executemany(
                "UPDATE recipes SET rating = ?, rating_count = ? WHERE id = ?", batch
            )
            updates.extend(batch)
        if scanned % 250_000 == 0:
            print(f"  scanned {scanned:,} food.com rows, {matched:,} rated so far...")

    if args.dry_run:
        print(f"[dry-run] scanned {scanned:,} food.com rows")
        print(f"[dry-run] would apply ratings to {matched:,} rows")
        print(f"[dry-run] unmatched: {unmatched_no_id:,} without id, {unmatched_not_in_source:,} id not in dataset")
        print("[dry-run] sample matches:")
        print("\n".join(samples))
        con.close()
        return

    # Provenance: register the source if new, then log the run.
    src_id = con.execute("SELECT id FROM data_sources WHERE name = ?", (SOURCE_NAME,)).fetchone()
    if src_id:
        src_id = src_id[0]
        con.execute(
            "UPDATE data_sources SET total_records = ?, license = ? WHERE id = ?",
            (len(ratings), SOURCE_LICENSE, src_id),
        )
    else:
        cur2 = con.execute(
            "INSERT INTO data_sources (name, url, license, description, total_records, format)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (
                SOURCE_NAME,
                SOURCE_URL,
                SOURCE_LICENSE,
                "Ratings backfill: AggregatedRating + ReviewCount applied to existing "
                "food.com recipes matched by numeric recipe id parsed from source_url",
                len(ratings),
                "parquet",
            ),
        )
        src_id = cur2.lastrowid
    con.execute(
        "INSERT INTO import_logs (source_id, records_imported, records_skipped, errors)"
        " VALUES (?, ?, ?, ?)",
        (
            src_id,
            matched,
            unmatched_no_id + unmatched_not_in_source,
            f"Backfill from recipes.parquet: {scanned:,} food.com rows scanned; "
            f"{unmatched_no_id:,} without parseable id, {unmatched_not_in_source:,} not in dataset",
        ),
    )
    con.commit()
    con.close()

    print(f"Scanned {scanned:,} food.com rows")
    print(f"Applied ratings to {matched:,} recipe rows")
    print(f"Skipped: {unmatched_no_id:,} without parseable id, {unmatched_not_in_source:,} not in dataset")
    print("\n".join(samples))


if __name__ == "__main__":
    main()
