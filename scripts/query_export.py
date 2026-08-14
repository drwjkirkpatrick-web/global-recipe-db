#!/usr/bin/env python3
"""
Query, export, and PDF book generator for global-recipe-db.

Search:
  --country "Thailand"           List recipes for a country
  --ingredient "lemongrass"      Find recipes containing an ingredient
  --match-all "a,b,c"            Recipes containing ALL listed ingredients
  --random                       One random recipe
  --id 42                        Full recipe details by ID

Export:
  --export-csv "Thailand"        Write exports/Thailand_recipes.csv
  --export-json "Thailand"       Write exports/Thailand_recipes.json

PDF / Markdown:
  --pdf-book "Thailand"          Write exports/Thailand_recipe_book.pdf
                                 Falls back to .md if fpdf2 is unavailable.
  --limit N                      Cap results (default 50, 0 = unlimited)

Examples:
  python query_export.py --country "Mexico" --limit 10
  python query_export.py --ingredient "cilantro" --limit 20
  python query_export.py --match-all "garlic,onion,tomato"
  python query_export.py --random
  python query_export.py --id 42
  python query_export.py --export-csv "Japan"
  python query_export.py --pdf-book "Thailand"
"""

import argparse
import csv
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

DB_PATH = os.path.expanduser("~/projects/global-recipe-db/recipes.db")
EXPORT_DIR = os.path.expanduser("~/projects/global-recipe-db/exports")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def fmt_recipe(row):
    """Human-friendly single-recipe string."""
    lines = []
    lines.append(f"\n{'=' * 60}")
    lines.append(f"  {row['title']}")
    lines.append(f"{'=' * 60}")
    if row['name']:
        lines.append(f"  Origin: {row['name']}")
    if row['cuisine_tag']:
        lines.append(f"  Cuisine: {row['cuisine_tag']}")
    lines.append(f"  ID: {row['id']}")
    lines.append("")

    # Ingredients
    lines.append("  Ingredients:")
    try:
        ings = json.loads(row['ingredients_raw']) if row['ingredients_raw'] else []
        for ing in ings:
            lines.append(f"    • {ing}")
    except json.JSONDecodeError:
        lines.append(f"    {row['ingredients_raw']}")
    lines.append("")

    # Instructions
    lines.append("  Instructions:")
    if row['instructions']:
        steps = [s.strip() for s in row['instructions'].split('\n\n') if s.strip()]
        for i, step in enumerate(steps, 1):
            lines.append(f"    {i}. {step}")
    else:
        lines.append("    (no instructions)")

    lines.append(f"{'=' * 60}\n")
    return "\n".join(lines)


def query_country(conn, country_name, limit):
    c = conn.cursor()
    sql = """
        SELECT r.*, c.name
        FROM recipes r
        LEFT JOIN countries c ON r.country_id = c.id
        WHERE c.name = ? COLLATE NOCASE
        ORDER BY r.title
    """
    if limit:
        sql += f" LIMIT {int(limit)}"
    c.execute(sql, (country_name,))
    return c.fetchall()


def query_ingredient(conn, ing_name, limit):
    c = conn.cursor()
    sql = """
        SELECT DISTINCT r.*, c.name
        FROM recipes r
        JOIN recipe_ingredients ri ON r.id = ri.recipe_id
        JOIN ingredients i ON ri.ingredient_id = i.id
        LEFT JOIN countries c ON r.country_id = c.id
        WHERE i.normalized_name LIKE ? OR i.name LIKE ?
        ORDER BY r.title
    """
    if limit:
        sql += f" LIMIT {int(limit)}"
    like = f"%{ing_name.lower()}%"
    c.execute(sql, (like, like))
    return c.fetchall()


def query_match_all(conn, ing_list, limit):
    c = conn.cursor()
    ing_list = [i.strip().lower() for i in ing_list.split(",") if i.strip()]
    if not ing_list:
        return []

    # Use INTERSECT to enforce ALL ingredients
    subqs = []
    params = []
    for ing in ing_list:
        subqs.append("""
            SELECT r.id FROM recipes r
            JOIN recipe_ingredients ri ON r.id = ri.recipe_id
            JOIN ingredients i ON ri.ingredient_id = i.id
            WHERE i.normalized_name LIKE ? OR i.name LIKE ?
        """)
        params.extend([f"%{ing}%", f"%{ing}%"])

    intersect_sql = " INTERSECT ".join(subqs)
    sql = f"""
        SELECT r.*, c.name FROM recipes r
        LEFT JOIN countries c ON r.country_id = c.id
        WHERE r.id IN ({intersect_sql})
        ORDER BY r.title
    """
    if limit:
        sql += f" LIMIT {int(limit)}"
    c.execute(sql, tuple(params))
    return c.fetchall()


