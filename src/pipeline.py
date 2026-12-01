from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

# 프로젝트 루트를 sys.path에 추가
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.ai_curator import AICurator
from src.collectors.finance_realty import collect_finance_realty
from src.collectors.gov_support import collect_gov_support
from src.collectors.trend_sourcing import collect_trend_sourcing
from src.guardrails import WhiteHatGuardrails
from src.models import RawItem
from src.publishers.sns_promoter import SNSPromoter
from src.publishers.telegram_pub import TelegramPublisher
from src.publishers.web_builder import TOPIC_LABELS, WebArchiveBuilder, make_slug
from src.revenue_optimizer import RevenueOptimizer
from src.storage import AgentStorage

COLLECTOR_MAP = {
    "gov_support": collect_gov_support,
    "finance_realty": collect_finance_realty,
    "trend_sourcing": collect_trend_sourcing,
}


def run_daily_pipeline(
    topics: list[str],
    demo: bool = False,
    dry_run: bool = False,
    ignore_quiet_hours: bool = False,
    db_path: Path | None = None,
    docs_dir: Path | None = None,
) -> dict[str, Any]:
    storage = AgentStorage(db_path or (ROOT_DIR / "data" / "agent.db"))
    guardrails = WhiteHatGuardrails(ROOT_DIR / "config" / "policies.json")
    optimizer = RevenueOptimizer(ROOT_DIR / "config" / "monetization.json", storage)
    curator = AICurator()
    web_builder = WebArchiveBuilder(docs_dir or (ROOT_DIR / "docs"))
    telegram = TelegramPublisher()

    max_per_digest = int(guardrails.policy["rate_limits"].get("max_items_per_digest", 5))
    base_url = os.getenv(
        "SITE_BASE_URL", "https://joy900908.github.io/whitehat-revenue-agent-"
    ).rstrip("/")

    stats: dict[str, Any] = {
        "collected": 0,
        "approved": 0,
        "blocked": 0,
        "telegram_sent_topics": [],
        "skipped_reasons": [],
    }

    for topic in topics:
        collector_fn = COLLECTOR_MAP.get(topic)
        if not collector_fn:
            continue

        raw_items: list[RawItem] = collector_fn(demo=demo, max_items=max_per_digest)
        stats["collected"] += len(raw_items)

        new_topic_records: list[dict[str, Any]] = []
        headline_variant = optimizer.select_headline_variant(topic)

        for raw in raw_items:
            if storage.is_published(raw.item_id):
                continue

            curated = curator.curate_and_review(raw, headline_variant)
            audit = guardrails.audit_curated_item(curated)
            if not audit.passed:
                stats["blocked"] += 1
                stats["skipped_reasons"].append(f"[{raw.item_id}] {'; '.join(audit.reasons)}")
                continue

            # 맥락에 꼭 맞는 합법적 오퍼 1건만 AI 최적화 선택 (없으면 None)
            context_text = curated.headline + " " + " ".join(curated.summary_bullets)
            best_offer = optimizer.select_best_offer(topic, context_text, raw.tags)
            offer_payload = None
            has_affiliate = False
            if best_offer:
                tracked_url = optimizer.build_tracked_url(
                    best_offer.url, "web", topic, best_offer.offer_id, headline_variant["id"]
                )
                offer_payload = {
                    "id": best_offer.offer_id,
                    "title": best_offer.title,
                    "description": best_offer.description,
                    "tracked_url": tracked_url,
                    "is_affiliate": best_offer.is_affiliate,
                }
                has_affiliate = best_offer.is_affiliate
                storage.record_impression("offer", best_offer.offer_id, topic)

            storage.record_impression("headline", headline_variant["id"], topic)

            disclosures = guardrails.get_disclosures(topic, has_affiliate=has_affiliate)
            slug = make_slug(raw.item_id)
            payload = {
                "headline": curated.headline,
                "source_name": raw.source_name,
                "source_url": raw.source_url,
                "verified_facts": raw.verified_facts,
                "summary_bullets": curated.summary_bullets,
                "action_tip": curated.action_tip,
                "quality_score": curated.quality_score,
                "critic_notes": curated.critic_notes,
                "offer": offer_payload,
                "disclosures": disclosures,
            }

            storage.save_published_item(
                item_id=raw.item_id,
                topic=topic,
                title=curated.headline,
                source_url=raw.source_url,
                web_slug=slug,
                offer_id=best_offer.offer_id if best_offer else None,
                headline_variant_id=headline_variant["id"],
                quality_score=curated.quality_score,
                payload=payload,
            )
            stats["approved"] += 1
            new_topic_records.append(
                {
                    "item_id": raw.item_id,
                    "topic": topic,
                    "web_slug": slug,
                    "payload": payload,
                }
            )

        # 텔레그램 발송: 신규 승인 아이템이 있을 때만 + 스팸/야간 가드레일 통과 시
        if new_topic_records:
            dispatch_check = guardrails.can_dispatch_telegram(
                storage, topic, ignore_quiet_hours=ignore_quiet_hours
            )
            if not dispatch_check.passed:
                stats["skipped_reasons"].extend(dispatch_check.reasons)
                continue

            topic_label = TOPIC_LABELS.get(topic, (topic, ""))[0]
            digest_offer = new_topic_records[0]["payload"].get("offer")
            if digest_offer:
                digest_offer = dict(digest_offer)
                digest_offer["tracked_url"] = optimizer.build_tracked_url(
                    digest_offer["tracked_url"],
                    "telegram",
                    topic,
                    digest_offer["id"],
                    headline_variant["id"],
                )
            disclosures = guardrails.get_disclosures(
                topic, has_affiliate=bool(digest_offer and digest_offer.get("is_affiliate"))
            )
            info_text, promo_and_footer = telegram.format_digest_message(
                topic_label=topic_label,
                items=new_topic_records,
                base_url=base_url,
                selected_offer=digest_offer,
                disclosures=disclosures,
            )

            # 제휴 비중 15% 이하 가드레일 검증 (초과 시 추천 문구 자동 제거 후 순수 정보만 발송)
            promo_only = digest_offer["title"] if digest_offer else ""
            ratio_check = guardrails.check_promo_ratio(info_text, promo_only)
            if not ratio_check.passed:
                _, promo_and_footer = telegram.format_digest_message(
                    topic_label=topic_label,
                    items=new_topic_records,
                    base_url=base_url,
                    selected_offer=None,
                    disclosures=guardrails.get_disclosures(topic, has_affiliate=False),
                )

            full_msg = f"{info_text}\n\n{promo_and_footer}".strip()
            sent = telegram.send_channel_digest(full_msg, dry_run=dry_run)
            if sent or dry_run:
                storage.log_dispatch("telegram", topic, len(new_topic_records))
                stats["telegram_sent_topics"].append(topic)

    # 무료 정적 웹사이트(애드센스 + SEO + 제휴 아카이브) 항상 최신 상태로 재빌드
    all_records = storage.get_all_published_items(limit=120)
    build_info = web_builder.build_site(all_records)
    stats["web_build"] = build_info

    # 스레드/블로그 자동 모객(Growth Loop) 콘텐츠 생성 및 Threads API 연동 시 자동 게시
    sns_promoter = SNSPromoter(docs_dir or (ROOT_DIR / "docs"))
    stats["sns_promotion"] = sns_promoter.generate_and_publish(
        all_records, base_url=base_url, dry_run=dry_run
    )
    return stats


