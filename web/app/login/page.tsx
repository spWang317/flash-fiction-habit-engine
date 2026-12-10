"use client";

import { useState, type FormEvent } from "react";

import { post } from "@/lib/api";

export default function LoginPage() {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("demo");
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await post(`/auth/${mode}`, { username, password });
      window.location.href = "/";
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <main>
      <section className="card">
        <h1>매일 한 편</h1>
        <p className="muted">하루 한 편의 짧은 소설을 받아 읽는 데모입니다. 데모 계정이 미리 채워져 있습니다.</p>
        <form className="stack" onSubmit={submit}>
          <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="아이디" autoComplete="username" />
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="비밀번호 (8자 이상)"
            autoComplete={mode === "login" ? "current-password" : "new-password"}
          />
          {error && <p className="error">{error}</p>}
          <button type="submit">{mode === "login" ? "로그인" : "가입하고 시작"}</button>
        </form>
        <p className="muted">
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "새 계정으로 처음부터 써 보기" : "데모 계정으로 로그인"}
          </button>
        </p>
      </section>
    </main>
  );
}
