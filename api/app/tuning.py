"""조정 가능한 상수 모음.

이 파일의 기본값은 데모가 돌아가도록 넣은 예시 값이다. 실제 서비스에 쓸 값은
따로 조정해 쓰며 이 저장소에 싣지 않는다. 환경변수 `TUNE_<이름>`으로 덮어쓴다.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Tuning(BaseSettings):
    # ── 오늘의 한 편 ──────────────────────────────────────
    curated_min_score: float = 7.0  # 전문가 선별 풀에 드는 최소 점수(10점제)
    newcomer_days: int = 7  # 가입 후 이 기간은 선별 풀에서만 고른다
    ratings_for_taste: int = 5  # 평가가 이만큼 쌓이면 취향 단계로 넘어간다
    taste_min_rating: float = 4.0  # 취향 벡터에 넣는 평가의 최소 별점
    taste_history: int = 50  # 취향 벡터에 쓰는 최근 평가 수
    taste_top_k: int = 20  # 취향 순위 상위 몇 편에서 하루 한 편을 고를지
    w_editorial: float = 0.2  # 전문가 점수 가중
    w_partner: float = 0.1  # 협력 출판사 가중
    w_brevity: float = 0.05  # 짧은 분량 가중
    brevity_cap_chars: int = 8000  # 분량 가중을 계산하는 기준 길이
    partner_multiplicity: int = 2  # 선별 단계에서 협력 출판사 작품을 후보에 넣는 횟수

    # ── 검색 순위 ────────────────────────────────────────
    search_w_taste: float = 0.25
    search_w_editorial: float = 0.05
    search_w_partner: float = 0.02
    search_w_brevity: float = 0.03

    # ── 연속 읽기 ────────────────────────────────────────
    forgive_per_month: int = 2  # 한 달에 하루짜리 빈틈을 이어 주는 횟수

    # ── 완독 판정 ────────────────────────────────────────
    reading_speed_cpm: float = 500.0  # 예상 읽기 시간 계산에 쓰는 분당 글자 수
    ping_interval_sec: int = 20  # 읽는 동안 클라이언트가 신호를 보내는 간격

    # ── 원문 보호 ────────────────────────────────────────
    unique_views_per_hour: int = 30  # 한 시간에 새로 열 수 있는 작품 수
    preview_max_chars: int = 400
    preview_max_ratio: float = 0.1

    # ── 정산 ────────────────────────────────────────────
    pool_rate: float = 0.3  # 구독 매출 중 정산 풀 비율
    reference_chars: int = 3000  # 분량 가중 1.0에 해당하는 글자 수

    model_config = SettingsConfigDict(env_prefix="TUNE_", case_sensitive=False, extra="ignore")


tuning = Tuning()
