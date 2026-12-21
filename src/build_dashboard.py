import json
import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "agent.db")
MON_PATH = os.path.join(BASE_DIR, "config", "monetization.json")
METRICS_PATH = os.path.join(BASE_DIR, "data", "metrics_import.json")
OUT_PATH = os.path.join(BASE_DIR, "docs", "dashboard.html")


def load_stats():
    stats = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_posts": 0,
        "total_dispatches": 0,
        "last_dispatch": "-",
        "by_topic": {},
        "offers": [],
        "auto_revenue": {},
    }
    if os.path.exists(DB_PATH):
        con = sqlite3.connect(DB_PATH)
        cur = con.cursor()
        stats["total_posts"] = cur.execute("SELECT COUNT(*) FROM published_items").fetchone()[0]
        stats["total_dispatches"] = cur.execute("SELECT COUNT(*) FROM dispatch_log").fetchone()[0]
        row = cur.execute("SELECT MAX(dispatched_at) FROM dispatch_log").fetchone()
        if row and row[0]:
            stats["last_dispatch"] = row[0][:16].replace("T", " ")
        for topic, cnt in cur.execute("SELECT topic, COUNT(*) FROM published_items GROUP BY topic ORDER BY COUNT(*) DESC").fetchall():
            stats["by_topic"][topic] = cnt
        con.close()

    if os.path.exists(MON_PATH):
        with open(MON_PATH, encoding="utf-8") as f:
            mon = json.load(f)
            stats["offers"] = [
                {
                    "id": o.get("id", ""),
                    "topic": o.get("topic", ""),
                    "title": o.get("title", ""),
                    "url": o.get("url", ""),
                    "epc": o.get("estimated_epc_krw", 0),
                    "enabled": o.get("enabled", True),
                }
                for o in mon.get("offers", [])
            ]
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH, encoding="utf-8") as f:
            metrics = json.load(f)
            ch = metrics.get("channels", {})
            stats["auto_revenue"] = {
                "tradingview": ch.get("tradingview", 0),
                "iryan_cpa": ch.get("cpa_iryan", 0),
                "bitl_ali": ch.get("aliexpress", 0),
                "coupang": ch.get("coupang", 0),
                "adsense": ch.get("adsense", 0),
                "adobe_stock": ch.get("adobe_stock", 0),
                "etsy_digital": ch.get("etsy", 0),
                "smartstore": ch.get("smartstore", 0),
                "shopee": ch.get("shopee", 0),
                "playconsole": ch.get("google_play", 0),
            }
    return stats


