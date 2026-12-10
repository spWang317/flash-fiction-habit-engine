"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import Header from "@/components/Header";
import { api, post, type SearchItem, type Today } from "@/lib/api";

const PHASE_LABEL = { curated: "선별 작품에서 고름", taste: "취향에 맞춰 고름" } as const;

export default function HomePage() {
  const router = useRouter();
  const [today, setToday] = useState<Today | null>(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Today>("/today")
      .then(setToday)
      .catch((e: Error) => setError(e.message));
  }, []);

  async function readOneMore() {
    const { id } = await api<{ id: string }>("/today/extra");
    router.push(`/works/${id}`);
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    const res = await post<{ results: SearchItem[] }>("/search", { query, k: 3 });
    setResults(res.results);
  }

  return (
    <>
      <Header />
      <main>
        {error && <p className="error">{error}</p>}
        {today && (
          <>
            <section className="card">
              <p className="muted">
                {today.date} · 오늘의 한 편 <span className="badge">{PHASE_LABEL[today.phase]}</span>
              </p>
              <h1>{today.work.title}</h1>
              <p className="muted">
                {today.work.author}
                {today.work.read_minutes && ` · 약 ${today.work.read_minutes}분`}
              </p>
              {today.work.one_line_summary && <p>{today.work.one_line_summary}</p>}
              <div className="row">
                <Link className="button" href={`/works/${today.work.id}`}>
                  {today.today_done ? "다시 읽기" : "읽기"}
                </Link>
                {today.today_done && (
                  <button type="button" className="ghost" onClick={readOneMore}>
                    한 편 더
                  </button>
                )}
              </div>
            </section>

            <section className="card">
              <h2>{today.streak.days > 0 ? `${today.streak.days}일째 이어 읽는 중` : "오늘부터 시작"}</h2>
              <div className="week" aria-label="최근 7일">
                {today.week.map((on, i) => (
                  <span key={i} className={`dot${on ? " on" : ""}${i === 6 ? " today" : ""}`} />
                ))}
              </div>
              <p className="muted">
                {today.streak.forgave_yesterday
                  ? "어제의 빈틈은 책갈피가 이어 두었어요."
                  : today.today_done
                    ? `오늘 ${today.today_reads}편을 읽었어요.`
                    : today.streak.alive
                      ? "오늘 읽으면 기록이 이어져요."
                      : "하루 한 편이면 충분해요."}
              </p>
            </section>
          </>
        )}

        <section className="card">
          <h2>한 줄로 찾기</h2>
          <form className="row" onSubmit={search} style={{ marginTop: 12 }}>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="읽고 싶은 이야기를 적어 보세요 (비우면 아무거나)"
            />
            <button type="submit">찾기</button>
          </form>
          {results && (
            <ul className="results">
              {results.map((item) => (
                <li key={item.id}>
                  <Link href={`/works/${item.id}`}>
                    <strong>{item.title}</strong>
                  </Link>{" "}
                  <span className="muted">
                    {item.author}
                    {item.already_read && " · 읽음"}
                  </span>
                  {item.one_line_summary && <div className="muted">{item.one_line_summary}</div>}
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </>
  );
}
