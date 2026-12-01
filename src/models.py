from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RawItem:
    """공식 API/RSS에서 수집한 원본 사실 데이터 (할루시네이션 방지용 원본 필드 보존)."""

    item_id: str
    topic: str  # "gov_support" | "finance_realty" | "trend_sourcing"
    source_name: str
    title: str
    source_url: str
    published_at: str
    raw_summary: str
    verified_facts: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)


@dataclass
class CuratedItem:
    """AI 요약 및 윤리/품질 검수를 거친 최종 콘텐츠."""

    raw: RawItem
    headline: str
    headline_variant_id: str
    summary_bullets: list[str]
    action_tip: str
    quality_score: int
    critic_notes: str
    approved: bool = False


@dataclass
class MonetizationOffer:
    """맥락에 맞는 합법적 수익 오퍼(제휴, CPA, 디지털 상품 등)."""

    offer_id: str
    topic: str
    keywords: list[str]
    offer_type: str
    title: str
    description: str
    url: str
    estimated_epc_krw: float
    is_affiliate: bool
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.offer_id,
            "topic": self.topic,
            "keywords": self.keywords,
            "type": self.offer_type,
            "title": self.title,
            "description": self.description,
            "url": self.url,
            "estimated_epc_krw": self.estimated_epc_krw,
            "is_affiliate": self.is_affiliate,
            "enabled": self.enabled,
        }


@dataclass
class AuditResult:
    """화이트햇 윤리·스팸·법규 가드레일 검사 결과."""

    passed: bool
    reasons: list[str] = field(default_factory=list)
    sanitized_text: str = ""
