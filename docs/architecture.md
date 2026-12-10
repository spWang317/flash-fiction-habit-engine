# 구조

## 계층

```mermaid
flowchart LR
    B[브라우저] -->|"http://localhost:3000"| W["web<br>Next.js (App Router)"]
    W -->|"/api/* 를 대신 호출"| A["api<br>FastAPI"]
    A --> P[("PostgreSQL 16<br>+ pgvector")]
    A --> R[("Redis")]
    A -.->|"선택"| E["임베딩 API"]
```

브라우저는 web 하나만 안다. web이 `/api/*` 요청을 api로 넘기므로 브라우저 쪽에서는
모든 요청이 같은 출처이고, 세션은 httpOnly 쿠키 하나로 끝난다. PostgreSQL이 작품·기록·
임베딩 벡터를 모두 가지고, Redis는 조회 한도를 세는 데만 쓴다.

## 데이터

```mermaid
erDiagram
    users ||--o{ reads : "평가"
    users ||--o{ events : "행동"
    books ||--o{ works : "수록"
    works ||--o{ reads : ""
    works ||--o{ events : ""
    users ||--o{ audit_log : ""

    works {
        uuid id PK
        uuid book_id FK
        text title
        text author
        numeric editorial_score "전문가 점수(일부 작품)"
        bool licensed "이용 허락"
        text body
        int length_chars
        vector embedding
    }
    reads {
        uuid user_id FK
        uuid work_id FK
        numeric rating
        text comment
    }
    events {
        uuid user_id FK
        uuid work_id FK
        text event_type "finish | purchase_click | heartbeat"
        jsonb meta
        timestamptz created_at
    }
    settings {
        text key PK
        jsonb value "reading_mode, partner_publishers"
    }
```

두 가지 기록을 나눠 둔다.

- `reads` — 별점과 한 줄 평. 사용자·작품마다 한 행이고 다시 평가하면 덮어쓴다. 취향 벡터의 재료다.
- `events` — 완독, 구매 링크 클릭, 읽기 신호를 시간순으로 쌓는 표. 연속 읽기·달력·정산이 모두
  여기서 나온다. 평가 없이 읽기만 하는 독자의 완독도 빠지지 않는다.

## 하루의 흐름

```mermaid
sequenceDiagram
    participant U as 독자
    participant W as web
    participant A as api
    participant D as PostgreSQL

    U->>W: 홈 열기
    W->>A: GET /today
    A->>D: 오늘 0시 이전 기록으로 후보 조회
    A-->>W: 오늘의 한 편 + 연속 기록 + 주간 리듬
    U->>W: 읽기
    W->>A: GET /works/{id}
    A->>A: 제공 범위 판정 · 조회 한도 확인 · 접근 기록
    A-->>W: 본문
    loop 화면이 보이는 동안
        W->>A: POST /events (heartbeat)
        A->>D: 머문 시간이 읽기 시간을 채우면 완독 기록
    end
    U->>W: 다 읽었어요
    W->>A: POST /events (finish), POST /reads (별점)
```

## 오늘의 한 편을 고르는 순서

```mermaid
flowchart TD
    S[오늘 0시 이전의 기록] --> Q{가입 초기이거나<br>평가가 적은가}
    Q -->|예| C["선별 단계<br>전문가 점수가 높은 작품<br>(협력 출판사 작품은 여러 번 넣음)"]
    Q -->|아니오| T["취향 단계<br>취향 거리 − 전문가 점수 − 협력 출판사 − 짧은 분량<br>상위 K편"]
    T -->|후보 없음| C
    C -->|후보 없음| F[아직 안 읽은 작품 전체]
    F -->|후보 없음| G[전체 작품]
    C & T & F & G --> H["sha256(사용자:날짜) mod 후보 수"]
    H --> O[오늘의 한 편]
```

후보 목록은 정렬이 고정된 질의로 만들고, 그중 한 편은 사용자 식별자와 날짜의 해시로 고른다.
선택 결과를 저장하는 표가 없어도 같은 날에는 같은 작품이 나온다.

## 모듈

| 경로 | 내용 |
|---|---|
| `api/app/daily/pick.py` | 날짜 해시 선택, 배급 단계 판정, 협력 출판사 가중 (순수 함수) |
| `api/app/daily/service.py` | 취향 벡터, 정렬 점수, 후보 질의 |
| `api/app/streak/calc.py` | 연속 읽기와 빈틈 잇기 (순수 함수) |
| `api/app/events/completion.py` | 예상 읽기 시간, 머문 시간에 따른 완독 판정 (순수 함수) |
| `api/app/works/gate.py` | 본문 제공 범위, 도입부 자르기 (순수 함수) |
| `api/app/search/` | 임베딩 제공자, 검색 순위 |
| `api/app/settlement/calc.py` | 정산 명세 계산 (순수 함수) |
| `api/app/tuning.py` | 조정 가능한 상수 (예시 값) |
| `api/scripts/seed_demo.py` | 데모 데이터 |
| `web/app/` | 로그인, 오늘, 읽기, 기록 화면 |

규칙은 데이터베이스와 떨어진 순수 함수에 두고, 라우터와 서비스는 질의와 조립만 맡는다.
그래서 `api/tests/`의 테스트는 데이터베이스 없이 돈다.
