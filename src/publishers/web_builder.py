from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any

from src.publishers.tools_guides_builder import ToolsAndGuidesBuilder
from src.storage import now_kst

TOPIC_INTERNAL_LINKS = {
    "gov_support": (
        "../tools/gov-grant-calculator.html",
        "정부지원금 자부담·사업비 배분 무료 계산기",
        "../guides/gov-support-checklist.html",
        "정부지원사업 신청 전 필수 체크리스트",
    ),
    "finance_realty": (
        "../tools/dividend-ipo-calculator.html",
        "배당금·공모주 세후 실수령액 무료 계산기",
        "../guides/dart-disclosure-guide.html",
        "DART·미국 SEC 공시 핵심 확인 지표 가이드",
    ),
    "trend_sourcing": (
        "../tools/margin-calculator.html",
        "해외소싱·스마트스토어 순이익 마진 계산기",
        "../guides/sourcing-comparison-guide.html",
        "알리익스프레스 vs 알리바바닷컴 비교 가이드",
    ),
    "global_sec": (
        "../tools/dividend-ipo-calculator.html",
        "배당금·공모주 세후 실수령액 무료 계산기",
        "../guides/dart-disclosure-guide.html",
        "DART·미국 SEC Form 4 핵심 확인 지표 가이드",
    ),
}

TOPIC_LABELS = {
    "gov_support": ("정부지원금 · 입찰", "#0f766e"),
    "finance_realty": ("DART 공시 · 청약", "#1d4ed8"),
    "trend_sourcing": ("해외 히트상품 · 소싱", "#b45309"),
    "global_sec": ("미국 SEC 공시 (Global)", "#7c3aed"),
}


