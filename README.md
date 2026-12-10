# Flash Fiction Habit Engine

하루 한 편의 초단편(flash fiction)을 배달하고, 읽은 날이 쌓이게 하는 독서 습관 서비스의 뼈대입니다.

출시를 준비하고 있는 서비스 **서점초단편**을 혼자 설계하고 만들면서 내린 설계 결정 가운데 공개할 수 있는
부분을 새 코드로 옮겨 적었습니다. `docker compose up` 한 번으로 웹·API·데이터베이스가 함께 뜨고,
저작권 보호 기간이 끝난 한국 근대 단편으로 끝까지 써 볼 수 있습니다.

**서비스 소개와 화면: <https://chodanpyeon-landing.vercel.app>**

> A habit engine for reading one piece of flash fiction a day: deterministic daily delivery,
> streaks with forgiveness, dwell-based completion, a per-work licence gate, hybrid ranking,
> and a transparent royalty statement. FastAPI · Next.js · PostgreSQL/pgvector · Redis.

## 구조

```mermaid
flowchart LR
    B[브라우저] --> W["web<br>Next.js (App Router)"]
    W -->|"/api/* 를 대신 호출"| A["api<br>FastAPI"]
    A --> P[("PostgreSQL 16 + pgvector<br>작품 · 기록 · 임베딩")]
    A --> R[("Redis<br>조회 한도")]
```

브라우저는 web 하나만 압니다. web이 `/api/*` 요청을 api로 넘겨서 모든 요청이 같은 출처가 되고,
세션은 httpOnly 쿠키 하나로 끝납니다.

오늘의 한 편은 아래 순서로 정해집니다. 후보 목록은 오늘 0시 이전의 기록으로 만들고, 그중 한 편은
사용자와 날짜의 해시로 고릅니다.

```mermaid
flowchart TD
    S[오늘 0시 이전의 기록] --> Q{가입 초기이거나<br>평가가 적은가}
    Q -->|예| C["선별 단계<br>전문가 점수가 높은 작품"]
    Q -->|아니오| T["취향 단계<br>취향 거리 − 전문가 점수 − 협력 출판사 − 짧은 분량<br>상위 K편"]
    T -->|후보 없음| C
    C -->|후보 없음| F[아직 안 읽은 작품 전체]
    C & T & F --> H["sha256(사용자:날짜) mod 후보 수"]
    H --> O[오늘의 한 편]
    O --> E["완독 기록(events)"]
    E --> K[연속 읽기 · 달력]
    E --> M[월 정산 명세]
```

데이터 모델과 요청 흐름은 [docs/architecture.md](docs/architecture.md)에 있습니다.

## 담긴 것

| 설계 | 한 줄 설명 | 코드 |
|---|---|---|
| 오늘의 한 편 | 같은 사용자는 같은 날 언제 들어와도 같은 작품을 받는다. 선택 결과를 저장하지 않는다. | [`daily/pick.py`](api/app/daily/pick.py) · [`daily/service.py`](api/app/daily/service.py) |
| 두 단계 배급 | 처음에는 전문가가 고른 작품에서, 평가가 쌓이면 취향에 가까운 작품에서 고른다. | [`daily/service.py`](api/app/daily/service.py) |
| 연속 읽기와 빈틈 잇기 | 하루짜리 빈틈은 한 달에 정해진 횟수만큼 이어 준다. | [`streak/calc.py`](api/app/streak/calc.py) |
| 완독 판정 | '다 읽었어요' 버튼, 또는 작품 길이에 맞는 시간만큼 머물렀을 때. | [`events/completion.py`](api/app/events/completion.py) · [`events/router.py`](api/app/events/router.py) |
| 본문 제공 범위 | 운영 설정 하나와 작품별 이용 허락 표시로 작품마다 본문 공개 범위를 정한다. | [`works/gate.py`](api/app/works/gate.py) |
| 검색 순위 | 검색어 거리를 주축으로 취향·전문가 점수·분량을 함께 본다. | [`search/router.py`](api/app/search/router.py) |
| 정산 명세 | 완독 수 × 분량 가중으로 풀을 나누고, 받는 쪽이 다시 계산할 수 있게 전부 적는다. | [`settlement/calc.py`](api/app/settlement/calc.py) |

## 설계 결정

**1. 오늘의 한 편은 저장하지 않고 계산한다.**
후보 목록을 고정된 순서로 만들고 `sha256(사용자:날짜)`로 한 편을 고릅니다. 배급 결과를 담는 표도,
자정마다 도는 작업도 없습니다. 후보는 오늘 0시 이전의 기록만으로 만들어서, 낮에 다른 작품을
읽거나 평가해도 그날의 한 편은 바뀌지 않습니다.

**2. 취향을 모를 때는 사람이 고른 작품부터 보낸다.**
새 독자에게는 전문가가 미리 읽고 점수를 준 작품만 보냅니다. 평가가 쌓이면 높게 평가한 작품들의
임베딩 평균을 취향 벡터로 삼고, 그 거리에서 전문가 점수와 짧은 분량만큼을 빼서 순위를 매깁니다.
더하는 항이 취향을 덮지 않도록 가중을 작게 둡니다.

