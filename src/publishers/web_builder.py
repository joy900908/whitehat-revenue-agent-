from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any

from src.publishers.tools_guides_builder import ToolsAndGuidesBuilder
from src.storage import now_kst

TOPIC_LABELS = {
    "gov_support": ("정부지원금 · 입찰", "#0f766e", "#f0fdfa"),
    "finance_realty": ("DART 공시 · 청약", "#1d4ed8", "#eff6ff"),
    "trend_sourcing": ("해외 히트상품 · 소싱", "#b45309", "#fffbeb"),
    "global_sec": ("미국 SEC 공시", "#6d28d9", "#f5f3ff"),
}

TOPIC_INTERNAL_LINKS = {
    "gov_support": (
        "../tools/gov-grant-calculator.html",
        "정부지원금 자부담 · 사업비 배분 계산기",
        "../guides/gov-support-checklist.html",
        "정부지원사업 신청 전 필수 체크리스트",
    ),
    "finance_realty": (
        "../tools/dividend-ipo-calculator.html",
        "배당금 · 공모주 세후 실수령액 계산기",
        "../guides/dart-disclosure-guide.html",
        "DART · 미국 SEC 공시 핵심 확인 지표 가이드",
    ),
    "trend_sourcing": (
        "../tools/margin-calculator.html",
        "해외소싱 · 스마트스토어 순이익 마진 계산기",
        "../guides/sourcing-comparison-guide.html",
        "알리익스프레스 vs 알리바바닷컴 비교 가이드",
    ),
    "global_sec": (
        "../tools/dividend-ipo-calculator.html",
        "배당금 · 공모주 세후 실수령액 계산기",
        "../guides/dart-disclosure-guide.html",
        "DART · 미국 SEC Form 4 핵심 확인 지표 가이드",
    ),
}


