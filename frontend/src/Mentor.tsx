import { useRef, useState, useEffect } from "react";
import {
  BookOpen,
  Lightbulb,
  ArrowUp,
  Plus,
  Bookmark,
  MessageCircle,
  MessagesSquare,
  PencilLine,
  CircleHelp,
  Sparkles,
} from "lucide-react";
import { api, useData, Attempt, originalPreview } from "./api";
import { Evidence, type Reply as SearchResult } from "./Assistant";
import { Design } from "./Design";
import { lessons, Flight, Rich } from "./senseLesson";
import layout from "./senseLayout.css?raw";
import { X, Check, Undo2 } from "lucide-react";
import { Scratch, Reply, content } from "./Tutor";
import { Crop, Feedback, Start } from "./common";
import { useStudent, Brand } from "./Workspace";
import buddy from "./study-star.svg";
type Thread = {
  title: string;
  subject: string;
  link: string;
  messages: { q: string; r: Reply }[];
};
const threads = new Map<string, Thread>();
type Saved = {
  items: {
    record_id: string;
    subject: string;
    note: string;
    question_number: number;
  }[];
  total: number;
};
function Notes() {
  const [offset, set] = useState(0);
  const { data, error } = useData<Saved>(
    "papers?bookmarked=false&limit=10&offset=" + offset,
  );
  if (!data) return <Feedback error={error} />;
  return (
    <>
      {!data.items.length && <p>Save a note from a question to see it here.</p>}
      {data.items.map((x) => (
        <section key={x.record_id} className="savedNote">
          <b>
            {x.subject} · Q{x.question_number}
          </b>
          <p>{x.note || "Bookmarked or annotated question"}</p>
          <Crop
            label="Original question"
            path={"library/" + x.record_id + "/image"}
          />
          <Start url="practice" body={{ ids: [x.record_id] }}>
            Practise again
          </Start>
        </section>
      ))}
      <button disabled={!offset} onClick={() => set(offset - 10)}>
        Previous
      </button>
      <button
        disabled={offset + 10 >= data.total}
        onClick={() => set(offset + 10)}
      >
        Next
      </button>
    </>
  );
}
function Choose() {
  const history = useData<{
    items: {
      attempt_id: string;
      mode: string;
      total: number;
      status: string;
      updated: string;
    }[];
  }>("history?limit=20");
  const [token, set] = useState("");
  return (
    <>
      <a className="btn" href="#library">
        Find a new question
      </a>
      {token ? (
        <>
          <button onClick={() => set("")}>← Sessions</button>
          <Questions token={token} />
        </>
      ) : (
        history.data?.items
          .filter((x) => x.mode !== "exam" || x.status === "completed")
          .map((item) => (
            <button
              className="outline"
              key={item.attempt_id}
              onClick={() => set(item.attempt_id)}
            >
              {item.mode} · {item.updated.slice(0, 16)} · {item.total} questions
            </button>
          ))
      )}
      {!history.data && <Feedback error={history.error} />}
    </>
  );
}
function Questions({ token }: { token: string }) {
  const { data, error } = useData<Attempt>("attempt/" + token);
  return !data ? (
    <Feedback error={error} />
  ) : (
    <>
      {data.questions.map((q, i) => (
        <a
          className="pickOne"
          key={q.record_id}
          href={
            "#assistant/" +
            token +
            "/" +
            q.record_id +
            (data.result ? "/review" : "")
          }
        >
          {i + 1} · {q.subject} · {q.type}
        </a>
      ))}
    </>
  );
}
type Message = {
  q: string;
  answer?: string;
  quiz?: boolean;
  search?: SearchResult;
};
const lessonHistory = new Map<number, Message[]>();
const drawings = new Map<number, number[][][]>();
const bookmarks = new Map<string, string>();
function Pad({ topic }: { topic: number }) {
  const [lines, draw] = useState<number[][][]>(() => drawings.get(topic) || []);
  const pen = useRef<number | null>(null);
  function stroke(e: React.PointerEvent<SVGSVGElement>, first = false) {
    if (e.pointerId !== pen.current) return;
    const b = e.currentTarget.getBoundingClientRect();
    const point = [
      ((e.clientX - b.left) * 800) / b.width,
      ((e.clientY - b.top) * 1200) / b.height,
    ];
    draw((prev) =>
      first
        ? [...prev, [point]]
        : [...prev.slice(0, -1), [...(prev.at(-1) || []), point]],
    );
  }
  useEffect(() => {
    drawings.set(topic, lines);
  }, [lines, topic]);
  return (
    <>
      <div className="between">
        <button onClick={() => draw(lines.slice(0, -1))}>
          <Undo2 />
          Undo
        </button>
        <button onClick={() => draw([])}>Clear page</button>
      </div>
      <svg
        id="paper"
        aria-label="Scratchpad"
        viewBox="0 0 800 1200"
        preserveAspectRatio="none"
        onPointerDown={(e) => {
          if (!e.isPrimary) return;
          pen.current = e.pointerId;
          e.currentTarget.setPointerCapture(e.pointerId);
          stroke(e, true);
        }}
        onPointerMove={(e) => stroke(e)}
        onLostPointerCapture={() => (pen.current = null)}
      >
        {lines.map((l, i) => (
          <polyline
            key={i}
            points={l.map((p) => p.join(",")).join(" ")}
            fill="none"
            stroke="#103d34"
            strokeWidth="5"
            strokeLinecap="round"
          />
        ))}
      </svg>
      <p className="sub">
        Scratch work stays with this example until you reload.
      </p>
    </>
  );
}
function Sense() {
  return (
    <div className="labelRow">
      <img className="buddy" src={buddy} alt="" />
      Sense <small>AI tutor</small>
    </div>
  );
}
export function Mentor({
  id,
  rid,
  review,
}: {
  id?: string;
  rid?: string;
  review: boolean;
}) {
  const s = useStudent();
  const [pendingNote, addNote] = useState("");
  const [dialog, show] = useState(""),
    [menu, toggle] = useState(false),
    [tab, select] = useState("question");
  const modal = useRef<HTMLDialogElement>(null),
    end = useRef<HTMLDivElement>(null);
  const link = "#assistant/" + id + "/" + rid + (review ? "/review" : "");
  const [chat, send] = useState<Thread["messages"]>(
      () => threads.get(link)?.messages || [],
    ),
    [text, type] = useState(""),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const path = "attempt/" + encodeURIComponent(id || ""),
    key = encodeURIComponent(rid || "");
  const endpoint = path + "/tutor/" + key;
  const intro = useData<
    Reply & { chapter: string; paper: string; question_number: number }
  >(id && rid ? endpoint : "");
  const subject = useData<{
    items: { subject: string; study_topic: string }[];
  }>(rid ? "library?q=" + key + "&limit=1" : "");
  const item = rid ? subject.data?.items[0] : undefined;
  const title =
    item?.study_topic ||
    intro.data?.chapter ||
    "Question " + (intro.data?.question_number || "");
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (dialog) modal.current?.showModal();
    else modal.current?.close();
  }, [dialog]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [chat, busy]);
  async function ask(
    q: string,
    route = "/ask",
    body: unknown = { question: q },
  ) {
    if (!q.trim() || busy || !intro.data) return;
    const c = new AbortController();
    controller.current = c;
    const timer = setTimeout(() => c.abort(), 45000);
    wait(true);
    fail("");
    try {
      const r = await api<Reply>(
        endpoint + route,
        route.startsWith("?") ? "GET" : "POST",
        route.startsWith("?") ? undefined : body,
        c.signal,
      );
      const messages = [...chat, { q, r }];
      threads.delete(link);
      threads.set(link, {
        messages,
        title,
        subject: item?.subject || "JEE Main",
        link,
      });
      if (threads.size > 30) threads.delete(threads.keys().next().value!);
      send(messages);
      type("");
    } catch (e) {
      fail(
        c.signal.aborted
          ? "Request timed out. Try again."
          : (e as Error).message,
      );
    } finally {
      clearTimeout(timer);
      wait(false);
    }
  }
  const transcript = chat.map(({ q, r }) => q + "\n" + content(r)).join("\n");
  const live = !!(id && rid);
  const topic =
    id === "chemistry" ? 1 : id === "maths" ? 2 : id === "new" ? -1 : 0;
  const lesson = lessons[topic];
  const [messages, reply] = useState<Message[]>(
    () => lessonHistory.get(topic) || [],
  );
  const [picked, pick] = useState<number>();
  const [work, setWork] = useState(false);
  const [, redraw] = useState(0);
  const log = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const recent = Array.from(threads.values()).reverse();
  const examples = ["#assistant", "#assistant/chemistry", "#assistant/maths"];
  const dashboard = useData<{ mock?: { status: string; id?: string } }>(
    "dashboard/home",
  );
  const paused = dashboard.data?.mock?.status === "In progress";
  useEffect(() => {
    const channel = new BroadcastChannel("jee-exam");
    channel.onmessage = () => location.reload();
    return () => channel.close();
  }, []);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !modal.current?.open) {
        setWork(false);
        toggle(false);
      }
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  useEffect(() => {
    if (log.current && (chat.length || messages.length || error || busy))
      log.current.scrollTop = log.current.scrollHeight;
  }, [messages, chat, busy, error]);
  function append(m: Message) {
    const list = [...messages, m];
    lessonHistory.set(topic, list);
    reply(list);
    type("");
    fail("");
  }
  async function question(q: string) {
    if (!q.trim() || busy) return;
    setWork(false);
    if (live) return ask(q);
    if (lesson) {
      if (/quiz|test me/i.test(q))
        return append({ q, quiz: true, answer: lesson.quiz });
      if (/hint|clue/i.test(q)) return append({ q, answer: lesson.hint });
      if (
        q === lesson.extra ||
        [/lands? lower|below|lower ground/i, /water/i, /factor/i][topic].test(q)
      )
        return append({ q, answer: lesson.detail });
      if (
        /step|explain|solution|how|why|answer/i.test(q) &&
        !/weak|revision|search|find|practice/i.test(q)
      )
        return append({ q, answer: lesson.steps });
    }
    wait(true);
    fail("");
    const c = new AbortController();
    controller.current = c;
    const timer = setTimeout(() => c.abort(), 20000);
    try {
      append({
        q,
        search: await api<SearchResult>(
          "assistant",
          "POST",
          { question: q },
          c.signal,
        ),
      });
    } catch (e) {
      fail(
        c.signal.aborted
          ? "Request timed out. Try again."
          : (e as Error).message,
      );
    } finally {
      clearTimeout(timer);
      wait(false);
    }
  }
  function saveNote(q: string, a: string) {
    const key = topic + "-" + q + "-" + a;
    const saved = bookmarks.has(key);
    return (
      <div className="actions">
        <button
          className={saved ? "saved" : ""}
          aria-pressed={saved}
          onClick={() => {
            if (saved) bookmarks.delete(key);
            else
              bookmarks.set(
                key,
                [q, a.replaceAll("<br>", "\n").replace(/<[^>]+>/g, "")].join(
                  "\n",
                ),
              );
            redraw((n) => n + 1);
          }}
        >
          {saved ? <Check /> : <Bookmark />}
          {saved ? "Saved" : "Save note"}
        </button>
      </div>
    );
  }
  const user = (q: string) => (
    <div className="user">
      <div className="bubble">{q}</div>
      <span className="avatar">{s.initials}</span>
    </div>
  );
  const choose = () => {
    setWork(false);
    toggle(false);
    show("Choose a question");
  };
  const notes = () => {
    toggle(false);
    show("Saved notes");
  };
  const close = () => {
    toggle(false);
    setWork(false);
  };
  const newChat = () => {
    lessonHistory.delete(-1);
    close();
    if (topic === -1) {
      reply([]);
      type("");
      input.current?.focus();
    } else location.hash = "assistant/new";
  };
  const actions = live
    ? ["Hint", "Show steps", "Similar questions", "Quiz me"]
    : lesson
      ? ["Hint", "Show steps", lesson.extra, "Quiz me"]
      : [
          "Find questions on rotational motion",
          "Where am I weak?",
          "Plan my revision",
        ];
  if (paused)
    return (
      <div className="mentor">
        <div style={{ padding: "10vh 6%", color: "var(--jee-text)" }}>
          Study help is paused during your timed mock.{" "}
          <a href={"#attempt/" + dashboard.data?.mock?.id}>Resume mock</a>
        </div>
      </div>
    );
  if (!dashboard.data)
    return (
      <div className="mentor">
        <Feedback error={dashboard.error} />
      </div>
    );
  return (
    <div className="mentor">
      <Design style={layout} page="tutor">
        <aside className={menu ? "open" : ""}>
          <a href="#dashboard" className="brand">
            <img src="/learn/assets/home/mark.svg" alt="" />
            JEE Sense <span>AI</span>
          </a>
          <button className="yellow" onClick={newChat}>
            <Plus />
            New chat
          </button>
          <div className="label">
            {recent.length ? "Recent chats" : "Worked examples"}
          </div>
          <div id="history">
            {recent.map((t) => (
              <a
                key={t.link}
                href={t.link}
                onClick={close}
                className={"link " + (t.link === link ? "active" : "")}
              >
                <MessageCircle />
                <span>
                  {t.title}
                  <small>{t.subject}</small>
                </span>
              </a>
            ))}
            {!!recent.length && <div className="label">Worked examples</div>}
            {lessons.map((l, i) => (
              <a
                key={l.name}
                href={examples[i]}
                className={"link " + (!live && topic === i ? "active" : "")}
                onClick={close}
              >
                <MessageCircle />
                <span>
                  {l.title}
                  <small>{l.subject}</small>
                </span>
              </a>
            ))}
          </div>
          <button className="link" onClick={notes}>
            <Bookmark />
            Saved notes
          </button>
          <button
            className="link"
            onClick={() => {
              toggle(false);
              show("How to use");
            }}
          >
            <CircleHelp />
            How to use
          </button>
          <a href={s.href} className="profile row">
            <span className="avatar">{s.initials}</span>
            <span>
              {s.name}
              <small>{s.label}</small>
            </span>
          </a>
        </aside>
        <button id="veil" aria-label="Close menu" onClick={close} />
        <main>
          <header>
            <div className="row">
              <button
                className="narrow"
                aria-label="Chats and worked examples"
                title="Chats and worked examples"
                aria-expanded={menu}
                onClick={() => toggle(true)}
              >
                <MessagesSquare />
              </button>
              <h1>Study assistant</h1>
              {originalPreview && (
                <a
                  href="#coach"
                  style={{ color: "var(--jee-link)", fontWeight: 700 }}
                >
                  Mentor ↗
                </a>
              )}
            </div>
            <button className="hideMob" onClick={notes}>
              <Bookmark />
              Saved notes
            </button>
            <button className="mobile" onClick={() => setWork(true)}>
              <BookOpen />
              Question
            </button>
          </header>
          <div className="stage">
            <section id="conversation">
              <div id="log" ref={log}>
                <div id="messages" aria-live="polite">
                  {live ? (
                    !intro.data ? (
                      <Feedback error={intro.error} />
                    ) : (
                      <>
                        {!chat.length && (
                          <div className="reply">
                            <Sense />
                            <h2>{title}</h2>
                            <p>{intro.data.hint}</p>
                          </div>
                        )}
                        {chat.map(({ q, r }, i) => (
                          <div key={i}>
                            {user(q)}
                            <div className="reply">
                              <Sense />
                              {r.steps?.length ? (
                                <div className="board steps">
                                  {r.steps.map((v, j) => (
                                    <p key={j}>
                                      <b>{j + 1}</b> {v}
                                    </p>
                                  ))}
                                </div>
                              ) : (
                                <p className="answer">
                                  {content(r) ||
                                    (!r.items?.length
                                      ? "No matching guidance available."
                                      : "")}
                                </p>
                              )}
                              {r.items?.map((row, j) => (
                                <Start
                                  url="practice"
                                  key={row.record_id}
                                  body={{ ids: [row.record_id] }}
                                >
                                  Related question {j + 1}
                                </Start>
                              ))}
                              {r.checkpoint && (
                                <>
                                  <b>{r.checkpoint}</b>
                                  {r.choices?.map((v, j) => (
                                    <button
                                      className="outline"
                                      disabled={busy || (live && !intro.data)}
                                      key={j}
                                      onClick={() =>
                                        ask(v, "/checkpoint", { choice: j })
                                      }
                                    >
                                      {v}
                                    </button>
                                  ))}
                                </>
                              )}
                              {r.correct !== undefined && (
                                <b>{r.correct ? "Correct" : "Try again"}</b>
                              )}
                              <div className="actions">
                                <button
                                  onClick={() => {
                                    addNote(q + "\n" + content(r));
                                    select("scratch");
                                    setWork(true);
                                  }}
                                >
                                  <Bookmark />
                                  Copy to scratchpad
                                </button>
                              </div>
                            </div>
                          </div>
                        ))}
                      </>
                    )
                  ) : (
                    <>
                      {lesson ? (
                        <>
                          {user(lesson.ask)}
                          <div className="reply">
                            <Sense />
                            <p>
                              <Rich value={lesson.lead} />
                            </p>
                            {topic === 0 && <Flight />}
                            <p>
                              <Rich value={lesson.end} />
                            </p>
                            {saveNote(
                              lesson.ask,
                              lesson.lead + " " + lesson.end,
                            )}
                          </div>
                        </>
                      ) : (
                        !messages.length && (
                          <div className="reply">
                            <Sense />
                            <p>
                              Choose a question from your practice sessions,
                              search a topic or ask for your revision plan.
                            </p>
                            <button className="outline" onClick={choose}>
                              Choose a question
                            </button>
                          </div>
                        )
                      )}
                      {messages.map((m, i) => (
                        <div key={i}>
                          {user(m.q)}
                          <div className="reply">
                            <Sense />
                            {m.search ? (
                              <Evidence r={m.search} />
                            ) : (
                              <>
                                <p>
                                  <Rich value={m.answer || ""} />
                                </p>
                                {m.quiz && (
                                  <div className="prompt">
                                    {lesson.choices.map((v, j) => (
                                      <button
                                        key={j}
                                        onClick={() =>
                                          append({
                                            q: v,
                                            answer:
                                              (j === lesson.key
                                                ? "Correct. "
                                                : "The answer is " +
                                                  lesson.choices[lesson.key] +
                                                  ". ") + lesson.solution,
                                          })
                                        }
                                      >
                                        {v}
                                      </button>
                                    ))}
                                  </div>
                                )}
                                {m.answer && saveNote(m.q, m.answer)}
                              </>
                            )}
                          </div>
                        </div>
                      ))}
                    </>
                  )}
                  {busy && <p>Checking…</p>}
                  {error && <p role="alert">{error}</p>}
                  <div ref={end} />
                </div>
              </div>
              <div className="compose">
                <div className="dock">
                  <div className="prompt">
                    {actions.map((v, i) => (
                      <button
                        disabled={busy || (live && !intro.data)}
                        key={v}
                        onClick={() =>
                          live
                            ? ask(
                                v,
                                i === 0
                                  ? "?stage=hint"
                                  : i === 1
                                    ? "?stage=steps"
                                    : "/ask",
                                { question: v },
                              )
                            : question(v)
                        }
                      >
                        {i === 0 && <Lightbulb />}
                        {v}
                      </button>
                    ))}
                  </div>
                  <form
                    className="entry"
                    onSubmit={(e) => {
                      e.preventDefault();
                      question(text.trim());
                    }}
                  >
                    <textarea
                      ref={input}
                      aria-label="Follow-up question"
                      placeholder={
                        topic === -1
                          ? "Search questions or ask about your progress…"
                          : "Ask Sense a follow-up…"
                      }
                      rows={1}
                      maxLength={240}
                      value={text}
                      onChange={(e) => type(e.target.value)}
                      onKeyDown={(e) => {
                        if (
                          e.key === "Enter" &&
                          !e.shiftKey &&
                          !e.nativeEvent.isComposing
                        ) {
                          e.preventDefault();
                          question(text.trim());
                        }
                      }}
                    />
                    <button
                      id="send"
                      disabled={busy || !text.trim() || (live && !intro.data)}
                      aria-label="Send"
                    >
                      <ArrowUp />
                    </button>
                  </form>
                  <div className="sub">
                    {live
                      ? "Question guidance · Save notes to keep them after reload"
                      : lesson
                        ? "Worked example · Unscored"
                        : "Search your question bank or ask for revision help"}
                  </div>
                </div>
              </div>
            </section>
            <section id="work" className={work ? "open" : ""}>
              <div className="mobile between">
                <strong>Workspace</strong>
                <button onClick={close} aria-label="Close workspace">
                  <X />
                </button>
              </div>
              <div className="tabs">
                <button
                  className={tab === "question" ? "active" : ""}
                  aria-pressed={tab === "question"}
                  onClick={() => select("question")}
                >
                  <BookOpen />
                  Question
                </button>
                <button
                  className={tab === "scratch" ? "active" : ""}
                  aria-pressed={tab === "scratch"}
                  onClick={() => select("scratch")}
                >
                  <PencilLine />
                  Scratchpad
                </button>
              </div>
              <div id="question" hidden={tab !== "question"}>
                <div className="card">
                  <div className="between">
                    <span className="tag">
                      {live
                        ? item?.subject || "JEE Main"
                        : lesson?.subject || "JEE Main"}
                    </span>
                    <button onClick={choose}>Change</button>
                  </div>
                  {live && intro.data ? (
                    <>
                      <h2>{title}</h2>
                      <Crop path={path + "/image/" + key} label={title} />
                      <button
                        className="outline"
                        onClick={() => {
                          close();
                          ask(
                            "Explain this question",
                            review ? "?stage=solution" : "?stage=steps",
                          );
                        }}
                      >
                        <Sparkles />
                        Explain this question
                      </button>
                      <a
                        className="back"
                        href={"#attempt/" + id + (review ? "/" + rid : "")}
                      >
                        Back to session
                      </a>
                    </>
                  ) : !live && lesson ? (
                    <>
                      <h2>{lesson.name}</h2>
                      <p>{lesson.question}</p>
                      <div className="options">
                        {lesson.opts.map((v, i) => (
                          <button
                            key={v}
                            aria-pressed={picked === i}
                            className={
                              picked === i
                                ? i === lesson.answer
                                  ? "right"
                                  : "wrong"
                                : ""
                            }
                            onClick={() => pick(i)}
                          >
                            <i>{"ABCD"[i]}</i>
                            {v}
                          </button>
                        ))}
                      </div>
                      <div id="feedback" role="status">
                        {picked !== undefined &&
                          (picked === lesson.answer
                            ? "Correct. " + lesson.why
                            : "Try again. " + lesson.hint)}
                      </div>
                      <button
                        className="outline"
                        onClick={() => {
                          close();
                          question("Explain this question");
                        }}
                      >
                        <Sparkles />
                        Explain this question
                      </button>
                    </>
                  ) : (
                    <button className="outline" onClick={choose}>
                      Choose a question
                    </button>
                  )}
                </div>
                <div className="remember">
                  <div className="row">
                    <Lightbulb />
                    Remember
                  </div>
                  <p>
                    {live
                      ? intro.data?.hint
                      : lesson?.note ||
                        "Open a practice question to get hints and a concept check."}
                  </p>
                </div>
              </div>
              <div id="scratch" hidden={tab !== "scratch"}>
                {live && intro.data ? (
                  <Scratch
                    rid={key}
                    transcript={transcript}
                    excerpt={pendingNote}
                    clearExcerpt={() => addNote("")}
                  />
                ) : (
                  <Pad topic={topic} />
                )}
              </div>
            </section>
          </div>
        </main>
        <dialog
          ref={modal}
          aria-labelledby="noteTitle"
          onClose={() => show("")}
        >
          <div className="between">
            <h2 id="noteTitle">{dialog}</h2>
            <button aria-label="Close" onClick={() => show("")}>
              <X />
            </button>
          </div>
          {dialog === "Saved notes" ? (
            <>
              {!!bookmarks.size && (
                <>
                  <p>Examples saved for this visit</p>
                  {Array.from(bookmarks).map(([k, a]) => (
                    <div className="card answer" key={k}>
                      {a}
                      <button
                        onClick={() => {
                          bookmarks.delete(k);
                          redraw((n) => n + 1);
                        }}
                      >
                        Remove
                      </button>
                    </div>
                  ))}
                </>
              )}
              <h3>Practice notes</h3>
              <Notes />
            </>
          ) : dialog === "Choose a question" ? (
            <>
              {lessons.map((l, i) => (
                <a
                  key={l.name}
                  className="pickOne"
                  href={examples[i]}
                  onClick={() => show("")}
                >
                  {l.title} · {l.subject}
                </a>
              ))}
              <Choose />
            </>
          ) : (
            <p>
              Try the worked examples, play the trajectory or choose a real
              question using Change. New chat searches the question bank and
              your study history. Examples are unscored and their notes last for
              this visit. Use Save notes &amp; work in a practice scratchpad for
              permanent notes.
            </p>
          )}
        </dialog>
      </Design>
    </div>
  );
}
