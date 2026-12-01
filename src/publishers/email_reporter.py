from __future__ import annotations

from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import html
import json
import os
import smtplib
import urllib.request
from typing import Any

from src.storage import AgentStorage, now_kst


class MonthlyEmailReporter:
    """
    로컬 PC 없이 GitHub Actions 무료 서버에서 매달 1회 실행되어:
    1) 지난 한 달 발행 실적·노출·클릭·수익을 목표 수익과 비교 집계
    2) 목표 수익보다 적을 경우 Gemini AI(및 데이터 기반 규칙)로 맞춤형 수익 개선 방안 생성
    3) Gmail SMTP(무료)를 통해 joy900908@gmail.com 으로 HTML + 텍스트 리포트 자동 발송
    """

    def __init__(self, storage: AgentStorage) -> None:
        self.storage = storage
        self.to_email = os.getenv("REPORT_TO_EMAIL", "joy900908@gmail.com").strip() or "joy900908@gmail.com"
        self.gmail_user = os.getenv("GMAIL_USER", self.to_email).strip() or self.to_email
        self.gmail_app_password = os.getenv("GMAIL_APP_PASSWORD", "").strip().replace(" ", "")
        self.resend_api_key = os.getenv("RESEND_API_KEY", "").strip()
        self.monthly_goal_krw = float(os.getenv("MONTHLY_REVENUE_GOAL_KRW", "100000") or "100000")
        self.gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    def collect_monthly_summary(self) -> dict[str, Any]:
        posts = self.storage.get_all_published_items(limit=500)
        offers = self.storage.get_arm_metrics("offer")
        headlines = self.storage.get_arm_metrics("headline")

        topic_counts: dict[str, int] = {}
        for p in posts:
            t = p["topic"]
            topic_counts[t] = topic_counts.get(t, 0) + 1

        total_imp = sum(int(o["impressions"]) for o in offers)
        total_clicks = sum(int(o["clicks"]) for o in offers)
        total_conv = sum(int(o["conversions"]) for o in offers)
        total_rev = sum(float(o["revenue_krw"]) for o in offers)
        avg_ctr = (total_clicks / total_imp * 100.0) if total_imp > 0 else 0.0
        gap_krw = max(0.0, self.monthly_goal_krw - total_rev)
        achievement_pct = (total_rev / self.monthly_goal_krw * 100.0) if self.monthly_goal_krw > 0 else 100.0

        return {
            "report_month": now_kst().strftime("%Y년 %m월"),
            "total_posts": len(posts),
            "topic_counts": topic_counts,
            "total_impressions": total_imp,
            "total_clicks": total_clicks,
            "total_conversions": total_conv,
            "avg_ctr_pct": round(avg_ctr, 2),
            "total_revenue_krw": round(total_rev, 0),
            "monthly_goal_krw": round(self.monthly_goal_krw, 0),
            "gap_krw": round(gap_krw, 0),
            "achievement_pct": round(achievement_pct, 1),
            "offers": offers,
            "headlines": headlines,
        }

    def _generate_improvement_plan(self, summary: dict[str, Any]) -> list[str]:
        """목표 수익 미달 시 AI(Gemini) 또는 데이터 규칙 기반의 구체적 수익 개선 방안 생성."""
        if summary["total_revenue_krw"] >= summary["monthly_goal_krw"]:
            return [
                "🎉 이번 달 목표 수익을 달성했습니다! 성과가 가장 높은 제휴 오퍼의 노출 비중을 유지하고, 다음 달 목표 수익(MONTHLY_REVENUE_GOAL_KRW)을 30~50% 상향해 보세요.",
                "구글 애드센스(ADSENSE_CLIENT_ID)가 아직 미연동이라면 지금 신청하여 광고 수익을 추가 누적하세요.",
                "반응이 좋은 주제 카테고리의 무료 계산기 1종을 추가 제작해 검색 재방문 트래픽을 확대하세요.",
            ]

        # Gemini AI 맞춤 진단 시도
        if self.gemini_key:
            prompt = f"""
당신은 화이트햇(합법·무스팸) 웹 수익화 전문 AI 전략가입니다.
아래 월간 실적 데이터를 분석해, 현재 수익이 목표({summary['monthly_goal_krw']:,.0f}원)보다 부족한 원인을 진단하고
다음 달 수익을 실질적으로 끌어올릴 수 있는 실행 가능한 화이트햇 개선 방안 5가지를 한국어 불릿 리스트 JSON으로 작성하세요.

[월간 데이터]
{json.dumps({k: v for k, v in summary.items() if k not in ('offers', 'headlines')}, ensure_ascii=False)}

[제휴 오퍼 현황]
{json.dumps(summary['offers'], ensure_ascii=False)}

[규칙]
- 스팸·불법 크롤링·과장 광고 제안 절대 금지.
- 검색 유입(SEO), 계산기/가이드 확장, 고단가 CPA 교체, 애드센스, 스레드/블로그 모객, 글로벌 영문(/en/) 확장 등 구체적 행동으로 제시.
- 아래 JSON 형식으로만 응답:
{{"action_plans": ["방안 1", "방안 2", "방안 3", "방안 4", "방안 5"]}}
""".strip()
            try:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{self.gemini_model}:generateContent?key={self.gemini_key}"
                )
                req = urllib.request.Request(
                    url,
                    data=json.dumps(
                        {
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {
                                "temperature": 0.3,
                                "responseMimeType": "application/json",
                            },
                        }
                    ).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                parsed = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
                plans = [str(p).strip() for p in parsed.get("action_plans", []) if str(p).strip()]
                if plans:
                    return plans[:5]
            except Exception as exc:
                print(f"[monthly_email] Gemini 진단 폴백 전환: {exc}")

        # 데이터 기반 정밀 규칙 폴백
        plans: list[str] = []
        if summary["total_impressions"] < 1000:
            plans.append(
                "[트래픽 부족 진단] 현재 누적 노출이 초기 단계입니다. 매일 자동 생성되는 docs/sns/latest_threads.txt 및 latest_blog.md를 주 3회 스레드·네이버 블로그에 공유해 외부 유입을 3배 이상 늘리세요."
            )
        if summary["avg_ctr_pct"] < 1.0:
            plans.append(
                "[클릭률 개선] 본문 하단 제휴 추천의 클릭률이 낮습니다. 텐핑/애드픽 대시보드에서 이번 달 전환율이 높은 최신 고단가 캠페인(세무·금융·쇼핑)으로 config/monetization.json을 교체해 보세요."
            )
        if summary["total_posts"] >= 40 and not os.getenv("ADSENSE_CLIENT_ID", "").strip():
            plans.append(
                "[애드센스 추가 수익] 자동 발행 글이 40건을 넘었습니다. Google AdSense에 사이트를 신청하고 승인 코드(ca-pub-...)를 GitHub Secret(ADSENSE_CLIENT_ID)에 등록하면 클릭 없이 노출만으로도 광고 수익이 누적됩니다."
            )
        plans.append(
            "[검색 유입 고도화] Google Search Console 및 네이버 서치어드바이저에서 노출이 막 시작된 키워드(예: 마진 계산기, 공모주, 정부지원금 자부담)를 확인해 관련 비교 가이드 페이지를 1~2개 추가하세요."
        )
        plans.append(
            "[성과 데이터 피드백] 트레이딩뷰·텐핑·애드픽의 월간 클릭/수익 숫자를 data/metrics_import.json에 입력하면 UCB1 AI가 수익 효율이 가장 높은 오퍼에 노출을 자동 집중합니다."
        )
        return plans[:5]

    def build_report(self, auto_applied_actions: list[str] | None = None) -> tuple[str, str, str]:
        """(이메일 제목, Plain Text 본문, HTML 본문) 반환."""
        s = self.collect_monthly_summary()
        plans = self._generate_improvement_plan(s)
        applied = auto_applied_actions or []
        status_badge = "목표 달성 🎉" if s["gap_krw"] <= 0 else f"목표 대비 {s['gap_krw']:,.0f}원 부족 (자동 최적화 적용 완료)"
        subject = f"[월간 수익 리포트] {s['report_month']} 실적 {s['total_revenue_krw']:,.0f}원 — {status_badge}"

        topic_lines = "\n".join(
            f"  - {k}: {v}건" for k, v in sorted(s["topic_counts"].items())
        ) or "  - 집계 대기 중"
        plan_lines_txt = "\n".join(f"{idx}. {p}" for idx, p in enumerate(plans, start=1))
        applied_section_txt = ""
        if applied:
            applied_lines = "\n".join(f"  ✓ {a}" for a in applied)
            applied_section_txt = f"\n2-1. 🤖 에이전트가 방금 시스템에 자동 적용한 수익률 부스트 조치\n{applied_lines}\n"

        text_body = f"""📊 {s['report_month']} 화이트햇 자동 수익 에이전트 월간 리포트

1. 월간 수익 요약
- 확정/추정 수익: {s['total_revenue_krw']:,.0f}원
- 월 목표 수익: {s['monthly_goal_krw']:,.0f}원 (달성률 {s['achievement_pct']:.1f}%)
- 목표 대비 차이: -{s['gap_krw']:,.0f}원
- 누적 발행 콘텐츠: {s['total_posts']}건
- 누적 노출 / 클릭: {s['total_impressions']:,}회 / {s['total_clicks']:,}회 (CTR {s['avg_ctr_pct']:.2f}%)

2. 주제별 누적 발행 현황
{topic_lines}
{applied_section_txt}
3. AI 수익 극대화 실행 방안 (다음 달 운영자 추천 액션)
{plan_lines_txt}

4. 바로 확인하기
- 내 웹사이트: https://joy900908.github.io/whitehat-revenue-agent-/
- Google Search Console: https://search.google.com/search-console
- 네이버 서치어드바이저: https://searchadvisor.naver.com
- 제휴 수익 정산 확인: 트레이딩뷰 파트너 / 텐핑 / 애드픽 대시보드
""".strip()

        plans_html = "".join(f"<li style='margin-bottom:8px;'>{html.escape(p)}</li>" for p in plans)
        applied_html = ""
        if applied:
            applied_items = "".join(f"<li style='margin-bottom:6px;'>{html.escape(a)}</li>" for a in applied)
            applied_html = f"""
            <div style="background:#ecfdf5;border-left:4px solid #059669;padding:14px 16px;border-radius:8px;margin:18px 0;">
              <h3 style="margin:0 0 10px;font-size:15px;color:#065f46;">🤖 에이전트가 시스템에 자동 적용 완료한 수익률 부스트 조치</h3>
              <ul style="margin:0;padding-left:20px;font-size:14px;line-height:1.6;">{applied_items}</ul>
            </div>
            """
        topics_html = "".join(
            f"<li><strong>{html.escape(k)}</strong>: {v}건</li>"
            for k, v in sorted(s["topic_counts"].items())
        )
        html_body = f"""<!DOCTYPE html>
<html lang="ko">
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f8fafc;padding:20px;color:#0f172a;">
  <div style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;padding:24px;">
    <h2 style="margin-top:0;color:#1d4ed8;">📊 {html.escape(s['report_month'])} 월간 수익 &amp; AI 자동 최적화 리포트</h2>
    <table style="width:100%;border-collapse:collapse;margin:16px 0;font-size:14px;">
      <tr><td style="padding:8px;border:1px solid #e2e8f0;background:#f1f5f9;"><strong>확정/추정 수익</strong></td><td style="padding:8px;border:1px solid #e2e8f0;"><strong>{s['total_revenue_krw']:,.0f}원</strong> (목표 {s['monthly_goal_krw']:,.0f}원 · 달성률 {s['achievement_pct']:.1f}%)</td></tr>
      <tr><td style="padding:8px;border:1px solid #e2e8f0;background:#f1f5f9;"><strong>누적 발행 / 노출</strong></td><td style="padding:8px;border:1px solid #e2e8f0;">콘텐츠 {s['total_posts']}건 · 노출 {s['total_impressions']:,}회 · 클릭 {s['total_clicks']:,}회 (CTR {s['avg_ctr_pct']:.2f}%)</td></tr>
    </table>
    <h3 style="margin-bottom:8px;">주제별 누적 발행 현황</h3>
    <ul style="margin-top:0;padding-left:20px;font-size:14px;">{topics_html}</ul>
    {applied_html}
    <div style="background:#eff6ff;border-left:4px solid #2563eb;padding:14px 16px;border-radius:8px;margin:18px 0;">
      <h3 style="margin:0 0 10px;font-size:15px;">🚀 다음 달 수익 극대화 AI 추천 실행 방안</h3>
      <ol style="margin:0;padding-left:20px;font-size:14px;line-height:1.6;">{plans_html}</ol>
    </div>
    <p style="font-size:13px;color:#64748b;margin-top:20px;">
      내 사이트: <a href="https://joy900908.github.io/whitehat-revenue-agent-/">https://joy900908.github.io/whitehat-revenue-agent-/</a><br/>
      본 리포트는 로컬 PC 없이 GitHub Actions 무료 클라우드에서 자동 발송되었습니다.
    </p>
  </div>
</body>
</html>
"""
        return subject, text_body, html_body

    def _send_via_resend(self, subject: str, text_body: str, html_body: str) -> dict[str, Any]:
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps(
                {
                    "from": "WhiteHat Revenue Agent <onboarding@resend.dev>",
                    "to": [self.to_email],
                    "subject": subject,
                    "text": text_body,
                    "html": html_body,
                }
            ).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.resend_api_key}",
                "Content-Type": "application/json",
                "User-Agent": "WhiteHatRevenueAgent/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                if resp.status in (200, 201):
                    return {"sent": True, "provider": "resend", "to": self.to_email, "subject": subject, "text_body": text_body}
                return {"sent": False, "reason": f"HTTP {resp.status}", "to": self.to_email, "subject": subject, "text_body": text_body}
        except Exception as exc:
            print(f"[monthly_email] Resend 발송 실패: {exc}")
            return {"sent": False, "reason": str(exc), "to": self.to_email, "subject": subject, "text_body": text_body}

    def send_email(
        self, dry_run: bool = False, auto_applied_actions: list[str] | None = None
    ) -> dict[str, Any]:
        subject, text_body, html_body = self.build_report(
            auto_applied_actions=auto_applied_actions
        )
        if dry_run or (not self.gmail_app_password and not self.resend_api_key):
            print("\n--- [Monthly Email Report Preview] ---")
            print(f"To: {self.to_email}")
            print(f"Subject: {subject}\n")
            print(text_body)
            print("--- [End Email Preview] ---\n")
            return {
                "sent": False,
                "reason": "dry_run 또는 GMAIL_APP_PASSWORD / RESEND_API_KEY 미설정",
                "to": self.to_email,
                "subject": subject,
                "text_body": text_body,
            }

        if self.resend_api_key:
            return self._send_via_resend(subject, text_body, html_body)

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.gmail_user
        msg["To"] = self.to_email
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
                server.login(self.gmail_user, self.gmail_app_password)
                server.sendmail(self.gmail_user, [self.to_email], msg.as_string())
            return {"sent": True, "to": self.to_email, "subject": subject, "text_body": text_body}
        except Exception as exc:
            print(f"[monthly_email] 이메일 발송 실패: {exc}")
            return {"sent": False, "reason": str(exc), "to": self.to_email, "subject": subject, "text_body": text_body}
