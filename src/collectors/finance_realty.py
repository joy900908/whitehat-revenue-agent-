from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

from src.models import RawItem
from src.storage import today_kst_str

# 수익성·관심도가 가장 높은 핵심 사실 공시 분류 (IPO·공모주, 배당·자사주, 수주·실적, 5% 지분)
DART_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("IPO·공모주", ("증권신고서(지분증권)", "투자설명서", "증권발행실적보고서", "신규상장")),
    ("배당·주주환원", ("현금ㆍ현물배당", "주식소각결정", "자기주식취득", "자기주식처분", "무상증자")),
    ("수주·실적", ("단일판매", "공급계약", "영업(잠정)실적", "신규시설투자")),
    ("지분·자본변동", ("대량보유상황보고서", "최대주주변경", "유상증자", "전환사채", "주요사항보고서")),
]

IMPORTANT_DART_KEYWORDS: tuple[str, ...] = tuple(
    kw for _, kws in DART_CATEGORY_RULES for kw in kws
)


def _classify_dart_report(report_nm: str) -> str | None:
    for label, keywords in DART_CATEGORY_RULES:
        if any(kw in report_nm for kw in keywords):
            return label
    return None


def _http_get_json(url: str, timeout: int = 15) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "WhiteHatCurationAgent/1.0 (+official-api-client)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _collect_dart_public_rss(max_items: int) -> list[RawItem]:
    """API 키 없이 100% 실시간으로 동작하는 금융감독원 DART 공식 오늘의 공시 RSS."""
    url = "https://dart.fss.or.kr/api/todayRSS.xml"
    items: list[RawItem] = []
    fallback_items: list[RawItem] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        channel = root.find("channel")
        if channel is None:
            return []
        for entry in channel.findall("item"):
            title = (entry.findtext("title") or "").strip()
            link = (entry.findtext("link") or "").strip()
            pub_date = (entry.findtext("pubDate") or today_kst_str()).strip()
            if not title or not link:
                continue
            item_hash = hashlib.sha256(link.encode("utf-8")).hexdigest()[:12]
            raw_obj = RawItem(
                item_id=f"dart-rss-{item_hash}",
                topic="finance_realty",
                source_name="금융감독원 DART 공식 RSS",
                title=title,
                source_url=link,
                published_at=today_kst_str(),
                raw_summary=f"금융감독원 전자공시시스템(DART)에 공식 접수된 공시입니다: {title}",
                verified_facts={
                    "공시제목": title,
                    "공시출처": "금융감독원 DART (공식 RSS)",
                    "접수시각": pub_date[:25],
                },
                tags=["공시", "DART", "주식", "기업", "실적"],
            )
            if any(kw in title for kw in IMPORTANT_DART_KEYWORDS):
                items.append(raw_obj)
            elif len(fallback_items) < max_items:
                fallback_items.append(raw_obj)
            if len(items) >= max_items:
                break
    except Exception as exc:
        print(f"[finance_realty] DART 공식 RSS 수집 경고: {exc}")

    return (items or fallback_items)[:max_items]


