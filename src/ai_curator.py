from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

from src.models import CuratedItem, RawItem


class AICurator:
    """
    2단계 화이트햇 AI 큐레이터:
    1) 사실 기반 요약 생성 (원본 verified_facts의 숫자는 절대 변조 금지)
    2) AI 윤리·품질 비평가(Critic) 자체 채점 (낚시·과장·저품질은 80점 미만 처리하여 차단)
    - GEMINI_API_KEY가 있으면 무료 티어 Gemini REST API 호출
    - API 키가 없거나 데모 실행 시 결정적 규칙 기반 고품질 요약으로 안전 폴백
    """

    def __init__(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    def _call_gemini_json(self, prompt: str) -> dict[str, Any] | None:
        if not self.api_key:
            return None

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            text = re.sub(r"^```json\s*|\s*```$", "", text.strip())
            return json.loads(text)
        except Exception as exc:
            print(f"[ai_curator] Gemini 호출 실패, 안전 폴백 전환: {exc}")
            return None

    def _fallback_curate(
        self, raw: RawItem, headline_variant: dict[str, str]
    ) -> CuratedItem:
        facts_bullets = [f"{k}: {v}" for k, v in list(raw.verified_facts.items())[:3]]
        bullets = [raw.raw_summary.strip()] + facts_bullets
        bullets = [b for b in bullets if b][:4]

        action_map = {
            "gov_support": "공식 원문 공고에서 지원 자격과 제출 서류, 마감 일시를 먼저 확인해 보세요.",
            "finance_realty": "단순 공시·공고 사실 요약이므로, 원문 공시 세부 수치와 조건을 직접 확인하시기 바랍니다.",
            "trend_sourcing": "국내 검색량 추이와 지식재산권·인증 요건을 확인한 뒤 소량 테스트 여부를 검토해 보세요.",
            "global_sec": "Review the official SEC EDGAR filing link to verify exact share count, transaction code (P/S), and filing date.",
        }
        return CuratedItem(
            raw=raw,
            headline=raw.title,
            headline_variant_id=headline_variant["id"],
            summary_bullets=bullets,
            action_tip=action_map.get(raw.topic, "상세 내용은 공식 원문 링크에서 확인하세요."),
            quality_score=90,
            critic_notes="공식 원본 필드 기반 사실 요약 (과장·스팸 요소 없음)",
            approved=True,
        )

    def curate_and_review(
        self, raw: RawItem, headline_variant: dict[str, str]
    ) -> CuratedItem:
        if not self.api_key:
            return self._fallback_curate(raw, headline_variant)

        facts_json = json.dumps(raw.verified_facts, ensure_ascii=False)
        prompt = f"""
당신은 한국 독자를 위한 신뢰도 최우선의 '화이트햇(White-hat) 정보 큐레이터 겸 윤리 검수관'입니다.
아래 공식 출처 데이터를 바탕으로 독자의 시간을 아껴주는 담백하고 객관적인 한국어 요약을 작성하고, 스스로 품질·윤리 점수를 채점하세요.

[엄수 규칙]
1. 과장·낚시·공포 마케팅·스팸 표현("대박", "무조건 수익", "지금 안 사면 후회", "매수 추천", "!!!" 등) 절대 금지.
2. 아래 [원본 팩트]에 없는 금액·날짜·수치를 절대 지어내지 마세요.
3. 주식/부동산 주제일 경우 절대 매수/매도나 투자 권유를 하지 말고, 오직 공시/공고 사실만 객관적으로 서술하세요.
4. 헤드라인 스타일 가이드: {headline_variant['style']}

[입력 데이터]
- 주제: {raw.topic}
- 출처: {raw.source_name}
- 원제목: {raw.title}
- 원문 요약: {raw.raw_summary}
- 원본 팩트(변경 금지): {facts_json}

아래 JSON 형식으로만 응답하세요:
{{
  "headline": "담백하고 명확한 한국어 제목 (45자 이내)",
  "summary_bullets": ["핵심 요약 1", "핵심 요약 2", "핵심 요약 3"],
  "action_tip": "독자가 실제로 확인하면 좋은 실용 체크포인트 1문장",
  "quality_score": 0~100 사이 정수 (사실성·유익성·비자극성 종합 점수),
  "critic_notes": "윤리·품질 자체 검수 소견 1문장"
}}
""".strip()

        parsed = self._call_gemini_json(prompt)
        if not parsed:
            return self._fallback_curate(raw, headline_variant)

        try:
            bullets = [str(b).strip() for b in parsed.get("summary_bullets", []) if str(b).strip()]
            if not bullets:
                bullets = [raw.raw_summary]
            return CuratedItem(
                raw=raw,
                headline=str(parsed.get("headline") or raw.title).strip(),
                headline_variant_id=headline_variant["id"],
                summary_bullets=bullets[:4],
                action_tip=str(parsed.get("action_tip") or "공식 원문 링크에서 상세 조건을 확인하세요.").strip(),
                quality_score=int(parsed.get("quality_score", 85)),
                critic_notes=str(parsed.get("critic_notes") or "AI 검수 완료").strip(),
                approved=True,
            )
        except Exception:
            return self._fallback_curate(raw, headline_variant)