**3. 하루 쉬어도 끊기지 않는다.**
연속 기록은 한 번 끊기면 다시 시작할 이유가 약해집니다. 하루짜리 빈틈은 한 달에 정해진 횟수만큼
이어 주되, 이어 준 날은 일수에 더하지 않습니다. 횟수는 오래된 빈틈부터 쓰도록 날짜를 앞에서부터
훑어 계산합니다.

**4. 완독은 버튼만으로 세지 않는다.**
읽고도 버튼을 누르지 않는 독자가 있습니다. 화면이 보이는 동안 클라이언트가 일정 간격으로 신호를
보내고, 서버는 머문 시간이 작품 길이에 맞는 읽기 시간을 채우면 완독을 기록합니다. 이 기록이
연속 읽기와 정산의 공통 근거입니다.

**5. 계약이 늘어나도 배포하지 않는다.**
`reading_mode` 설정(서지만 / 도입부 / 이용 허락 작품만 전문 / 전부 전문)과 작품의 `licensed` 표시로
본문 공개 범위를 정합니다. 새 작품의 이용 허락을 받으면 표시 하나만 바꾸면 됩니다. 도입부는 본문
앞부분을 요청 때 잘라 보내고 따로 저장하지 않습니다.

**6. 정산은 받는 쪽이 검산할 수 있어야 한다.**
구독 매출의 일정 비율을 풀로 두고 `완독 수 × (글자 수 ÷ 기준 글자 수)`에 비례해 나눕니다.
명세에 작품별 완독 수·가중치·단가를 모두 적고, 원 단위 아래를 버려 남은 금액도 적습니다.
같은 독자의 같은 작품은 한 달에 한 번만 셉니다.

**7. 규칙은 순수 함수에 둔다.**
위의 규칙은 모두 데이터베이스를 모르는 함수로 떼어 두었습니다. 라우터는 질의하고 조립만 합니다.
테스트는 데이터베이스 없이 돕니다.

## 실행

Docker가 필요합니다.

```bash
docker compose up -d --build
docker compose exec api python -m scripts.seed_demo
```

- 웹: <http://localhost:3000> — 데모 계정 `demo` / `demo1234`
- API 문서: <http://localhost:8000/docs>
- 관리자 계정 `admin` / `admin1234` — 정산 명세 `GET /admin/settlement?month=YYYY-MM&subscribers=100&price=5000`

시드 스크립트는 작품 13편을 [한국어 위키문헌](https://ko.wikisource.org)에서 받아 넣고, 데모 계정에
엿새 치 읽기 기록(하루 빈틈 포함)을 만듭니다. 내려받지 않으려면 `--offline`을 붙입니다.

데모 계정으로 볼 수 있는 것:

1. 홈 — 오늘의 한 편, 연속 일수, 최근 7일. 새로 고쳐도 같은 작품입니다.
2. 읽기 — 쪽을 넘겨 끝까지 읽고 '다 읽었어요'를 누르면 연속 일수가 하루 늘어납니다.
3. 기록 — 읽은 날과 책갈피가 이어 준 날이 달력에 표시됩니다.
4. 검색 — 「술 권하는 사회」는 이용 허락 표시가 꺼져 있어 본문이 열리지 않습니다.

테스트:

```bash
docker compose exec api pytest
```

기본 임베딩은 글자 n-gram을 해시해 만드는 벡터라 외부 키 없이 돌아갑니다. 낱말이 겹치는 정도만
반영하므로, 의미 검색을 보려면 `.env`에 `EMBEDDING_PROVIDER=solar`, `EMBED_DIM=4096`,
`UPSTAGE_API_KEY`를 넣고 `--reset`으로 다시 채웁니다.

## 이 저장소에 없는 것

출시를 준비하는 서비스라 다음은 싣지 않았습니다.

- 조정된 상수 값. [`tuning.py`](api/app/tuning.py)의 숫자는 데모가 돌아가도록 넣은 예시입니다.
- 정산에 넣을 완독을 가리는 규칙. 자리([`FinishValidator`](api/app/events/completion.py))만 있고 데모는 모두 인정합니다.
- 원문 보호 구현.
- 작품 목록과 원문, 운영 데이터.
- 서재, 문장 모으기, 관리자 화면 등 나머지 화면.

## 데모 데이터

김유정·김동인·현진건·이효석의 단편으로, 모두 저작권 보호 기간이 끝난 작품입니다. 본문은 저장소에
넣지 않고 시드 스크립트가 위키문헌에서 받아 옵니다. 요약, 점수, 읽기 기록은 데모용으로 지어낸 값입니다.

## 기술

FastAPI · SQLAlchemy 2 (async) · PostgreSQL 16 + pgvector · Redis · Next.js 16 · React 19 · Docker Compose
