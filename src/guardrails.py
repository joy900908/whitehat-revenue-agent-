from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from src.models import AuditResult, CuratedItem
from src.storage import AgentStorage, now_kst


class WhiteHatGuardrails:
    """불법·저작권 침해·스팸·과장 광고·유사투자자문 위반을 코드 레벨에서 차단하는 가드레일."""

    def __init__(self, policy_path: Path) -> None:
        with policy_path.open("r", encoding="utf-8") as f:
            self.policy: dict[str, Any] = json.load(f)

    def is_quiet_hours(self, current_time: datetime | None = None) -> bool:
        t = current_time or now_kst()
        qh = self.policy["quiet_hours_kst"]
        start_min = int(qh["start_hour"]) * 60
        end_min = int(qh["end_hour"]) * 60 + int(qh.get("end_minute", 0))
        cur_min = t.hour * 60 + t.minute
        if start_min > end_min:
            return cur_min >= start_min or cur_min < end_min
        return start_min <= cur_min < end_min

    def can_dispatch_channel(
        self,
        storage: AgentStorage,
        channel: str,
        topic: str,
        current_time: datetime | None = None,
        ignore_quiet_hours: bool = False,
    ) -> AuditResult:
        reasons: list[str] = []
        if not ignore_quiet_hours and self.is_quiet_hours(current_time):
            reasons.append("야간 방해 금지 시간대(21:00~07:30 KST)이므로 발송을 보류합니다.")

        max_per_day = int(self.policy["rate_limits"]["max_telegram_messages_per_day_per_topic"])
        sent_today = storage.count_dispatches_today(channel, topic)
        if sent_today >= max_per_day:
            reasons.append(
                f"스팸 방지 한도 도달: '{channel}:{topic}' 채널은 오늘 이미 {sent_today}/{max_per_day}회 발송되었습니다."
            )

        return AuditResult(passed=len(reasons) == 0, reasons=reasons)

    def can_dispatch_telegram(
        self,
        storage: AgentStorage,
        topic: str,
        current_time: datetime | None = None,
        ignore_quiet_hours: bool = False,
    ) -> AuditResult:
        return self.can_dispatch_channel(
            storage, "telegram", topic, current_time=current_time, ignore_quiet_hours=ignore_quiet_hours
        )

    def is_valid_source_url(self, url: str) -> bool:
        if not url:
            return False
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)

    def find_blocked_phrases(self, text: str) -> list[str]:
        found: list[str] = []
        normalized = re.sub(r"\s+", " ", text)
        for phrase in self.policy.get("blocked_phrases", []):
            if phrase in normalized:
                found.append(phrase)
        return found

    def has_spam_formatting(self, text: str) -> list[str]:
        issues: list[str] = []
        if re.search(r"[!?]{3,}", text):
            issues.append("과도한 느낌표/물음표(3회 이상 연속) 사용")
        if re.search(r"(무료\s*입장|리딩|원금\s*회복|지금\s*바로\s*클릭)", text):
            issues.append("스팸성 유도 문구 감지")
        return issues

    def audit_curated_item(self, item: CuratedItem) -> AuditResult:
        reasons: list[str] = []
        qt = self.policy["quality_thresholds"]

        if qt.get("require_source_url", True) and not self.is_valid_source_url(item.raw.source_url):
            reasons.append("공식 원문 출처 URL이 누락되었거나 유효하지 않습니다.")

        full_text = "\n".join([item.headline, *item.summary_bullets, item.action_tip])

        blocked = self.find_blocked_phrases(full_text)
        if blocked:
            reasons.append(f"금지된 과장·낚시·투자권유 표현 감지: {', '.join(blocked)}")

        spam_issues = self.has_spam_formatting(full_text)
        reasons.extend(spam_issues)

        min_score = int(qt.get("min_critic_score", 80))
        if item.quality_score < min_score:
            reasons.append(
                f"AI 품질·윤리 검수 점수 미달 ({item.quality_score}점 < 기준 {min_score}점): {item.critic_notes}"
            )

        # 금융/부동산 주제는 추가적인 투자권유 표현 엄격 차단
        if item.raw.topic == "finance_realty":
            if re.search(r"(사야\s*합니다|매수\s*기회|목표가\s*\d+|무조건\s*오릅니다)", full_text):
                reasons.append("유사투자자문 오해 소지가 있는 투자 권유 표현이 감지되었습니다.")

        return AuditResult(passed=len(reasons) == 0, reasons=reasons, sanitized_text=full_text)

    def check_promo_ratio(self, info_text: str, promo_text: str) -> AuditResult:
        if not promo_text.strip():
            return AuditResult(passed=True)
        total_len = max(1, len(info_text.strip()) + len(promo_text.strip()))
        ratio = len(promo_text.strip()) / total_len
        max_ratio = float(self.policy["rate_limits"].get("max_promo_text_ratio", 0.15))
        if ratio > max_ratio:
            return AuditResult(
                passed=False,
                reasons=[
                    f"제휴/추천 문구 비중({ratio:.1%})이 허용 상한({max_ratio:.0%})을 초과했습니다."
                ],
            )
        return AuditResult(passed=True)

    def get_disclosures(self, topic: str, has_affiliate: bool) -> list[str]:
        disclosures: list[str] = []
        d_map = self.policy.get("disclosures", {})
        if topic in d_map:
            disclosures.append(d_map[topic])
        if has_affiliate and "affiliate" in d_map:
            disclosures.append(d_map["affiliate"])
        return disclosures
