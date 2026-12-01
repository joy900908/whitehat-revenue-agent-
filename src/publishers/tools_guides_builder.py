from __future__ import annotations

import html
from pathlib import Path

from src.storage import now_kst

AFFILIATE_DISCLOSURE = (
    "※ 안내: 본 페이지의 추천 링크는 제휴 마케팅 활동의 일환으로, "
    "이용 시 운영자에게 소정의 수수료가 제공될 수 있으며 이용자에게 추가 비용은 발생하지 않습니다."
)
FINANCE_DISCLOSURE = (
    "※ 면책 고지: 본 계산기 및 가이드는 참고용 정보 제공을 목적으로 하며, "
    "특정 금융상품·종목의 매수·매도 권유나 세무·투자 자문이 아닙니다."
)


class ToolsAndGuidesBuilder:
    """
    검색 트래픽과 제휴 전환율을 극대화하는 정적 무료 계산기 3종 + 에버그린 가이드 3종 빌더.
    - 100% 정적 HTML/JS (서버비 0원)
    - 모든 생성 URL을 반환해 sitemap.xml에 자동 포함
    """

    def __init__(
        self,
        docs_dir: Path,
        site_title: str,
        base_url: str,
        base_css: str,
        head_meta_html: str,
        adsense_slot_html: str,
    ) -> None:
        self.docs_dir = docs_dir
        self.tools_dir = docs_dir / "tools"
        self.guides_dir = docs_dir / "guides"
        self.site_title = site_title
        self.base_url = base_url.rstrip("/")
        self.base_css = base_css
        self.head_meta_html = head_meta_html
        self.adsense_slot_html = adsense_slot_html

    def _nav_html(self, prefix: str, active: str) -> str:
        links = [
            ("home", f"{prefix}index.html", "데일리 브리핑"),
            ("tools", f"{prefix}tools/index.html", "무료 실무 계산기"),
            ("guides", f"{prefix}guides/index.html", "핵심 비교 가이드"),
            ("en", f"{prefix}en/index.html", "Global (US SEC)"),
        ]
        items = []
        for key, href, label in links:
            cls = "nav-link active" if key == active else "nav-link"
            items.append(f'<a class="{cls}" href="{href}">{label}</a>')
        return f'<nav class="top-nav">{"".join(items)}</nav>'

    def _wrap_page(
        self,
        title: str,
        description: str,
        body_html: str,
        prefix: str,
        active: str,
        extra_script: str = "",
    ) -> str:
        extra_css = """
        .top-nav { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }
        .nav-link {
          text-decoration: none; font-size: 0.88rem; font-weight: 600;
          padding: 7px 14px; border-radius: 999px; border: 1px solid var(--border);
          background: var(--card); color: var(--text);
        }
        .nav-link.active { background: var(--accent); color: #fff; border-color: var(--accent); }
        .calc-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin: 16px 0; }
        .field label { display: block; font-size: 0.85rem; font-weight: 600; color: #334155; margin-bottom: 5px; }
        .field input, .field select {
          width: 100%; padding: 9px 11px; border: 1px solid #cbd5e1; border-radius: 8px;
          font-size: 0.95rem; background: #fff;
        }
        .result-box {
          display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px;
          background: #eff6ff; border: 1px solid #bfdbfe; border-radius: 12px; padding: 16px; margin-top: 16px;
        }
        .metric-label { font-size: 0.8rem; color: #475569; }
        .metric-val { font-size: 1.25rem; font-weight: 800; color: #0f172a; margin-top: 2px; }
        .metric-val.positive { color: #0f766e; }
        .metric-val.negative { color: #dc2626; }
        .compare-table { width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 0.92rem; }
        .compare-table th, .compare-table td { border: 1px solid var(--border); padding: 10px 12px; text-align: left; }
        .compare-table th { background: #f1f5f9; }
        """
        return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)} | {html.escape(self.site_title)}</title>
  <meta name="description" content="{html.escape(description)}" />
  {self.head_meta_html}
  <style>{self.base_css}{extra_css}</style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <h1><a href="{prefix}index.html">{html.escape(self.site_title)}</a></h1>
        <p class="subtitle">공식 출처 기반 화이트햇 데일리 브리핑 · 무료 실무 계산기 · 핵심 비교 가이드</p>
      </div>
    </header>
    {self._nav_html(prefix, active)}
    {body_html}
    <footer>
      <span>&copy; {now_kst().year} {html.escape(self.site_title)}</span>
      <span><a href="{prefix}rss.xml">RSS</a> · <a href="{prefix}sitemap.xml">Sitemap</a></span>
    </footer>
  </div>
  {extra_script}
