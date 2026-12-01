from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from src.guardrails import WhiteHatGuardrails
from src.models import CuratedItem, RawItem
from src.pipeline import run_daily_pipeline, run_monthly_email_report
from src.revenue_optimizer import RevenueOptimizer
from src.storage import AgentStorage, KST

ROOT = Path(__file__).resolve().parent.parent


class TestWhiteHatRevenueAgent(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.storage = AgentStorage(self.tmp_path / "test.db")
        self.guardrails = WhiteHatGuardrails(ROOT / "config" / "policies.json")
        self.optimizer = RevenueOptimizer(ROOT / "config" / "monetization.json", self.storage)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_guardrails_blocks_spam_and_illegal_investment_advice(self) -> None:
        raw = RawItem(
            item_id="bad-1",
            topic="finance_realty",
            source_name="DART",
            title="테스트 공시",
            source_url="https://dart.fss.or.kr/",
            published_at="2026-12-01",
            raw_summary="요약",
        )
        bad_item = CuratedItem(
            raw=raw,
            headline="지금 안 사면 후회!!! 무조건 수익 매수 추천",
            headline_variant_id="practical_brief",
            summary_bullets=["급등 확정 종목입니다."],
            action_tip="바로 매수하세요",
            quality_score=95,
            critic_notes="test",
        )
        result = self.guardrails.audit_curated_item(bad_item)
        self.assertFalse(result.passed)
        self.assertTrue(any("금지된" in r for r in result.reasons))

    def test_guardrails_blocks_missing_source_and_low_quality(self) -> None:
        raw = RawItem(
            item_id="bad-2",
            topic="gov_support",
            source_name="unknown",
            title="출처 없는 글",
            source_url="",
            published_at="2026-12-01",
            raw_summary="요약",
        )
        item = CuratedItem(
            raw=raw,
            headline="출처 없는 지원금 안내",
            headline_variant_id="practical_brief",
            summary_bullets=["내용"],
            action_tip="확인",
            quality_score=65,
            critic_notes="정보 부족",
        )
        result = self.guardrails.audit_curated_item(item)
        self.assertFalse(result.passed)
        self.assertGreaterEqual(len(result.reasons), 2)

    def test_quiet_hours_and_daily_rate_limit(self) -> None:
        night_kst = datetime(2026, 12, 1, 22, 30, tzinfo=KST)
        morning_kst = datetime(2026, 12, 1, 8, 15, tzinfo=KST)
        self.assertTrue(self.guardrails.is_quiet_hours(night_kst))
        self.assertFalse(self.guardrails.is_quiet_hours(morning_kst))

        check_night = self.guardrails.can_dispatch_telegram(self.storage, "gov_support", night_kst)
        self.assertFalse(check_night.passed)

        check_morning = self.guardrails.can_dispatch_telegram(self.storage, "gov_support", morning_kst)
        self.assertTrue(check_morning.passed)

        # 하루 1회 발송 후 두 번째 시도는 스팸 가드레일에 의해 차단되어야 함
        self.storage.log_dispatch("telegram", "gov_support", 3)
        check_second = self.guardrails.can_dispatch_telegram(self.storage, "gov_support", morning_kst)
        self.assertFalse(check_second.passed)

    def test_promo_ratio_guardrail(self) -> None:
        short_info = "짧은 정보입니다."
        long_promo = "아주 긴 광고 문구입니다. " * 10
        self.assertFalse(self.guardrails.check_promo_ratio(short_info, long_promo).passed)

        rich_info = "공식 출처 기반의 상세한 실무 요약 정보입니다. " * 25
        concise_promo = "관련 체크리스트 참고"
        self.assertTrue(self.guardrails.check_promo_ratio(rich_info, concise_promo).passed)

    def test_optimizer_context_matching_and_auto_pause(self) -> None:
        # 맥락과 무관한 텍스트에는 광고를 억지로 붙이지 않음 (None)
        irrelevant = self.optimizer.select_best_offer("gov_support", "오늘 날씨가 맑습니다", ["날씨"])
        self.assertIsNone(irrelevant)

        # 맥락에 맞는 텍스트에는 관련 오퍼 선택
        matched = self.optimizer.select_best_offer("gov_support", "소상공인 정책자금 창업 지원", ["지원", "소상공인"])
        self.assertIsNotNone(matched)

        # 성과가 좋은 오퍼가 UCB1에서 선택되는지 검증
        self.storage.record_impression("offer", "gov_alibaba_b2b", "gov_support", count=200)
        self.storage.record_outcome("offer", "gov_alibaba_b2b", "gov_support", clicks=2, revenue_krw=100)
        self.storage.record_impression("offer", "gov_albamon_biz", "gov_support", count=200)
        self.storage.record_outcome("offer", "gov_albamon_biz", "gov_support", clicks=30, revenue_krw=126000)

        best = self.optimizer.select_best_offer("gov_support", "창업 소상공인 기업 지원", ["창업", "소상공인", "지원", "기업"])
        self.assertIsNotNone(best)
        self.assertEqual(best.offer_id, "gov_albamon_biz")

        # 단축 제휴 URL 및 aff_id 파라미터가 손상되지 않고 원형 보존되는지 검증
        self.assertEqual(
            self.optimizer.build_tracked_url("https://iryan.kr/t8hg0p2j3o", "web", "gov_support", "gov_albamon_biz", "v1"),
            "https://iryan.kr/t8hg0p2j3o",
        )
        self.assertEqual(
            self.optimizer.build_tracked_url("https://kr.tradingview.com/?aff_id=1176586", "web", "finance_realty", "fin_tradingview_partner", "v1"),
            "https://kr.tradingview.com/?aff_id=1176586",
        )

        # 노출 1,200회인데 클릭 2회(CTR 0.17% < 기준 0.2%)인 저효율 오퍼 자동 일시정지 검증
        self.storage.record_impression("offer", "gov_alibaba_b2b", "gov_support", count=1000)
        report = self.optimizer.run_weekly_optimization()
        self.assertIn("자동 중지", report)
        metrics = {
            m["arm_id"]: m for m in self.storage.get_arm_metrics("offer", "gov_support")
        }
        self.assertEqual(metrics["gov_alibaba_b2b"]["paused"], 1)

    def test_end_to_end_demo_pipeline_and_deduplication(self) -> None:
        docs_dir = self.tmp_path / "docs"
        db_path = self.tmp_path / "e2e.db"

        stats1 = run_daily_pipeline(
            topics=["gov_support", "finance_realty", "trend_sourcing", "global_sec"],
            demo=True,
            dry_run=True,
            ignore_quiet_hours=True,
            db_path=db_path,
            docs_dir=docs_dir,
        )
        self.assertEqual(stats1["approved"], 8)
        self.assertEqual(stats1["blocked"], 0)
        self.assertEqual(len(stats1["telegram_sent_topics"]), 4)
        self.assertEqual(len(stats1["discord_sent_topics"]), 4)
        self.assertTrue((docs_dir / "index.html").exists())
        self.assertTrue((docs_dir / "sitemap.xml").exists())
        self.assertTrue((docs_dir / "rss.xml").exists())
        self.assertTrue((docs_dir / "tools" / "margin-calculator.html").exists())
        self.assertTrue((docs_dir / "tools" / "dividend-ipo-calculator.html").exists())
        self.assertTrue((docs_dir / "tools" / "gov-grant-calculator.html").exists())
        self.assertTrue((docs_dir / "guides" / "sourcing-comparison-guide.html").exists())
        self.assertTrue((docs_dir / "en" / "index.html").exists())

        # 같은 날 재실행 시 SQLite 중복 방지로 추가 승인/발송 0건 확인
        stats2 = run_daily_pipeline(
            topics=["gov_support", "finance_realty", "trend_sourcing", "global_sec"],
            demo=True,
            dry_run=True,
            ignore_quiet_hours=True,
            db_path=db_path,
            docs_dir=docs_dir,
        )
        self.assertEqual(stats2["approved"], 0)
        self.assertEqual(len(stats2["telegram_sent_topics"]), 0)

    def test_monthly_email_report_includes_improvement_plan_below_goal(self) -> None:
        res = run_monthly_email_report(dry_run=True, db_path=self.tmp_path / "test.db")
        self.assertEqual(res["to"], "joy900908@gmail.com")
        self.assertIn("부족", res["subject"])
        self.assertIn("AI 수익 극대화 실행 방안", res["text_body"])

    def test_auto_apply_revenue_boost_tunes_config_safely(self) -> None:
        import shutil
        tmp_monet = self.tmp_path / "monetization.json"
        tmp_growth = self.tmp_path / "growth_tuning.json"
        shutil.copy(ROOT / "config" / "monetization.json", tmp_monet)
        shutil.copy(ROOT / "config" / "growth_tuning.json", tmp_growth)

        opt = RevenueOptimizer(tmp_monet, self.storage)
        actions = opt.auto_apply_revenue_boost(
            monthly_revenue_krw=0.0,
            monthly_goal_krw=100000.0,
            growth_config_path=tmp_growth,
        )
        self.assertGreaterEqual(len(actions), 2)
        self.assertTrue(any("UCB1" in a for a in actions))
        self.assertTrue(any("CTA" in a for a in actions))


if __name__ == "__main__":
    unittest.main()
