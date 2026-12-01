from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

TOPIC_COLORS_INT = {
    "gov_support": 0x0F766E,
    "finance_realty": 0x1D4ED8,
    "trend_sourcing": 0xB45309,
    "global_sec": 0x7C3AED,
}


class DiscordPublisher:
    """
    이메일 기반 무료 알림 채널(Discord Webhook) 발송기.
    - 전화번호 없이 Discord 무료 서버/채널의 Webhook URL 1개만으로 자동 발송
    - 화이트햇 가드레일(야간 방해 금지, 일일 1회 한도, 제휴 15% 이하) 동일 적용
    """

    def __init__(self) -> None:
        self.webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
        self.admin_webhook_url = (
            os.getenv("DISCORD_ADMIN_WEBHOOK_URL", "").strip() or self.webhook_url
        )

    def _post_webhook(self, url: str, payload: dict[str, Any]) -> bool:
        if not url:
            return False
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": "WhiteHatRevenueAgent/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status in (200, 204)
        except Exception as exc:
            print(f"[discord] 웹훅 발송 실패: {exc}")
            return False

    def build_digest_payload(
        self,
        topic: str,
        topic_label: str,
        items: list[dict[str, Any]],
        base_url: str,
        selected_offer: dict[str, Any] | None,
        disclosures: list[str],
    ) -> dict[str, Any]:
        fields: list[dict[str, Any]] = []
        for idx, rec in enumerate(items[:5], start=1):
            p = rec["payload"]
            detail_url = f"{base_url.rstrip('/')}/posts/{rec['web_slug']}.html"
            first_bullet = (p.get("summary_bullets") or [""])[0][:180]
            fields.append(
                {
                    "name": f"{idx}. {p['headline'][:240]}",
                    "value": f"{first_bullet}\n[상세 요약 및 공식 원문 보기]({detail_url})",
                    "inline": False,
                }
            )

        if selected_offer:
            label = "제휴 참고 (1건 엄선)" if selected_offer.get("is_affiliate") else "실무 자료"
            fields.append(
                {
                    "name": f"💡 {label}",
                    "value": f"[{selected_offer['title']}]({selected_offer['tracked_url']})",
                    "inline": False,
                }
            )

        footer_text = " | ".join(disclosures)[:1900]
        embed = {
            "title": f"📌 [{topic_label}] 오늘의 화이트햇 핵심 요약 ({len(items)}건)",
            "color": TOPIC_COLORS_INT.get(topic, 0x2563EB),
            "fields": fields,
            "footer": {"text": footer_text} if footer_text else {},
        }
        return {
            "username": "데일리 실용 인사이트 봇",
            "embeds": [embed],
        }

    def send_channel_digest(self, payload: dict[str, Any], dry_run: bool = False) -> bool:
        if dry_run or not self.webhook_url:
            print("\n--- [Discord Digest Preview] ---")
            embed = payload["embeds"][0]
            print(embed["title"])
            for f in embed.get("fields", []):
                print(f"  - {f['name']}")
            print("--- [End Discord Preview] ---\n")
            return False
        return self._post_webhook(self.webhook_url, payload)

    def send_admin_report(self, report_text: str, dry_run: bool = False) -> bool:
        if dry_run or not self.admin_webhook_url:
            print("\n--- [Discord Admin Report Preview] ---")
            print(report_text)
            print("--- [End Discord Report] ---\n")
            return False
        payload = {
            "username": "AI 수익 최적화 리포터",
            "content": report_text[:1950],
        }
        return self._post_webhook(self.admin_webhook_url, payload)
