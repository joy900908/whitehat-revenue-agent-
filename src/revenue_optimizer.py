from __future__ import annotations

from datetime import datetime
import json
import math
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl

from src.models import MonetizationOffer
from src.storage import AgentStorage, now_kst


class RevenueOptimizer:
    """
    합법적·비침해적 범위 내에서 수익을 자동 최적화하는 AI 에이전트 엔진.
    - 맥락 적합도(Context Relevance) 우선 필터링: 글과 무관한 광고는 노출하지 않음
    - UCB1 (Multi-Armed Bandit): 성과가 좋은 오퍼와 헤드라인 스타일 비중을 자동 증대
    - 자동 피로도 차단: 클릭률이 극도로 낮은 오퍼는 자동 일시정지
    """

    def __init__(self, config_path: Path, storage: AgentStorage) -> None:
        self.config_path = config_path
        self.storage = storage
        with config_path.open("r", encoding="utf-8") as f:
            self.config: dict[str, Any] = json.load(f)

        self.offers: list[MonetizationOffer] = [
            MonetizationOffer(
                offer_id=o["id"],
                topic=o["topic"],
                keywords=o.get("keywords", []),
                offer_type=o["type"],
                title=o["title"],
                description=o["description"],
                url=o["url"],
                estimated_epc_krw=float(o.get("estimated_epc_krw", 100.0)),
                is_affiliate=bool(o.get("is_affiliate", False)),
                enabled=bool(o.get("enabled", True)),
            )
            for o in self.config.get("offers", [])
        ]
        self.headline_variants: list[dict[str, str]] = self.config.get("headline_variants", [])

    def _ucb1_score(
        self,
        impressions: int,
        reward_per_impression: float,
        total_impressions: int,
        prior_reward: float,
    ) -> float:
        c = float(self.config["optimizer"].get("exploration_weight", 1.2))
        if impressions <= 0:
            # 아직 노출되지 않은 오퍼는 사전 기대값 + 탐색 우선권 부여
            return prior_reward + c * 2.0
        explore = c * math.sqrt(math.log(max(2, total_impressions + 1)) / impressions)
        return reward_per_impression + explore

    def select_headline_variant(self, topic: str) -> dict[str, str]:
        if not self.headline_variants:
            return {"id": "default", "style": "사실 중심의 담백한 실무 요약형"}

        metrics_map = {
            m["arm_id"]: m for m in self.storage.get_arm_metrics("headline", topic)
        }
        total_imp = sum(m["impressions"] for m in metrics_map.values())

        best_variant = self.headline_variants[0]
        best_score = -1.0
        for v in self.headline_variants:
            m = metrics_map.get(v["id"])
            imp = m["impressions"] if m else 0
            clicks = m["clicks"] if m else 0
            ctr = (clicks / imp) if imp > 0 else 0.03
            score = self._ucb1_score(imp, ctr * 100.0, total_imp, prior_reward=3.0)
            if score > best_score:
                best_score = score
                best_variant = v

        return best_variant

    def compute_context_relevance(
        self, offer: MonetizationOffer, text: str, tags: list[str]
    ) -> float:
        haystack = (text + " " + " ".join(tags)).lower()
        if not offer.keywords:
            return 0.5
        hits = sum(1 for kw in offer.keywords if kw.lower() in haystack)
        # 1개 이상 매칭되면 기본 맥락 통과(0.6), 2개 이상이면 0.8~1.0
        if hits == 0:
            return 0.0
        return min(1.0, 0.5 + 0.25 * hits)

    def select_best_offer(
        self, topic: str, context_text: str, tags: list[str]
    ) -> MonetizationOffer | None:
        min_rel = float(self.config["optimizer"].get("min_context_relevance", 0.5))
        metrics_map = {
            m["arm_id"]: m for m in self.storage.get_arm_metrics("offer", topic)
        }
        total_imp = sum(m["impressions"] for m in metrics_map.values())

        candidates: list[tuple[float, MonetizationOffer]] = []
        for offer in self.offers:
            if not offer.enabled or offer.topic != topic:
                continue
            m = metrics_map.get(offer.offer_id)
            if m and m.get("paused", 0) == 1:
                continue

            relevance = self.compute_context_relevance(offer, context_text, tags)
            if relevance < min_rel:
                continue

            imp = m["impressions"] if m else 0
            clicks = m["clicks"] if m else 0
            rev = float(m["revenue_krw"]) if m else 0.0

            # 실측 데이터가 있으면 실측 노출당 수익(원), 없으면 예상 EPC * 기본 CTR(2%)
            prior_rpi = offer.estimated_epc_krw * 0.02
            if imp > 0:
                actual_rpi = (rev / imp) if rev > 0 else (clicks / imp) * offer.estimated_epc_krw
            else:
                actual_rpi = prior_rpi

            ucb = self._ucb1_score(imp, actual_rpi, total_imp, prior_reward=prior_rpi)
            # 최종 점수 = 수익 효율(UCB) * 맥락 적합도 (독자 유익성 가중)
            final_score = ucb * relevance
            candidates.append((final_score, offer))

        if not candidates:
            return None

        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]

    @staticmethod
    def build_tracked_url(
        base_url: str, source: str, topic: str, offer_id: str, variant_id: str
    ) -> str:
        """
        외부 제휴 단축 링크(iryan.kr, bitl.bz, link.coupang.com 등) 및
        파트너 추적 파라미터(aff_id 등)가 포함된 링크는 리다이렉트/정산 누락을
        방지하기 위해 원본 제휴 URL을 100% 그대로 보존합니다.
        """
        parsed = urlparse(base_url)
        host = parsed.netloc.lower()
        protected_hosts = ("iryan.kr", "bitl.bz", "link.coupang.com", "bit.ly", "adpick.co.kr")
        query = dict(parse_qsl(parsed.query))
        if any(h in host for h in protected_hosts) or "aff_id" in query:
            return base_url

        query.update(
            {
                "utm_source": source,
                "utm_medium": "curation_agent",
                "utm_campaign": topic,
                "utm_content": f"{offer_id}_{variant_id}",
            }
        )
        return urlunparse(parsed._replace(query=urlencode(query)))

    def import_external_metrics(self, import_path: Path) -> int:
        """외부(애널리틱스/제휴 대시보드) 성과 JSON을 DB에 반영."""
        if not import_path.exists():
            return 0
        with import_path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, dict):
            if isinstance(data.get("records"), list):
                records = data["records"]
            elif isinstance(data.get("channels"), dict):
                count = 0
                for channel, amount in data["channels"].items():
                    rev = float(amount or 0.0)
                    if rev > 0:
                        self.storage.record_outcome(
                            arm_type="channel",
                            arm_id=str(channel),
                            topic="all",
                            clicks=0,
                            conversions=0,
                            revenue_krw=rev,
                        )
                        count += 1
                return count
            else:
                return 0
        elif isinstance(data, list):
            records = data
        else:
            return 0

        count = 0
        for rec in records:
            if not isinstance(rec, dict) or "arm_type" not in rec or "arm_id" not in rec:
                continue
            self.storage.record_outcome(
                arm_type=rec["arm_type"],
                arm_id=rec["arm_id"],
                topic=rec.get("topic", "all"),
                clicks=int(rec.get("clicks", 0)),
                conversions=int(rec.get("conversions", 0)),
                revenue_krw=float(rec.get("revenue_krw", 0.0)),
            )
            count += 1
        return count

    def run_weekly_optimization(self) -> str:
        """
        주간 수익·반응 분석 및 자동 전략 조정:
        1) 노출은 충분한데 클릭률이 극도로 낮은 오퍼 자동 일시정지(독자 피로 방지)
        2) 토픽별 최고 효율 오퍼/헤드라인 요약 리포트 반환
        """
        min_imp = int(self.config["optimizer"].get("min_impressions_before_pause", 500))
        ctr_cut = float(self.config["optimizer"].get("auto_pause_ctr_threshold", 0.002))

        offer_metrics = self.storage.get_arm_metrics("offer")
        headline_metrics = self.storage.get_arm_metrics("headline")

        auto_paused: list[str] = []
        lines: list[str] = ["📊 [주간 AI 수익·품질 자율 최적화 리포트]"]

        if not offer_metrics and not headline_metrics:
            lines.append("- 아직 누적된 성과 데이터가 없습니다. 데일리 파이프라인 가동 후 자동 집계됩니다.")
            return "\n".join(lines)

        total_rev = sum(float(m["revenue_krw"]) for m in offer_metrics)
        total_clicks = sum(int(m["clicks"]) for m in offer_metrics)
        total_imp = sum(int(m["impressions"]) for m in offer_metrics)
        avg_ctr = (total_clicks / total_imp * 100.0) if total_imp > 0 else 0.0

        lines.append(
            f"- 누적 노출: {total_imp:,}회 | 클릭: {total_clicks:,}회 (평균 CTR {avg_ctr:.2f}%) | 추정/확정 수익: {total_rev:,.0f}원"
        )
        lines.append("")
        lines.append("1️⃣ 제휴/상품 오퍼 성과 (UCB1 자동 최적화 적용 중):")

        for m in sorted(offer_metrics, key=lambda x: x["revenue_krw"], reverse=True):
            imp = int(m["impressions"])
            clicks = int(m["clicks"])
            ctr = (clicks / imp) if imp > 0 else 0.0
            status = "운영 중"
            if imp >= min_imp and ctr < ctr_cut and m["paused"] == 0:
                self.storage.set_arm_paused("offer", m["arm_id"], m["topic"], True)
                auto_paused.append(f"{m['topic']}:{m['arm_id']}")
                status = "자동 중지됨(저반응)"
            elif m["paused"] == 1:
                status = "일시중지"

            lines.append(
                f"  · [{m['topic']}] {m['arm_id']}: 노출 {imp} / 클릭 {clicks} (CTR {ctr*100:.2f}%) / 수익 {m['revenue_krw']:,.0f}원 [{status}]"
            )

        if auto_paused:
            lines.append(
                f"\n🛡️ 독자 피로도 방지를 위해 저효율 오퍼 {len(auto_paused)}건을 자동 중지했습니다: {', '.join(auto_paused)}"
            )

        if headline_metrics:
            lines.append("\n2️⃣ 헤드라인 포맷 A/B 테스트 결과:")
            for h in sorted(headline_metrics, key=lambda x: x["clicks"], reverse=True):
                imp = int(h["impressions"])
                ctr = (int(h["clicks"]) / imp * 100.0) if imp > 0 else 0.0
                lines.append(
                    f"  · [{h['topic']}] {h['arm_id']}: 노출 {imp} / 클릭 {h['clicks']} (CTR {ctr:.2f}%)"
                )

        return "\n".join(lines)

    def auto_apply_revenue_boost(
        self,
        monthly_revenue_krw: float,
        monthly_goal_krw: float,
        growth_config_path: Path,
    ) -> list[str]:
        """
        월간 수익이 목표보다 낮을 때 화이트햇 안전 한도 내에서 시스템 설정을
        스스로 자동 튜닝(Self-Tuning)하고 적용 내역을 반환합니다.
        (절대 금지: 스팸 발송 증가, 야간 발송, 과장 광고, 15% 홍보 비율 위반)
        """
        actions_applied: list[str] = []
        if monthly_revenue_krw >= monthly_goal_krw:
            return actions_applied

        # 1) 저효율 오퍼 자동 중지 먼저 실행
        self.run_weekly_optimization()

        offer_metrics = self.storage.get_arm_metrics("offer")
        total_imp = sum(int(m["impressions"]) for m in offer_metrics)

        # 2) UCB1 탐색/집중 가중치 동적 튜닝
        opt_cfg = self.config.setdefault("optimizer", {})
        old_weight = float(opt_cfg.get("exploration_weight", 1.2))
        if total_imp < 300:
            new_weight = 1.6
            mode_desc = "초기 데이터 확보를 위한 A/B 탐색 가속 모드"
        else:
            new_weight = 0.7
            mode_desc = "고효율·고단가 오퍼 트래픽 집중(Exploitation) 모드"

        if abs(old_weight - new_weight) > 0.01:
            opt_cfg["exploration_weight"] = new_weight
            actions_applied.append(
                f"UCB1 최적화 가중치 자동 조정 ({old_weight} → {new_weight}): {mode_desc}"
            )

        # 3) 실측 전환/클릭 기반 오퍼 EPC 자동 보정 (실적 우수한 오퍼 우선순위 상향)
        metrics_by_id = {m["arm_id"]: m for m in offer_metrics}
        boosted_offers: list[str] = []
        for offer_dict in self.config.get("offers", []):
            m = metrics_by_id.get(offer_dict["id"])
            if not m:
                continue
            clicks = int(m["clicks"])
            rev = float(m["revenue_krw"])
            if clicks >= 5 and rev > 0:
                real_epc = round(rev / clicks, 1)
                blended = round(float(offer_dict.get("estimated_epc_krw", 200)) * 0.4 + real_epc * 0.6, 1)
                if blended != offer_dict.get("estimated_epc_krw"):
                    offer_dict["estimated_epc_krw"] = blended
                    boosted_offers.append(f"{offer_dict['id']}({blended:.0f}원)")
        if boosted_offers:
            actions_applied.append(
                f"실측 클릭·수익 기반 오퍼 단가(EPC) 자동 보정: {', '.join(boosted_offers)}"
            )

        # monetization.json 저장
        with self.config_path.open("w", encoding="utf-8") as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

        # 4) 화이트햇 CTA 스타일 자동 로테이션 & 무료 계산기 내부 링크 강화 활성화
        growth_cfg: dict[str, Any] = {}
        if growth_config_path.exists():
            with growth_config_path.open("r", encoding="utf-8") as f:
                growth_cfg = json.load(f)

        variants = growth_cfg.get("cta_variants", [])
        if variants:
            old_idx = int(growth_cfg.get("cta_variant_index", 0))
            new_idx = (old_idx + 1) % len(variants)
            growth_cfg["cta_variant_index"] = new_idx
            new_variant = variants[new_idx]
            actions_applied.append(
                f"화이트햇 추천 박스 CTA 스타일 자동 로테이션 적용 ('{new_variant['id']}': \"{new_variant['link_text']}\")"
            )

        # 5) 사용자 반응 기반 UI 테마 · 레이아웃 · 히어로 카피 자동 A/B 로테이션
        ui_themes = list(growth_cfg.get("ui_themes", {}).keys())
        if ui_themes:
            cur_theme = growth_cfg.get("active_ui_theme", ui_themes[0])
            cur_t_idx = ui_themes.index(cur_theme) if cur_theme in ui_themes else 0
            next_theme = ui_themes[(cur_t_idx + 1) % len(ui_themes)]
            growth_cfg["active_ui_theme"] = next_theme
            actions_applied.append(
                f"UI 컬러 테마 자동 A/B 전환 ({cur_theme} → {next_theme})로 체류시간·클릭률 개선 테스트"
            )

        hero_variants = growth_cfg.get("hero_variants", [])
        if hero_variants:
            old_h = int(growth_cfg.get("hero_variant_index", 0))
            new_h = (old_h + 1) % len(hero_variants)
            growth_cfg["hero_variant_index"] = new_h
            actions_applied.append(
                f"메인 히어로 카피 자동 A/B 전환 ('{hero_variants[new_h]['id']}')"
            )

        cur_layout = growth_cfg.get("layout_variant", "grid_2col")
        next_layout = "editorial_list" if cur_layout == "grid_2col" else "grid_2col"
        growth_cfg["layout_variant"] = next_layout
        actions_applied.append(
            f"카드 레이아웃 자동 테스트 전환 ({cur_layout} → {next_layout})"
        )

        # 성과가 가장 좋은 주제를 메인 상단 우선순위로 자동 승격
        topic_scores: dict[str, float] = {}
        for m in offer_metrics:
            t = m["topic"]
            topic_scores[t] = topic_scores.get(t, 0.0) + float(m["revenue_krw"]) + int(m["clicks"]) * 50.0
        if topic_scores:
            base_order = ["finance_realty", "gov_support", "trend_sourcing", "global_sec"]
            sorted_topics = sorted(base_order, key=lambda t: topic_scores.get(t, 0.0), reverse=True)
            growth_cfg["featured_topic_order"] = sorted_topics
            actions_applied.append(
                f"반응·수익 우수 주제 상단 우선 배치 자동 정렬: {' > '.join(sorted_topics)}"
            )

        growth_cfg["enable_internal_tool_links"] = True
        growth_cfg["boost_level"] = min(3, int(growth_cfg.get("boost_level", 1)) + 1)
        growth_cfg["last_tuned_at"] = now_kst().isoformat()
        history = growth_cfg.setdefault("tuning_history", [])
        history.append(
            {
                "tuned_at": growth_cfg["last_tuned_at"],
                "revenue_krw": monthly_revenue_krw,
                "goal_krw": monthly_goal_krw,
                "actions": actions_applied,
            }
        )
        growth_cfg["tuning_history"] = history[-12:]

        growth_config_path.parent.mkdir(parents=True, exist_ok=True)
        with growth_config_path.open("w", encoding="utf-8") as f:
            json.dump(growth_cfg, f, ensure_ascii=False, indent=2)

        actions_applied.append(
            "모든 브리핑 포스트 하단에 관련 무료 계산기·비교 가이드 내부 연결(Internal Link) 자동 활성화 (체류시간·페이지뷰·제휴 전환율 동시 향상)"
        )
        return actions_applied