def make_slug(item_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", item_id).strip("-").lower()
    return cleaned[:80] or "post"


class WebArchiveBuilder:
    """
    프리미엄 핀테크·에디토리얼 정적 웹사이트 빌더 (월 0원 GitHub Pages 호스팅):
    - Pretendard + Inter 모던 타이포그래피, Glassmorphism 스티키 헤더, 다크/라이트 모드
    - 실시간 키워드 검색, 2컬럼 반응형 매거진 그리드, 읽기 진행률 바, 유용도 투표 위젯
    - AI 자동 UI 테마·레이아웃·히어로 카피·CTA 튜닝(config/growth_tuning.json) 자동 반영
    - GA4 이벤트 추적(affiliate_click, helpful_vote, tool_open) 및 구글 애드센스 슬롯 내장
    """

    def __init__(self, docs_dir: Path) -> None:
        self.docs_dir = docs_dir
        self.posts_dir = docs_dir / "posts"
        self.site_title = (
            os.getenv("SITE_TITLE", "").strip() or "데일리 실용 인사이트 허브"
        )
        self.base_url = (
            os.getenv("SITE_BASE_URL", "").strip()
            or "https://joy900908.github.io/whitehat-revenue-agent-"
        ).rstrip("/")
        self.adsense_id = (
            os.getenv("ADSENSE_CLIENT_ID", "").strip()
            or "ca-pub-3659341751544123"
        )
        self.ga4_id = (
            os.getenv("GA4_MEASUREMENT_ID", "").strip() or "G-K58D1GQFQF"
        )
        self.gsc_verification = (
            os.getenv("GSC_VERIFICATION_TOKEN", "").strip()
            or "RVzOJADleIQoAoMsspRgadfYIdIbjWHaXxbgBZZ8djo"
        )
        self.naver_verification = (
            os.getenv("NAVER_VERIFICATION_TOKEN", "").strip()
            or "fc78ed4bfe776e6cde2ca5a95e7c22214b5ee999"
        )
        self.growth_cfg = self._load_growth_config()

    def _load_growth_config(self) -> dict[str, Any]:
        cfg_path = self.docs_dir.parent / "config" / "growth_tuning.json"
        if not cfg_path.exists():
            return {
                "enable_internal_tool_links": True,
                "active_ui_theme": "editorial_slate",
                "layout_variant": "grid_2col",
                "hero_variant_index": 0,
                "cta_variant_index": 0,
                "ui_themes": {},
                "hero_variants": [],
                "cta_variants": [],
            }
        try:
            with cfg_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"enable_internal_tool_links": True, "active_ui_theme": "editorial_slate"}

    def _active_theme(self) -> dict[str, str]:
        themes = self.growth_cfg.get("ui_themes", {})
        key = self.growth_cfg.get("active_ui_theme", "editorial_slate")
        return themes.get(
            key,
            {
                "name": "Editorial Slate",
                "accent": "#2563eb",
                "accent_dark": "#1d4ed8",
                "hero_bg": "linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #0f766e 100%)",
                "soft_bg": "#eff6ff",
            },
        )

    def _gsc_head(self) -> str:
        tags: list[str] = [
            '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin />',
            '<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />',
        ]
        if self.gsc_verification:
            tags.append(
                f'<meta name="google-site-verification" content="{html.escape(self.gsc_verification)}" />'
            )
        if self.naver_verification:
            tags.append(
                f'<meta name="naver-site-verification" content="{html.escape(self.naver_verification)}" />'
            )
        if self.ga4_id:
            gid = html.escape(self.ga4_id)
            tags.append(
                f'<script async src="https://www.googletagmanager.com/gtag/js?id={gid}"></script>\n'
                f'  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}'
                f"gtag('js',new Date());gtag('config','{gid}');</script>"
            )
        return "\n  ".join(tags)

    def _adsense_head(self) -> str:
        if not self.adsense_id:
            return ""
        safe_id = html.escape(self.adsense_id)
        return (
            f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
            f'?client={safe_id}" crossorigin="anonymous"></script>'
        )

    def _adsense_slot(self) -> str:
        if not self.adsense_id:
            return ""
        safe_id = html.escape(self.adsense_id)
        return f"""
        <div class="ad-slot" aria-label="광고 영역">
          <ins class="adsbygoogle"
               style="display:block"
               data-ad-client="{safe_id}"
               data-ad-format="auto"
               data-full-width-responsive="true"></ins>
          <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
        </div>
        """

    def _telemetry_script(self) -> str:
        return """
        <script>
        (function() {
          const saved = localStorage.getItem('wh_theme_mode');
          if (saved === 'dark') document.documentElement.setAttribute('data-mode', 'dark');
        })();
        function toggleThemeMode() {
          const isDark = document.documentElement.getAttribute('data-mode') === 'dark';
          document.documentElement.setAttribute('data-mode', isDark ? 'light' : 'dark');
          localStorage.setItem('wh_theme_mode', isDark ? 'light' : 'dark');
          const btn = document.getElementById('theme-toggle-btn');
          if (btn) btn.textContent = isDark ? '🌙 다크' : '☀️ 라이트';
        }
        function trackEvent(eventName, params) {
          try {
            if (typeof gtag === 'function') gtag('event', eventName, params || {});
            const key = 'wh_ux_events';
            const logs = JSON.parse(localStorage.getItem(key) || '[]');
            logs.push({ event: eventName, params: params || {}, ts: Date.now() });
            localStorage.setItem(key, JSON.stringify(logs.slice(-50)));
          } catch (e) {}
        }
        function voteHelpful(slug, voteType, btn) {
          trackEvent('helpful_vote', { slug: slug, vote: voteType });
          const box = document.getElementById('vote-feedback');
          if (box) {
            box.innerHTML = voteType === 'up'
              ? '<span style="color:var(--accent);font-weight:700;">감사합니다! 👍 유익한 주제는 AI가 다음 브리핑에 더 자주 반영합니다.</span>'
              : '<span style="color:var(--accent);font-weight:700;">소중한 의견 감사합니다! 💡 다음 업데이트 시 더 심층적인 분석으로 개선하겠습니다.</span>';
          }
        }
        function copyCurrentLink(btn) {
          if (navigator.clipboard) {
            navigator.clipboard.writeText(window.location.href).then(() => {
              const orig = btn.textContent;
              btn.textContent = '✓ 링크 복사됨';
              setTimeout(() => { btn.textContent = orig; }, 1800);
            });
          }
          trackEvent('share_copy', { path: window.location.pathname });
        }
        document.addEventListener('DOMContentLoaded', () => {
          const btn = document.getElementById('theme-toggle-btn');
          if (btn && document.documentElement.getAttribute('data-mode') === 'dark') {
            btn.textContent = '☀️ 라이트';
          }
          const bar = document.getElementById('read-progress');
          if (bar) {
            window.addEventListener('scroll', () => {
              const h = document.documentElement.scrollHeight - window.innerHeight;
              const pct = h > 0 ? Math.min(100, (window.scrollY / h) * 100) : 0;
              bar.style.width = pct + '%';
            });
          }
        });
        </script>
        """

    def _base_css(self) -> str:
        t = self._active_theme()
        layout = self.growth_cfg.get("layout_variant", "grid_2col")
        grid_cols = "repeat(auto-fill, minmax(340px, 1fr))" if layout == "grid_2col" else "1fr"
        return f"""
        :root {{
          --bg: #f8fafc;
          --surface: #ffffff;
          --surface-2: #f1f5f9;
          --text: #0f172a;
          --muted: #475569;
          --border: #e2e8f0;
          --accent: {t['accent']};
          --accent-dark: {t['accent_dark']};
          --soft: {t['soft_bg']};
          --hero-bg: {t['hero_bg']};
          --shadow: 0 4px 20px rgba(15, 23, 42, 0.05);
          --shadow-hover: 0 14px 32px rgba(15, 23, 42, 0.10);
          --nav-bg: rgba(255, 255, 255, 0.82);
        }}
        [data-mode="dark"] {{
          --bg: #0b1120;
          --surface: #111827;
          --surface-2: #1e293b;
          --text: #f1f5f9;
          --muted: #94a3b8;
          --border: #1f2937;
          --soft: rgba(37, 99, 235, 0.14);
          --shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
          --shadow-hover: 0 14px 34px rgba(0, 0, 0, 0.5);
          --nav-bg: rgba(11, 17, 32, 0.82);
        }}
        * {{ box-sizing: border-box; }}
        html {{ scroll-behavior: smooth; }}
        body {{
          margin: 0;
          font-family: "Pretendard Variable", Pretendard, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: var(--bg);
          color: var(--text);
          line-height: 1.68;
          -webkit-font-smoothing: antialiased;
        }}
        #read-progress {{
          position: fixed; top: 0; left: 0; height: 3px; width: 0%;
          background: linear-gradient(90deg, var(--accent), #10b981);
          z-index: 999; transition: width 0.08s linear;
        }}
        .sticky-header {{
          position: sticky; top: 0; z-index: 100;
          background: var(--nav-bg);
          backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
          border-bottom: 1px solid var(--border);
        }}
        .header-inner {{
          max-width: 1060px; margin: 0 auto; padding: 12px 20px;
          display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap;
        }}
        .brand {{
          display: flex; align-items: center; gap: 10px;
          font-weight: 800; font-size: 1.08rem; color: var(--text); text-decoration: none;
          letter-spacing: -0.02em;
        }}
        .brand-icon {{
          width: 32px; height: 32px; border-radius: 9px;
          background: var(--hero-bg); color: #fff;
          display: inline-flex; align-items: center; justify-content: center;
          font-size: 0.95rem; font-weight: 900; box-shadow: 0 4px 12px rgba(37, 99, 235, 0.25);
        }}
        .top-nav {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
        .nav-link {{
          text-decoration: none; font-size: 0.87rem; font-weight: 600;
          padding: 7px 13px; border-radius: 999px; color: var(--muted);
          transition: all 0.15s ease;
        }}
        .nav-link:hover {{ color: var(--text); background: var(--surface-2); }}
        .nav-link.active {{ color: #fff; background: var(--accent); }}
        .theme-btn {{
          border: 1px solid var(--border); background: var(--surface); color: var(--text);
          padding: 6px 12px; border-radius: 999px; cursor: pointer; font-size: 0.82rem; font-weight: 600;
        }}
        .container {{ max-width: 1060px; margin: 0 auto; padding: 28px 20px 72px; }}
        .container.narrow {{ max-width: 820px; }}
        .hero {{
          background: var(--hero-bg); color: #fff; border-radius: 22px;
          padding: 36px 32px; margin-bottom: 26px; position: relative; overflow: hidden;
          box-shadow: 0 18px 40px rgba(15, 23, 42, 0.18);
        }}
        .hero::after {{
          content: ""; position: absolute; right: -60px; top: -60px;
          width: 260px; height: 260px; border-radius: 50%;
          background: radial-gradient(circle, rgba(255,255,255,0.16) 0%, transparent 70%);
          pointer-events: none;
        }}
        .hero-pill {{
          display: inline-flex; align-items: center; gap: 6px;
          background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.24);
          padding: 5px 13px; border-radius: 999px; font-size: 0.8rem; font-weight: 600;
          margin-bottom: 14px;
        }}
        .hero h1 {{ margin: 0 0 10px; font-size: clamp(1.55rem, 3vw, 2.15rem); line-height: 1.25; letter-spacing: -0.025em; }}
        .hero p {{ margin: 0 0 22px; color: rgba(255,255,255,0.86); max-width: 680px; font-size: 0.98rem; }}
        .hero-search-row {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
        .search-input {{
          flex: 1; min-width: 240px; padding: 12px 16px; border-radius: 12px;
          border: 1px solid rgba(255,255,255,0.28); background: rgba(255,255,255,0.95);
          color: #0f172a; font-size: 0.95rem; outline: none;
        }}
        .hero-stats {{
          display: flex; flex-wrap: wrap; gap: 18px; margin-top: 20px; padding-top: 16px;
          border-top: 1px solid rgba(255,255,255,0.16); font-size: 0.84rem; color: rgba(255,255,255,0.85);
        }}
        .hero-stats strong {{ color: #fff; font-size: 0.95rem; }}
        .quick-tools {{
          display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
          gap: 14px; margin-bottom: 26px;
        }}
        .quick-card {{
          background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
          padding: 16px 18px; text-decoration: none; color: inherit;
          display: flex; align-items: flex-start; gap: 12px;
          box-shadow: var(--shadow); transition: transform 0.16s ease, border-color 0.16s ease;
        }}
        .quick-card:hover {{ transform: translateY(-2px); border-color: var(--accent); }}
        .quick-icon {{
          width: 40px; height: 40px; border-radius: 11px; flex-shrink: 0;
          display: flex; align-items: center; justify-content: center; font-size: 1.15rem;
          background: var(--soft); color: var(--accent);
        }}
        .quick-card h3 {{ margin: 0 0 3px; font-size: 0.96rem; color: var(--text); }}
        .quick-card p {{ margin: 0; font-size: 0.82rem; color: var(--muted); }}
        .section-bar {{
          display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
          gap: 12px; margin-bottom: 16px;
        }}
        .filters {{ display: flex; flex-wrap: wrap; gap: 8px; }}
        .filter-btn {{
          border: 1px solid var(--border); background: var(--surface); color: var(--muted);
          padding: 7px 15px; border-radius: 999px; cursor: pointer; font-size: 0.86rem; font-weight: 600;
          transition: all 0.15s ease;
        }}
        .filter-btn:hover {{ color: var(--text); border-color: var(--accent); }}
        .filter-btn.active {{ background: var(--text); color: var(--bg); border-color: var(--text); }}
        .post-grid {{
          display: grid; grid-template-columns: {grid_cols}; gap: 16px;
        }}
        .card {{
          background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
          padding: 22px 24px; box-shadow: var(--shadow);
          transition: transform 0.18s ease, box-shadow 0.18s ease, border-color 0.18s ease;
        }}
        .post-card {{ display: flex; flex-direction: column; justify-content: space-between; }}
        .post-card:hover {{ transform: translateY(-3px); box-shadow: var(--shadow-hover); border-color: var(--accent); }}
        .badge {{
          display: inline-block; font-size: 0.75rem; font-weight: 700; color: #fff;
          padding: 4px 10px; border-radius: 999px; letter-spacing: -0.01em;
        }}
        .meta {{ display: flex; align-items: center; flex-wrap: wrap; gap: 8px; color: var(--muted); font-size: 0.81rem; margin-bottom: 10px; }}
        .card h2 {{ margin: 4px 0 10px; font-size: 1.1rem; line-height: 1.4; letter-spacing: -0.015em; }}
        .card h2 a {{ color: var(--text); text-decoration: none; }}
        .card h2 a:hover {{ color: var(--accent); }}
        .card-excerpt {{ margin: 0 0 14px; color: var(--muted); font-size: 0.9rem; }}
        .card-footer {{
          display: flex; align-items: center; justify-content: space-between;
          padding-top: 12px; border-top: 1px solid var(--border); font-size: 0.82rem; color: var(--muted);
        }}
        .read-more {{ color: var(--accent); font-weight: 700; text-decoration: none; }}
        .facts-grid {{
          display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
          gap: 10px; margin: 18px 0;
        }}
        .fact-item {{
          background: var(--surface-2); border: 1px solid var(--border); border-radius: 11px; padding: 12px 14px;
        }}
        .fact-k {{ font-size: 0.76rem; font-weight: 700; color: var(--muted); margin-bottom: 3px; }}
        .fact-v {{ font-size: 0.93rem; font-weight: 600; color: var(--text); }}
        .bullets {{ padding-left: 20px; margin: 14px 0; }}
        .bullets li {{ margin-bottom: 8px; font-size: 0.97rem; }}
        .tip-box {{
          background: var(--soft); border-left: 4px solid var(--accent);
          padding: 14px 16px; border-radius: 10px; margin: 18px 0; font-size: 0.93rem;
        }}
        .action-row {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-top: 14px; }}
        .source-btn {{
          display: inline-flex; align-items: center; gap: 6px; padding: 11px 18px; border-radius: 10px;
          background: var(--accent); color: #fff; text-decoration: none; font-size: 0.92rem; font-weight: 700;
          transition: background 0.15s ease;
        }}
        .source-btn:hover {{ background: var(--accent-dark); }}
        .ghost-btn {{
          border: 1px solid var(--border); background: var(--surface-2); color: var(--text);
          padding: 10px 15px; border-radius: 10px; cursor: pointer; font-size: 0.86rem; font-weight: 600;
        }}
        .offer-box {{
          margin-top: 24px; padding: 20px 22px; border-radius: 16px;
          border: 1px solid var(--accent); background: linear-gradient(180deg, var(--soft) 0%, var(--surface) 100%);
        }}
        .offer-label {{
          display: inline-block; font-size: 0.72rem; font-weight: 800; color: var(--accent);
          letter-spacing: 0.04em; text-transform: uppercase; margin-bottom: 6px;
        }}
        .offer-box h3 {{ margin: 0 0 6px; font-size: 1.06rem; color: var(--text); }}
        .offer-box p {{ margin: 0 0 12px; font-size: 0.9rem; color: var(--muted); }}
        .offer-link {{
          display: inline-flex; align-items: center; gap: 6px;
          background: var(--text); color: var(--bg); padding: 9px 16px; border-radius: 9px;
          font-weight: 700; text-decoration: none; font-size: 0.88rem;
        }}
        .vote-box {{
          margin-top: 22px; padding: 16px 18px; border-radius: 12px;
          background: var(--surface-2); border: 1px solid var(--border);
          display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
        }}
        .vote-btns {{ display: flex; gap: 8px; }}
        .vote-btn {{
          border: 1px solid var(--border); background: var(--surface); color: var(--text);
          padding: 7px 14px; border-radius: 999px; cursor: pointer; font-size: 0.84rem; font-weight: 600;
        }}
        .vote-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
        .disclosure {{
          margin-top: 20px; padding-top: 14px; border-top: 1px solid var(--border);
          font-size: 0.79rem; color: var(--muted);
        }}
        .ad-slot {{ margin: 22px 0; min-height: 24px; }}
        footer {{
          margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border);
          color: var(--muted); font-size: 0.83rem; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px;
        }}
        footer a {{ color: var(--muted); text-decoration: none; }}
        footer a:hover {{ color: var(--accent); }}
        @media (max-width: 640px) {{
          .hero {{ padding: 26px 20px; }}
          .post-grid {{ grid-template-columns: 1fr; }}
        }}
        """

    def _sticky_header_html(self, prefix: str, active: str) -> str:
        nav_items = [
            ("home", f"{prefix}index.html", "데일리 브리핑"),
            ("tools", f"{prefix}tools/index.html", "무료 계산기"),
            ("guides", f"{prefix}guides/index.html", "비교 가이드"),
            ("en", f"{prefix}en/index.html", "Global SEC"),
        ]
        links_html = "".join(
            f'<a class="nav-link {"active" if k == active else ""}" href="{href}">{label}</a>'
            for k, href, label in nav_items
        )
        return f"""
        <header class="sticky-header">
          <div class="header-inner">
            <a class="brand" href="{prefix}index.html">
              <span class="brand-icon">DI</span>
              <span>{html.escape(self.site_title)}</span>
            </a>
            <nav class="top-nav">
              {links_html}
              <button id="theme-toggle-btn" class="theme-btn" type="button" onclick="toggleThemeMode()">🌙 다크</button>
            </nav>
          </div>
        </header>
        """

    def _render_post(self, record: dict[str, Any]) -> str:
        p = record["payload"]
        topic = record["topic"]
        topic_name, color, _ = TOPIC_LABELS.get(topic, (topic, "#334155", "#f1f5f9"))
        headline = html.escape(p["headline"])
        source_name = html.escape(p["source_name"])
        source_url = html.escape(p["source_url"])
        pub_date = html.escape(record["published_date"])
        slug = html.escape(record["web_slug"])

        facts_cards = "".join(
            f'<div class="fact-item"><div class="fact-k">{html.escape(str(k))}</div>'
            f'<div class="fact-v">{html.escape(str(v))}</div></div>'
            for k, v in p.get("verified_facts", {}).items()
        )
        bullets_html = "".join(
            f"<li>{html.escape(str(b))}</li>" for b in p.get("summary_bullets", [])
        )
        action_tip = html.escape(p.get("action_tip", ""))

        offer_html = ""
        offer = p.get("offer")
        if offer:
            variants = self.growth_cfg.get("cta_variants", [])
            v_idx = int(self.growth_cfg.get("cta_variant_index", 0))
            active_v = variants[v_idx % len(variants)] if variants else {}
            offer_badge = (
                active_v.get("label_affiliate", "EDITOR'S PICK · 본문 연계 공식 파트너")
                if offer.get("is_affiliate")
                else "실무 참고 자료"
            )
            link_cta = active_v.get("link_text", "공식 페이지에서 자세히 확인하기")
            offer_id_js = html.escape(str(offer.get("id", "")))
            offer_html = f"""
            <aside class="offer-box">
              <div class="offer-label">{html.escape(offer_badge)}</div>
              <h3>{html.escape(offer['title'])}</h3>
              <p>{html.escape(offer['description'])}</p>
              <a class="offer-link" href="{html.escape(offer['tracked_url'])}" target="_blank" rel="noopener noreferrer nofollow"
                 onclick="trackEvent('affiliate_click', {{offer_id:'{offer_id_js}', topic:'{html.escape(topic)}'}})">
                {html.escape(link_cta)} &rarr;
              </a>
            </aside>
            """

        internal_links_html = ""
        if self.growth_cfg.get("enable_internal_tool_links", True) and topic in TOPIC_INTERNAL_LINKS:
            t_href, t_label, g_href, g_label = TOPIC_INTERNAL_LINKS[topic]
            internal_links_html = f"""
            <div class="tip-box" style="border-left-color:#059669;">
              <strong>함께 쓰면 좋은 무료 실무 도구 · 가이드</strong><br/>
              <div style="margin-top:6px;display:flex;flex-wrap:wrap;gap:14px;">
                <a href="{t_href}" onclick="trackEvent('tool_open', {{from:'post', tool:'{t_href}'}})" style="color:var(--accent);font-weight:700;text-decoration:none;">🧮 {html.escape(t_label)} &rarr;</a>
                <a href="{g_href}" style="color:#059669;font-weight:700;text-decoration:none;">📘 {html.escape(g_label)} &rarr;</a>
              </div>
            </div>
            """

        disclosures_html = "".join(
            f"<p>{html.escape(d)}</p>" for d in p.get("disclosures", [])
        )

        return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{headline} | {html.escape(self.site_title)}</title>
  <meta name="description" content="{html.escape(' '.join(p.get('summary_bullets', []))[:155])}" />
  <link rel="canonical" href="{html.escape(f'{self.base_url}/posts/{slug}.html')}" />
  {self._gsc_head()}
  <style>{self._base_css()}</style>
  {self._adsense_head()}
