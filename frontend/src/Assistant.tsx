import { Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, date, type Task } from "./api";
import { Crop, Start, Title } from "./common";

export type Reply =
  | {
      kind: "plan";
      pending: number;
      steps: Pick<
        Task,
        | "day"
        | "rid"
        | "ready"
        | "chapter"
        | "source"
        | "child"
        | "due"
        | "reason"
      >[];
    }
  | {
      kind: "weak";
      minimum: number;
      threshold: number;
      chapters: {
        id: number;
        subject: string;
        chapter: string;
        correct: number;
        total: number;
        status: string;
      }[];
    }
  | {
      kind: "sources";
      mode: string;
      items: {
        record_id: string;
        subject: string;
        type: string;
        paper: string;
        question_number: number;
      }[];
    }
  | { kind: "clarify" };

export function Evidence({ r }: { r: Reply }) {
  if (r.kind === "clarify")
    return (
      <p>
        Ask for a topic, one subject or a question ID. I can also review your
        results or plan revision. I can't solve questions or predict exam
        content.
      </p>
    );
  if (r.kind === "weak")
    return (
      <>
        <h2>
          {r.chapters.some((c) => c.status === "focus")
            ? "Chapters to revisit"
            : "No confirmed weak chapter yet"}
        </h2>
        <p>
          All time · Below {r.threshold}% correct after at least {r.minimum}{" "}
          first answers in a chapter. Skips, repeats and guided work are
          excluded.
        </p>
        {r.chapters.map((c) => (
          <div key={c.id} className="panel tile between my-3">
            <div>
              <small>
                {c.subject} ·{" "}
                {c.status === "focus"
                  ? "Revisit"
                  : c.status === "collecting"
                    ? "More data needed"
                    : "Above or at threshold"}
              </small>
              <h3>{c.chapter}</h3>
              {c.correct} of {c.total} correct
            </div>
            <a className="btn" href={"#library/" + c.id}>
              Practise chapter
            </a>
          </div>
        ))}
        {!r.chapters.length && (
          <p>Answer a question with a verified chapter to get started.</p>
        )}
        <a className="link" href="#dashboard">
          Check performance data
        </a>
      </>
    );
  if (r.kind === "plan")
    return (
      <>
        <h2>
          {r.pending
            ? "Your next revision steps"
            : "No scheduled checks pending"}
        </h2>
        <p>
          {r.pending
            ? "Showing " +
              r.steps.length +
              " of " +
              r.pending +
              " pending checks, earliest due first."
            : "Try a practice question. Mistakes with verified chapters create revision tasks."}
        </p>
        {r.steps.map((t) => (
          <div
            className="panel tile between my-3"
            key={t.source + t.rid + t.day}
          >
            <div>
              <small>
                {t.ready ? "Due now" : date(new Date(t.due * 1000))} ·{" "}
                {t.day ? "Day " + t.day + " check" : "Guided practice"}
              </small>
              <h3>{t.chapter}</h3>
              {t.reason && <p>{t.reason}</p>}
              <a className="link" href={"#attempt/" + t.source + "/" + t.rid}>
                Review original mistake
              </a>
            </div>
            {t.child ? (
              <a className="btn" href={"#attempt/" + t.child}>
                Resume check
              </a>
            ) : t.ready ? (
              <Start
                url={"attempt/" + t.source + "/revision/" + t.rid + "/" + t.day}
              >
                Begin review
              </Start>
            ) : null}
          </div>
        ))}
        <a className="link" href="#revision">
          Open revision queue
        </a>
      </>
    );
  if (!r.items.length)
    return <p>No verified match found. Try fewer terms or another year.</p>;
  return (
    <>
      <h2>Past questions</h2>
      <p>
        {r.mode === "hybrid"
          ? "Semantic and keyword search"
          : r.mode === "bm25"
            ? "Keyword search"
            : "Library lookup"}{" "}
        · Open a question to see the complete problem.
      </p>
      <div className="cards mt-4">
        {r.items.map((x, i) => (
          <article className="panel tile" key={x.record_id}>
            <small>
              [{i + 1}] {x.subject} · {x.type}
            </small>
            <h3>
              {x.paper.startsWith("Original") ? x.paper : x.paper.slice(8, 12)} · Question {x.question_number}
            </h3>
            <Crop
              path={"assistant/" + x.record_id + "/image"}
              label={x.record_id}
            />
            <p className="text-sm my-3">
              {x.paper}
              <br />
              {x.record_id}
            </p>
            <Start secondary url={"library/" + x.record_id + "/practice"}>
              Try this question
            </Start>
          </article>
        ))}
      </div>
    </>
  );
}

export function Assistant() {
  const [q, set] = useState(""),
    [reply, show] = useState<Reply>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const current = useRef<AbortController | null>(null);
  useEffect(() => {
    const channel = new BroadcastChannel("jee-exam");
    channel.onmessage = () => {
      current.current?.abort();
      show(undefined);
      wait(false);
      fail("Study help is paused during your timed exam.");
    };
    return () => {
      channel.close();
      current.current?.abort();
    };
  }, []);
  async function ask(question: string) {
    if (!question.trim() || busy) return;
    const controller = new AbortController();
    current.current = controller;
    set(question);
    wait(true);
    show(undefined);
    fail("");
    try {
      const result = await api<Reply>(
        "assistant",
        "POST",
        { question },
        controller.signal,
      );
      if (!controller.signal.aborted) show(result);
    } catch (e) {
      if (!controller.signal.aborted) fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div style={{ overflowWrap: "anywhere" }}>
      
      <form
        className="panel tile mb-6 ask-panel"
        onSubmit={(e) => {
          e.preventDefault();
          ask(q);
        }}
      >
        <label htmlFor="ask">
          <Sparkles />
          <strong>Find past questions or plan your next session</strong>
        </label>
        <div className="line my-4">
          <input
            style={{ flex: "1 1 240px", minWidth: 0, width: "100%" }}
            id="ask"
            value={q}
            onChange={(e) => {
              set(e.target.value);
              show(undefined);
              fail("");
            }}
            disabled={busy}
            maxLength={240}
            placeholder="Find 3 questions on capacitance"
          />
          <button className="primary" disabled={busy || !q.trim()}>
            Ask
          </button>
        </div>
        <div className="line">
          {[
            "Find questions on rotational motion",
            "Where am I weak?",
            "Plan my revision",
          ].map((prompt) => (
            <button
              type="button"
              disabled={busy}
              key={prompt}
              onClick={() => ask(prompt)}
            >
              {prompt}
            </button>
          ))}
        </div>
      </form>
      <section aria-live="polite">
        {busy ? (
          "Checking local evidence..."
        ) : error ? (
          <p role="alert">{error}</p>
        ) : reply ? (
          <Evidence r={reply} />
        ) : (
          <p className="muted">
            Use a topic and optional year, or paste a record ID. Results come
            from the approved library and your own study history.
          </p>
        )}
      </section>
    </div>
  );
}
