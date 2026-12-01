from __future__ import annotations

import hashlib
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

from src.models import RawItem
from src.storage import today_kst_str


def _fetch_xml(url: str, timeout: int = 15) -> ET.Element:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "WhiteHatCurationAgent/1.0 (+rss-reader)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        xml_bytes = resp.read()
    return ET.fromstring(xml_bytes)


def _check_naver_datalab_ratio(keyword: str) -> str:
    """네이버 데이터랩 공식 API가 설정되어 있으면 최근 30일 국내 검색 추이 확인."""
    cid = os.getenv("NAVER_CLIENT_ID", "").strip()
    csec = os.getenv("NAVER_CLIENT_SECRET", "").strip()
    if not cid or not csec:
        return "네이버 API 미설정 (해외 공식 피드 단독 분석)"

    end_dt = datetime.now()
    start_dt = end_dt - timedelta(days=30)
    payload = {
        "startDate": start_dt.strftime("%Y-%m-%d"),
        "endDate": end_dt.strftime("%Y-%m-%d"),
        "timeUnit": "week",
        "keywordGroups": [{"groupName": keyword[:20], "keywords": [keyword[:20]]}],
    }
    req = urllib.request.Request(
        "https://openapi.naver.com/v1/datalab/search",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "X-Naver-Client-Id": cid,
            "X-Naver-Client-Secret": csec,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        pts = data.get("results", [{}])[0].get("data", [])
        if len(pts) >= 2:
            first_r = float(pts[0].get("ratio", 0))
            last_r = float(pts[-1].get("ratio", 0))
            return f"최근 4주 국내 검색지수 변화: {first_r:.1f} → {last_r:.1f}"
        return "국내 초기 진입 구간 (검색 데이터 적음)"
    except Exception:
        return "네이버 검색지수 조회 보류"


def collect_trend_sourcing(demo: bool = False, max_items: int = 5) -> list[RawItem]:
    """
    주제 3: 해외 신제품·트렌드 공식 RSS (Product Hunt Atom / Google Trends RSS)
    + 네이버 데이터랩 공식 API 교차 검증 수집기.
    """
    if demo:
        today = today_kst_str()
        return [
            RawItem(
                item_id=f"trend-demo-{today}-1",
                topic="trend_sourcing",
                source_name="해외 신제품 피드 + 네이버 데이터랩 교차분석",
                title="모듈형 자석 데스크 케이블 정리 트레이 (해외 데스크테리어 급상승 카테고리)",
                source_url="https://www.producthunt.com/",
                published_at=today,
                raw_summary=(
                    "북미·일본 재택근무 및 데스크테리어 커뮤니티에서 드릴 없이 부착 가능한 "
                    "모듈형 자석 케이블 정리 액세서리가 높은 관심도를 기록 중이며, "
                    "국내 검색량은 아직 초기 상승 구간입니다."
                ),
                verified_facts={
                    "해외카테고리": "데스크테리어 · 홈오피스 액세서리",
                    "국내검색동향": "최근 4주 검색지수 18.2 → 41.5 (상승 초기)",
                    "소싱체크포인트": "비전자제품으로 KC 전파인증 부담 적음 (디자인권 확인 필수)",
                    "주요타겟": "재택근무 직장인 · 게이밍 데스크 세팅 수요",
                },
                tags=["해외", "트렌드", "소싱", "상품", "키워드", "이커머스"],
            ),
            RawItem(
                item_id=f"trend-demo-{today}-2",
                topic="trend_sourcing",
                source_name="Google Trends 공식 RSS + 네이버 데이터랩",
                title="초경량 접이식 여행용 멀티 파우치·압축 패킹 큐브 (해외 여행 시즌 선행 키워드)",
                source_url="https://trends.google.com/trending?geo=US",
                published_at=today,
                raw_summary=(
                    "미국·유럽 연말·신년 여행 시즌을 앞두고 기내 수하물 무게 제한을 줄여주는 "
                    "초경량 압축 패킹 큐브 검색량이 전년 대비 증가세를 보이고 있습니다."
                ),
                verified_facts={
                    "해외카테고리": "여행용품 · 수납정리",
                    "국내검색동향": "겨울 해외여행 시즌 전 선행 수요 구간",
                    "소싱체크포인트": "경량 부피 상품으로 항공 배송비 절감 유리",
                    "주요타겟": "단기 해외여행객 · 출장 직장인",
                },
                tags=["해외", "트렌드", "신제품", "구매대행", "마진", "소싱"],
            ),
        ][:max_items]

    items: list[RawItem] = []

    # 1) Product Hunt 공식 Atom 피드 (저작권 안전한 공식 공개 피드)
    try:
        root = _fetch_xml("https://www.producthunt.com/feed")
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entries = root.findall("atom:entry", ns)
        for entry in entries[:max_items]:
            title_el = entry.find("atom:title", ns)
            link_el = entry.find("atom:link", ns)
            id_el = entry.find("atom:id", ns)
            title = (title_el.text or "").strip() if title_el is not None else ""
            link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            raw_id = (id_el.text or title) if id_el is not None else title
            if not title or not link:
                continue
            item_hash = hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:12]
            naver_note = _check_naver_datalab_ratio(title.split("-")[0].strip())
            items.append(
                RawItem(
                    item_id=f"ph-{item_hash}",
                    topic="trend_sourcing",
                    source_name="Product Hunt 공식 피드",
                    title=f"[해외 신제품/툴] {title}",
                    source_url=link,
                    published_at=today_kst_str(),
                    raw_summary=f"글로벌 Product Hunt 신규 주목 프로젝트: {title}",
                    verified_facts={
                        "출처피드": "Product Hunt 공식 Atom 피드",
                        "국내검색동향": naver_note,
                        "수집일자": today_kst_str(),
                    },
                    tags=["해외", "트렌드", "신제품", "아이디어", "키워드"],
                )
            )
    except Exception as exc:
        print(f"[trend_sourcing] Product Hunt 피드 수집 경고: {exc}")

    # 2) Google Trends US 공식 RSS (보조)
    if len(items) < max_items:
        try:
            root = _fetch_xml("https://trends.google.com/trending/rss?geo=US")
            channel = root.find("channel")
            if channel is not None:
                for entry in channel.findall("item")[: max_items - len(items)]:
                    title = (entry.findtext("title") or "").strip()
                    link = (entry.findtext("link") or "https://trends.google.com/trending?geo=US").strip()
                    if not title:
                        continue
                    item_hash = hashlib.sha256(f"gt-{today_kst_str()}-{title}".encode("utf-8")).hexdigest()[:12]
                    naver_note = _check_naver_datalab_ratio(title)
                    items.append(
                        RawItem(
                            item_id=f"gtrends-{item_hash}",
                            topic="trend_sourcing",
                            source_name="Google Trends US 공식 RSS",
                            title=f"[미국 급상승 키워드] {title}",
                            source_url=link,
                            published_at=today_kst_str(),
                            raw_summary=f"미국 Google Trends 급상승 검색 키워드: {title}",
                            verified_facts={
                                "지역": "미국 (US)",
                                "국내검색동향": naver_note,
                                "수집일자": today_kst_str(),
                            },
                            tags=["해외", "트렌드", "키워드", "소싱"],
                        )
                    )
        except Exception as exc:
            print(f"[trend_sourcing] Google Trends RSS 수집 경고: {exc}")

    return items[:max_items]