</head>
<body>
  <div id="read-progress"></div>
  {self._sticky_header_html('../', 'home')}
  <div class="container narrow">
    <div style="margin-bottom:14px;">
      <a href="../index.html" style="font-size:0.88rem;color:var(--muted);text-decoration:none;font-weight:600;">&larr; 전체 브리핑 목록으로</a>
    </div>

    <article class="card">
      <div class="meta">
        <span class="badge" style="background:{color}">{html.escape(topic_name)}</span>
        <span>출처: {source_name}</span> · <span>{pub_date}</span> · <span>약 1분 요약</span>
      </div>
      <h1 style="font-size:clamp(1.3rem,2.6vw,1.65rem);margin:6px 0 16px;line-height:1.35;letter-spacing:-0.02em;">{headline}</h1>

      <ul class="bullets">{bullets_html}</ul>

      <div class="facts-grid">{facts_cards}</div>

      <div class="tip-box">
        <strong>실무 체크포인트:</strong> {action_tip}
      </div>

      <div class="action-row">
        <a class="source-btn" href="{source_url}" target="_blank" rel="noopener noreferrer" onclick="trackEvent('source_click', {{topic:'{html.escape(topic)}'}})">
          공식 원문 바로 확인하기 &rarr;
        </a>
        <button type="button" class="ghost-btn" onclick="copyCurrentLink(this)">🔗 링크 복사</button>
      </div>

      {internal_links_html}
      {self._adsense_slot()}
      {offer_html}

      <div class="vote-box" id="vote-feedback">
        <span style="font-size:0.88rem;font-weight:600;">이 브리핑이 실무에 도움이 되셨나요?</span>
        <div class="vote-btns">
          <button type="button" class="vote-btn" onclick="voteHelpful('{slug}', 'up', this)">👍 유익해요</button>
          <button type="button" class="vote-btn" onclick="voteHelpful('{slug}', 'more', this)">💡 더 깊은 분석 원해요</button>
        </div>
      </div>

      <div class="disclosure">
        {disclosures_html}
      </div>
    </article>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)} · White-Hat Verified</span>
      <span><a href="../rss.xml">RSS</a> · <a href="../sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
  {self._telemetry_script()}
