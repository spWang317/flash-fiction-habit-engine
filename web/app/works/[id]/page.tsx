"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import Header from "@/components/Header";
import { api, post, type Today, type WorkDetail } from "@/lib/api";

const PAGE_CHARS = 900;

/** 문단을 끊지 않고 한 화면 분량으로 나눈다. */
function paginate(body: string): string[][] {
  const pages: string[][] = [];
  let current: string[] = [];
  let size = 0;
  for (const paragraph of body.split(/\n{2,}/)) {
    if (size > 0 && size + paragraph.length > PAGE_CHARS) {
      pages.push(current);
      current = [];
      size = 0;
    }
    current.push(paragraph);
    size += paragraph.length;
  }
  if (current.length) pages.push(current);
  return pages;
}

/** 화면이 보이는 동안 일정 간격으로 읽기 신호를 보낸다. */
function useReadingPings(workId: string | undefined, active: boolean) {
  useEffect(() => {
    if (!workId || !active) return;
    let timer: ReturnType<typeof setInterval> | undefined;
    api<{ ping_interval_sec: number }>("/events/config").then(({ ping_interval_sec }) => {
      timer = setInterval(() => {
        if (document.visibilityState === "visible") {
          post("/events", { event_type: "heartbeat", work_id: workId }).catch(() => {});
        }
      }, ping_interval_sec * 1000);
    });
    return () => clearInterval(timer);
  }, [workId, active]);
}

export default function WorkPage() {
  const { id } = useParams<{ id: string }>();
  const [work, setWork] = useState<WorkDetail | null>(null);
  const [page, setPage] = useState(0);
  const [done, setDone] = useState(false);
  const [rating, setRating] = useState(0);
  const [streakDays, setStreakDays] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<WorkDetail>(`/works/${id}`)
      .then((w) => {
        setWork(w);
        setRating(w.my_rating ? Number(w.my_rating) : 0);
      })
      .catch((e: Error) => setError(e.message));
  }, [id]);

  const pages = useMemo(() => (work?.body ? paginate(work.body) : []), [work]);
  useReadingPings(work?.id, work?.access === "full" && !done);

  async function finish() {
    await post("/events", { event_type: "finish", work_id: id, source: "reader" });
    setDone(true);
    const today = await api<Today>("/today");
    setStreakDays(today.streak.days);
  }

  async function rate(value: number) {
    setRating(value);
    await post("/reads", { work_id: id, rating: value });
  }

  if (error) {
    return (
      <>
        <Header />
        <main>
          <p className="error">{error}</p>
        </main>
      </>
    );
  }
  if (!work) return <Header />;

  const lastPage = page >= pages.length - 1;

  return (
    <>
      <Header />
      <main>
        <h1>{work.title}</h1>
        <p className="muted">
          {work.author}
          {work.first_published && ` · ${work.first_published}`}
          {work.read_minutes && ` · 약 ${work.read_minutes}분`}
          {work.finished && " · 읽음"}
        </p>

        {work.access === "none" && (
          <section className="card">
            {work.one_line_summary && <p>{work.one_line_summary}</p>}
            <p className="muted">이 작품은 아직 본문을 제공하지 않습니다. 이용 허락을 받은 작품만 본문이 열립니다.</p>
          </section>
        )}

        {done ? (
          <section className="card">
            <h2>다 읽었어요</h2>
            {streakDays !== null && <p>{streakDays}일째 이어 읽는 중이에요.</p>}
            <p className="muted">이 작품은 어땠나요?</p>
            <div className="stars" role="radiogroup" aria-label="별점">
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} type="button" className={n <= rating ? "on" : ""} aria-label={`${n}점`} onClick={() => rate(n)}>
                  ★
                </button>
              ))}
            </div>
            <div className="row" style={{ marginTop: 16 }}>
              <Link className="button" href="/">
                오늘로 돌아가기
              </Link>
              <Link className="button ghost" href="/record">
                기록 보기
              </Link>
            </div>
          </section>
        ) : (
          pages.length > 0 && (
            <>
              <article className="reader">
                {pages[page].map((paragraph, i) => (
                  <p key={i}>{paragraph}</p>
                ))}
              </article>
              {work.access === "preview" && lastPage && <p className="muted">도입부만 제공하는 작품입니다.</p>}
              <div className="pager">
                <button type="button" className="ghost" disabled={page === 0} onClick={() => setPage(page - 1)}>
                  이전
                </button>
                <span className="muted">
                  {page + 1} / {pages.length}
                </span>
                {!lastPage ? (
                  <button type="button" onClick={() => { setPage(page + 1); window.scrollTo(0, 0); }}>
                    다음
                  </button>
                ) : work.access === "full" ? (
                  <button type="button" onClick={finish}>
                    다 읽었어요
                  </button>
                ) : (
                  <span />
                )}
              </div>
            </>
          )
        )}

        {work.source_url && (
          <p className="muted" style={{ marginTop: 32 }}>
            원문 출처: <a href={work.source_url}>위키문헌</a> (저작권 보호 기간이 끝난 작품)
          </p>
        )}
      </main>
    </>
  );
}
