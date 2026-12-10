"use client";

import Link from "next/link";

import { post } from "@/lib/api";

export default function Header() {
  async function logout() {
    await post("/auth/logout");
    window.location.href = "/login";
  }
  return (
    <header className="header">
      <Link href="/" className="brand">
        매일 한 편
      </Link>
      <nav>
        <Link href="/">오늘</Link>
        <Link href="/record">기록</Link>
        <button type="button" className="link" onClick={logout}>
          로그아웃
        </button>
      </nav>
    </header>
  );
}
