#!/usr/bin/env python3
"""
Bridge between the global recipe database and the grounded-citations ledger.

Loads recipe source URLs from recipes.db into the citation ledger managed by
the grounded-citations skill (scripts/sources.py), producing a JSON mapping
{recipe_id: citation_id} that export scripts use to add inline [n] citations
to PDF and markdown recipe books.

Usage:
  # Load all sources for a specific country into the ledger
  python recipe_citations.py --country "Thailand" --output thai_citations.json

  # Load sources for specific recipe IDs
  python recipe_citations.py --recipe-ids 42,100,200 --output subset.json

  # Load all sources for the entire database (may take a minute for 75K recipes)
  python recipe_citations.py --all --output full_citations.json

  # Reset the ledger first, then load (useful for a clean export run)
  python recipe_citations.py --country "Greece" --reset-ledger --output greek_citations.json

  # Show citation coverage stats for the current DB
  python recipe_citations.py --stats

The output JSON file has the shape:
  {
    "ledger_path": "/home/walker/.hermes/cache/citations/ledger.json",
    "total_recipes": 150,
    "recipes_with_url": 145,
    "recipes_without_url": 5,
    "mapping": {"42": 1, "100": 2, "200": 3}
  }

Environment variables:
  OPEN_GLOBAL_RECIPES_DB   Path to recipes.db (default: ~/projects/global-recipe-db/recipes.db)
  HERMES_CITATION_LEDGER   Path to the citation ledger (default: $HERMES_HOME/cache/citations/ledger.json)

Dependencies:
  - The grounded-citations skill's sources.py script (path auto-detected)
  - Standard library only (sqlite3, json, subprocess, argparse)
"""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

# --- Path resolution --------------------------------------------------------

DB_PATH = Path(os.environ.get(
    "OPEN_GLOBAL_RECIPES_DB",
    os.path.expanduser("~/projects/global-recipe-db/recipes.db")
))

# Auto-detect the sources.py script from the grounded-citations skill
_SOURCES_PY_CANDIDATES = [
    os.path.expanduser("~/.hermes/skills/research/grounded-citations/scripts/sources.py"),
    # Allow override via environment variable
    os.environ.get("GROUNDED_CITATIONS_SOURCES_PY", ""),
]

def find_sources_py() -> Path:
    """Locate the grounded-citations sources.py script."""
    for candidate in _SOURCES_PY_CANDIDATES:
        if candidate and Path(candidate).exists():
            return Path(candidate)
    # Try to find it via a broader search
    skills_dir = Path(os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))) / "skills"
    if skills_dir.exists():
        for p in skills_dir.rglob("sources.py"):
            # Verify it's the grounded-citations one by checking the parent path
            if "grounded-citations" in str(p):
                return p
    sys.exit(f"ERROR: Could not find grounded-citations/scripts/sources.py. "
             f"Set GROUNDED_CITATIONS_SOURCES_PY to its path.")


def get_ledger_path(sources_py: Path) -> Path:
    """Get the ledger path that sources.py will use (same resolution logic)."""
    env = os.environ.get("HERMES_CITATION_LEDGER", "").strip()
    if env:
        return Path(env).expanduser()
    hermes_home = os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes"))
    return Path(hermes_home) / "cache" / "citations" / "ledger.json"


# --- Core operations --------------------------------------------------------