</body>
</html>
"""

    def build_site(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        self.posts_dir.mkdir(parents=True, exist_ok=True)

        # AI가 최적화한 주제 우선순위를 반영하되 최신순 유지
        cards_html: list[str] = []
        sitemap_urls: list[str] = [f"{self.base_url}/"]
        rss_items: list[str] = []

        for rec in records:
            slug = rec["web_slug"]
            post_file = self.posts_dir / f"{slug}.html"
            post_file.write_text(self._render_post(rec), encoding="utf-8")

            p = rec["payload"]
            topic = rec["topic"]
            topic_name, color, _ = TOPIC_LABELS.get(topic, (topic, "#334155", "#f1f5f9"))
            post_url = f"{self.base_url}/posts/{slug}.html"
            sitemap_urls.append(post_url)

            first_bullet = html.escape((p.get("summary_bullets") or [""])[0][:135])
            search_blob = html.escape(f"{p['headline']} {p['source_name']} {first_bullet}".lower())
            cards_html.append(
                f"""
                <article class="card post-card" data-topic="{html.escape(topic)}" data-search="{search_blob}">
                  <div>
                    <div class="meta">
                      <span class="badge" style="background:{color}">{html.escape(topic_name)}</span>
                      <span>{html.escape(rec['published_date'])}</span>
                    </div>
                    <h2><a href="posts/{slug}.html">{html.escape(p['headline'])}</a></h2>
                    <p class="card-excerpt">{first_bullet}</p>
                  </div>
                  <div class="card-footer">
                    <span>{html.escape(p['source_name'])}</span>
                    <a class="read-more" href="posts/{slug}.html">핵심 보기 &rarr;</a>
                  </div>
                </article>
                """
            )
            rss_items.append(
                f"""
                <item>
                  <title>{html.escape(p['headline'])}</title>
                  <link>{html.escape(post_url)}</link>
                  <description>{first_bullet}</description>
                  <guid>{html.escape(post_url)}</guid>
                </item>
                """
            )

        hero_variants = self.growth_cfg.get("hero_variants", [])
        h_idx = int(self.growth_cfg.get("hero_variant_index", 0))
        hero = hero_variants[h_idx % len(hero_variants)] if hero_variants else {
            "badge": "100% 공식 출처 · 매일 오전 8시 자동 업데이트",
            "title": "돈과 시간을 아껴주는 핵심 실용 브리핑",
            "subtitle": "정부지원금·나라장터 입찰, DART·미국 SEC 공시, 해외 히트상품 트렌드와 무료 실무 계산기를 한눈에 확인하세요.",
        }

        index_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(self.site_title)} | 공식 출처 데일리 브리핑 &amp; 무료 실무 계산기</title>
  <meta name="description" content="정부지원금·입찰, DART·미국 SEC 공시, 청약 일정, 해외 히트상품 트렌드와 무료 마진·배당·자부담 계산기를 매일 제공합니다." />
  <link rel="canonical" href="{html.escape(f'{self.base_url}/')}" />
  {self._gsc_head()}
  <style>{self._base_css()}</style>
  {self._adsense_head()}
</head>
<body>
  {self._sticky_header_html('', 'home')}
  <div class="container">
    <section class="hero">
      <div class="hero-pill">✨ {html.escape(hero['badge'])}</div>
      <h1>{html.escape(hero['title'])}</h1>
      <p>{html.escape(hero['subtitle'])}</p>
      <div class="hero-search-row">
        <input id="live-search" class="search-input" type="search" placeholder="키워드 실시간 검색 (예: 공모주, 전환사채, 지원사업, SEC, 소싱...)" oninput="applyFilters()" />
      </div>
      <div class="hero-stats">
        <span>누적 브리핑 <strong>{len(records)}건</strong></span>
        <span>공식 데이터 소스 <strong>6개 기관</strong></span>
        <span>무료 실무 도구 <strong>계산기 3종 · 가이드 3종</strong></span>
        <span>최근 갱신 <strong>{now_kst().strftime('%Y-%m-%d %H:%M KST')}</strong></span>
      </div>
    </section>

    <section class="quick-tools" aria-label="무료 실무 계산기 바로가기">
      <a class="quick-card" href="tools/margin-calculator.html" onclick="trackEvent('tool_open', {{from:'hero', tool:'margin'}})">
        <div class="quick-icon">📦</div>
        <div>
          <h3>해외소싱 마진 계산기</h3>
          <p>환율·관부가세·수수료 반영 실순이익</p>
        </div>
      </a>
      <a class="quick-card" href="tools/dividend-ipo-calculator.html" onclick="trackEvent('tool_open', {{from:'hero', tool:'dividend_ipo'}})">
        <div class="quick-icon">📈</div>
        <div>
          <h3>배당 · 공모주 수익 계산기</h3>
          <p>배당세 15.4% 공제 및 IPO 순수익</p>
        </div>
      </a>
      <a class="quick-card" href="tools/gov-grant-calculator.html" onclick="trackEvent('tool_open', {{from:'hero', tool:'gov_grant'}})">
        <div class="quick-icon">🏛️</div>
        <div>
          <h3>정부지원금 자부담 계산기</h3>
          <p>현금·현물 자부담 및 부가세 예비비</p>
        </div>
      </a>
    </section>

    <div class="section-bar">
      <div class="filters">
        <button class="filter-btn active" onclick="selectTopic('all', this)">전체 ({len(records)})</button>
        <button class="filter-btn" onclick="selectTopic('gov_support', this)">정부지원금 · 입찰</button>
        <button class="filter-btn" onclick="selectTopic('finance_realty', this)">DART 공시 · 청약</button>
        <button class="filter-btn" onclick="selectTopic('trend_sourcing', this)">해외 히트상품 · 소싱</button>
        <button class="filter-btn" onclick="selectTopic('global_sec', this)">미국 SEC 공시</button>
      </div>
      <span id="visible-count" style="font-size:0.83rem;color:var(--muted);font-weight:600;">표시 중: {len(records)}건</span>
    </div>

    {self._adsense_slot()}
    <main id="post-list" class="post-grid">
      {''.join(cards_html) or '<div class="card">아직 등록된 브리핑이 없습니다.</div>'}
    </main>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)} · 공식 출처 기반 무스팸 큐레이션</span>
      <span><a href="tools/index.html">무료 계산기</a> · <a href="guides/index.html">비교 가이드</a> · <a href="rss.xml">RSS</a> · <a href="sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
  <script>
    let activeTopic = 'all';
    function selectTopic(topic, btn) {{
      activeTopic = topic;
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      applyFilters();
      trackEvent('topic_filter', {{ topic: topic }});
    }}
    function applyFilters() {{
      const q = (document.getElementById('live-search')?.value || '').trim().toLowerCase();
      let shown = 0;
      document.querySelectorAll('.post-card').forEach(card => {{
        const matchTopic = activeTopic === 'all' || card.dataset.topic === activeTopic;
        const matchSearch = !q || (card.dataset.search || '').includes(q);
        const visible = matchTopic && matchSearch;
        card.style.display = visible ? 'flex' : 'none';
        if (visible) shown++;
      }});
      const cnt = document.getElementById('visible-count');
      if (cnt) cnt.textContent = '표시 중: ' + shown + '건';
    }}
  </script>
  {self._telemetry_script()}
</body>
</html>
"""
        (self.docs_dir / "index.html").write_text(index_html, encoding="utf-8")

        # 무료 실무 계산기 3종 + 에버그린 가이드 3종 자동 빌드 및 sitemap 등록
        tg_builder = ToolsAndGuidesBuilder(
            docs_dir=self.docs_dir,
            site_title=self.site_title,
            base_url=self.base_url,
            base_css=self._base_css(),
            head_meta_html=f"{self._gsc_head()}\n  {self._adsense_head()}",
            adsense_slot_html=self._adsense_slot(),
            sticky_header_fn=self._sticky_header_html,
            telemetry_script=self._telemetry_script(),
        )
        extra_urls = tg_builder.build_all()
        sitemap_urls.extend(extra_urls)

        # 글로벌 영문 허브 (/en/index.html) 자동 빌드
        en_url = self._build_global_en_hub(records)
        sitemap_urls.append(en_url)

        today_iso = now_kst().strftime("%Y-%m-%d")
        sitemap_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(
                f"  <url><loc>{html.escape(u)}</loc><lastmod>{today_iso}</lastmod></url>"
                for u in sitemap_urls
            )
            + "\n</urlset>\n"
        )
        (self.docs_dir / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")
        (self.docs_dir / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\nSitemap: {self.base_url}/sitemap.xml\n",
            encoding="utf-8",
        )

        rss_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0"><channel>\n'
            f"<title>{html.escape(self.site_title)}</title>\n"
            f"<link>{html.escape(self.base_url)}</link>\n"
            "<description>공식 출처 기반 화이트햇 데일리 큐레이션</description>\n"
            + "".join(rss_items[:30])
            + "\n</channel></rss>\n"
        )
        (self.docs_dir / "rss.xml").write_text(rss_xml, encoding="utf-8")

        return {
            "index_path": str(self.docs_dir / "index.html"),
            "posts_built": len(records),
            "tools_and_guides_built": len(extra_urls),
            "global_en_path": str(self.docs_dir / "en" / "index.html"),
        }

    def _build_global_en_hub(self, records: list[dict[str, Any]]) -> str:
        en_dir = self.docs_dir / "en"
        en_dir.mkdir(parents=True, exist_ok=True)
        global_recs = [r for r in records if r["topic"] in ("global_sec", "trend_sourcing")]

        cards: list[str] = []
        for rec in global_recs[:30]:
            p = rec["payload"]
            badge = "US SEC Filing" if rec["topic"] == "global_sec" else "Global Product"
            color = "#6d28d9" if rec["topic"] == "global_sec" else "#b45309"
            summary = html.escape((p.get("summary_bullets") or [""])[0][:155])
            cards.append(
                f"""
                <article class="card post-card">
                  <div>
                    <div class="meta">
                      <span class="badge" style="background:{color}">{badge}</span>
                      <span>{html.escape(rec['published_date'])}</span>
                    </div>
                    <h2><a href="../posts/{rec['web_slug']}.html">{html.escape(p['headline'])}</a></h2>
                    <p class="card-excerpt">{summary}</p>
                  </div>
                  <div class="card-footer">
                    <span>{html.escape(p['source_name'])}</span>
                    <a class="read-more" href="../posts/{rec['web_slug']}.html">Read Filing &rarr;</a>
                  </div>
                </article>
                """
            )

        en_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Global US SEC Insider Filings &amp; Product Radar | {html.escape(self.site_title)}</title>
  <meta name="description" content="Daily factual summaries of official U.S. SEC Form 4 insider filings, 8-K corporate reports, and trending global products." />
  {self._gsc_head()}
  {self._adsense_head()}
  <style>{self._base_css()}</style>
