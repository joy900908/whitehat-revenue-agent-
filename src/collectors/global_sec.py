from __future__ import annotations

import hashlib
import urllib.request
import xml.etree.ElementTree as ET

from src.models import RawItem
from src.storage import today_kst_str


def collect_global_sec(demo: bool = False, max_items: int = 5) -> list[RawItem]:
    """
    주제 4 (글로벌 달러 수익용): 미국 증권거래위원회(SEC EDGAR) 공식 Form 4(내부자 거래)
    및 8-K(주요 경영사항) 공개 Atom 피드 수집기.
    - 100% 공식 미국 정부 공개 데이터 (API 키 불필요, 저작권 자유)
    - SEC 정책에 따라 식별 가능한 User-Agent 헤더 준수
    """
    if demo:
        today = today_kst_str()
        return [
            RawItem(
                item_id=f"sec-demo-{today}-1",
                topic="global_sec",
                source_name="US SEC EDGAR Official Feed (Form 4)",
                title="US SEC Form 4 Insider Filing Summary — Tech Sector Executive Filing",
                source_url="https://www.sec.gov/edgar/searchedgar/currentevents",
                published_at=today,
                raw_summary=(
                    "Official US SEC EDGAR Form 4 filing reporting executive beneficial ownership "
                    "changes in a publicly traded US technology company."
                ),
                verified_facts={
                    "Filing Type": "SEC Form 4 (Statement of Changes in Beneficial Ownership)",
                    "Source": "U.S. Securities and Exchange Commission (EDGAR)",
                    "Date": today,
                    "Note": "Factual filing summary only — not investment advice.",
                },
                tags=["sec", "form4", "insider", "us_stock", "trading", "global"],
            ),
            RawItem(
                item_id=f"sec-demo-{today}-2",
                topic="global_sec",
                source_name="US SEC EDGAR Official Feed (8-K)",
                title="US SEC Form 8-K Current Report — Material Corporate Event",
                source_url="https://www.sec.gov/edgar/searchedgar/currentevents",
                published_at=today,
                raw_summary=(
                    "Official US SEC Form 8-K current report disclosing material corporate agreements "
                    "or financial updates filed with the U.S. SEC."
                ),
                verified_facts={
                    "Filing Type": "SEC Form 8-K (Current Report)",
                    "Source": "U.S. Securities and Exchange Commission (EDGAR)",
                    "Date": today,
                    "Note": "Factual filing summary only — not investment advice.",
                },
                tags=["sec", "8-k", "us_stock", "earnings", "trading", "global"],
            ),
        ][:max_items]

    items: list[RawItem] = []
    # SEC EDGAR Form 4 (내부자 거래 공식 피드) 우선 수집, 부족 시 8-K 보완
    feeds = [
        (
            "Form 4",
            "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=4&owner=only&count=10&output=atom",
        ),
        (
            "8-K",
            "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&owner=include&count=10&output=atom",
        ),
    ]
    ns = {"atom": "http://www.w3.org/2005/Atom"}

    for form_label, url in feeds:
        if len(items) >= max_items:
            break
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "WhiteHatInsightHub joy900908@gmail.com"},
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                root = ET.fromstring(resp.read())

            for entry in root.findall("atom:entry", ns):
                title_el = entry.find("atom:title", ns)
                link_el = entry.find("atom:link", ns)
                id_el = entry.find("atom:id", ns)
                updated_el = entry.find("atom:updated", ns)

                title = (title_el.text or "").strip() if title_el is not None else ""
                link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
                raw_id = (id_el.text or link or title) if id_el is not None else title
                updated = (updated_el.text or today_kst_str())[:10] if updated_el is not None else today_kst_str()
                if not title or not link:
                    continue

                item_hash = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:12]
                items.append(
                    RawItem(
                        item_id=f"sec-{form_label.lower().replace(' ', '')}-{item_hash}",
                        topic="global_sec",
                        source_name=f"US SEC EDGAR ({form_label})",
                        title=f"[US SEC {form_label}] {title}",
                        source_url=link,
                        published_at=today_kst_str(),
                        raw_summary=(
                            f"Official U.S. SEC EDGAR {form_label} filing: {title}. "
                            f"미국 증권거래위원회(SEC) 공식 전자공시({form_label}) 접수 건입니다."
                        ),
                        verified_facts={
                            "Filing Type": f"SEC {form_label}",
                            "Filing Title": title,
                            "Filed Date": updated,
                            "Official Source": "U.S. SEC EDGAR",
                        },
                        tags=["sec", "us_stock", "insider", "trading", "global", form_label.lower()],
                    )
                )
                if len(items) >= max_items:
                    break
        except Exception as exc:
            print(f"[global_sec] SEC {form_label} 피드 수집 경고: {exc}")

    return items[:max_items]