def make_slug(item_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", item_id).strip("-").lower()
    return cleaned[:80] or "post"


class WebArchiveBuilder:
    """
    월 0원 GitHub Pages / Cloudflare Pages 호스팅용 SEO + 애드센스 + 맥락형 제휴 정적 사이트 빌더.
    - 순수 정보 중심의 깔끔한 가독성 UI (팝업·스팸 광고 배제)
    - 애드센스 ID 입력 시 자동 광고 스크립트 및 적정 위치 슬롯 삽입
    - sitemap.xml 및 rss.xml 자동 생성으로 검색 유입(SEO) 최적화
    """

    def __init__(self, docs_dir: Path) -> None:
        self.docs_dir = docs_dir
        self.posts_dir = docs_dir / "posts"
        self.site_title = os.getenv("SITE_TITLE", "데일리 실용 인사이트 허브")
        self.base_url = os.getenv(
            "SITE_BASE_URL", "https://joy900908.github.io/whitehat-revenue-agent-"
        ).rstrip("/")
        self.adsense_id = os.getenv("ADSENSE_CLIENT_ID", "").strip()
        self.gsc_verification = os.getenv(
            "GSC_VERIFICATION_TOKEN", "RVzOJADleIQoAoMsspRgadfYIdIbjWHaXxbgBZZ8djo"
        ).strip()
        self.naver_verification = os.getenv(
            "NAVER_VERIFICATION_TOKEN", "fc78ed4bfe776e6cde2ca5a95e7c22214b5ee999"
        ).strip()
        self.growth_cfg = self._load_growth_config()

    def _load_growth_config(self) -> dict[str, Any]:
        cfg_path = self.docs_dir.parent / "config" / "growth_tuning.json"
        if not cfg_path.exists():
            return {"enable_internal_tool_links": True, "cta_variant_index": 0, "cta_variants": []}
        try:
            with cfg_path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {"enable_internal_tool_links": True, "cta_variant_index": 0, "cta_variants": []}

    def _gsc_head(self) -> str:
        tags: list[str] = []
        if self.gsc_verification:
            tags.append(
                f'<meta name="google-site-verification" content="{html.escape(self.gsc_verification)}" />'
            )
        if self.naver_verification:
            tags.append(
                f'<meta name="naver-site-verification" content="{html.escape(self.naver_verification)}" />'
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

    def _base_css(self) -> str:
        return """
        :root {
          --bg: #f8fafc; --card: #ffffff; --text: #0f172a; --muted: #475569;
          --border: #e2e8f0; --accent: #2563eb; --soft: #eff6ff;
        }
        * { box-sizing: border-box; }
        body {
          margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Pretendard", "Segoe UI", sans-serif;
          background: var(--bg); color: var(--text); line-height: 1.65;
        }
        .container { max-width: 880px; margin: 0 auto; padding: 24px 18px 60px; }
        header {
          border-bottom: 1px solid var(--border); padding-bottom: 18px; margin-bottom: 24px;
          display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 12px;
        }
        header h1 { margin: 0; font-size: 1.45rem; }
        header h1 a { color: inherit; text-decoration: none; }
        .subtitle { color: var(--muted); font-size: 0.92rem; margin: 4px 0 0; }
        .filters { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
        .top-nav { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }
        .nav-link {
          text-decoration: none; font-size: 0.88rem; font-weight: 600;
          padding: 7px 14px; border-radius: 999px; border: 1px solid var(--border);
          background: var(--card); color: var(--text);
        }
        .nav-link.active { background: var(--accent); color: #fff; border-color: var(--accent); }
        .filter-btn {
          border: 1px solid var(--border); background: var(--card); color: var(--text);
          padding: 6px 14px; border-radius: 999px; cursor: pointer; font-size: 0.88rem;
        }
        .filter-btn.active { background: var(--text); color: #fff; border-color: var(--text); }
        .card {
          background: var(--card); border: 1px solid var(--border); border-radius: 14px;
          padding: 20px 22px; margin-bottom: 16px; transition: box-shadow 0.15s ease;
        }
        .card:hover { box-shadow: 0 6px 20px rgba(15, 23, 42, 0.06); }
        .badge {
          display: inline-block; font-size: 0.78rem; font-weight: 600; color: #fff;
          padding: 3px 10px; border-radius: 999px; margin-right: 8px;
        }
        .meta { color: var(--muted); font-size: 0.84rem; margin-bottom: 8px; }
        .card h2 { margin: 6px 0 10px; font-size: 1.15rem; }
        .card h2 a { color: var(--text); text-decoration: none; }
        .card h2 a:hover { color: var(--accent); }
        .facts-table {
          width: 100%; border-collapse: collapse; margin: 14px 0; font-size: 0.92rem;
        }
        .facts-table th, .facts-table td {
          border: 1px solid var(--border); padding: 9px 12px; text-align: left;
        }
        .facts-table th { background: #f1f5f9; width: 28%; color: #334155; }
        .bullets { padding-left: 20px; margin: 12px 0; }
        .bullets li { margin-bottom: 6px; }
        .tip-box {
          background: var(--soft); border-left: 4px solid var(--accent);
          padding: 12px 14px; border-radius: 8px; margin: 16px 0; font-size: 0.94rem;
        }
        .source-btn {
          display: inline-block; margin-top: 8px; padding: 9px 16px; border-radius: 8px;
          background: var(--text); color: #fff; text-decoration: none; font-size: 0.9rem; font-weight: 600;
        }
        .offer-box {
          margin-top: 24px; padding: 16px 18px; border-radius: 12px;
          border: 1px dashed #94a3b8; background: #f8fafc;
        }
        .offer-label { font-size: 0.76rem; font-weight: 700; color: #64748b; text-transform: uppercase; }
        .offer-box h3 { margin: 4px 0 6px; font-size: 1.02rem; }
        .offer-box p { margin: 0 0 10px; font-size: 0.9rem; color: var(--muted); }
        .offer-link { color: var(--accent); font-weight: 600; text-decoration: none; font-size: 0.92rem; }
        .disclosure {
          margin-top: 18px; padding-top: 12px; border-top: 1px solid var(--border);
          font-size: 0.8rem; color: #64748b;
        }
        .ad-slot { margin: 20px 0; min-height: 24px; }
        footer {
          margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border);
          color: var(--muted); font-size: 0.82rem; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px;
        }
        """

    def _render_post(self, record: dict[str, Any]) -> str:
        p = record["payload"]
        topic = record["topic"]
        topic_name, color = TOPIC_LABELS.get(topic, (topic, "#334155"))
        headline = html.escape(p["headline"])
        source_name = html.escape(p["source_name"])
        source_url = html.escape(p["source_url"])
        pub_date = html.escape(record["published_date"])

        facts_rows = "".join(
            f"<tr><th>{html.escape(str(k))}</th><td>{html.escape(str(v))}</td></tr>"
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
                active_v.get("label_affiliate", "제휴 추천 도구 (본문 관련 1건 엄선)")
                if offer.get("is_affiliate")
                else "실무 참고 자료"
            )
            link_cta = active_v.get("link_text", "자세히 살펴보기")
            offer_html = f"""
            <aside class="offer-box">
              <div class="offer-label">{html.escape(offer_badge)}</div>
              <h3>{html.escape(offer['title'])}</h3>
              <p>{html.escape(offer['description'])}</p>
              <a class="offer-link" href="{html.escape(offer['tracked_url'])}" target="_blank" rel="noopener noreferrer nofollow">
                {html.escape(link_cta)} &rarr;
              </a>
            </aside>
            """

        internal_links_html = ""
        if self.growth_cfg.get("enable_internal_tool_links", True) and topic in TOPIC_INTERNAL_LINKS:
            t_href, t_label, g_href, g_label = TOPIC_INTERNAL_LINKS[topic]
            internal_links_html = f"""
            <div class="tip-box" style="background:#f8fafc;border-left-color:#0f766e;">
              <strong>함께 쓰면 좋은 무료 도구 · 가이드:</strong><br/>
              · <a href="{t_href}" style="color:#0f766e;font-weight:600;text-decoration:none;">{html.escape(t_label)} &rarr;</a><br/>
              · <a href="{g_href}" style="color:#1d4ed8;font-weight:600;text-decoration:none;">{html.escape(g_label)} &rarr;</a>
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
  {self._gsc_head()}
  <style>{self._base_css()}</style>
  {self._adsense_head()}
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1><a href="../index.html">{html.escape(self.site_title)}</a></h1>
        <p class="subtitle">공식 출처 기반 화이트햇 데일리 브리핑 (스팸·과장 없는 사실 요약)</p>
      </div>
      <a href="../index.html" style="font-size:0.9rem;color:#2563eb;text-decoration:none;">&larr; 전체 목록</a>
    </header>

    <article class="card">
      <div class="meta">
        <span class="badge" style="background:{color}">{html.escape(topic_name)}</span>
        <span>출처: {source_name}</span> · <span>{pub_date}</span>
      </div>
      <h2 style="font-size:1.35rem;margin-bottom:14px;">{headline}</h2>

      <ul class="bullets">{bullets_html}</ul>

      <table class="facts-table">
        <tbody>{facts_rows}</tbody>
      </table>

      <div class="tip-box">
        <strong>실무 체크포인트:</strong> {action_tip}
      </div>

      <a class="source-btn" href="{source_url}" target="_blank" rel="noopener noreferrer">
        공식 원문 바로 확인하기 &rarr;
      </a>

      {internal_links_html}
      {self._adsense_slot()}
      {offer_html}

      <div class="disclosure">
        {disclosures_html}
      </div>
    </article>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)}</span>
      <span>White-Hat Automated Curation · <a href="../rss.xml">RSS</a></span>
    </footer>
  </div>
</body>
</html>
"""

    def build_site(self, records: list[dict[str, Any]]) -> dict[str, Any]:
        self.docs_dir.mkdir(parents=True, exist_ok=True)
        self.posts_dir.mkdir(parents=True, exist_ok=True)

        # 개별 포스트 HTML 생성
        cards_html: list[str] = []
        sitemap_urls: list[str] = [f"{self.base_url}/"]
        rss_items: list[str] = []

        for rec in records:
            slug = rec["web_slug"]
            post_file = self.posts_dir / f"{slug}.html"
            post_file.write_text(self._render_post(rec), encoding="utf-8")

            p = rec["payload"]
            topic = rec["topic"]
            topic_name, color = TOPIC_LABELS.get(topic, (topic, "#334155"))
            post_url = f"{self.base_url}/posts/{slug}.html"
            sitemap_urls.append(post_url)

            first_bullet = html.escape(p.get("summary_bullets", [""])[0][:140])
            cards_html.append(
                f"""
                <article class="card post-card" data-topic="{html.escape(topic)}">
                  <div class="meta">
                    <span class="badge" style="background:{color}">{html.escape(topic_name)}</span>
                    <span>{html.escape(p['source_name'])}</span> · <span>{html.escape(rec['published_date'])}</span>
                  </div>
                  <h2><a href="posts/{slug}.html">{html.escape(p['headline'])}</a></h2>
                  <p style="margin:0;color:#475569;font-size:0.93rem;">{first_bullet}</p>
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

        index_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(self.site_title)}</title>
  <meta name="description" content="정부지원금·입찰, DART 공시·청약, 해외 히트상품 트렌드를 공식 출처 기반으로 매일 요약해 드립니다." />
  {self._gsc_head()}
  <style>{self._base_css()}</style>
  {self._adsense_head()}
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1><a href="index.html">{html.escape(self.site_title)}</a></h1>
        <p class="subtitle">공식 출처 기반 화이트햇 데일리 브리핑 · 광고·스팸 최소화 원칙 준수</p>
      </div>
      <span style="font-size:0.84rem;color:#64748b;">최근 업데이트: {now_kst().strftime('%Y-%m-%d %H:%M KST')}</span>
    </header>

    <nav class="top-nav">
      <a class="nav-link active" href="index.html">데일리 브리핑</a>
      <a class="nav-link" href="tools/index.html">무료 실무 계산기 (3종)</a>
      <a class="nav-link" href="guides/index.html">핵심 비교 가이드</a>
      <a class="nav-link" href="en/index.html">Global (US SEC)</a>
    </nav>

    <div class="filters">
      <button class="filter-btn active" onclick="filterTopic('all', this)">전체 ({len(records)})</button>
      <button class="filter-btn" onclick="filterTopic('gov_support', this)">정부지원금 · 입찰</button>
      <button class="filter-btn" onclick="filterTopic('finance_realty', this)">DART 공시 · 청약</button>
      <button class="filter-btn" onclick="filterTopic('trend_sourcing', this)">해외 히트상품 · 소싱</button>
      <button class="filter-btn" onclick="filterTopic('global_sec', this)">미국 SEC 공시</button>
    </div>

    {self._adsense_slot()}
    <main id="post-list">
      {''.join(cards_html) or '<div class="card">아직 등록된 브리핑이 없습니다.</div>'}
    </main>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)}</span>
      <span><a href="rss.xml">RSS 피드</a> · <a href="sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
  <script>
    function filterTopic(topic, btn) {{
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('.post-card').forEach(card => {{
        card.style.display = (topic === 'all' || card.dataset.topic === topic) ? 'block' : 'none';
      }});
    }}
  </script>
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
        )
        extra_urls = tg_builder.build_all()
        sitemap_urls.extend(extra_urls)

        # 글로벌 영문 허브 (/en/index.html) 자동 빌드 (US SEC Form 4 / 8-K + Global Products)
        en_url = self._build_global_en_hub(records)
        sitemap_urls.append(en_url)

        sitemap_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(f"  <url><loc>{html.escape(u)}</loc></url>" for u in sitemap_urls)
            + "\n</urlset>\n"
        )
        (self.docs_dir / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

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
            color = "#7c3aed" if rec["topic"] == "global_sec" else "#b45309"
            summary = html.escape((p.get("summary_bullets") or [""])[0][:160])
            cards.append(
                f"""
                <article class="card">
                  <div class="meta">
                    <span class="badge" style="background:{color}">{badge}</span>
                    <span>{html.escape(p['source_name'])}</span> · <span>{html.escape(rec['published_date'])}</span>
                  </div>
                  <h2><a href="../posts/{rec['web_slug']}.html">{html.escape(p['headline'])}</a></h2>
                  <p style="margin:0;color:#475569;font-size:0.93rem;">{summary}</p>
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
  <div class="container">
    <header>
      <div>
        <h1><a href="index.html">Global US SEC &amp; Product Radar</a></h1>
        <p class="subtitle">Official U.S. SEC EDGAR Filings (Form 4 / 8-K) &amp; Global Product Trends — Factual White-Hat Briefings</p>
      </div>
      <a href="../index.html" style="font-size:0.9rem;color:#2563eb;text-decoration:none;">한국어 메인 &rarr;</a>
    </header>

    <nav class="top-nav">
      <a class="nav-link" href="../index.html">한국어 브리핑</a>
      <a class="nav-link" href="../tools/index.html">Free Calculators</a>
      <a class="nav-link" href="../guides/index.html">Guides</a>
      <a class="nav-link active" href="index.html">Global (US SEC)</a>
    </nav>

    <aside class="offer-box" style="margin-top:0;margin-bottom:20px;">
      <div class="offer-label">Official Partner Tool</div>
      <h3>Chart US Stocks &amp; Track SEC Filing Reactions on TradingView</h3>
      <p>Analyze global equities, financial metrics, and real-time market charts. Partner link includes new-plan discount eligibility.</p>
      <a class="offer-link" href="https://www.tradingview.com/?aff_id=1176586" target="_blank" rel="noopener noreferrer nofollow">
        Explore TradingView Official Partner &rarr;
      </a>
    </aside>

    {self._adsense_slot()}
    <main>
      {''.join(cards) or '<div class="card">No global filings yet. Updated daily automatically.</div>'}
    </main>

    <div class="disclosure">
      <p>Disclaimer: Factual summaries of official public filings (U.S. SEC EDGAR) and public product feeds only. Not investment advice. Partner links may earn a commission at no extra cost to you.</p>
    </div>

    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)}</span>
      <span><a href="../rss.xml">RSS</a> · <a href="../sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
</body>
</html>
"""
        (en_dir / "index.html").write_text(en_html, encoding="utf-8")
        return f"{self.base_url}/en/index.html"