</body>
</html>
"""

    def build_all(self) -> list[str]:
        self.tools_dir.mkdir(parents=True, exist_ok=True)
        self.guides_dir.mkdir(parents=True, exist_ok=True)
        urls: list[str] = []

        # 1) 무료 계산기 허브 + 3종
        urls.extend(self._build_tools())
        # 2) 에버그린 가이드 허브 + 3종
        urls.extend(self._build_guides())
        return urls

    def _build_tools(self) -> list[str]:
        urls: list[str] = []

        # --- Tools Hub ---
        hub_body = f"""
        <section class="card">
          <h2>무료 실무 계산기 3종</h2>
          <p style="color:#475569;">회원가입 없이 브라우저에서 바로 계산해 볼 수 있는 실무 도구입니다.</p>
        </section>
        <div class="card">
          <span class="badge" style="background:#b45309;">해외소싱 · 셀러</span>
          <h2><a href="margin-calculator.html">해외소싱 · 스마트스토어 순이익 / 마진율 계산기</a></h2>
          <p style="color:#475569;margin:0;">환율, 관부가세, 해외배송비, 마켓 수수료를 반영한 실수령 순이익과 ROI를 즉시 계산합니다.</p>
        </div>
        <div class="card">
          <span class="badge" style="background:#1d4ed8;">주식 · 공모주</span>
          <h2><a href="dividend-ipo-calculator.html">배당금 · 공모주 세후 실수령액 계산기</a></h2>
          <p style="color:#475569;margin:0;">배당소득세(15.4%) 공제 후 실수령 배당금과 공모주 청약 매도 시 순수익·수익률을 계산합니다.</p>
        </div>
        <div class="card">
          <span class="badge" style="background:#0f766e;">정부지원사업</span>
          <h2><a href="gov-grant-calculator.html">정부지원금 자부담 · 사업비 배분 계산기</a></h2>
          <p style="color:#475569;margin:0;">정부지원금, 현금·현물 자부담 비율, 부가세 예비비까지 실제 필요한 초기 자금을 자동 계산합니다.</p>
        </div>
        {self.adsense_slot_html}
        """
        (self.tools_dir / "index.html").write_text(
            self._wrap_page(
                "무료 실무 계산기 모음",
                "해외소싱 마진 계산기, 배당금·공모주 세후 실수령액 계산기, 정부지원금 자부담 계산기를 무료로 이용해 보세요.",
                hub_body,
                prefix="../",
                active="tools",
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/tools/index.html")

        # --- 1. 해외소싱 마진 계산기 ---
        margin_body = f"""
        <article class="card">
          <span class="badge" style="background:#b45309;">해외소싱 · 이커머스</span>
          <h2 style="font-size:1.35rem;">해외소싱 · 스마트스토어 순이익 &amp; 마진율 계산기</h2>
          <p style="color:#475569;">알리익스프레스·알리바바 도매가와 환율, 관부가세, 수수료를 입력하면 개당 순이익이 자동 계산됩니다.</p>
          <div class="calc-grid">
            <div class="field"><label>해외 도매가 (외화 기준)</label><input id="m_cost" type="number" value="8" step="0.1" oninput="calcMargin()"></div>
            <div class="field"><label>적용 환율 (원 / 1외화)</label><input id="m_fx" type="number" value="1400" step="10" oninput="calcMargin()"></div>
            <div class="field"><label>해외·배대지 배송비 (원)</label><input id="m_ship_intl" type="number" value="3500" step="100" oninput="calcMargin()"></div>
            <div class="field"><label>관부가세율 (%)</label><input id="m_tax" type="number" value="18" step="1" oninput="calcMargin()"></div>
            <div class="field"><label>국내 택배·포장비 (원)</label><input id="m_ship_dom" type="number" value="3000" step="100" oninput="calcMargin()"></div>
            <div class="field"><label>마켓 판매 수수료 (%)</label><input id="m_fee" type="number" value="6" step="0.5" oninput="calcMargin()"></div>
            <div class="field"><label>예상 판매가 (원)</label><input id="m_price" type="number" value="29900" step="500" oninput="calcMargin()"></div>
          </div>
          <div class="result-box">
            <div><div class="metric-label">개당 총 원가 (수수료 포함)</div><div class="metric-val" id="r_total_cost">-</div></div>
            <div><div class="metric-label">개당 예상 순이익</div><div class="metric-val positive" id="r_profit">-</div></div>
            <div><div class="metric-label">순이익 마진율</div><div class="metric-val" id="r_margin">-</div></div>
            <div><div class="metric-label">투자 대비 수익률 (ROI)</div><div class="metric-val" id="r_roi">-</div></div>
          </div>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 추천 도구 (실무 소싱 비교)</div>
            <h3>알리바바닷컴 B2B 도매 단가 &amp; 알리익스프레스 소량 테스트 비교</h3>
            <p>계산하신 원가 기준에 맞는 제조사 도매가와 소량 직구 시세를 바로 확인해 보세요.</p>
            <a class="offer-link" href="https://bitl.bz/nJrRdT" target="_blank" rel="noopener noreferrer nofollow">알리바바닷컴 B2B 도매 보기 &rarr;</a>
            &nbsp;&nbsp;|&nbsp;&nbsp;
            <a class="offer-link" href="https://bitl.bz/SyA88z" target="_blank" rel="noopener noreferrer nofollow">알리익스프레스 직구 시세 보기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        margin_js = """
        <script>
        function calcMargin() {
          const cost = parseFloat(document.getElementById('m_cost').value) || 0;
          const fx = parseFloat(document.getElementById('m_fx').value) || 0;
          const shipIntl = parseFloat(document.getElementById('m_ship_intl').value) || 0;
          const taxPct = (parseFloat(document.getElementById('m_tax').value) || 0) / 100;
          const shipDom = parseFloat(document.getElementById('m_ship_dom').value) || 0;
          const feePct = (parseFloat(document.getElementById('m_fee').value) || 0) / 100;
          const price = parseFloat(document.getElementById('m_price').value) || 0;

          const baseKrw = cost * fx;
          const customs = (baseKrw + shipIntl) * taxPct;
          const marketFee = price * feePct;
          const totalCost = baseKrw + shipIntl + customs + shipDom + marketFee;
          const profit = price - totalCost;
          const margin = price > 0 ? (profit / price) * 100 : 0;
          const roi = (totalCost - marketFee) > 0 ? (profit / (totalCost - marketFee)) * 100 : 0;

          document.getElementById('r_total_cost').textContent = Math.round(totalCost).toLocaleString() + '원';
          const pEl = document.getElementById('r_profit');
          pEl.textContent = Math.round(profit).toLocaleString() + '원';
          pEl.className = 'metric-val ' + (profit >= 0 ? 'positive' : 'negative');
          document.getElementById('r_margin').textContent = margin.toFixed(1) + '%';
          document.getElementById('r_roi').textContent = roi.toFixed(1) + '%';
        }
        calcMargin();
        </script>
        """
        (self.tools_dir / "margin-calculator.html").write_text(
            self._wrap_page(
                "해외소싱 · 스마트스토어 마진율 계산기",
                "해외 도매가, 환율, 관부가세, 배송비, 마켓 수수료를 반영한 순이익 및 마진율 무료 계산기입니다.",
                margin_body,
                prefix="../",
                active="tools",
                extra_script=margin_js,
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/tools/margin-calculator.html")

        # --- 2. 배당금 · 공모주 계산기 ---
        div_body = f"""
        <article class="card">
          <span class="badge" style="background:#1d4ed8;">주식 · 배당 · 공모주</span>
          <h2 style="font-size:1.35rem;">배당금 세후 실수령액 &amp; 공모주 수익 계산기</h2>
          <h3 style="margin-top:18px;">1) 배당금 세후 실수령액 계산 (배당소득세 15.4%)</h3>
          <div class="calc-grid">
            <div class="field"><label>주당 배당금 (원)</label><input id="d_dps" type="number" value="1500" step="100" oninput="calcFinance()"></div>
            <div class="field"><label>보유 주식 수 (주)</label><input id="d_qty" type="number" value="200" step="10" oninput="calcFinance()"></div>
            <div class="field"><label>평균 매수가 (원)</label><input id="d_avg" type="number" value="30000" step="500" oninput="calcFinance()"></div>
          </div>
          <div class="result-box">
            <div><div class="metric-label">세전 배당금</div><div class="metric-val" id="rd_gross">-</div></div>
            <div><div class="metric-label">세금 (15.4%)</div><div class="metric-val" id="rd_tax">-</div></div>
            <div><div class="metric-label">세후 실수령 배당금</div><div class="metric-val positive" id="rd_net">-</div></div>
            <div><div class="metric-label">세후 시가배당률</div><div class="metric-val" id="rd_yield">-</div></div>
          </div>

          <h3 style="margin-top:26px;">2) 공모주(IPO) 매도 순수익 계산</h3>
          <div class="calc-grid">
            <div class="field"><label>공모가 (원)</label><input id="i_offer" type="number" value="20000" step="500" oninput="calcFinance()"></div>
            <div class="field"><label>배정 수량 (주)</label><input id="i_qty" type="number" value="10" step="1" oninput="calcFinance()"></div>
            <div class="field"><label>목표 매도가 (원)</label><input id="i_sell" type="number" value="32000" step="500" oninput="calcFinance()"></div>
            <div class="field"><label>청약·매매 수수료 합계 (원)</label><input id="i_fee" type="number" value="2000" step="500" oninput="calcFinance()"></div>
          </div>
          <div class="result-box">
            <div><div class="metric-label">총 투자원금</div><div class="metric-val" id="ri_cost">-</div></div>
            <div><div class="metric-label">예상 순수익 (수수료 차감)</div><div class="metric-val positive" id="ri_profit">-</div></div>
            <div><div class="metric-label">수익률</div><div class="metric-val" id="ri_pct">-</div></div>
          </div>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 추천 분석 툴 (공식 파트너)</div>
            <h3>글로벌 주식·배당·재무 차트 한눈에 비교 (TradingView)</h3>
            <p>국내외 상장사 배당 이력, 실적 추이, 주요 지표를 실시간 차트로 점검해 보세요.</p>
            <a class="offer-link" href="https://kr.tradingview.com/?aff_id=1176586" target="_blank" rel="noopener noreferrer nofollow">TradingView 공식 파트너 페이지 열기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{FINANCE_DISCLOSURE}</p><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        div_js = """
        <script>
        function calcFinance() {
          const dps = parseFloat(document.getElementById('d_dps').value) || 0;
          const qty = parseFloat(document.getElementById('d_qty').value) || 0;
          const avg = parseFloat(document.getElementById('d_avg').value) || 0;
          const gross = dps * qty;
          const tax = gross * 0.154;
          const net = gross - tax;
          const yld = (avg * qty) > 0 ? (net / (avg * qty)) * 100 : 0;
          document.getElementById('rd_gross').textContent = Math.round(gross).toLocaleString() + '원';
          document.getElementById('rd_tax').textContent = Math.round(tax).toLocaleString() + '원';
          document.getElementById('rd_net').textContent = Math.round(net).toLocaleString() + '원';
          document.getElementById('rd_yield').textContent = yld.toFixed(2) + '%';

          const offer = parseFloat(document.getElementById('i_offer').value) || 0;
          const iqty = parseFloat(document.getElementById('i_qty').value) || 0;
          const sell = parseFloat(document.getElementById('i_sell').value) || 0;
          const fee = parseFloat(document.getElementById('i_fee').value) || 0;
          const icost = offer * iqty;
          const iprofit = (sell - offer) * iqty - fee;
          const ipct = icost > 0 ? (iprofit / icost) * 100 : 0;
          document.getElementById('ri_cost').textContent = Math.round(icost).toLocaleString() + '원';
          const ipEl = document.getElementById('ri_profit');
          ipEl.textContent = Math.round(iprofit).toLocaleString() + '원';
          ipEl.className = 'metric-val ' + (iprofit >= 0 ? 'positive' : 'negative');
          document.getElementById('ri_pct').textContent = ipct.toFixed(1) + '%';
        }
        calcFinance();
        </script>
        """
        (self.tools_dir / "dividend-ipo-calculator.html").write_text(
            self._wrap_page(
                "배당금 세후 실수령액 · 공모주 수익 계산기",
                "배당소득세 15.4%를 반영한 세후 배당금 실수령액과 IPO 공모주 순수익을 무료로 계산해 보세요.",
                div_body,
                prefix="../",
                active="tools",
                extra_script=div_js,
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/tools/dividend-ipo-calculator.html")

        # --- 3. 정부지원금 자부담 계산기 ---
        gov_body = f"""
        <article class="card">
          <span class="badge" style="background:#0f766e;">정부지원사업 · 창업</span>
          <h2 style="font-size:1.35rem;">정부지원금 자부담 · 사업비 배분 계산기</h2>
          <p style="color:#475569;">정부지원사업 선정 시 필요한 현금 자부담과 부가세(10% 별도 부담) 예비비까지 한 번에 계산합니다.</p>
          <div class="calc-grid">
            <div class="field"><label>정부지원금 신청액 (만 원)</label><input id="g_grant" type="number" value="5000" step="100" oninput="calcGrant()"></div>
            <div class="field"><label>정부지원 비율 (%)</label><input id="g_ratio" type="number" value="70" step="5" oninput="calcGrant()"></div>
            <div class="field"><label>자부담 중 현금 비율 (%)</label><input id="g_cash_pct" type="number" value="35" step="5" oninput="calcGrant()"></div>
            <div class="field"><label>부가세(10%) 적용 집행 비중 (%)</label><input id="g_vat_pct" type="number" value="70" step="10" oninput="calcGrant()"></div>
          </div>
          <div class="result-box">
            <div><div class="metric-label">총 사업비 규모</div><div class="metric-val" id="rg_total">-</div></div>
            <div><div class="metric-label">기업 현금 자부담</div><div class="metric-val" id="rg_cash">-</div></div>
            <div><div class="metric-label">기업 현물 부담</div><div class="metric-val" id="rg_inkind">-</div></div>
            <div><div class="metric-label">부가세 포함 초기 필요 현금</div><div class="metric-val positive" id="rg_needed">-</div></div>
          </div>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 추천 서비스 (소상공인·초기기업 실무)</div>
            <h3>인력 채용·전자 근로계약서 간편 관리 (알바몬 기업회원)</h3>
            <p>정부지원사업 수행 중 단기·정규 인력 채용과 근로계약서 관리가 필요할 때 활용할 수 있는 기업용 서비스입니다.</p>
            <a class="offer-link" href="https://iryan.kr/t8hg0p2j3o" target="_blank" rel="noopener noreferrer nofollow">알바몬 기업회원 혜택 확인하기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        gov_js = """
        <script>
        function calcGrant() {
          const grant = parseFloat(document.getElementById('g_grant').value) || 0;
          const ratio = Math.min(99, Math.max(10, parseFloat(document.getElementById('g_ratio').value) || 70)) / 100;
          const cashPct = (parseFloat(document.getElementById('g_cash_pct').value) || 0) / 100;
          const vatPct = (parseFloat(document.getElementById('g_vat_pct').value) || 0) / 100;

          const total = grant / ratio;
          const selfTotal = total - grant;
          const selfCash = selfTotal * cashPct;
          const selfInkind = selfTotal - selfCash;
          const estVat = (grant + selfCash) * vatPct * 0.1;
          const needed = selfCash + estVat;

          document.getElementById('rg_total').textContent = Math.round(total).toLocaleString() + '만 원';
          document.getElementById('rg_cash').textContent = Math.round(selfCash).toLocaleString() + '만 원';
          document.getElementById('rg_inkind').textContent = Math.round(selfInkind).toLocaleString() + '만 원';
          document.getElementById('rg_needed').textContent = Math.round(needed).toLocaleString() + '만 원';
        }
        calcGrant();
        </script>
        """
        (self.tools_dir / "gov-grant-calculator.html").write_text(
            self._wrap_page(
                "정부지원금 자부담 · 사업비 계산기",
                "정부지원사업 총사업비, 현금·현물 자부담, 부가세 예비비까지 한 번에 계산하는 무료 계산기입니다.",
                gov_body,
                prefix="../",
                active="tools",
                extra_script=gov_js,
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/tools/gov-grant-calculator.html")
        return urls

    def _build_guides(self) -> list[str]:
        urls: list[str] = []

        # --- Guides Hub ---
        hub_body = f"""
        <section class="card">
          <h2>핵심 비교 &amp; 실무 체크리스트 가이드</h2>
          <p style="color:#475569;">실제 공고·공시·소싱 실무에서 가장 자주 찾는 핵심 기준을 표로 정리했습니다.</p>
        </section>
        <div class="card">
          <span class="badge" style="background:#0f766e;">정부지원사업</span>
          <h2><a href="gov-support-checklist.html">소상공인·초기 창업자 정부지원사업 신청 전 필수 체크리스트</a></h2>
          <p style="color:#475569;margin:0;">지원 자격, 자부담 구조, 가점 항목, 탈락을 피하는 사업계획서 핵심 점검 항목을 정리했습니다.</p>
        </div>
        <div class="card">
          <span class="badge" style="background:#1d4ed8;">DART · SEC 공시</span>
          <h2><a href="dart-disclosure-guide.html">DART·미국 SEC 공시(IPO·배당·자사주·수주) 핵심 확인 지표 가이드</a></h2>
          <p style="color:#475569;margin:0;">공시 유형별 꼭 확인해야 할 숫자 포인트와 글로벌 차트 분석 도구 활용법을 정리했습니다.</p>
        </div>
        <div class="card">
          <span class="badge" style="background:#b45309;">해외소싱 비교</span>
          <h2><a href="sourcing-comparison-guide.html">알리익스프레스 vs 알리바바닷컴 해외 직구·소싱 비교 가이드</a></h2>
          <p style="color:#475569;margin:0;">최소 주문 수량(MOQ), 단가, 테스트 판매와 대량 도매 소싱 시 선택 기준을 한눈에 비교합니다.</p>
        </div>
        {self.adsense_slot_html}
        """
        (self.guides_dir / "index.html").write_text(
            self._wrap_page(
                "핵심 비교 & 실무 가이드 모음",
                "정부지원금 체크리스트, DART·SEC 공시 핵심 지표, 알리익스프레스 vs 알리바바 소싱 비교 가이드입니다.",
                hub_body,
                prefix="../",
                active="guides",
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/guides/index.html")

        # --- Guide 1: 정부지원금 체크리스트 ---
        g1 = f"""
        <article class="card">
          <span class="badge" style="background:#0f766e;">정부지원사업 가이드</span>
          <h2 style="font-size:1.35rem;">소상공인·초기 창업자 정부지원사업 신청 전 필수 체크리스트</h2>
          <table class="compare-table">
            <thead><tr><th>점검 항목</th><th>확인해야 할 핵심 내용</th></tr></thead>
            <tbody>
              <tr><td><strong>업력 및 기업 규모</strong></td><td>예비창업 / 3년 미만(초기) / 7년 미만(도약) 구분 및 소상공인확인서 발급 가능 여부</td></tr>
              <tr><td><strong>자부담 현금 &amp; 부가세</strong></td><td>정부지원금은 공급가액 기준이므로 부가세(10%)와 현금 자부담을 별도 통장에 준비 필요 (<a href="../tools/gov-grant-calculator.html">자부담 계산기 바로가기</a>)</td></tr>
              <tr><td><strong>중복 수혜 제한</strong></td><td>동일 연도 유사 중앙부처 창업패키지 중복 참여 제한 여부 공고문 확인</td></tr>
              <tr><td><strong>국세·지방세 완납</strong></td><td>체납 이력이 있으면 서류 단계에서 자동 탈락하므로 신청 전 홈택스 완납증명서 확인 필수</td></tr>
            </tbody>
          </table>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 추천 실무 서비스</div>
            <h3>사업자 인력 채용·근로계약서 관리 (알바몬 기업회원)</h3>
            <p>지원사업 선정 후 인력 충원 및 근로계약서 작성 시 기업회원 전용 혜택을 활용할 수 있습니다.</p>
            <a class="offer-link" href="https://iryan.kr/t8hg0p2j3o" target="_blank" rel="noopener noreferrer nofollow">알바몬 기업회원 확인하기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        (self.guides_dir / "gov-support-checklist.html").write_text(
            self._wrap_page(
                "정부지원사업 신청 전 필수 체크리스트",
                "소상공인·초기 창업자가 정부지원금 신청 전 반드시 확인해야 할 자격, 자부담, 부가세, 서류 체크리스트입니다.",
                g1,
                prefix="../",
                active="guides",
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/guides/gov-support-checklist.html")

        # --- Guide 2: DART & SEC 공시 가이드 ---
        g2 = f"""
        <article class="card">
          <span class="badge" style="background:#1d4ed8;">DART · SEC 공시 가이드</span>
          <h2 style="font-size:1.35rem;">DART · 미국 SEC 공시 유형별 핵심 확인 지표 정리</h2>
          <table class="compare-table">
            <thead><tr><th>공시 유형</th><th>원문에서 반드시 확인할 핵심 숫자</th></tr></thead>
            <tbody>
              <tr><td><strong>IPO · 공모주 증권신고서</strong></td><td>희망 공모가 밴드, 상장 직후 유통 가능 물량(%), 기관 의무보유 확약 비율 (<a href="../tools/dividend-ipo-calculator.html">공모주 수익 계산기</a>)</td></tr>
              <tr><td><strong>단일판매·공급계약</strong></td><td>최근 매출액 대비 계약 비중(%), 계약 기간, 계약금/중도금 조건 및 거래 상대방 신용도</td></tr>
              <tr><td><strong>배당 · 자사주 소각</strong></td><td>주당 배당금, 배당 기준일, 단순 자사주 취득인지 실제 소각까지 이어지는지 여부</td></tr>
              <tr><td><strong>미국 SEC Form 4</strong></td><td>내부자(CEO·CFO·이사)의 공개시장 직접 매수(P) 여부 vs 스톡옵션 행사/자동매도(10b5-1) 구분</td></tr>
            </tbody>
          </table>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 추천 분석 툴 (공식 파트너)</div>
            <h3>글로벌 주식·재무 차트 분석 플랫폼 (TradingView)</h3>
            <p>공시 발표 직후 주가 흐름, 거래량, 글로벌 동종 업계 재무 지표를 한 화면에서 비교해 보세요.</p>
            <a class="offer-link" href="https://kr.tradingview.com/?aff_id=1176586" target="_blank" rel="noopener noreferrer nofollow">TradingView 공식 파트너 혜택 보기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{FINANCE_DISCLOSURE}</p><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        (self.guides_dir / "dart-disclosure-guide.html").write_text(
            self._wrap_page(
                "DART · 미국 SEC 공시 핵심 확인 지표 가이드",
                "IPO 공모주, 단일판매 수주, 배당·자사주, 미국 SEC Form 4 공시에서 확인해야 할 핵심 지표 가이드입니다.",
                g2,
                prefix="../",
                active="guides",
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/guides/dart-disclosure-guide.html")

        # --- Guide 3: 알리익스프레스 vs 알리바바 비교 ---
        g3 = f"""
        <article class="card">
          <span class="badge" style="background:#b45309;">해외소싱 비교 가이드</span>
          <h2 style="font-size:1.35rem;">알리익스프레스 vs 알리바바닷컴 — 해외 직구·소싱 선택 기준 비교</h2>
          <table class="compare-table">
            <thead><tr><th>구분</th><th>알리익스프레스 (B2C)</th><th>알리바바닷컴 (B2B 도매)</th></tr></thead>
            <tbody>
              <tr><td><strong>최소 주문 수량(MOQ)</strong></td><td>1개부터 즉시 구매 가능</td><td>보통 50~500개 (샘플 주문 가능)</td></tr>
              <tr><td><strong>개당 상품 단가</strong></td><td>소매가 기준 (소량 테스트 적합)</td><td>제조사 도매가 (마진율 극대화)</td></tr>
              <tr><td><strong>로고 인쇄 / OEM</strong></td><td>불가</td><td>자체 브랜드 패키징·OEM 협의 가능</td></tr>
              <tr><td><strong>추천 활용 단계</strong></td><td>초기 수요 검증 · 구매대행 · 샘플 확인</td><td>검증된 히트상품 대량 사입 · 브랜딩</td></tr>
            </tbody>
          </table>
          <div class="tip-box">
            <strong>실무 팁:</strong> 먼저 <a href="../tools/margin-calculator.html">해외소싱 마진 계산기</a>로 관부가세와 배송비를 포함한 손익분기점을 계산한 뒤 소량 테스트부터 시작하는 것이 안전합니다.
          </div>
          {self.adsense_slot_html}
          <aside class="offer-box">
            <div class="offer-label">제휴 공식 탐색 링크</div>
            <h3>오늘의 해외 히트상품 시세 &amp; B2B 도매 단가 직접 비교</h3>
            <p>동일 카테고리 상품의 소매 직구가와 제조사 도매가를 바로 비교해 보세요.</p>
            <a class="offer-link" href="https://bitl.bz/SyA88z" target="_blank" rel="noopener noreferrer nofollow">알리익스프레스 바로가기 &rarr;</a>
            &nbsp;&nbsp;|&nbsp;&nbsp;
            <a class="offer-link" href="https://bitl.bz/nJrRdT" target="_blank" rel="noopener noreferrer nofollow">알리바바닷컴 도매 바로가기 &rarr;</a>
          </aside>
          <div class="disclosure"><p>{AFFILIATE_DISCLOSURE}</p></div>
        </article>
        """
        (self.guides_dir / "sourcing-comparison-guide.html").write_text(
            self._wrap_page(
                "알리익스프레스 vs 알리바바닷컴 해외소싱 비교 가이드",
                "초기 테스트 소싱(알리익스프레스)과 대량 B2B 도매(알리바바닷컴)의 MOQ, 단가, 마진 선택 기준을 비교합니다.",
                g3,
                prefix="../",
                active="guides",
            ),
            encoding="utf-8",
        )
        urls.append(f"{self.base_url}/guides/sourcing-comparison-guide.html")
        return urls
