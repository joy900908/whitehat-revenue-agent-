from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from src.storage import now_kst, today_kst_str


class SNSPromoter:
    """
    화이트햇 자동 모객(Growth Loop) 모듈:
    - 매일 가장 유익한 브리핑 1건을 스레드(Threads)/블로그용 담백한 요약 카드로 자동 생성
    - 스팸성 홍보 배제: 유익한 핵심 정보 + 전체 아카이브 링크 1줄만 포함
    - THREADS_ACCESS_TOKEN & THREADS_USER_ID가 등록되어 있으면 Meta Threads 공식 API로 자동 발행
    """

    def __init__(self, docs_dir: Path) -> None:
        self.sns_dir = docs_dir / "sns"
        self.threads_token = os.getenv("THREADS_ACCESS_TOKEN", "").strip()
        self.threads_user_id = os.getenv("THREADS_USER_ID", "").strip()

    def build_threads_post(self, record: dict[str, Any], base_url: str) -> str:
        p = record["payload"]
        detail_url = f"{base_url.rstrip('/')}/posts/{record['web_slug']}.html"
        bullets = p.get("summary_bullets", [])[:2]
        bullet_lines = "\n".join(f"· {b}" for b in bullets)
        return (
            f"[{today_kst_str()} 오늘의 실용 브리핑]\n\n"
            f"{p['headline']}\n\n"
            f"{bullet_lines}\n\n"
            f"공식 원문과 상세 조건 정리:\n{detail_url}\n\n"
            f"#데일리브리핑 #실용정보 #공식출처요약"
        )[:490]

    def build_blog_markdown(self, records: list[dict[str, Any]], base_url: str) -> str:
        lines = [
            f"# {today_kst_str()} 오늘의 공식 출처 핵심 브리핑 ({len(records)}선)",
            "",
            "매일 아침 공식 공공 API 및 글로벌 공식 피드에서 확인한 핵심 실용 정보만 담백하게 정리했습니다.",
            "",
        ]
        for idx, rec in enumerate(records[:6], start=1):
            p = rec["payload"]
            detail_url = f"{base_url.rstrip('/')}/posts/{rec['web_slug']}.html"
            lines.append(f"## {idx}. {p['headline']}")
            lines.append(f"- **출처**: {p['source_name']}")
            for b in p.get("summary_bullets", [])[:3]:
                lines.append(f"- {b}")
            lines.append(f"- **상세 조건 및 공식 원문 보기**: {detail_url}")
            lines.append("")
        lines.append("---")
        lines.append(f"전체 아카이브 및 매일 업데이트 보기: {base_url.rstrip('/')}/")
        return "\n".join(lines)

    def _publish_to_threads_api(self, text: str) -> bool:
        if not self.threads_token or not self.threads_user_id:
            return False
        try:
            # 1) Create Threads media container
            create_url = f"https://graph.threads.net/v1.0/{self.threads_user_id}/threads"
            create_data = urllib.parse.urlencode(
                {
                    "media_type": "TEXT",
                    "text": text,
                    "access_token": self.threads_token,
                }
            ).encode("utf-8")
            req1 = urllib.request.Request(create_url, data=create_data, method="POST")
            with urllib.request.urlopen(req1, timeout=15) as r1:
                creation_id = json.loads(r1.read().decode("utf-8")).get("id")
            if not creation_id:
                return False

            # 2) Publish container
            pub_url = f"https://graph.threads.net/v1.0/{self.threads_user_id}/threads_publish"
            pub_data = urllib.parse.urlencode(
                {
                    "creation_id": creation_id,
                    "access_token": self.threads_token,
                }
            ).encode("utf-8")
            req2 = urllib.request.Request(pub_url, data=pub_data, method="POST")
            with urllib.request.urlopen(req2, timeout=15) as r2:
                return "id" in json.loads(r2.read().decode("utf-8"))
        except Exception as exc:
            print(f"[sns_promoter] Threads 자동 게시 경고: {exc}")
            return False

    def generate_and_publish(
        self, records: list[dict[str, Any]], base_url: str, dry_run: bool = False
    ) -> dict[str, Any]:
        self.sns_dir.mkdir(parents=True, exist_ok=True)
        if not records:
            return {"generated": False, "threads_published": False}

        # 가장 품질 점수가 높은 대표 1건 선택
        top_record = max(records, key=lambda r: int(r.get("quality_score", 0)))
        threads_text = self.build_threads_post(top_record, base_url)
        blog_md = self.build_blog_markdown(records, base_url)

        (self.sns_dir / "latest_threads.txt").write_text(threads_text, encoding="utf-8")
        (self.sns_dir / "latest_blog.md").write_text(blog_md, encoding="utf-8")

        # 제휴 큐레이션 전용 스레드 포스트 (쿠팡 파트너스/애드픽 대가성 문구 포함)
        aff_url = os.getenv("COUPANG_PARTNERS_URL", "").strip() or "https://bitl.bz/SyA88z"
        aff_text = (
            f"[{today_kst_str()} 오늘의 실용 추천]\n\n"
            f"{top_record['payload']['headline']}\n\n"
            f"관련 인기 상품·실판매가 바로 확인:\n{aff_url}\n\n"
            f"※ 이 포스팅은 제휴 마케팅 활동의 일환으로 일정액의 수수료를 제공받을 수 있습니다."
        )[:490]
        (self.sns_dir / "latest_threads_affiliate.txt").write_text(aff_text, encoding="utf-8")

        # 스팸·도배 방지 가드: 하루 1회만 발행 허용 (중복 실행 시 자동 스킵)
        state_path = self.sns_dir / "last_published.json"
        today_str = today_kst_str()
        already_posted_today = False
        if state_path.exists():
            try:
                prev = json.loads(state_path.read_text(encoding="utf-8"))
                already_posted_today = prev.get("last_date") == today_str
            except Exception:
                already_posted_today = False

        published = False
        if not dry_run and not already_posted_today and self.threads_token and self.threads_user_id:
            published = self._publish_to_threads_api(threads_text)
            if published:
                state_path.write_text(
                    json.dumps({"last_date": today_str, "updated_at": now_kst().isoformat()}, ensure_ascii=False),
                    encoding="utf-8",
                )

        return {
            "generated": True,
            "threads_file": str(self.sns_dir / "latest_threads.txt"),
            "blog_file": str(self.sns_dir / "latest_blog.md"),
            "threads_published": published,
            "updated_at": now_kst().isoformat(),
        }