def query_random(conn):
    c = conn.cursor()
    c.execute("""
        SELECT r.*, c.name FROM recipes r
        LEFT JOIN countries c ON r.country_id = c.id
        ORDER BY RANDOM() LIMIT 1
    """)
    return c.fetchall()


def query_by_id(conn, rid):
    c = conn.cursor()
    c.execute("""
        SELECT r.*, c.name FROM recipes r
        LEFT JOIN countries c ON r.country_id = c.id
        WHERE r.id = ?
    """, (rid,))
    return c.fetchall()


def get_all_ingredients_for_recipes(conn, recipe_ids):
    """Return list of {name, raw_text} for a set of recipe IDs."""
    if not recipe_ids:
        return []
    c = conn.cursor()
    placeholders = ",".join("?" * len(recipe_ids))
    c.execute(f"""
        SELECT DISTINCT i.name, ri.raw_text
        FROM recipe_ingredients ri
        JOIN ingredients i ON ri.ingredient_id = i.id
        WHERE ri.recipe_id IN ({placeholders})
        ORDER BY i.name
    """, tuple(recipe_ids))
    return c.fetchall()


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------

def export_csv(rows, country_name):
    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)
    safe = country_name.replace(" ", "_").replace(",", "")
    out = os.path.join(EXPORT_DIR, f"{safe}_recipes.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "title", "country", "ingredients", "instructions", "source_url"])
        for r in rows:
            ings = ""
            if r["ingredients_raw"]:
                try:
                    parsed = json.loads(r["ingredients_raw"])
                    if isinstance(parsed, list):
                        # Handle list of strings or list of dicts
                        parts = []
                        for item in parsed:
                            if isinstance(item, dict):
                                parts.append(str(item))
                            else:
                                parts.append(str(item))
                        ings = "; ".join(parts)
                    else:
                        ings = str(parsed)
                except json.JSONDecodeError:
                    ings = r["ingredients_raw"]
            writer.writerow([r["id"], r["title"], r["name"] or "", ings, r["instructions"] or "", r["source_url"] or ""])
    print(f"CSV exported: {out} ({len(rows)} recipes)")
    return out


def export_json(rows, country_name):
    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)
    safe = country_name.replace(" ", "_").replace(",", "")
    out = os.path.join(EXPORT_DIR, f"{safe}_recipes.json")
    data = []
    for r in rows:
        data.append({
            "id": r["id"],
            "title": r["title"],
            "country": r["name"] or "",
            "ingredients": json.loads(r["ingredients_raw"]) if r["ingredients_raw"] else [],
            "instructions": r["instructions"] or "",
            "source_url": r["source_url"] or "",
            "cuisine_tag": r["cuisine_tag"] or "",
        })
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"JSON exported: {out} ({len(rows)} recipes)")
    return out


# ---------------------------------------------------------------------------
# Citation support (grounded-citations integration)
# ---------------------------------------------------------------------------