def run_weekly_optimizer(dry_run: bool = False, db_path: Path | None = None) -> str:
    storage = AgentStorage(db_path or (ROOT_DIR / "data" / "agent.db"))
    optimizer = RevenueOptimizer(ROOT_DIR / "config" / "monetization.json", storage)
    imported = optimizer.import_external_metrics(ROOT_DIR / "data" / "metrics_import.json")
    report = optimizer.run_weekly_optimization()
    if imported > 0:
        report = f"📥 외부 성과 지표 {imported}건 자동 반영 완료\n\n" + report
    TelegramPublisher().send_admin_report(report, dry_run=dry_run)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="White-Hat Autonomous Revenue Curation Agent")
    parser.add_argument(
        "--topic",
        choices=["all", "gov_support", "finance_realty", "trend_sourcing"],
        default="all",
        help="실행할 주제 선택 (기본값: all)",
    )
    parser.add_argument("--demo", action="store_true", help="공식 양식 샘플 데이터로 테스트 실행")
    parser.add_argument("--dry-run", action="store_true", help="텔레그램 실제 발송 없이 미리보기만 출력")
    parser.add_argument(
        "--ignore-quiet-hours",
        action="store_true",
        help="테스트 시 야간 방해 금지 시간대 체크 무시",
    )
    parser.add_argument(
        "--weekly-optimize",
        action="store_true",
        help="주간 AI 수익 최적화 및 리포트 실행",
    )
    args = parser.parse_args()

    if args.weekly_optimize:
        run_weekly_optimizer(dry_run=args.dry_run)
        return

    topics = (
        ["gov_support", "finance_realty", "trend_sourcing"]
        if args.topic == "all"
        else [args.topic]
    )
    stats = run_daily_pipeline(
        topics=topics,
        demo=args.demo,
        dry_run=args.dry_run,
        ignore_quiet_hours=args.ignore_quiet_hours,
    )
    print("=== Pipeline Execution Summary ===")
    print(stats)


if __name__ == "__main__":
    main()
