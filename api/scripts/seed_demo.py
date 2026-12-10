"""데모 데이터 채우기.

저작권 보호 기간이 끝난 한국 근대 단편을 한국어 위키문헌에서 받아 작품으로 넣고,
둘러볼 수 있도록 독자 계정과 며칠 치 읽기 기록을 만든다.

    python -m scripts.seed_demo            # 비어 있을 때만 채움
    python -m scripts.seed_demo --reset    # 표를 지우고 다시 채움
    python -m scripts.seed_demo --offline  # 내려받지 않고 자리 채움 글 사용

이 파일의 요약·점수·읽기 기록은 모두 데모용으로 지어낸 값이다.
"""
import argparse
import asyncio
import re
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote

import httpx
from sqlalchemy import func, select, text

from app.auth.security import hash_password
from app.clock import now_kst
from app.db import Base, engine, session_factory
from app.models import Book, Event, Read, Setting, User, Work
from app.search.embedding import get_embedder
from app.tuning import tuning

WIKISOURCE_API = "https://ko.wikisource.org/w/api.php"
WIKISOURCE_PAGE = "https://ko.wikisource.org/wiki/"
USER_AGENT = "flash-fiction-habit-engine-seed/0.1 (demo data loader)"
CACHE_DIR = Path(__file__).resolve().parent.parent / ".seed_cache"
MIN_BODY_CHARS = 500

# (위키문헌 문서 이름, 지은이, 발표 연도, 한 줄 소개, 전문가 점수, 이용 허락)
CATALOG = [
    ("동백꽃", "김유정", 1936, "닭싸움을 걸어오는 점순이와 그 마음을 모르는 소년의 봄날.", 9.0, True),
    ("봄봄", "김유정", 1935, "혼인을 자꾸 미루는 장인과 데릴사위의 실랑이.", 8.5, True),
    ("금 따는 콩밭", "김유정", 1935, "금이 나온다는 말에 멀쩡한 콩밭을 파헤치는 농부.", 7.0, True),
    ("소낙비", "김유정", 1935, "노름 밑천을 구해 오라는 남편과 길을 나서는 아내.", None, True),
    ("감자", "김동인", 1925, "가난 속에서 조금씩 달라져 가는 복녀의 삶.", 8.0, True),
    ("B사감과 러브레터", "현진건", 1925, "연애편지를 단속하던 엄격한 사감의 한밤중 비밀.", 8.5, True),
    ("운수 좋은 날", "현진건", 1924, "유난히 벌이가 좋던 날, 인력거꾼이 집에 가기를 미루는 까닭.", 9.0, True),
    ("빈처", "현진건", 1921, "가난한 무명작가와 묵묵히 곁을 지키는 아내.", None, False),
    ("돈", "이효석", 1933, "돼지 한 마리에 꿈을 건 식이의 하루.", 6.5, True),
    ("메밀꽃 필 무렵", "이효석", 1936, "달밤의 메밀밭 길을 걷는 장돌뱅이의 옛이야기.", 9.5, True),
    ("산 (이효석)", "이효석", 1936, "머슴살이에서 쫓겨나 산으로 들어간 중실의 나날.", 7.0, True),
    ("술 권하는 사회", "현진건", 1921, "밤늦게 취해 돌아온 남편과 그 까닭을 알 수 없는 아내.", 7.5, False),
    ("산골 나그네", "김유정", 1933, "산골 주막에 찾아든 나그네 여인과 덕돌 모자.", None, True),
]

FILLER = (
    "이 글은 데모용 자리 채움 글입니다. 원문을 내려받지 못했을 때 화면과 흐름을 "
    "확인할 수 있도록 넣습니다.\n\n"
) * 12


def _clean(raw: str) -> str:
    lines = [ln.strip() for ln in raw.splitlines()]
    lines = [ln for ln in lines if ln and not re.fullmatch(r"[\W_]+", ln)]
    return "\n\n".join(lines)


def fetch_body(client: httpx.Client, page: str) -> str:
    """위키문헌 문서의 본문을 평문으로 받는다. 한 번 받은 글은 로컬에 둔다."""
    cache = CACHE_DIR / f"{page}.txt"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    params = {
        "action": "query",
        "format": "json",
        "prop": "extracts",
        "explaintext": 1,
        "exlimit": 1,
        "redirects": 1,
        "titles": page,
    }
    for attempt in range(5):
        response = client.get(WIKISOURCE_API, params=params)
        if response.status_code == 429:
            time.sleep(5 * (attempt + 1))
            continue
        response.raise_for_status()
        pages = response.json()["query"]["pages"]
        body = _clean(next(iter(pages.values())).get("extract", ""))
        if len(body) < MIN_BODY_CHARS:
            raise RuntimeError(f"본문을 읽지 못했습니다: {page}")
        CACHE_DIR.mkdir(exist_ok=True)
        cache.write_text(body, encoding="utf-8")
        time.sleep(2)
        return body
    raise RuntimeError(f"요청이 계속 거절되었습니다: {page}")


