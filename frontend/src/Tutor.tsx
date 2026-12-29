import { useEffect, useState, useRef } from "react";
import { api, useData } from "./api";
import { Feedback, Start } from "./common";
import { Paper } from "./Explorer";
import buddy from "./study-star.svg";
export type Reply = {
  title?: string;
  scope?: string;
  hint?: string;
  checkpoint?: string;
  choices?: string[];
  steps?: string[];
  printed_answer?: string;
  explanation?: string;
  step?: string;
  reason?: string;
  correct?: boolean;
  supported?: string[];
  items?: { record_id: string }[];
};
export function content(r: Reply) {
  return [
    r.title,
    r.hint,
    r.steps?.join("\n"),
    r.step,
    r.reason,
    r.printed_answer && "Printed answer · " + r.printed_answer,
    r.explanation ||
      (r.printed_answer ? "A verified derivation is unavailable." : ""),
    r.supported?.join(" · "),
  ]
    .filter(Boolean)
    .join("\n");
}
export function Tutor({
  path,
  rid,
  done = false,
  expanded = false,
}: {
  path: string;
  rid: string;
  done?: boolean;
  expanded?: boolean;
}) {
  const endpoint = path + "/tutor/" + rid;
  const [chat, send] = useState<{ q: string; r: Reply }[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [question, type] = useState(""),
    [open, toggle] = useState(expanded);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  async function ask(q: string, route: string, body?: unknown) {
    if (busy) return;
    wait(true);
    fail("");
    const c = new AbortController();
    controller.current = c;
    const timer = setTimeout(() => c.abort(), 45000);
    try {
      const reply = await api<Reply>(
        endpoint + route,
        body ? "POST" : "GET",
        body,
        c.signal,
      );
      send((a) => [...a, { q, r: reply }]);
      type("");
    } catch (e) {
      fail(
        c.signal.aborted
          ? "Request stopped. Please retry."
          : (e as Error).message,
      );
    } finally {
      clearTimeout(timer);
      wait(false);
    }
  }
  return (
    <section className="tutor">
      <button aria-expanded={open} onClick={() => toggle(!open)}>
        <img src={buddy} width="34" alt="" />
        Study assistant & rough work
      </button>
      {open && (
        <div className="grid gap-3 mt-3">
          {!expanded && (
            <a
              className="link"
              href={
                "#assistant/" +
                path.split("/")[1] +
                "/" +
                rid +
                (done ? "/review" : "")
              }
            >
              Open alongside question
            </a>
          )}
          <div className="line">
            {(done ? ["hint", "steps", "solution"] : ["hint", "steps"]).map(
              (s) => (
                <button
                  key={s}
                  disabled={busy}
                  onClick={() => ask(s, "?stage=" + s)}
                >
                  {s}
                </button>
              ),
            )}
          </div>
          <div aria-live="polite">
            {chat.map(({ q, r }, i) => (
              <div className="solution mb-3" key={i}>
                <b>
                  {q} {r.scope && "· " + r.scope}
                </b>
                <p className="whitespace-pre-wrap">{content(r)}</p>
                {r.items?.slice(0, 3).map((item, j) => (
                  <Start
                    key={item.record_id}
                    url="practice"
                    body={{ ids: [item.record_id] }}
                  >
                    Related question {j + 1}
                  </Start>
                ))}
                {r.checkpoint && (
                  <>
                    <p>{r.checkpoint}</p>
                    {r.choices?.map((v, j) => (
                      <button
                        disabled={busy}
                        key={j}
                        onClick={() => ask(v, "/checkpoint", { choice: j })}
                      >
                        {v}
                      </button>
                    ))}
                  </>
                )}
                {r.correct !== undefined && (
                  <b>{r.correct ? "Correct" : "Try again"}</b>
                )}
              </div>
            ))}
          </div>
          <div className="line">
            <input
              placeholder="Ask for a hint, steps or related practice"
              aria-label="Follow-up question"
              value={question}
              maxLength={240}
              onChange={(e) => type(e.target.value)}
            />
            <button
              disabled={busy || !question.trim()}
              onClick={() => ask(question, "/ask", { question })}
            >
              {busy ? "Checking…" : "Ask"}
            </button>
          </div>
          {error && <p role="alert">{error}</p>}
          <Scratch
            rid={rid}
            transcript={chat
              .map(({ q, r }) => q + "\n" + content(r))
              .join("\n")}
          />
        </div>
      )}
    </section>
  );
}
export function Scratch({
  rid,
  transcript,
  excerpt,
  clearExcerpt,
}: {
  rid: string;
  transcript: string;
  excerpt?: string;
  clearExcerpt?: () => void;
}) {
  const path = "papers/" + rid;
  const { data, error } = useData<Paper>(path);
  const [edit, set] = useState<Paper>(),
    [status, show] = useState("");
  const drawing = useRef(false);
  const p = edit || data;
  useEffect(() => {
    if (!excerpt || !p) return;
    if (p.note.length + 1 + excerpt.length > 4000)
      show("Note is too long. Shorten it before copying.");
    else {
      set({ ...p, note: [p.note, excerpt].filter(Boolean).join("\n") });
      show("Copied. Save notes & work to keep it.");
    }
    clearExcerpt?.();
  }, [excerpt, data]);
  if (!p) return <Feedback error={error} />;
  function draw(e: React.PointerEvent<SVGSVGElement>, first = false) {
    if (!p || !drawing.current) return;
    const b = e.currentTarget.getBoundingClientRect(),
      clamp = (n: number) => Math.min(1, Math.max(0, n));
    const xy = [
      clamp((e.clientX - b.left) / b.width),
      clamp((e.clientY - b.top) / b.height),
    ];
    set((v) => {
      const current = v || p,
        lines = current.strokes;
      if ((first && lines.length >= 200) || lines.flat().length >= 5000)
        return current;
      return {
        ...current,
        strokes: first
          ? [...lines, [xy]]
          : [...lines.slice(0, -1), [...(lines.at(-1) || []), xy]],
      };
    });
    show("");
  }
  return (
    <>
      <label>
        My notes
        <textarea
          maxLength={4000}
          value={p.note}
          onChange={(e) => {
            set({ ...p, note: e.target.value });
            show("");
          }}
        />
      </label>
      <svg
        className="scratch"
        viewBox="0 0 500 200"
        preserveAspectRatio="none"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          drawing.current = true;
          draw(e, true);
        }}
        onPointerMove={(e) => draw(e)}
        onLostPointerCapture={() => (drawing.current = false)}
      >
        {p.strokes.map((line, i) => (
          <polyline
            key={i}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            points={line
              .map(([x, y]) => [500 * x, 200 * y].join(","))
              .join(" ")}
          />
        ))}
      </svg>
      <div className="line">
        <button
          onClick={() => {
            set({ ...p, strokes: p.strokes.slice(0, -1) });
            show("");
          }}
        >
          Undo stroke
        </button>
        {transcript && (
          <button
            disabled={p.note.length + transcript.length >= 4000}
            onClick={() => {
              set({ ...p, note: p.note + "\n" + transcript });
              show("Save to keep this conversation.");
            }}
          >
            Copy chat to notes
          </button>
        )}
        <button
          disabled={status === "Saving…"}
          onClick={async () => {
            show("Saving…");
            try {
              const next = await api<Paper>(path, "PUT", p);
              set((v) =>
                v && v !== p ? { ...v, version: next.version } : next,
              );
              show("Notes saved");
            } catch (e) {
              show((e as Error).message);
            }
          }}
        >
          Save notes & work
        </button>
      </div>
      <p role="status">{status}</p>
    </>
  );
}