def reset_ledger(sources_py: Path) -> None:
    """Reset the citation ledger to a clean state."""
    result = subprocess.run(
        [sys.executable, str(sources_py), "reset"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"WARNING: ledger reset returned non-zero: {result.stderr}", file=sys.stderr)
    else:
        print(f"Ledger reset: {result.stdout.strip()}")


def add_url_to_ledger(sources_py: Path, url: str, title: str = "") -> int:
    """Register a URL in the citation ledger and return its [n] id.
    
    Returns -1 if the URL could not be registered.
    """
    cmd = [sys.executable, str(sources_py), "add", url]
    if title:
        cmd.extend(["--title", title])
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        return -1
    # sources.py prints the id(s) like: [1] or [1]\n[2]
    output = result.stdout.strip()
    # Extract the first [n] from the output
    import re
    match = re.search(r'\[(\d+)\]', output)
    if match:
        return int(match.group(1))
    return -1


def load_country_recipe_sources(conn: sqlite3.Connection, country_name: str) -> list[dict]:
    """Get all recipes for a country with their source URLs."""
    c = conn.cursor()
    c.execute("""
        SELECT r.id, r.title, r.source_url, r.source_name
        FROM recipes r
        LEFT JOIN countries c ON r.country_id = c.id
        WHERE c.name = ? COLLATE NOCASE
          AND r.source_url IS NOT NULL AND r.source_url != ''
        ORDER BY r.id
    """, (country_name,))
    return [
        {"id": row[0], "title": row[1], "source_url": row[2], "source_name": row[3] or ""}
        for row in c.fetchall()
    ]


def load_recipe_sources_by_ids(conn: sqlite3.Connection, recipe_ids: list[int]) -> list[dict]:
    """Get specific recipes by ID with their source URLs."""
    if not recipe_ids:
        return []
    c = conn.cursor()
    placeholders = ",".join("?" * len(recipe_ids))
    c.execute(f"""
        SELECT r.id, r.title, r.source_url, r.source_name
        FROM recipes r
        WHERE r.id IN ({placeholders})
          AND r.source_url IS NOT NULL AND r.source_url != ''
        ORDER BY r.id
    """, recipe_ids)
    return [
        {"id": row[0], "title": row[1], "source_url": row[2], "source_name": row[3] or ""}
        for row in c.fetchall()
    ]


def load_all_recipe_sources(conn: sqlite3.Connection) -> list[dict]:
    """Get all recipes with source URLs (for full-DB citation loading)."""
    c = conn.cursor()
    c.execute("""
        SELECT r.id, r.title, r.source_url, r.source_name
        FROM recipes r
        WHERE r.source_url IS NOT NULL AND r.source_url != ''
        ORDER BY r.id
    """)
    return [
        {"id": row[0], "title": row[1], "source_url": row[2], "source_name": row[3] or ""}
        for row in c.fetchall()
    ]


def show_coverage_stats(conn: sqlite3.Connection) -> None:
    """Print citation coverage statistics for the database."""
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM recipes")
    total = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM recipes WHERE source_url IS NOT NULL AND source_url != ''")
    with_url = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM recipes WHERE source_url IS NULL OR source_url = ''")
    without_url = c.fetchone()[0]
    
    # Source breakdown
    c.execute("""
        SELECT ds.name, COUNT(*) as cnt,
               SUM(CASE WHEN r.source_url IS NOT NULL AND r.source_url != '' THEN 1 ELSE 0 END) as with_url
        FROM recipes r
        LEFT JOIN data_sources ds ON r.source_id = ds.id
        GROUP BY ds.name
        ORDER BY cnt DESC
    """)
    sources = c.fetchall()
    
    print(f"=== Citation Coverage Stats ===")
    print(f"Total recipes:        {total:,}")
    print(f"With source_url:      {with_url:,} ({with_url/total*100:.1f}%)" if total else "With source_url: 0")
    print(f"Without source_url:   {without_url:,} ({without_url/total*100:.1f}%)" if total else "Without source_url: 0")
    print()
    print(f"{'Source':<40} {'Total':>8} {'With URL':>10} {'Coverage':>10}")
    print("-" * 70)
    for name, cnt, wu in sources:
        name_display = (name or "(no source)")[:38]
        pct = f"{wu/cnt*100:.0f}%" if cnt else "N/A"
        print(f"{name_display:<40} {cnt:>8,} {wu:>10,} {pct:>10}")


def main():
    parser = argparse.ArgumentParser(
        description="Bridge recipe DB source URLs to the grounded-citations ledger"
    )
    parser.add_argument("--country", help="Load citations for all recipes from a country")
    parser.add_argument("--recipe-ids", help="Comma-separated recipe IDs to load citations for")
    parser.add_argument("--all", action="store_true", help="Load all recipe sources (75K+ — slow)")
    parser.add_argument("--stats", action="store_true", help="Show citation coverage stats and exit")
    parser.add_argument("--reset-ledger", action="store_true", help="Reset the citation ledger before loading")
    parser.add_argument("--output", "-o", required=False, help="Output JSON mapping file path")
    parser.add_argument("--db", default=str(DB_PATH), help="Path to recipes.db")
    args = parser.parse_args()
    
    db_path = Path(args.db)
    if not db_path.exists():
        sys.exit(f"ERROR: Database not found at {db_path}")
    
    # Stats-only mode
    if args.stats:
        conn = sqlite3.connect(str(db_path))
        show_coverage_stats(conn)
        conn.close()
        return
    
    # Require at least one selection mode
    if not any([args.country, args.recipe_ids, args.all]):
        parser.error("Provide --country, --recipe-ids, or --all (or --stats)")
    
    if not args.output and not args.all:
        parser.error("--output is required when loading citations (use -o <path.json>)")
    
    sources_py = find_sources_py()
    print(f"Using sources.py: {sources_py}")
    
    ledger_path = get_ledger_path(sources_py)
    print(f"Ledger path: {ledger_path}")
    
    if args.reset_ledger:
        reset_ledger(sources_py)
    
    conn = sqlite3.connect(str(db_path))
    
    # Load the recipe source data
    if args.country:
        recipes = load_country_recipe_sources(conn, args.country)
        print(f"Found {len(recipes)} recipes with source URLs for '{args.country}'")
    elif args.recipe_ids:
        ids = [int(x.strip()) for x in args.recipe_ids.split(",") if x.strip()]
        recipes = load_recipe_sources_by_ids(conn, ids)
        print(f"Found {len(recipes)} recipes with source URLs from {len(ids)} IDs")
    else:  # --all
        recipes = load_all_recipe_sources(conn)
        print(f"Found {len(recipes)} recipes with source URLs in the full database")
    
    conn.close()
    
    if not recipes:
        print("No recipes with source URLs found for the given selection.")
        return
    
    # Register each URL in the citation ledger
    mapping = {}
    registered = 0
    skipped = 0
    
    for r in recipes:
        url = r["source_url"]
        if not url or not url.startswith(("http://", "https://")):
            skipped += 1
            continue
        
        # Use recipe title as the source title
        title = r["title"] if r["title"] else r["source_name"]
        cid = add_url_to_ledger(sources_py, url, title)
        if cid > 0:
            mapping[str(r["id"])] = cid
            registered += 1
        else:
            skipped += 1
    
    print(f"\nRegistered {registered} sources in the ledger ({skipped} skipped)")
    
    # Write the mapping file
    if args.output:
        output_path = Path(args.output)
        output_data = {
            "ledger_path": str(ledger_path),
            "total_recipes": len(recipes),
            "recipes_with_url": registered,
            "recipes_without_url": skipped,
            "mapping": mapping
        }
        output_path.write_text(json.dumps(output_data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Mapping written to: {output_path}")
    else:
        # For --all mode without --output, just print stats
        print(f"\nMapping (first 20): {dict(list(mapping.items())[:20])}")


if __name__ == "__main__":
    main()