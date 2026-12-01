from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any

from src.models import RawItem
from src.storage import today_kst_str


def _http_get_json(url: str, timeout: int = 15) -> Any:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "WhiteHatCurationAgent/1.0 (+official-api-client)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _collect_gov_public_rss(max_items: int) -> list[RawItem]:
    """API 키 미설정 시 작동하는 공개 RSS 폴백 (정부지원사업·소상공인·창업 공고 최신 동향)."""
    query = urllib.parse.quote("정부지원사업 OR 소상공인 지원사업 모집 OR 창업지원 공고")
    url = f"https://news.google.com/rss/search?q={query}&hl=ko&gl=KR&ceid=KR:ko"
    items: list[RawItem] = []
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        channel = root.find("channel")
        if channel is None:
            return []
        for entry in channel.findall("item")[:max_items]:
            title = (entry.findtext("title") or "").strip()
            link = (entry.findtext("link") or "").strip()
            pub_date = (entry.findtext("pubDate") or today_kst_str()).strip()
            source_el = entry.find("source")
            source_nm = (source_el.text or "공고 동향 피드").strip() if source_el is not None else "공고 동향 피드"
            if not title or not link:
                continue
            item_hash = hashlib.sha256(f"govrss-{title}".encode("utf-8")).hexdigest()[:12]
            items.append(
                RawItem(
                    item_id=f"gov-rss-{item_hash}",
                    topic="gov_support",
                    source_name=f"{source_nm} (공개 RSS)",
                    title=title,
                    source_url=link,
                    published_at=today_kst_str(),
                    raw_summary=f"정부·지자체 지원사업 및 소상공인·창업 지원 관련 최신 공고 소식입니다: {title}",
                    verified_facts={
                        "정보출처": source_nm,
                        "등록일시": pub_date[:25],
                        "확인사항": "공식 공고문 및 신청 자격은 원문 링크에서 반드시 재확인 필요",
                    },
                    tags=["지원", "소상공인", "창업", "정책자금", "기업"],
                )
            )
    except Exception as exc:
        print(f"[gov_support] 공개 RSS 폴백 경고: {exc}")
    return items