def collect_finance_realty(demo: bool = False, max_items: int = 5) -> list[RawItem]:
    """
    주제 2: 금융감독원 DART 전자공시 공식 API & 청약홈 공공데이터 공식 API 수집기.
    - DART Open API: https://opendart.fss.or.kr/api/list.json
    - 청약홈 API: 공공데이터포털 한국부동산원 청약홈 분양정보 조회 서비스
    """
    if demo:
        today = today_kst_str()
        return [
            RawItem(
                item_id=f"fin-dart-demo-{today}-1",
                topic="finance_realty",
                source_name="금융감독원 DART 공식 API",
                title="[주요공시] 단일판매·공급계약 체결 공시 (최근 매출액 대비 18.4% 규모)",
                source_url="https://dart.fss.or.kr/",
                published_at=today,
                raw_summary=(
                    "상장 제조기업이 해외 고객사와 산업용 전력장비 공급계약을 체결한 사실을 "
                    "금융감독원 전자공시시스템(DART)에 공식 공시했습니다."
                ),
                verified_facts={
                    "공시유형": "단일판매·공급계약 체결",
                    "계약금액": "420억 원 (최근 매출액 대비 18.4%)",
                    "계약기간": "2026-12-01 ~ 2027-11-30",
                    "공시출처": "금융감독원 DART",
                },
                tags=["공시", "DART", "수주", "계약", "주식"],
            ),
            RawItem(
                item_id=f"fin-applyhome-demo-{today}-2",
                topic="finance_realty",
                source_name="한국부동산원 청약홈 공식 API",
                title="[청약일정] 수도권 주요 택지지구 신규 아파트 1순위 및 무순위 청약 접수 안내",
                source_url="https://www.applyhome.co.kr/",
                published_at=today,
                raw_summary=(
                    "분양가상한제가 적용되는 수도권 신규 공급 단지의 입주자모집공고가 등록되었습니다. "
                    "특별공급, 1순위 접수일과 당첨자 발표 일정을 한눈에 확인할 수 있습니다."
                ),
                verified_facts={
                    "공급지역": "경기도 수도권 주요 택지지구",
                    "공급규모": "총 480세대 (일반분양 포함)",
                    "청약접수": "공고일 기준 다음 주 월~수",
                    "당첨자발표": "접수 마감 후 7영업일 이내",
                },
                tags=["청약", "부동산", "분양", "실수요"],
            ),
        ][:max_items]

    items: list[RawItem] = []

    # 1) 금융감독원 DART 공식 API (최근 3일 윈도우 조회로 공모주·배당·수주 공시 누락 방지)
    dart_key = os.getenv("DART_API_KEY", "").strip()
    if dart_key:
        try:
            end_dt = datetime.now()
            bgn_dt = end_dt - timedelta(days=2)
            params = urllib.parse.urlencode(
                {
                    "crtfc_key": dart_key,
                    "bgn_de": bgn_dt.strftime("%Y%m%d"),
                    "end_de": end_dt.strftime("%Y%m%d"),
                    "page_no": "1",
                    "page_count": "100",
                }
            )
            url = f"https://opendart.fss.or.kr/api/list.json?{params}"
            data = _http_get_json(url)
            rows = data.get("list", []) if isinstance(data, dict) else []
            for row in rows:
                report_nm = str(row.get("report_nm") or "").strip()
                category = _classify_dart_report(report_nm)
                if not category:
                    continue
                rcept_no = str(row.get("rcept_no") or "")
                corp_name = str(row.get("corp_name") or "").strip()
                if not rcept_no or not corp_name:
                    continue
                link = f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcept_no}"
                items.append(
                    RawItem(
                        item_id=f"dart-{rcept_no}",
                        topic="finance_realty",
                        source_name=f"금융감독원 DART ({category})",
                        title=f"[{category} · {corp_name}] {report_nm}",
                        source_url=link,
                        published_at=today_kst_str(),
                        raw_summary=(
                            f"{corp_name}({row.get('stock_code') or '비상장/IPO'})의 "
                            f"[{category}] 공식 공시('{report_nm}')가 금융감독원 DART에 접수되었습니다."
                        ),
                        verified_facts={
                            "공시분류": category,
                            "기업명": corp_name,
                            "종목코드": str(row.get("stock_code") or "비상장/상장준비"),
                            "보고서명": report_nm,
                            "접수일자": str(row.get("rcept_dt") or end_dt.strftime("%Y%m%d")),
                        },
                        tags=["공시", "DART", "주식", "기업", category, report_nm],
                    )
                )
                if len(items) >= max_items:
                    break
        except Exception as exc:
            print(f"[finance_realty] DART API 수집 경고: {exc}")

    # 2) 청약홈 공공데이터 공식 API
    apply_key = os.getenv("APPLYHOME_API_KEY", "").strip()
    if apply_key and len(items) < max_items:
        try:
            params = urllib.parse.urlencode(
                {
                    "serviceKey": apply_key,
                    "page": "1",
                    "perPage": str(max_items),
                }
            )
            url = f"https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/getAPTLttotPblancDetail?{params}"
            data = _http_get_json(url)
            rows = data.get("data", []) if isinstance(data, dict) else []
            for row in rows[: max_items - len(items)]:
                pblanc_no = str(row.get("PBLANC_NO") or "")
                house_nm = str(row.get("HOUSE_NM") or "").strip()
                link = str(row.get("PBLANC_URL") or "https://www.applyhome.co.kr/").strip()
                if not pblanc_no or not house_nm:
                    continue
                items.append(
                    RawItem(
                        item_id=f"applyhome-{pblanc_no}",
                        topic="finance_realty",
                        source_name="청약홈 공식 API",
                        title=f"[청약공고] {house_nm} ({row.get('SUBSCRPT_AREA_CODE_NM', '전국')})",
                        source_url=link,
                        published_at=str(row.get("RCRIT_PBLANC_DE") or today_kst_str()),
                        raw_summary=(
                            f"위치: {row.get('HSSPLY_ADRES', '공고 참조')} / "
                            f"공급규모: {row.get('TOT_SUPLY_HSHLDCO', '공고 참조')}세대"
                        ),
                        verified_facts={
                            "단지명": house_nm,
                            "지역": str(row.get("SUBSCRPT_AREA_CODE_NM") or "공고 참조"),
                            "접수기간": f"{row.get('RCEPT_BGNDE', '')} ~ {row.get('RCEPT_ENDDE', '')}",
                            "당첨자발표": str(row.get("PRZWNER_PRESNATN_DE") or "공고 참조"),
                        },
                        tags=["청약", "부동산", "분양"],
                    )
                )
        except Exception as exc:
            print(f"[finance_realty] 청약홈 API 수집 경고: {exc}")

    # 3) DART/청약홈 API 키가 아직 없을 때 금융감독원 DART 공식 RSS로 즉시 실시간 공시 수집
    if not items:
        items.extend(_collect_dart_public_rss(max_items))

    return items[:max_items]
