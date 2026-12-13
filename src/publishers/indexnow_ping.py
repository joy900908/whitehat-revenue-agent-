import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

KEY = "cjl900908indexnow2026key"
HOST = "joy900908.github.io"
KEY_LOCATION = f"https://{HOST}/whitehat-revenue-agent-/{KEY}.txt"
SITEMAP_PATH = Path(__file__).resolve().parents[2] / "docs" / "sitemap.xml"


def submit_indexnow(max_urls: int = 100) -> None:
    if not SITEMAP_PATH.exists():
        print("sitemap.xml not found, skipping IndexNow.")
        return

    tree = ET.parse(SITEMAP_PATH)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [loc.text.strip() for loc in root.findall(".//sm:loc", ns) if loc.text]
    urls = urls[:max_urls]
    if not urls:
        print("No URLs in sitemap.xml.")
        return

    payload = json.dumps(
        {
            "host": HOST,
            "key": KEY,
            "keyLocation": KEY_LOCATION,
            "urlList": urls,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            print(f"IndexNow submitted {len(urls)} URLs -> HTTP {resp.status}")
    except Exception as exc:
        print(f"IndexNow submission warning (non-fatal): {exc}")


if __name__ == "__main__":
    submit_indexnow()
