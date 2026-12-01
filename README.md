# White-Hat Autonomous Revenue Curation Agent (월 0원 무인 수익 큐레이션 에이전트)

로컬 컴퓨터를 켜두지 않고 **GitHub Actions + GitHub Pages + 무료 AI API + 공식 공공 API** 조합으로 3가지 핵심 주제를 매일 자동 큐레이션하고, **스팸·불법·과장 없는 화이트햇(White-hat) 원칙** 아래 AI가 수익 구조를 스스로 최적화하는 시스템입니다.

---

## 1. 다루는 3가지 수익 주제
1. **정부지원금 · 나라장터 입찰** (`gov_support`): 기업마당 / 조달청 공공데이터 공식 API
2. **주식 공시(DART) · 부동산 청약** (`finance_realty`): 금융감독원 DART 공식 API / 청약홈 공공 API
3. **해외 히트상품 · 소싱 키워드** (`trend_sourcing`): Product Hunt · Google Trends 공식 RSS + 네이버 데이터랩 공식 API

---

## 2. 불법·스팸·불쾌감 원천 차단 가드레일 (`config/policies.json`, `src/guardrails.py`)
- **저작권·불법 크롤링 차단**: 공식 Open API 및 공개 RSS만 수집, 원문 전문 복제 금지, **공식 원문 링크 필수 표기**.
- **야간 방해 금지**: 한국시간 `21:00 ~ 07:30` 자동 발송 보류.
- **스팸 빈도 상한**: 주제당 텔레그램 일 최대 1회, 1회 최대 5건 엄선.
- **정보 우선 비율(85:15)**: 순수 정보 85% 이상, 맥락에 맞는 추천/제휴 블록은 하단 최대 1개(15% 이하)만 허용.
- **과장·낚시·유사투자자문 차단**: `"무조건 수익"`, `"매수 추천"`, `"대박"`, `"!!!"` 등 금지어 + AI 품질 비평가 80점 미만 자동 차단.
- **법적 고지 자동 삽입**: 공정위 제휴 대가성 문구 + 금융/부동산 투자 권유 아님 면책 고지 자동 삽입.

---

## 3. AI 자율 수익 최적화 (`src/revenue_optimizer.py`)
- **다중 수익 파이프라인**: ① 무료 정적 웹사이트(`docs/`) 구글 애드센스 ② 맥락형 제휴·CPA 링크 ③ 소액 디지털 템플릿 ④ 텔레그램 공개 채널 광고 수익 배분(1,000명+).
- **UCB1 (Multi-Armed Bandit) 자동 최적화**:
  - 글의 키워드와 맥락 적합도가 50% 이상인 오퍼만 후보로 선택 (무관한 광고 차단).
  - 실측 클릭/수익 데이터를 바탕으로 효율 높은 제휴 오퍼와 헤드라인 스타일 비중을 자동 확대.
  - 노출 500회 이상인데 CTR `0.2%` 미만인 반응 없는 오퍼는 **자동 일시정지**하여 독자 피로도 방지.
  - 매주 일요일 운영자 텔레그램으로 **주간 최적화 리포트** 자동 발송.

---

## 4. 월 0원 무인 배포 가이드 (10분 세팅)

### Step 1. 무료 API 키 발급 (전부 무료)
1. **Gemini API 키**: [Google AI Studio](https://aistudio.google.com/apikey) (무료 티어)
2. **텔레그램 봇**: 텔레그램 `@BotFather`에서 `/newbot`으로 토큰 발급 → 공개 채널 생성 후 봇을 관리자로 초대
3. **공공데이터 API** (필요한 주제만 발급해도 됨):
   - 기업마당 / 나라장터 / 청약홈: [공공데이터포털(data.go.kr)](https://www.data.go.kr)
   - 주식 공시: [금융감독원 Open DART](https://opendart.fss.or.kr)
   - 국내 검색량: [네이버 개발자센터](https://developers.naver.com)

### Step 2. GitHub 업로드 & 무료 자동 실행 켜기
1. 본 폴더를 GitHub 새 저장소(예: `whitehat-revenue-agent`)에 Push합니다.
2. GitHub 저장소 **Settings → Secrets and variables → Actions**에 `.env.example` 항목들을 등록합니다.
3. **Settings → Pages**에서 Source를 `Deploy from a branch`, Branch를 `main` / `/docs` 폴더로 선택하면 **무료 웹사이트가 즉시 공개**됩니다.
4. **Actions 탭**에서 `Daily White-Hat Curation & Web Build`를 수동 1회 실행(`demo: true` 가능)해 동작을 확인하면, 이후 매일 한국시간 오전 8시에 평생 무인 실행됩니다.

### Step 3. 수익 연결 및 성과 피드백
- `config/monetization.json`의 `url`을 본인의 실제 제휴 링크(쿠팡파트너스, 알리, CPA, 크몽/노션 상품 등)로 교체합니다.
- 구글 애드센스 승인 후 `ADSENSE_CLIENT_ID`(`ca-pub-xxxx`)를 GitHub Secret에 넣으면 모든 페이지에 자동 반영됩니다.
- 애널리틱스/제휴 대시보드의 주간 클릭·수익을 `data/metrics_import.json`에 기록해 두면 매주 일요일 AI가 자동으로 최적화를 반영합니다.

---

## 5. 로컬 테스트 실행
```bash
# 1) 유닛 테스트 (가드레일 차단 + UCB1 수익 최적화 + 엔드투엔드)
python -m unittest discover -s tests -v

# 2) 데모 모드 드라이런 (API 키 없이도 docs/ 웹사이트 즉시 생성)
python src/pipeline.py --demo --dry-run --ignore-quiet-hours
```