</head>
<body>
  {self._sticky_header_html('../', 'en')}
  <div class="container">
    <section class="hero">
      <div class="hero-pill">🌐 Official U.S. SEC EDGAR &amp; Global Product Radar</div>
      <h1>US SEC Insider Filings &amp; Trending Global Signals</h1>
      <p>Clean, spam-free daily factual summaries of official U.S. SEC Form 4 / 8-K disclosures and trending global products.</p>
    </section>

    <aside class="offer-box" style="margin-top:0;margin-bottom:24px;">
      <div class="offer-label">OFFICIAL PARTNER TOOL</div>
      <h3>Chart US Stocks &amp; Track SEC Filing Reactions on TradingView</h3>
      <p>Analyze global equities, financial metrics, and real-time market charts. Partner link includes new-plan discount eligibility.</p>
      <a class="offer-link" href="https://www.tradingview.com/?aff_id=1176586" target="_blank" rel="noopener noreferrer nofollow"
         onclick="trackEvent('affiliate_click', {{offer_id:'global_tradingview_usd', topic:'global_sec'}})">
        Explore TradingView Official Partner &rarr;
      </a>
    </aside>

    {self._adsense_slot()}
    <main class="post-grid">
      {''.join(cards) or '<div class="card">No global filings yet. Updated daily automatically.</div>'}
    </main>

    <div class="disclosure">
      <p>Disclaimer: Factual summaries of official public filings (U.S. SEC EDGAR) and public product feeds only. Not investment advice. Partner links may earn a commission at no extra cost to you.</p>
    </div>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)}</span>
      <span><a href="../index.html">한국어 메인</a> · <a href="../rss.xml">RSS</a> · <a href="../sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
  {self._telemetry_script()}
</body>
</html>
"""
        (en_dir / "index.html").write_text(en_html, encoding="utf-8")
        return f"{self.base_url}/en/index.html"