def collect_gov_support(demo: bool = False, max_items: int = 5) -> list[RawItem]:
    """
    주제 1: 정부지원금(기업마당) 및 나라장터 입찰 공고 공식 공공데이터 API 수집기.
    - 기업마당 Open API: https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do
    - 나라장터 Open API: 공공데이터포털 조달청 입찰공고정보서비스
    """
    if demo:
        today = today_kst_str()
        return [
            RawItem(
                item_id=f"gov-bizinfo-demo-{today}-1",
                topic="gov_support",
                source_name="기업마당 (중소벤처기업부 공식 API)",
                title="2026년 소상공인·1인기업 스마트 기술 보급 및 온라인 판로 지원사업 모집",
                source_url="https://www.bizinfo.go.kr/web/lay1/bbs/S1T122C128/AS/74/list.do",
                published_at=today,
                raw_summary=(
                    "소상공인 및 초기 창업기업을 대상으로 AI 업무 자동화 도구, 온라인 상세페이지 제작, "
                    "디지털 마케팅 비용의 최대 70%(기업당 최대 500만 원)를 바우처 형태로 지원하는 사업입니다."
                ),
                verified_facts={
                    "주관기관": "중소벤처기업부 · 소상공인시장진흥공단",
                    "지원규모": "최대 500만 원 (자부담 30%)",
                    "지원대상": "소상공인 및 업력 3년 미만 초기기업",
                    "신청마감": "예산 소진 시까지 (선착순 접수)",
                },
                tags=["지원", "소상공인", "창업", "바우처", "정책자금"],
            ),
            RawItem(
                item_id=f"gov-g2b-demo-{today}-2",
                topic="gov_support",
                source_name="나라장터 (조달청 공식 API)",
                title="공공기관 생성형 AI 민원 안내 웹서비스 구축 및 유지보수 용역 입찰 공고",
                source_url="https://www.g2b.go.kr/",
                published_at=today,
                raw_summary=(
                    "지방자치단체 민원 안내용 웹 챗봇 구축 및 연간 유지보수 사업으로, "
                    "중소 소프트웨어 사업자 참여가 가능한 제한경쟁 입찰 건입니다."
                ),
                verified_facts={
                    "수요기관": "공공기관 디지털혁신단",
                    "배정예산": "8,500만 원 (부가세 포함)",
                    "계약방법": "제한경쟁 (협상에 의한 계약)",
                    "입찰마감": "공고일로부터 14일 이내",
                },
                tags=["입찰", "나라장터", "소프트웨어", "기업", "R&D"],
            ),
        ][:max_items]

    items: list[RawItem] = []

    # 1) 기업마당 공식 API (BIZINFO_API_KEY)
    biz_key = os.getenv("BIZINFO_API_KEY", "").strip()
    if biz_key:
        try:
            params = urllib.parse.urlencode(
                {
                    "crtfcKey": biz_key,
                    "dataType": "json",
                    "searchCnt": str(max_items),
                }
            )
            url = f"https://www.bizinfo.go.kr/uss/rss/bizinfoApi.do?{params}"
            data = _http_get_json(url)
            rows = data.get("jsonArray", []) if isinstance(data, dict) else []
            for row in rows[:max_items]:
                pblanc_id = str(row.get("pblancId") or row.get("seq") or "")
                title = str(row.get("pblancNm") or "").strip()
                link = str(row.get("pblancUrl") or "").strip()
                if link and not link.startswith("http"):
                    link = f"https://www.bizinfo.go.kr{link}"
                if not pblanc_id or not title or not link:
                    continue
                items.append(
                    RawItem(
                        item_id=f"bizinfo-{pblanc_id}",
                        topic="gov_support",
                        source_name="기업마당 공식 API",
                        title=title,
                        source_url=link,
                        published_at=str(row.get("creatPnttm") or today_kst_str())[:10],
                        raw_summary=str(row.get("bsnsSumryCn") or title)[:600],
                        verified_facts={
                            "소관기관": str(row.get("jrsdInsttNm") or "공고 참조"),
                            "수행기관": str(row.get("excInsttNm") or "공고 참조"),
                            "신청기간": str(row.get("reqstBeginEndDe") or "공고 참조"),
                            "분야": str(row.get("pldirSportRealmLclasCodeNm") or "지원사업"),
                        },
                        tags=["지원", "정책자금", "창업", "기업", str(row.get("pldirSportRealmLclasCodeNm") or "")],
                    )
                )
        except Exception as exc:
            print(f"[gov_support] 기업마당 API 수집 경고: {exc}")

    # 2) 조달청 나라장터 입찰공고 공식 API (G2B_API_KEY)
    g2b_key = os.getenv("G2B_API_KEY", "").strip()
    if g2b_key and len(items) < max_items:
        try:
            today_compact = datetime.now().strftime("%Y%m%d")
            params = urllib.parse.urlencode(
                {
                    "serviceKey": g2b_key,
                    "numOfRows": str(max_items),
                    "pageNo": "1",
                    "inqryDiv": "1",
                    "inqryBgnDt": f"{today_compact}0000",
                    "inqryEndDt": f"{today_compact}2359",
                    "type": "json",
                }
            )
            url = (
                "https://apis.data.go.kr/1230000/BidPublicInfoService04/"
                f"getBidPblancListInfoServc01?{params}"
            )
            data = _http_get_json(url)
            body = data.get("response", {}).get("body", {})
            rows = body.get("items", []) or []
            for row in rows[: max_items - len(items)]:
                bid_no = str(row.get("bidNtceNo") or "")
                title = str(row.get("bidNtceNm") or "").strip()
                link = str(row.get("bidNtceDtlUrl") or "https://www.g2b.go.kr/").strip()
                if not bid_no or not title:
                    continue
                budget = row.get("asignBdgtAmt") or row.get("presmptPrce") or "공고 참조"
                items.append(
                    RawItem(
                        item_id=f"g2b-{bid_no}",
                        topic="gov_support",
                        source_name="나라장터 공식 API",
                        title=title,
                        source_url=link,
                        published_at=today_kst_str(),
                        raw_summary=f"발주기관: {row.get('ntceInsttNm', '공고 참조')} / 배정예산: {budget}",
                        verified_facts={
                            "공고기관": str(row.get("ntceInsttNm") or "공고 참조"),
                            "수요기관": str(row.get("dminsttNm") or "공고 참조"),
                            "배정예산": str(budget),
                            "입찰마감": str(row.get("bidClseDt") or "공고 참조"),
                        },
                        tags=["입찰", "나라장터", "기업", "용역"],
                    )
                )
        except Exception as exc:
            print(f"[gov_support] 나라장터 API 수집 경고: {exc}")

    # 3) API 키가 아직 등록되지 않았을 때 공개 RSS 폴백으로 즉시 실데이터 수집
    if not items:
        items.extend(_collect_gov_public_rss(max_items))

    return items[:max_items]
