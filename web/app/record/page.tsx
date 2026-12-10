"use client";

import { useEffect, useState } from "react";

import Header from "@/components/Header";
import { api, type RecordData } from "@/lib/api";

const WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

function iso(year: number, month: number, day: number): string {
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function Calendar({ year, month, record }: { year: number; month: number; record: RecordData }) {
  const read = new Set(record.read_days);
  const forgiven = new Set(record.forgiven_days);
  const offset = new Date(year, month, 1).getDay();
  const days = new Date(year, month + 1, 0).getDate();
  return (
    <div className="calendar">
      {WEEKDAYS.map((d) => (
        <div key={d} className="muted">
          {d}
        </div>
      ))}
      {Array.from({ length: offset }, (_, i) => (
        <div key={`pad-${i}`} />
      ))}
      {Array.from({ length: days }, (_, i) => {
        const key = iso(year, month, i + 1);
        const state = read.has(key) ? " read" : forgiven.has(key) ? " forgiven" : "";
        return (
          <div key={key} className={`cell${state}${key === record.today ? " today" : ""}`} title={forgiven.has(key) ? "책갈피가 이어 준 날" : undefined}>
            {i + 1}
          </div>
        );
      })}
    </div>
  );
}

export default function RecordPage() {
  const [record, setRecord] = useState<RecordData | null>(null);
  const [shift, setShift] = useState(0);

  useEffect(() => {
    api<RecordData>("/record").then(setRecord);
  }, []);

  if (!record) return <Header />;

  const [y, m] = record.today.split("-").map(Number);
  const shown = new Date(y, m - 1 + shift, 1);

  return (
    <>
      <Header />
      <main>
        <section className="card">
          <h1>{record.streak.days}일째 이어 읽는 중</h1>
          <p className="muted">지금까지 {record.total_finished}편을 끝까지 읽었어요.</p>
        </section>
        <section className="card">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <button type="button" className="ghost" onClick={() => setShift(shift - 1)}>
              이전 달
            </button>
            <h2>
              {shown.getFullYear()}년 {shown.getMonth() + 1}월
            </h2>
            <button type="button" className="ghost" disabled={shift >= 0} onClick={() => setShift(shift + 1)}>
              다음 달
            </button>
          </div>
          <Calendar year={shown.getFullYear()} month={shown.getMonth()} record={record} />
          <p className="muted" style={{ marginTop: 16 }}>
            채운 칸은 읽은 날, 점선 칸은 책갈피가 이어 준 날입니다.
          </p>
        </section>
      </main>
    </>
  );
}