def load_citation_map(map_path):
    """Load a {recipe_id_str: citation_id_int} mapping from recipe_citations.py output."""
    if not map_path or not os.path.exists(map_path):
        return {}
    with open(map_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("mapping", {})


def render_sources_block(citation_map, ledger_path=None):
    """Render a '## Sources' block from the citation ledger using sources.py.
    
    Falls back to manual rendering if sources.py is not available.
    """
    sources_py = os.path.expanduser(
        os.environ.get("GROUNDED_CITATIONS_SOURCES_PY",
                       "~/.hermes/skills/research/grounded-citations/scripts/sources.py")
    )
    
    # Get the unique citation IDs used in this export
    cited_ids = sorted(set(citation_map.values()))
    if not cited_ids:
        return ""
    
    # Try sources.py render --only <ids>
    if os.path.exists(sources_py):
        only_arg = ",".join(str(i) for i in cited_ids)
        try:
            import subprocess
            result = subprocess.run(
                [sys.executable, sources_py, "render", "--style", "markdown", "--only", only_arg],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except Exception:
            pass  # Fall through to manual rendering
    
    # Manual fallback: we can't get URLs without the ledger, so just note the IDs
    lines = ["## Sources", ""]
    for cid in cited_ids:
        lines.append(f"[{cid}] (see citation ledger)")
    return "\n".join(lines)


def make_cited_markdown_book(rows, country_name, shopping_list, citation_map):
    """Generate a markdown recipe book with inline [n] citations and a Sources block.

    Each recipe title is followed by its source citation [n] from the citation_map.
    The book ends with a Sources block rendered from the grounded-citations ledger.
    Recipes without a citation get an [unverified] marker noting no source URL.
    """
    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)
    safe = country_name.replace(" ", "_").replace(",", "")
    out = os.path.join(EXPORT_DIR, f"{safe}_recipe_book_cited.md")

    lines = []
    lines.append(f"# Recipes from {country_name}")
    lines.append("")
    lines.append(f"*{len(rows)} recipes — with grounded source citations*")
    lines.append("")
    lines.append("---")
    lines.append("")

    for r in rows:
        rid = str(r["id"])
        cite_marker = ""
        if rid in citation_map:
            cite_marker = f"[{citation_map[rid]}]"
        else:
            cite_marker = "[unverified]"

        lines.append(f"## {r['title']} {cite_marker}")
        lines.append("")
        if r["name"]:
            lines.append(f"**Origin:** {r['name']}")
            lines.append("")
        if r["source_url"]:
            lines.append(f"**Source URL:** {r['source_url']}")
            lines.append("")

        # Ingredients
        lines.append("### Ingredients")
        ings = json.loads(r["ingredients_raw"]) if r["ingredients_raw"] else []
        for ing in ings:
            lines.append(f"- {ing}")
        lines.append("")

        # Instructions
        lines.append("### Instructions")
        if r["instructions"]:
            steps = [s.strip() for s in r["instructions"].split("\n\n") if s.strip()]
            for i, step in enumerate(steps, 1):
                lines.append(f"{i}. {step}")
        else:
            lines.append("*(no instructions)*")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Shopping list appendix
    lines.append("# Shopping List")
    lines.append("")
    lines.append("*All ingredients across this book, deduplicated and alphabetized:*")
    lines.append("")
    for item in shopping_list:
        lines.append(f"- {item['name']}")
    lines.append("")

    # Sources block from the citation ledger
    sources_block = render_sources_block(citation_map)
    if sources_block:
        lines.append(sources_block)
        lines.append("")

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Cited markdown book exported: {out}")
    return out


# ---------------------------------------------------------------------------
# PDF / Markdown generation
# ---------------------------------------------------------------------------

def make_markdown_book(rows, country_name, shopping_list):
    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)
    safe = country_name.replace(" ", "_").replace(",", "")
    out = os.path.join(EXPORT_DIR, f"{safe}_recipe_book.md")

    lines = []
    lines.append(f"# Recipes from {country_name}")
    lines.append("")
    lines.append(f"*{len(rows)} recipes*")
    lines.append("")
    lines.append("---")
    lines.append("")

    for r in rows:
        lines.append(f"## {r['title']}")
        lines.append("")
        if r["name"]:
            lines.append(f"**Origin:** {r['name']}")
            lines.append("")

        # Ingredients
        lines.append("### Ingredients")
        ings = json.loads(r["ingredients_raw"]) if r["ingredients_raw"] else []
        for ing in ings:
            lines.append(f"- {ing}")
        lines.append("")

        # Instructions
        lines.append("### Instructions")
        if r["instructions"]:
            steps = [s.strip() for s in r["instructions"].split("\n\n") if s.strip()]
            for i, step in enumerate(steps, 1):
                lines.append(f"{i}. {step}")
        else:
            lines.append("*(no instructions)*")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Shopping list appendix
    lines.append("# Shopping List")
    lines.append("")
    lines.append("*All ingredients across this book, deduplicated and alphabetized:*")
    lines.append("")
    for item in shopping_list:
        lines.append(f"- {item['name']}")
    lines.append("")

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Markdown book exported: {out}")
    return out