def load_bodies(offline: bool) -> dict[str, str]:
    bodies: dict[str, str] = {}
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        for page, *_ in CATALOG:
            if offline:
                bodies[page] = FILLER
                continue
            try:
                bodies[page] = fetch_body(client, page)
                print(f"  받음  {page} ({len(bodies[page]):,}자)")
            except Exception as exc:  # 내려받지 못해도 데모는 돌아가게 한다
                print(f"  건너뜀 {page}: {exc}")
                bodies[page] = FILLER
    return bodies


async def seed_works(db, bodies: dict[str, str]) -> list[Work]:
    embedder = get_embedder()
    books: dict[str, Book] = {}
    works: list[Work] = []
    for page, author, year, summary, score, licensed in CATALOG:
        book = books.get(author)
        if book is None:
            book = Book(title=f"{author} 단편", publisher="위키문헌")
            books[author] = book
            db.add(book)
            await db.flush()
        body = bodies[page]
        title = re.sub(r"\s*\(.*\)$", "", page)  # 동명 문서를 가르는 괄호는 제목에서 뺀다
        order = sum(1 for w in works if w.book_id == book.id) + 1
        work = Work(
            book_id=book.id,
            order_in_book=order,
            title=title,
            author=author,
            one_line_summary=summary,
            editorial_score=score,
            licensed=licensed,
            body=body,
            length_chars=len(body),
            first_published=year,
            source_url=WIKISOURCE_PAGE + quote(page.replace(" ", "_")),
            embedding=await embedder.embed_passage(f"{title}\n{summary}\n{body}"),
        )
        db.add(work)
        works.append(work)
    await db.flush()
    return works


def _pings_for(work: Work) -> int:
    seconds = work.length_chars / tuning.reading_speed_cpm * 60
    return int(seconds // tuning.ping_interval_sec) + 1


async def seed_history(db, user: User, plan: list[tuple[Work, int, float | None]]) -> None:
    """plan: (작품, 며칠 전, 별점). 밤 9시쯤 읽은 것으로 기록한다."""
    today_evening = now_kst().replace(hour=21, minute=0, second=0, microsecond=0)
    for work, days_ago, rating in plan:
        finished_at = today_evening - timedelta(days=days_ago)
        for i in range(_pings_for(work)):
            db.add(
                Event(
                    user_id=user.id,
                    work_id=work.id,
                    event_type="heartbeat",
                    created_at=finished_at - timedelta(seconds=tuning.ping_interval_sec * (i + 1)),
                )
            )
        db.add(
            Event(
                user_id=user.id, work_id=work.id, event_type="finish", source="today", created_at=finished_at
            )
        )
        if rating is not None:
            db.add(Read(user_id=user.id, work_id=work.id, rating=rating, read_at=finished_at))


async def main(reset: bool, offline: bool) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        if reset:
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        if (await db.execute(select(func.count()).select_from(Work))).scalar_one():
            print("이미 데이터가 있습니다. 다시 채우려면 --reset 을 붙이세요.")
            return

        print("작품을 준비합니다.")
        works = await seed_works(db, load_bodies(offline))
        by_title = {w.title: w for w in works}

        db.add(Setting(key="reading_mode", value="licensed"))
        db.add(Setting(key="partner_publishers", value=[]))

        joined = now_kst() - timedelta(days=30)
        demo = User(username="demo", nickname="데모 독자", password_hash=hash_password("demo1234"), created_at=joined)
        second = User(username="reader2", nickname="두 번째 독자", password_hash=hash_password("demo1234"), created_at=joined)
        admin = User(username="admin", nickname="관리자", role="admin", password_hash=hash_password("admin1234"), created_at=joined)
        db.add_all([demo, second, admin])
        await db.flush()

        # 나흘 전 하루를 비워, 빈틈을 이어 주는 장면이 기록에 보이게 한다.
        await seed_history(
            db,
            demo,
            [
                (by_title["운수 좋은 날"], 7, 5.0),
                (by_title["B사감과 러브레터"], 6, 4.5),
                (by_title["감자"], 5, 4.0),
                (by_title["돈"], 3, 3.0),
                (by_title["봄봄"], 2, 4.5),
                (by_title["금 따는 콩밭"], 1, 4.0),
            ],
        )
        await seed_history(
            db,
            second,
            [
                (by_title["동백꽃"], 3, 5.0),
                (by_title["메밀꽃 필 무렵"], 2, 4.5),
                (by_title["운수 좋은 날"], 1, None),
                (by_title["동백꽃"], 0, None),
            ],
        )
        await db.commit()
        print(f"작품 {len(works)}편, 계정 3개(demo / reader2 / admin)를 만들었습니다.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.reset, args.offline))
