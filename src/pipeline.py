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
from src.collectors.global_sec import collect_global_sec
from src.collectors.gov_support import collect_gov_support
from src.collectors.trend_sourcing import collect_trend_sourcing
from src.guardrails import WhiteHatGuardrails
from src.models import RawItem
from src.publishers.discord_pub import DiscordPublisher
from src.publishers.email_reporter import MonthlyEmailReporter
from src.publishers.sns_promoter import SNSPromoter
from src.publishers.telegram_pub import TelegramPublisher
from src.publishers.web_builder import TOPIC_LABELS, WebArchiveBuilder, make_slug
from src.revenue_optimizer import RevenueOptimizer
from src.storage import AgentStorage

COLLECTOR_MAP = {
    "gov_support": collect_gov_support,
    "finance_realty": collect_finance_realty,
    "trend_sourcing": collect_trend_sourcing,
    "global_sec": collect_global_sec,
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
    discord = DiscordPublisher()

    max_per_digest = int(guardrails.policy["rate_limits"].get("max_items_per_digest", 5))
    base_url = os.getenv(
        "SITE_BASE_URL", "https://joy900908.github.io/whitehat-revenue-agent-"
    ).rstrip("/")

    stats: dict[str, Any] = {
        "collected": 0,
        "approved": 0,
        "blocked": 0,
        "telegram_sent_topics": [],
        "discord_sent_topics": [],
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

        # 텔레그램 & 디스코드 발송: 신규 승인 아이템이 있을 때만 + 스팸/야간 가드레일 독립 검증
        if new_topic_records:
            topic_label = TOPIC_LABELS.get(topic, (topic, ""))[0]
            digest_offer = new_topic_records[0]["payload"].get("offer")
            disclosures = guardrails.get_disclosures(
                topic, has_affiliate=bool(digest_offer and digest_offer.get("is_affiliate"))
            )
            info_text, _ = telegram.format_digest_message(
                topic_label=topic_label,
                items=new_topic_records,
                base_url=base_url,
                selected_offer=digest_offer,
                disclosures=disclosures,
            )
            promo_only = digest_offer["title"] if digest_offer else ""
            ratio_check = guardrails.check_promo_ratio(info_text, promo_only)

            # 1) 텔레그램 발송
            dispatch_check = guardrails.can_dispatch_telegram(
                storage, topic, ignore_quiet_hours=ignore_quiet_hours
            )
            if dispatch_check.passed:
                tg_offer = None
                if digest_offer and ratio_check.passed:
                    tg_offer = dict(digest_offer)
                    tg_offer["tracked_url"] = optimizer.build_tracked_url(
                        digest_offer["tracked_url"],
                        "telegram",
                        topic,
                        tg_offer["id"],
                        headline_variant["id"],
                    )
                tg_disclosures = guardrails.get_disclosures(
                    topic, has_affiliate=bool(tg_offer and tg_offer.get("is_affiliate"))
                )
                tg_info, tg_promo_and_footer = telegram.format_digest_message(
                    topic_label=topic_label,
                    items=new_topic_records,
                    base_url=base_url,
                    selected_offer=tg_offer,
                    disclosures=tg_disclosures,
                )
                full_msg = f"{tg_info}\n\n{tg_promo_and_footer}".strip()
                sent = telegram.send_channel_digest(full_msg, dry_run=dry_run)
                if sent or dry_run:
                    storage.log_dispatch("telegram", topic, len(new_topic_records))
                    stats["telegram_sent_topics"].append(topic)
            else:
                stats["skipped_reasons"].extend(dispatch_check.reasons)

            # 2) Discord 웹훅 발송 (이메일 기반 무료 알림 채널 - 야간/일일 스팸 가드레일 동일 적용)
            discord_check = guardrails.can_dispatch_channel(
                storage, "discord", topic, ignore_quiet_hours=ignore_quiet_hours
            )
            if discord_check.passed:
                discord_offer = None
                if digest_offer and ratio_check.passed:
                    discord_offer = dict(digest_offer)
                    discord_offer["tracked_url"] = optimizer.build_tracked_url(
                        digest_offer["tracked_url"],
                        "discord",
                        topic,
                        discord_offer["id"],
                        headline_variant["id"],
                    )
                discord_disclosures = guardrails.get_disclosures(
                    topic, has_affiliate=bool(discord_offer and discord_offer.get("is_affiliate"))
                )
                discord_payload = discord.build_digest_payload(
                    topic=topic,
                    topic_label=topic_label,
                    items=new_topic_records,
                    base_url=base_url,
                    selected_offer=discord_offer,
                    disclosures=discord_disclosures,
                )
                d_sent = discord.send_channel_digest(discord_payload, dry_run=dry_run)
                if d_sent or dry_run:
                    storage.log_dispatch("discord", topic, len(new_topic_records))
                    stats["discord_sent_topics"].append(topic)
            else:
                stats["skipped_reasons"].extend(discord_check.reasons)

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
    DiscordPublisher().send_admin_report(report, dry_run=dry_run)
    return report


def run_monthly_email_report(
    dry_run: bool = False,
    db_path: Path | None = None,
    docs_dir: Path | None = None,
    apply_auto_boost: bool = True,
) -> dict[str, Any]:
    storage = AgentStorage(db_path or (ROOT_DIR / "data" / "agent.db"))
    optimizer = RevenueOptimizer(ROOT_DIR / "config" / "monetization.json", storage)
    optimizer.import_external_metrics(ROOT_DIR / "data" / "metrics_import.json")
    reporter = MonthlyEmailReporter(storage)
    summary = reporter.collect_monthly_summary()

    auto_actions: list[str] = []
    if apply_auto_boost and not dry_run and summary["total_revenue_krw"] < summary["monthly_goal_krw"]:
        auto_actions = optimizer.auto_apply_revenue_boost(
            monthly_revenue_krw=summary["total_revenue_krw"],
            monthly_goal_krw=summary["monthly_goal_krw"],
            growth_config_path=ROOT_DIR / "config" / "growth_tuning.json",
        )
        # 변경된 CTA·내부 링크 전략을 즉시 웹사이트에 재빌드 반영
        WebArchiveBuilder(docs_dir or (ROOT_DIR / "docs")).build_site(
            storage.get_all_published_items(limit=120)
        )

    result = reporter.send_email(dry_run=dry_run, auto_applied_actions=auto_actions)
    result["auto_applied_actions"] = auto_actions
    # 디스코드에도 월간 리포트 요약 백업 알림 발송
    DiscordPublisher().send_admin_report(result["text_body"], dry_run=dry_run)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="White-Hat Autonomous Revenue Curation Agent")
    parser.add_argument(
        "--topic",
        choices=["all", "gov_support", "finance_realty", "trend_sourcing", "global_sec"],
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
    parser.add_argument(
        "--monthly-report",
        action="store_true",
        help="월간 수익 집계 + 목표 미달 시 AI 개선안 이메일 발송",
    )
    args = parser.parse_args()

    if args.weekly_optimize:
        run_weekly_optimizer(dry_run=args.dry_run)
        return

    if args.monthly_report:
        res = run_monthly_email_report(dry_run=args.dry_run)
        print("=== Monthly Email Report Summary ===")
        print({"sent": res["sent"], "to": res["to"], "subject": res["subject"]})
        return

    topics = (
        ["gov_support", "finance_realty", "trend_sourcing", "global_sec"]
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
