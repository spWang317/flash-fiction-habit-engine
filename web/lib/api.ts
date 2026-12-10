export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** 같은 출처의 /api 로 요청한다. 로그인이 풀렸으면 로그인 화면으로 보낸다. */
export async function api<T = void>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "content-type": "application/json", ...init?.headers },
  });
  if (res.status === 401 && window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
  if (!res.ok) {
    const detail = await res
      .json()
      .then((body) => (typeof body.detail === "string" ? body.detail : null))
      .catch(() => null);
    throw new ApiError(res.status, detail ?? "요청을 처리하지 못했습니다");
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export function post<T = void>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
}

export type Streak = { days: number; alive: boolean; forgave_yesterday: boolean };

export type Today = {
  date: string;
  phase: "curated" | "taste";
  work: {
    id: string;
    title: string;
    author: string;
    one_line_summary: string | null;
    book_title: string | null;
    length_chars: number | null;
    read_minutes: number | null;
  };
  today_done: boolean;
  today_reads: number;
  streak: Streak;
  week: boolean[];
};

export type WorkDetail = {
  id: string;
  title: string;
  author: string;
  book_title: string;
  first_published: number | null;
  source_url: string | null;
  one_line_summary: string | null;
  length_chars: number | null;
  read_minutes: number | null;
  access: "none" | "preview" | "full";
  body: string | null;
  my_rating: string | null;
  finished: boolean;
};

export type SearchItem = {
  id: string;
  title: string;
  author: string;
  one_line_summary: string | null;
  already_read: boolean;
};

export type RecordData = {
  today: string;
  streak: Streak;
  total_finished: number;
  read_days: string[];
  forgiven_days: string[];
};