def build():
    stats = load_stats()
    stats_json = json.dumps(stats, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CJL 통합 수익 대시보드</title>
  <style>
    :root {{
      --bg: #0b1120; --card: #111827; --border: #1f2937;
      --text: #f3f4f6; --muted: #9ca3af; --accent: #38bdf8;
      --green: #34d399; --amber: #fbbf24; --purple: #a78bfa;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans KR", sans-serif; background: var(--bg); color: var(--text); padding: 24px 16px 64px; line-height: 1.5; }}
    .wrap {{ max-width: 1080px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 12px; margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 16px; }}
    h1 {{ font-size: 24px; font-weight: 700; letter-spacing: -0.02em; }}
    .sub {{ color: var(--muted); font-size: 13px; margin-top: 4px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 24px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 18px; }}
    .kpi-label {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
    .kpi-val {{ font-size: 26px; font-weight: 700; margin-top: 6px; }}
    .kpi-val.green {{ color: var(--green); }}
    .kpi-val.blue {{ color: var(--accent); }}
    .kpi-val.amber {{ color: var(--amber); }}
    .section-title {{ font-size: 16px; font-weight: 700; margin: 24px 0 12px; display: flex; justify-content: space-between; align-items: center; }}
    .channels {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 12px; }}
    .ch-card {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }}
    .ch-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    .ch-name {{ font-weight: 600; font-size: 15px; }}
    .ch-tag {{ font-size: 11px; padding: 2px 8px; border-radius: 999px; background: #1e293b; color: var(--accent); }}
    .ch-row {{ display: flex; gap: 8px; align-items: center; }}
    input[type="number"], input[type="month"] {{
      background: #0f172a; border: 1px solid #334155; color: var(--text);
      border-radius: 8px; padding: 7px 10px; font-size: 14px; width: 100%;
    }}
    .btn {{
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
      padding: 7px 12px; border-radius: 8px; font-size: 13px; font-weight: 600;
      text-decoration: none; cursor: pointer; border: 1px solid #334155;
      background: #1e293b; color: var(--text); white-space: nowrap;
    }}
    .btn:hover {{ background: #334155; }}
    .btn.primary {{ background: #0284c7; border-color: #0284c7; }}
    .btn.primary:hover {{ background: #0369a1; }}
    .bar-wrap {{ height: 8px; background: #1e293b; border-radius: 999px; overflow: hidden; margin-top: 6px; }}
    .bar {{ height: 100%; background: linear-gradient(90deg, #38bdf8, #34d399); border-radius: 999px; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 600; }}
    a {{ color: var(--accent); text-decoration: none; }}
    .toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>CJL 통합 수익 대시보드</h1>
        <div class="sub">자동 수익 사이트 · 제휴 · 드랍쉬핑 · 앱 수익을 한 화면에서 관리 (데이터 갱신: <span id="genAt">-</span>)</div>
      </div>
      <div class="toolbar">
        <input type="month" id="monthPicker" style="width:155px;" />
        <button class="btn" onclick="exportData()">JSON 백업</button>
        <button class="btn" onclick="document.getElementById('importFile').click()">불러오기</button>
        <input type="file" id="importFile" accept=".json" style="display:none" onchange="importData(event)" />
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <div class="kpi-label">선택 월 총 수익</div>
        <div class="kpi-val green" id="monthTotal">₩0</div>
      </div>
      <div class="card">
        <div class="kpi-label">전체 누적 수익</div>
        <div class="kpi-val blue" id="allTimeTotal">₩0</div>
      </div>
      <div class="card">
        <div class="kpi-label">자동 수익 사이트 누적 글</div>
        <div class="kpi-val amber" id="totalPosts">0건</div>
      </div>
      <div class="card">
        <div class="kpi-label">최근 자동 발송</div>
        <div class="kpi-val" style="font-size:17px;margin-top:12px;" id="lastDispatch">-</div>
      </div>
    </div>

    <div class="section-title">
      <span>1. 전체 수익 채널 원클릭 바로가기 &amp; 월별 수익 입력</span>
      <span class="sub">숫자 입력 시 자동 저장 (브라우저 로컬 저장)</span>
    </div>
    <div class="channels" id="channelsGrid"></div>

    <div class="section-title">
      <span>2. 자동 수익 사이트 콘텐츠 &amp; 제휴 링크 현황</span>
      <a class="btn" href="./index.html" target="_blank">사이트 열기 ↗</a>
    </div>
    <div class="card">
      <table>
        <thead>
          <tr><th>토픽</th><th>제휴 오퍼</th><th>예상 EPC</th><th>링크</th></tr>
        </thead>
        <tbody id="offersBody"></tbody>
      </table>
    </div>
  </div>

  <script>
    const STATS = {stats_json};
    const CHANNELS = [
      {{ id: "tradingview", name: "TradingView 파트너", tag: "자동사이트 제휴", url: "https://www.tradingview.com/partner-program/" }},
      {{ id: "iryan_cpa", name: "제휴 CPA (iryan.kr)", tag: "알바몬·머니트리", url: "https://adpick.co.kr/" }},
      {{ id: "bitl_ali", name: "알리 / 알리바바 제휴", tag: "애드픽 쇼핑메이트", url: "https://adpick.co.kr/" }},
      {{ id: "coupang", name: "쿠팡 파트너스 (스레드)", tag: "SNS 제휴 자동화", url: "https://partners.coupang.com/" }},
      {{ id: "adsense", name: "Google AdSense", tag: "웹 광고 수익", url: "https://www.google.com/adsense/" }},
      {{ id: "adobe_stock", name: "Adobe Stock", tag: "디지털 스톡 자동화", url: "https://contributor.stock.adobe.com/" }},
      {{ id: "etsy_digital", name: "Etsy 디지털", tag: "PDF 템플릿 자동화", url: "https://www.etsy.com/your/shops/me/dashboard" }},
      {{ id: "smartstore", name: "네이버 스마트스토어", tag: "CGPShop (국내)", url: "https://sell.smartstore.naver.com/" }},
      {{ id: "shopee", name: "쇼피 (cjlshop.sg)", tag: "싱가포르 해외판매", url: "https://seller.shopee.kr/portal/finance/cncb-wallet" }},
      {{ id: "playconsole", name: "Google Play (CJL Labs)", tag: "Tbrowser 앱", url: "https://play.google.com/console/u/6/developers/5495637520909545543/home" }}
    ];

    const STORAGE_KEY = "cjl_unified_revenue_v1";
    function loadStore() {{
      let local = {{}};
      try {{ local = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{{}}"); }} catch {{ local = {{}}; }}
      const autoRev = STATS.auto_revenue || {{}};
      const ym = new Date().getFullYear() + "-" + String(new Date().getMonth() + 1).padStart(2, "0");
      local[ym] = Object.assign({{}}, autoRev, local[ym] || {{}});
      return local;
    }}
    function saveStore(data) {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(data)); }}

    const now = new Date();
    const defaultMonth = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");
    const picker = document.getElementById("monthPicker");
    picker.value = defaultMonth;

    function fmt(n) {{ return "₩" + Math.round(n || 0).toLocaleString("ko-KR"); }}

    function render() {{
      document.getElementById("genAt").textContent = STATS.generated_at;
      document.getElementById("totalPosts").textContent = STATS.total_posts.toLocaleString("ko-KR") + "건";
      document.getElementById("lastDispatch").textContent = STATS.last_dispatch;

      const store = loadStore();
      const ym = picker.value || defaultMonth;
      const cur = store[ym] || {{}};

      let monthSum = 0;
      CHANNELS.forEach(c => monthSum += Number(cur[c.id] || 0));
      let allSum = 0;
      Object.values(store).forEach(m => {{
        Object.values(m || {{}}).forEach(v => allSum += Number(v || 0));
      }});

      document.getElementById("monthTotal").textContent = fmt(monthSum);
      document.getElementById("allTimeTotal").textContent = fmt(allSum);

      const grid = document.getElementById("channelsGrid");
      grid.innerHTML = "";
      CHANNELS.forEach(c => {{
        const val = Number(cur[c.id] || 0);
        const pct = monthSum > 0 ? Math.round((val / monthSum) * 100) : 0;
        const div = document.createElement("div");
        div.className = "ch-card";
        div.innerHTML = `
          <div class="ch-top">
            <span class="ch-name">${{c.name}}</span>
            <span class="ch-tag">${{c.tag}}</span>
          </div>
          <div class="ch-row">
            <input type="number" min="0" step="1000" placeholder="이번 달 수익 (원)" value="${{val || ''}}" data-id="${{c.id}}" />
            <a class="btn primary" href="${{c.url}}" target="_blank">열기 ↗</a>
          </div>
          <div class="bar-wrap"><div class="bar" style="width:${{pct}}%"></div></div>
        `;
        div.querySelector("input").addEventListener("input", (e) => {{
          const s = loadStore();
          if (!s[ym]) s[ym] = {{}};
          s[ym][c.id] = Number(e.target.value || 0);
          saveStore(s);
          updateTotalsOnly();
        }});
        grid.appendChild(div);
      }});

      const tbody = document.getElementById("offersBody");
      tbody.innerHTML = "";
      (STATS.offers || []).forEach(o => {{
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>${{o.topic}}</td>
          <td>${{o.title}}</td>
          <td>₩${{(o.epc || 0).toLocaleString("ko-KR")}}</td>
          <td><a href="${{o.url}}" target="_blank">확인 ↗</a></td>
        `;
        tbody.appendChild(tr);
      }});
    }}

    function updateTotalsOnly() {{
      const store = loadStore();
      const ym = picker.value || defaultMonth;
      const cur = store[ym] || {{}};
      let monthSum = 0;
      CHANNELS.forEach(c => monthSum += Number(cur[c.id] || 0));
      let allSum = 0;
      Object.values(store).forEach(m => Object.values(m || {{}}).forEach(v => allSum += Number(v || 0)));
      document.getElementById("monthTotal").textContent = fmt(monthSum);
      document.getElementById("allTimeTotal").textContent = fmt(allSum);
    }}

    function exportData() {{
      const blob = new Blob([JSON.stringify(loadStore(), null, 2)], {{ type: "application/json" }});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "cjl_revenue_backup.json";
      a.click();
    }}

    function importData(ev) {{
      const file = ev.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = () => {{
        try {{
          saveStore(JSON.parse(reader.result));
          render();
          alert("수익 데이터를 불러왔습니다!");
        }} catch {{ alert("올바른 JSON 파일이 아닙니다."); }}
      }};
      reader.readAsText(file);
    }}

    picker.addEventListener("change", render);
    render();
  </script>
</body>
</html>
"""
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print("Generated:", OUT_PATH)


if __name__ == "__main__":
    build()
