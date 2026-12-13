from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


ADOBE_STOCK_CONCEPTS: list[dict[str, Any]] = [
    {
        "filename": "cjl_minimal_finance_grid_01.svg",
        "title": "Minimalist dark navy financial data grid abstract background for corporate presentation",
        "keywords": "finance, background, abstract, minimal, grid, corporate, business, technology, dark, navy, data, analytics, modern, clean, vector, presentation, fintech, chart, geometric, digital",
        "category": 2,
        "bg": "#0f172a",
        "accent": "#38bdf8",
        "accent2": "#34d399",
    },
    {
        "filename": "cjl_soft_gradient_workspace_02.svg",
        "title": "Soft pastel blue and indigo gradient minimal aesthetic background for web banner",
        "keywords": "gradient, pastel, blue, indigo, minimal, background, aesthetic, web, banner, modern, clean, soft, wallpaper, design, template, abstract, smooth, digital, presentation, light",
        "category": 8,
        "bg": "#1e1b4b",
        "accent": "#818cf8",
        "accent2": "#c084fc",
    },
    {
        "filename": "cjl_eco_green_waves_03.svg",
        "title": "Abstract emerald green geometric waves ESG sustainability business background",
        "keywords": "green, emerald, esg, sustainability, eco, abstract, waves, geometric, business, corporate, environment, modern, clean, background, vector, technology, growth, energy, minimal, banner",
        "category": 7,
        "bg": "#064e3b",
        "accent": "#34d399",
        "accent2": "#a7f3d0",
    },
]

ETSY_DIGITAL_PRODUCTS: list[dict[str, Any]] = [
    {
        "slug": "minimal-startup-budget-tracker",
        "title": "Minimalist Startup & Freelancer Monthly Budget Tracker Printable PDF Template | Business Expense Planner",
        "price_usd": 4.90,
        "tags": [
            "budget tracker",
            "business planner",
            "startup template",
            "expense tracker",
            "printable pdf",
            "freelancer finance",
            "minimalist planner",
            "small business",
            "cash flow sheet",
            "digital download",
            "accounting sheet",
            "monthly budget",
            "finance printable",
        ],
        "description": (
            "Clean, minimalist A4/Letter printable business budget & cash-flow tracker designed for "
            "solo founders, freelancers, and side-hustlers. Instant digital download."
        ),
    },
    {
        "slug": "daily-focus-timeblock-planner",
        "title": "Minimalist Daily Time-Blocking & Deep Work Planner Printable PDF | Productivity Desk Sheet",
        "price_usd": 3.90,
        "tags": [
            "daily planner",
            "time blocking",
            "deep work",
            "productivity pdf",
            "printable planner",
            "desk organizer",
            "minimalist sheet",
            "adhd planner",
            "work schedule",
            "digital download",
            "to do list",
            "study planner",
            "office printable",
        ],
        "description": (
            "Structured daily time-blocking worksheet with top-3 priorities, focus blocks, "
            "and end-of-day review. Print at home or use in GoodNotes/Notability."
        ),
    },
]


def _render_stock_svg(item: dict[str, Any]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1920 1080" width="1920" height="1080">
  <defs>
    <linearGradient id="g1" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{item['bg']}" />
      <stop offset="100%" stop-color="{item['accent']}" stop-opacity="0.35" />
    </linearGradient>
    <linearGradient id="g2" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{item['accent']}" stop-opacity="0.45" />
      <stop offset="100%" stop-color="{item['accent2']}" stop-opacity="0.15" />
    </linearGradient>
  </defs>
  <rect width="1920" height="1080" fill="{item['bg']}" />
  <rect width="1920" height="1080" fill="url(#g1)" />
  <circle cx="1520" cy="240" r="420" fill="url(#g2)" />
  <circle cx="360" cy="860" r="340" fill="{item['accent2']}" fill-opacity="0.12" />
  <path d="M0 780 Q 480 620 960 760 T 1920 680 L 1920 1080 L 0 1080 Z" fill="{item['accent']}" fill-opacity="0.14" />
  <path d="M0 880 Q 520 740 1040 860 T 1920 800 L 1920 1080 L 0 1080 Z" fill="{item['accent2']}" fill-opacity="0.10" />
</svg>
"""


def _render_etsy_printable_html(prod: dict[str, Any]) -> str:
    rows = "".join(
        f"<tr><td>{h:02d}:00</td><td></td><td></td><td></td></tr>" for h in range(8, 22)
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{prod['title']}</title>
  <style>
    @page {{ size: A4; margin: 16mm; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #0f172a; margin: 0; padding: 24px; }}
    h1 {{ font-size: 20px; margin: 0 0 6px; }}
    .sub {{ color: #64748b; font-size: 12px; margin-bottom: 18px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px; text-align: left; height: 22px; }}
    th {{ background: #f1f5f9; }}
  </style>
</head>
<body>
  <h1>{prod['slug'].replace('-', ' ').title()}</h1>
  <div class="sub">CJL Digital Studio · Printable A4 / GoodNotes Ready</div>
  <table>
    <thead><tr><th style="width:14%">Time / Item</th><th style="width:46%">Task / Description</th><th style="width:20%">Category</th><th style="width:20%">Status / Amount</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</body>
</html>
"""


def build_digital_assets(docs_dir: Path) -> dict[str, Any]:
    adobe_dir = docs_dir / "assets" / "adobe_stock"
    etsy_dir = docs_dir / "assets" / "etsy"
    adobe_dir.mkdir(parents=True, exist_ok=True)
    etsy_dir.mkdir(parents=True, exist_ok=True)

    # 1. Adobe Stock SVG assets + official CSV metadata
    csv_path = adobe_dir / "adobe_stock_metadata.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Filename", "Title", "Keywords", "Category", "Releases"])
        for item in ADOBE_STOCK_CONCEPTS:
            (adobe_dir / item["filename"]).write_text(_render_stock_svg(item), encoding="utf-8")
            writer.writerow([item["filename"], item["title"], item["keywords"], item["category"], ""])

    # 2. Etsy digital printable templates + SEO listing JSON
    listings_path = etsy_dir / "etsy_listings.json"
    for prod in ETSY_DIGITAL_PRODUCTS:
        (etsy_dir / f"{prod['slug']}.html").write_text(_render_etsy_printable_html(prod), encoding="utf-8")
    listings_path.write_text(
        json.dumps(
            {
                "generated_at": datetime.now().isoformat(timespec="seconds"),
                "products": ETSY_DIGITAL_PRODUCTS,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "adobe_stock_assets": len(ADOBE_STOCK_CONCEPTS),
        "adobe_stock_csv": str(csv_path),
        "etsy_products": len(ETSY_DIGITAL_PRODUCTS),
        "etsy_listings_json": str(listings_path),
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    print(json.dumps(build_digital_assets(root / "docs"), ensure_ascii=False))
