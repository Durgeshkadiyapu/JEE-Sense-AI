import { useCallback, useEffect, useState } from "react";
export const base = "/api/v1/mock/";
// Preview metadata is provided by FastAPI, independent of deployment URL.
export let originalPreview = false;
export let original525 = false;
export let supportsMint = false;
export class Failure extends Error {
  constructor(
    public status: number,
    message: string,
    public requestId?: string,
    public retryAfter = 0,
  ) {
    super(message);
  }
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (signal?.aborted) cancel();
  signal?.addEventListener("abort", cancel, { once: true });
  const timeout = setTimeout(
    cancel,
    path.includes("tutor") || path.includes("mentor") ? 90000 : 45000,
  );
  try {
    const send = () =>
      fetch(base + path, {
        method,
        signal: controller.signal,
        cache: "no-store",
        headers: body ? { "Content-Type": "application/json" } : {},
        body: JSON.stringify(body),
      });
    // A short gateway outage should not strand the student on a loading screen.
    // Keep the original time budget and never replay writes or nonce requests.
    let res = await send();
    if (
      method === "GET" &&
      !path.startsWith("account/google") &&
      [502, 503, 504].includes(res.status) &&
      !res.headers.has("Retry-After")
    ) {
      await res.body?.cancel().catch(() => {});
      await new Promise<void>((resolve) => {
        const finish = () => {
          clearTimeout(timer);
          controller.signal.removeEventListener("abort", finish);
          resolve();
        };
        const timer = setTimeout(finish, 600 + Math.random() * 300);
        controller.signal.addEventListener("abort", finish, { once: true });
        if (controller.signal.aborted) finish();
      });
      controller.signal.throwIfAborted();
      res = await send();
    }
    if (res.headers.get("X-JEE-Edition") === "original-525") original525 = true;
    if (res.headers.get("X-JEE-Bank") === "original-preview")
      originalPreview = true;
    if (res.ok && path === "profile" && method === "GET")
      supportsMint =
        res.headers.get("X-JEE-Themes")?.split(" ").includes("mint") ?? false;
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      if (res.status >= 500 && !data.detail)
        throw new Failure(
          res.status,
          "Couldn’t reach the study server. Try again shortly.",
          res.headers.get("X-Request-ID") || undefined,
          Number(res.headers.get("Retry-After")) ||
            (res.status === 429 ? 60 : 0),
        );
      throw new Failure(
        res.status,
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message || "Request failed. Try again.",
        res.headers.get("X-Request-ID") || undefined,
        Number(res.headers.get("Retry-After")) || (res.status === 429 ? 60 : 0),
      );
    }
    return await res.json();
  } catch (e) {
    if (signal?.aborted || e instanceof Failure) throw e;
    if (controller.signal.aborted)
      throw new TypeError("The server took too long to respond. Please retry.");
    if (e instanceof TypeError)
      throw new TypeError(
        navigator.onLine
          ? "Connection interrupted. Please retry."
          : "You’re offline. Reconnect to continue.",
      );
    throw e;
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", cancel);
  }
}
export function useData<T>(path: string) {
  const [generation, refresh] = useState(0);
  const retry = useCallback(() => refresh((n) => n + 1), []);
  const [state, set] = useState<{ path: string; data?: T; error?: string }>({
    path: "",
  });
  useEffect(() => {
    if (!path) return;
    set((old) =>
      old.path === path && old.data !== undefined ? old : { path },
    );
    const controller = new AbortController();
    api<T>(path, "GET", undefined, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) set({ path, data });
      })
      .catch((e) => {
        if (!controller.signal.aborted) set({ path, error: e.message });
      });
    return () => controller.abort();
  }, [path, generation]);
  useEffect(() => {
    if (state.path !== path || !state.error) return;
    window.addEventListener("online", retry);
    return () => window.removeEventListener("online", retry);
  }, [state, path, retry]);
  return {
    data: state.path === path ? state.data : undefined,
    error: state.path === path ? state.error : undefined,
    retry,
  };
}
export type Item = {
  record_id: string;
  subject: string;
  type: string;
  repeat?: boolean;
  prompt?: { stem: string; choices: string[]; diagram: boolean; graph_choices: boolean; prompt_height?: number | null };
};
export type Library = {
  search_mode: "exact" | "hybrid" | "semantic" | "bm25";
  bank_total: number;
  total: number;
  chapter_verified: number;
  subjects: Record<string, number>;
  years: string[];
  chapters: { id: number; name: string; subject: string; count: number }[];
  items: (Item & {
    chapter_id: number | null;
    paper: string;
    level?: string;
    practice_topic?: string;
    question_number: number;
  })[];
};
export type History = {
  items: {
    attempt_id: string;
    updated: string;
    total: number;
    score: number | null;
    deadline: number | null;
  }[];
  more: boolean;
};
export type Exam = {
  deadline: number;
  server_time: number;
  visited: number[];
  flagged: number[];
  position: number;
};
export type Result = {
  score: number;
  maximum: number;
  questions: {
    record_id: string;
    response: string;
    printed_answer: string;
    marks: number;
    flagged?: boolean;
  }[];
  exam?: {
    elapsed: number;
    expired: boolean;
    subjects: Record<
      string,
      {
        correct: number;
        incorrect: number;
        skipped: number;
        flagged: number;
        score: number;
      }
    >;
  };
};
export type Attempt = {
  attempt_id: string;
  questions: Item[];
  answers: Record<string, string>;
  result: Result | null;
  exam: Exam | null;
  navigation?: Partial<Pick<Exam, "flagged" | "visited" | "position">>;
  revision: number;
  guidance?: { scope: string; day: number; hint?: string };
};
export type Review = {
  items: Record<
    string,
    {
      reason: string | null;
      chapter: string | null;
      explanation: string | null;
      can_reflect: boolean;
    }
  >;
  reasons: Record<string, [string, string]>;
};
export type Task = {
  source: string;
  rid: string;
  day: number;
  due: number;
  ready: boolean;
  available: boolean;
  subject: string;
  chapter: string;
  scope: string | null;
  score: number | null;
  child: string | null;
  reason: string | null;
};
export function clock(s: number) {
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
}
export const date = (d: Date) =>
  d.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