def make_pdf_book(rows, country_name, shopping_list):
    try:
        from fpdf import FPDF
    except ImportError:
        print("fpdf2 not installed. Falling back to Markdown.")
        return make_markdown_book(rows, country_name, shopping_list)

    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)
    safe = country_name.replace(" ", "_").replace(",", "")
    out = os.path.join(EXPORT_DIR, f"{safe}_recipe_book.pdf")

    class RecipePDF(FPDF):
        def header(self):
            if self.page_no() == 1:
                return
            self.set_font("Helvetica", "B", 10)
            self.set_text_color(100, 100, 100)
            self.cell(0, 10, f"Recipes from {country_name}", align="C")
            self.ln(5)
            self.set_draw_color(200, 200, 200)
            self.line(10, self.get_y(), 200, self.get_y())
            self.ln(5)

        def footer(self):
            self.set_y(-15)
            self.set_font("Helvetica", "I", 8)
            self.set_text_color(128, 128, 128)
            self.cell(0, 10, f"Page {self.page_no()}", align="C")

    pdf = RecipePDF()
    pdf.set_auto_page_break(auto=True, margin=15)

    def pdf_safe(text):
        """Replace Unicode chars that Helvetica doesn't support."""
        if not isinstance(text, str):
            text = str(text)
        # Replace common Unicode characters with ASCII equivalents
        replacements = {
            '\u2022': '-',   # bullet
            '\u2013': '-',   # en dash
            '\u2014': '-',   # em dash
            '\u2018': "'",   # left single quote
            '\u2019': "'",   # right single quote
            '\u201c': '"',   # left double quote
            '\u201d': '"',   # right double quote
            '\u00a0': ' ',   # non-breaking space
            '\u00b0': 'deg', # degree
            '\u00bc': '1/4', # ¼
            '\u00bd': '1/2', # ½
            '\u00be': '3/4', # ¾
        }
        for uni, asc in replacements.items():
            text = text.replace(uni, asc)
        # Strip remaining non-latin1 chars as last resort
        return text.encode('latin-1', 'replace').decode('latin-1')

    # Title page
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 28)
    pdf.set_text_color(40, 40, 40)
    pdf.ln(80)
    pdf.cell(0, 20, pdf_safe(f"Recipes from"), align="C", ln=True)
    pdf.set_font("Helvetica", "B", 36)
    pdf.cell(0, 25, pdf_safe(country_name), align="C", ln=True)
    pdf.set_font("Helvetica", "", 14)
    pdf.set_text_color(100, 100, 100)
    pdf.ln(10)
    pdf.cell(0, 10, pdf_safe(f"{len(rows)} recipes"), align="C", ln=True)

    # Recipe pages
    for r in rows:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 18)
        pdf.set_text_color(30, 30, 30)
        pdf.cell(0, 12, pdf_safe(r["title"]), ln=True)
        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(100, 100, 100)
        if r["name"]:
            pdf.cell(0, 6, pdf_safe(f"Origin: {r['name']}"), ln=True)
        pdf.ln(4)

        # Ingredients
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(0, 8, "Ingredients", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(40, 40, 40)
        ings = json.loads(r["ingredients_raw"]) if r["ingredients_raw"] else []
        for ing in ings:
            ing_str = pdf_safe(str(ing))
            pdf.cell(8)
            pdf.cell(0, 6, f"- {ing_str}", ln=True)
        pdf.ln(4)

        # Instructions
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(0, 8, "Instructions", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(40, 40, 40)
        if r["instructions"]:
            steps = [s.strip() for s in r["instructions"].split("\n\n") if s.strip()]
            for i, step in enumerate(steps, 1):
                pdf.set_x(18)
                pdf.set_font("Helvetica", "B", 11)
                step_text = pdf_safe(f"{i}. {step}")
                pdf.set_font("Helvetica", "", 11)
                pdf.multi_cell(0, 6, step_text)
        else:
            pdf.cell(0, 6, "(no instructions)", ln=True)

    # Shopping list appendix
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(30, 30, 30)
    pdf.cell(0, 15, "Shopping List", ln=True)
    pdf.set_font("Helvetica", "I", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 8, "All ingredients across this book, deduplicated:", ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(40, 40, 40)
    for item in shopping_list:
        pdf.cell(8)
        pdf.cell(0, 6, pdf_safe(f"- {item['name']}"), ln=True)

    pdf.output(out)
    print(f"PDF book exported: {out} ({len(rows)} recipes)")
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Query, export, and PDF book generator for global-recipe-db")
    parser.add_argument("--country", help="List recipes for a country")
    parser.add_argument("--ingredient", help="Find recipes containing an ingredient")
    parser.add_argument("--match-all", help="Comma-separated ingredients; recipes must contain ALL")
    parser.add_argument("--random", action="store_true", help="One random recipe")
    parser.add_argument("--id", type=int, help="Show full recipe by ID")
    parser.add_argument("--export-csv", metavar="COUNTRY", help="Export country recipes to CSV")
    parser.add_argument("--export-json", metavar="COUNTRY", help="Export country recipes to JSON")
    parser.add_argument("--pdf-book", metavar="COUNTRY", help="Generate PDF recipe book (fallback: markdown)")
    parser.add_argument("--limit", type=int, default=50, help="Max results (default 50, 0 = unlimited)")
    parser.add_argument("--db", default=DB_PATH, help="Path to SQLite database")
    parser.add_argument("--cited", action="store_true",
                        help="Generate a cited markdown book with inline [n] citations and a Sources block")
    parser.add_argument("--citation-map", metavar="PATH",
                        help="Path to a recipe_citations.py JSON mapping file. "
                             "If omitted with --cited, auto-generates one for the target country.")
    args = parser.parse_args()

    db_path = args.db

    # Validate at least one action
    actions = [args.country, args.ingredient, args.match_all, args.random, args.id,
               args.export_csv, args.export_json, args.pdf_book]
    if not any(a is not None and a is not False for a in actions):
        parser.error("Provide at least one action flag (see --help)")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # ------------------------------------------------------------------
    # Search / display modes
    # ------------------------------------------------------------------
    if args.id is not None:
        rows = query_by_id(conn, args.id)
        if rows:
            print(fmt_recipe(rows[0]))
        else:
            print(f"No recipe found with id={args.id}")
        conn.close()
        return

    if args.random:
        rows = query_random(conn)
        if rows:
            print(fmt_recipe(rows[0]))
        else:
            print("Database is empty.")
        conn.close()
        return

    if args.country:
        rows = query_country(conn, args.country, args.limit)
        if not rows:
            print(f"No recipes found for country: {args.country}")
            conn.close()
            return
        for r in rows:
            print(f"  [{r['id']}] {r['title']}" + (f"  ({r['name']})" if r['name'] else ""))
        print(f"\nTotal: {len(rows)} recipes")
        conn.close()
        return

    if args.ingredient:
        rows = query_ingredient(conn, args.ingredient, args.limit)
        if not rows:
            print(f"No recipes found with ingredient: {args.ingredient}")
            conn.close()
            return
        for r in rows:
            print(f"  [{r['id']}] {r['title']}" + (f"  ({r['name']})" if r['name'] else ""))
        print(f"\nTotal: {len(rows)} recipes")
        conn.close()
        return

    if args.match_all:
        rows = query_match_all(conn, args.match_all, args.limit)
        if not rows:
            print(f"No recipes found matching all ingredients: {args.match_all}")
            conn.close()
            return
        for r in rows:
            print(f"  [{r['id']}] {r['title']}" + (f"  ({r['name']})" if r['name'] else ""))
        print(f"\nTotal: {len(rows)} recipes")
        conn.close()
        return

    # ------------------------------------------------------------------
    # Export / PDF modes
    # ------------------------------------------------------------------
    target_country = args.export_csv or args.export_json or args.pdf_book

    if args.export_csv:
        rows = query_country(conn, target_country, limit=0)
        if not rows:
            print(f"No recipes found for country: {target_country}")
            conn.close()
            return
        export_csv(rows, target_country)
        conn.close()
        return

    if args.export_json:
        rows = query_country(conn, target_country, limit=0)
        if not rows:
            print(f"No recipes found for country: {target_country}")
            conn.close()
            return
        export_json(rows, target_country)
        conn.close()
        return

    if args.pdf_book:
        rows = query_country(conn, target_country, limit=0)
        if not rows:
            print(f"No recipes found for country: {target_country}")
            conn.close()
            return
        recipe_ids = [r["id"] for r in rows]
        shopping_list = get_all_ingredients_for_recipes(conn, recipe_ids)
        # Deduplicate shopping list by name
        seen = set()
        deduped = []
        for item in shopping_list:
            if item["name"] not in seen:
                seen.add(item["name"])
                deduped.append(item)
        
        if args.cited:
            # Load or generate citation mapping
            if args.citation_map:
                citation_map = load_citation_map(args.citation_map)
                print(f"Loaded {len(citation_map)} citation mappings from {args.citation_map}")
            else:
                # Auto-generate citation map for this country
                import subprocess as _subproc
                script_dir = os.path.dirname(os.path.abspath(__file__))
                map_path = os.path.join(EXPORT_DIR, f"{target_country.replace(' ', '_')}_citations.json")
                print(f"Auto-generating citation map for '{target_country}'...")
                rc = _subproc.run(
                    [sys.executable, os.path.join(script_dir, "recipe_citations.py"),
                     "--country", target_country, "-o", map_path, "--db", db_path],
                    capture_output=True, text=True
                )
                if rc.returncode != 0:
                    print(f"WARNING: recipe_citations.py failed: {rc.stderr}", file=sys.stderr)
                citation_map = load_citation_map(map_path)
                print(f"Loaded {len(citation_map)} citation mappings")
            
            # Generate cited markdown book
            make_cited_markdown_book(rows, target_country, deduped, citation_map)
        else:
            make_pdf_book(rows, target_country, deduped)
        conn.close()
        return

    conn.close()


if __name__ == "__main__":
    main()
