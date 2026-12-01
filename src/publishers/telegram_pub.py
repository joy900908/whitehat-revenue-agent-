from __future__ import annotations

import json
import os
import urllib.request
from typing import Any


class TelegramPublisher:
    """
    텔레그램 공개 채널 발송기 & 운영자 주간 리포트/에러 알림기.
    - 순수 정보 요약 중심 + 내 웹페이지(애드센스) 상세보기 링크 + 맥락형 추천 최대 1건
    """

    def __init__(self) -> None:
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
        self.channel_id = os.getenv("TELEGRAM_CHANNEL_ID", "").strip()
        self.admin_chat_id = os.getenv("TELEGRAM_ADMIN_CHAT_ID", "").strip()

    def _send_message(self, chat_id: str, text: str) -> bool:
        if not self.bot_token or not chat_id:
            return False
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text[:4000],
            "disable_web_page_preview": False,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return bool(result.get("ok"))
        except Exception as exc:
            print(f"[telegram] 발송 실패: {exc}")
            return False

    def format_digest_message(
        self,
        topic_label: str,
        items: list[dict[str, Any]],
        base_url: str,
        selected_offer: dict[str, Any] | None,
        disclosures: list[str],
    ) -> tuple[str, str]:
        """(순수 정보 텍스트, 홍보 텍스트)를 분리 반환하여 가드레일 비율 검증 지원."""
        info_lines = [f"📌 [{topic_label}] 오늘의 핵심 요약 ({len(items)}건)", ""]
        for idx, rec in enumerate(items, start=1):
            p = rec["payload"]
            detail_url = f"{base_url.rstrip('/')}/posts/{rec['web_slug']}.html"
            first_bullet = p["summary_bullets"][0] if p.get("summary_bullets") else ""
            info_lines.append(f"{idx}. {p['headline']}")
            info_lines.append(f"   · {first_bullet}")
            info_lines.append(f"   · 상세/공식원문: {detail_url}")
            info_lines.append("")

        info_text = "\n".join(info_lines).strip()

        promo_text = ""
        if selected_offer:
            label = "제휴 참고" if selected_offer.get("is_affiliate") else "실무 자료"
            promo_text = f"💡 [{label}] {selected_offer['title']}\n👉 {selected_offer['tracked_url']}"

        footer = "\n".join(disclosures)
        return info_text, (promo_text + ("\n\n" + footer if footer else "")).strip()

    def send_channel_digest(self, full_text: str, dry_run: bool = False) -> bool:
        if dry_run or not self.bot_token or not self.channel_id:
            print("\n--- [Telegram Digest Preview] ---")
            print(full_text)
            print("--- [End Preview] ---\n")
            return False
        return self._send_message(self.channel_id, full_text)

    def send_admin_report(self, text: str, dry_run: bool = False) -> bool:
        if dry_run or not self.bot_token or not self.admin_chat_id:
            print("\n--- [Admin Report Preview] ---")
            print(text)
            print("--- [End Report] ---\n")
            return False
        return self._send_message(self.admin_chat_id, text)
