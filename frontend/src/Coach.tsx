import { useState, useEffect, useRef } from "react";
import { BookOpen, Sparkles, ArrowRight, Clock3 } from "lucide-react";
import { api, Failure, useData } from "./api";
import { PageHead } from "./Workspace";
import buddy from "./study-star.svg";
import "./coach.css";
type Topic = { topic: string; subject: string; chapter: string; chapterId: string; aliases: string[] };
type Caps = { catalog?: Topic[]; topics: string[]; external_generation: boolean; saved_chats?: boolean };
type Thread = { chat_id: string; version: number };
type Chat = Thread & { turns: { question: string; reply: Reply }[] };
type Saved = { items: (Thread & { topic: string; count: number })[] };
type Reply = {
  chat_id?: string;
  version?: number;
  message: string;
  action: string;
  subject?: string;
  chapter?: string;
  chapterId?: string;
  resume_id?: string;
  tip?: string;
  preview?: {
    token: string;
    count: number;
    reviews: number;
    minutes: number;
    chapterId: string | null;
    reason: string;
  };
  lesson?: {
    topic: string;
    explanation: string;
    example: string;
    check: string;
    answer: string;
    evidence_id: string;
  };
  references?: { evidence: { id: string; text: string; source: string }[] };
  tutor?: {
    status: string;
    steps?: { id: string; quote: string; explanation: string }[];
    retry_seconds?: number;
  };
  suggestions?: string[];
  refreshers?: { question: string; topic: string }[];
  total?: { correct: number; wrong: number; skipped: number };
  score?: number;
  maximum?: number;
  due_checks?: number;
  upcoming_checks?: number;
  mistakes?: { rid: string; chapterId?: string; chapter?: string; reason?: string; tip?: string }[];
  skipped_ids?: string[];
  next_review?: { chapter: string; state: string; child?: string };
};
function Login() {
  return (
    <section>
      <h2>Keep your practice connected</h2>
      <p>
        Sign in for study cards, session planning and feedback on your own
        attempts. Worked examples are available to guests.
      </p>
      <a
        className="go"
        href="#account"
        onClick={() =>
          sessionStorage.setItem("returnTo", location.hash.slice(1))
        }
      >
        Sign in <ArrowRight />
      </a>
    </section>
  );
}
export default function Coach({
  signed,
  error,
  feedback,
  reviewChapter,
}: {
  reviewChapter?: string;
  signed?: boolean;
  error?: string;
  feedback?: string;
}) {
  const { data: caps, error: unavailable } = useData<Caps>(
    "assistant/capabilities",
  );
  return (
    <div className="coach">
      <PageHead
        section="Study mentor"
        label="Worked examples"
        href="#assistant"
        icon={<BookOpen />}
      />
      <main>
        <div className="coachHead">
          <div>
            <h1>
              {feedback ? "Session feedback" : "Study mentor"}
              <span>✦</span>
            </h1>
            <p>
              {feedback
                ? "Review your attempt and decide what to practise next."
                : "Explore a concept or plan your next practice session."}
            </p>
          </div>
          <img src={buddy} alt="" />
        </div>
        {error ? (
          <p role="alert">{error}</p>
        ) : signed === false ? (
          <Login />
        ) : unavailable ? (
          <section>
            Study cards are unavailable.{" "}
            <a href="#assistant">Open worked examples</a>
          </section>
        ) : signed && caps ? (
          <Desk caps={caps} feedback={feedback} reviewChapter={reviewChapter} />
        ) : (
          <p role="status">Opening your study space…</p>
        )}
      </main>
    </div>
  );
}
function Desk({ caps, feedback, reviewChapter }: { caps: Caps; feedback?: string; reviewChapter?: string }) {
  const chapterFilter = caps.catalog?.find((c) => c.chapterId === reviewChapter)?.chapter;
  const [filter, search] = useState("");
  const [subjectFilter, filterSubject] = useState("");
  const [review, filterChapter] = useState(chapterFilter);
  const normalize = (s: string) => s.toLowerCase().replace(/[’']/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  const names = normalize(filter).split(" ").filter(Boolean);
  const topics = caps.catalog?.filter((c) => {
    if ((review && review !== c.chapter) || (subjectFilter && c.subject !== subjectFilter)) return false;
    const description = normalize([c.subject, c.chapter, c.topic, ...c.aliases].join(" "));
    return names.every((n) => description.includes(n));
  }).sort((a, b) => a.topic.localeCompare(b.topic));
  const [keep, remember] = useState(false);
  const [active, select] = useState<Thread>();
  const [reading, read] = useState<Chat>();
  const [showSaved, browse] = useState(false);
  const [historyError, showError] = useState("");
  const saved = useData<Saved>(caps.saved_chats && showSaved && !feedback ? "assistant/chats" : "");
  const [question, ask] = useState(""),
    [plan, planning] = useState(false),
    [minutes, time] = useState(25),
    [subject, scope] = useState(""),
    [generate, opt] = useState(false);
  const [reply, set] = useState<Reply>(),
    [busy, pending] = useState(false),
    [failure, fail] = useState<Failure>(),
    [wait, delay] = useState(0);
  const key = useRef(""),
    ctrl = useRef<AbortController | null>(null),
    panel = useRef<HTMLElement>(null);
  async function send(action: "ask" | "start" | "preview" = "ask", topicQuestion?: string) {
    if (wait || ctrl.current) return;
    const c = new AbortController();
    ctrl.current = c;
    pending(true);
    fail(undefined);
    try {
      if (action === "preview" && reply?.chapterId) {
        const preview = await api<NonNullable<Reply["preview"]>>(
          "dashboard/preview", "POST", { chapterId: reply.chapterId, minutes }, c.signal,
        );
        if (!c.signal.aborted) {
          key.current = crypto.randomUUID();
          set({ ...reply, preview });
          requestAnimationFrame(() => panel.current?.querySelector(".lessonPlan")?.scrollIntoView({block: "nearest"}));
        }
        return;
      }
      if (action === "start" && reply?.preview) {
        const { token, minutes, chapterId } = reply.preview;
        const r = await api<{ attempt_id: string }>(
          "dashboard/start",
          "POST",
          { token, minutes, chapterId, requestId: key.current },
          c.signal,
        );
        if (!c.signal.aborted)
          location.hash = "attempt/" + encodeURIComponent(r.attempt_id);
        return;
      }
      set(undefined);
      const r = feedback
        ? await api<Reply>(
            "assistant/mentor/feedback/" + encodeURIComponent(feedback),
            "GET",
            undefined,
            c.signal,
          )
        : await api<Reply>(
            "assistant/mentor" + (plan && !topicQuestion ? "/next" : ""),
            "POST",
            plan && !topicQuestion
              ? { minutes, subject: subject || undefined }
              : {
                  question: topicQuestion ?? question.trim(),
                  generate_from_card: !topicQuestion && generate,
                  ...(caps.saved_chats && keep ? { save_chat: true, ...active } : {}),
                },
            c.signal,
          );
      if (c.signal.aborted) return;
      key.current = crypto.randomUUID();
      set(r);
      if (r.chat_id && r.version) {
        select({ chat_id: r.chat_id, version: r.version });
        read(undefined);
        if (showSaved) saved.retry();
      }
      delay(r.tutor?.retry_seconds || 0);
      if (!feedback && innerWidth < 800)
        requestAnimationFrame(() =>
          panel.current?.scrollIntoView({ block: "start" }),
        );
    } catch (e) {
      if (!c.signal.aborted) {
        const err =
          e instanceof Failure
            ? e
            : new Failure(0, "Connection lost. Try again.");
        fail(err);
        delay(err.retryAfter);
      }
    } finally {
      if (ctrl.current === c) {
        ctrl.current = null;
        pending(false);
      }
    }
  }
  useEffect(() => {
    if (feedback) void send();
    return () => {
      ctrl.current?.abort();
      ctrl.current = null;
    };
  }, [feedback]);
  useEffect(() => {
    if (!wait) return;
    const timer = setTimeout(() => delay((v) => Math.max(0, v - 1)), 1000);
    return () => clearTimeout(timer);
  }, [wait]);
  async function manageChat(thread: Thread, remove = false) {
    if (ctrl.current || busy) return;
    if (remove && !window.confirm("Delete this saved chat from your account?")) return;
    const c = new AbortController();
    ctrl.current = c;
    pending(true);
    showError("");
    try {
      const path = "assistant/chats/" + encodeURIComponent(thread.chat_id);
      if (remove) {
        await api(path + "?version=" + thread.version, "DELETE", undefined, c.signal);
        if (active?.chat_id === thread.chat_id || reading?.chat_id === thread.chat_id) resetChat();
        saved.retry();
      } else {
        const chat = await api<Chat>(path, "GET", undefined, c.signal);
        if (c.signal.aborted) return;
        read(chat);
        select({ chat_id: chat.chat_id, version: chat.version });
        remember(false);
        opt(false);
        ask("");
        fail(undefined);
        set(chat.turns[chat.turns.length - 1]?.reply);
      }
    } catch (e) {
      if (!c.signal.aborted) showError((e as Error).message);
    } finally {
      if (ctrl.current === c) {
        ctrl.current = null;
        pending(false);
      }
    }
  }
  function resetChat() {
    select(undefined);
    read(undefined);
    remember(false);
    opt(false);
    set(undefined);
    ask("");
    showError("");
    fail(undefined);
  }
  function choose(q: string) {
    if (busy || wait) return;
    planning(false);
    ask(q);
    opt(false);
    read(undefined);
    void send("ask", q);
  }
  const r = reply,
    l = r?.lesson,
    p = r?.preview,
    t = r?.tutor,
    source = (id: string) => r?.references?.evidence.find((x) => x.id === id);
  const steps = t?.steps?.filter(
    (s) => s.quote && source(s.id)?.text.includes(s.quote),
  );
  const next = r?.resume_id || r?.next_review?.child;
  const nav: Record<string, [string, string]> = {
    tag_mistake: ["mistakes", "Classify a mistake"],
    review: ["mistakes", "Review mistakes"],
    start_revision: ["revision", "Open revision"],
    resume_revision: ["revision", "Resume revision"],
    open_performance: ["performance", "See performance"],
    choose_chapter: ["library", "Choose a chapter"],
    plan: ["coach", "Plan another session"],
  };
  const link = r && nav[r.action];
  if (failure?.status === 401) return <Login />;
  return (
    <div className={feedback ? "" : "desk"}>
      {!feedback && (
        <section>
          <div className="switcher">
            {["Ask a concept", "Plan a session"].map((v, i) => (
              <button
                key={v}
                disabled={busy}
                aria-pressed={plan === !!i}
                onClick={() => {
                  planning(!!i);
                  set(undefined);
                  fail(undefined);
                  opt(false);
                }}
              >
                {v}
              </button>
            ))}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void send();
            }}
          >
            <fieldset disabled={busy}>
              {plan ? (
                <>
                  <label>
                    Subject
                    <select
                      value={subject}
                      onChange={(e) => {
                        scope(e.target.value);
                        set(undefined);
                      }}
                    >
                      <option value="">Any subject</option>
                      {["Physics", "Chemistry", "Mathematics"].map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Time available · {minutes} min
                    <input
                      type="range"
                      min="10"
                      max="60"
                      step="5"
                      value={minutes}
                      onChange={(e) => {
                        time(+e.target.value);
                        set(undefined);
                      }}
                    />
                  </label>
                </>
              ) : (
                <>
                  <label>
                    What would you like to understand?
                    <input
                      required
                      maxLength={600}
                      placeholder="Explain inertia"
                      value={question}
                      onChange={(e) => ask(e.target.value)}
                    />
                  </label>
                  <details className="lessonBrowser" open={review ? true : undefined}>
                    <summary>Browse {caps.topics.length} topics</summary>
                    {topics && (
                      <>
                        {review && <button type="button" onClick={() => filterChapter(undefined)}>
                          {review} · Clear chapter ×
                        </button>}
                        <label>
                          Find a lesson
                          <input type="search" value={filter} placeholder="Topic or chapter" maxLength={100}
                            onKeyDown={(e) => { if (e.key === "Enter") e.preventDefault(); }}
                            onChange={(e) => search(e.target.value)} />
                        </label>
                        <label>
                          Filter by subject
                          <select value={subjectFilter} onChange={(e) => { filterSubject(e.target.value); filterChapter(undefined); }}>
                            <option value="">All subjects</option>
                            {["Physics", "Chemistry", "Mathematics"].map((s) => <option key={s}>{s}</option>)}
                          </select>
                        </label>
                        <small role="status">{topics.length === 0 ? "No lessons found. Try a different topic."
                          : topics.length + (topics.length === 1 ? " lesson" : " lessons") + " · Choose one to open it without Groq."}</small>
                      </>
                    )}
                    <div className="topics">
                      {(topics?.map((c) => c.topic) ?? caps.topics).map((v) => (
                        <button
                          type="button"
                          key={v}
                          disabled={!!wait}
                          onClick={(e) => {
                            e.currentTarget.closest("details")!.open = false;
                            choose("Explain " + v);
                          }}
                        >
                          {v}
                        </button>
                      ))}
                    </div>
                  </details>
                  {caps.saved_chats && (
                    <div className="consent">
                      <label>
                        <input type="checkbox" checked={keep} onChange={(e) => remember(e.target.checked)} />
                        {active ? "Add to this saved chat" : "Save concept chat"}
                      </label>
                      <small>Keep up to 12 questions and replies per chat in your account. Leave personal details out.</small>
                    </div>
                  )}
                  {caps.external_generation && (
                    <div className="consent">
                      <label>
                        <input
                          type="checkbox"
                          checked={generate}
                          onChange={(e) => opt(e.target.checked)}
                        />{" "}
                        Generate with Groq
                      </label>
                      <small>
                        Only the matched topic and original lesson go to Groq.
                        Your wording, profile, history and answers stay out of
                        the request.
                      </small>
                    </div>
                  )}
                </>
              )}
              <button
                className="go"
                disabled={!!wait || (!plan && !question.trim())}
              >
                {busy
                  ? "Working…"
                  : plan
                    ? "Suggest a session"
                    : "Explain concept"}
                <ArrowRight />
              </button>
            </fieldset>
          </form>
          {caps.saved_chats && !plan && (
            <div className="chatShelf">
              {active && <small role="status">Saved chat · {active.version} {active.version === 1 ? "turn" : "turns"}</small>}
              <div>
                <button type="button" disabled={busy} onClick={() => browse(!showSaved)} aria-expanded={showSaved}>Saved chats</button>
                {active && <button type="button" disabled={busy} onClick={resetChat}>New chat</button>}
              </div>
              {showSaved && (
                <>
                  {!!(historyError || saved.error) && <p role="alert">{historyError || saved.error} <button onClick={saved.retry}>Refresh</button></p>}
                  {!saved.data && !saved.error && <small>Loading saved chats…</small>}
                  {saved.data?.items.length === 0 && <small>No saved chats yet.</small>}
                  {saved.data?.items.map((chat) => (
                    <div key={chat.chat_id}>
                      <button disabled={busy} onClick={() => manageChat(chat)}>{chat.topic} · {chat.count}</button>
                      <button disabled={busy} aria-label={"Delete chat about " + chat.topic} onClick={() => manageChat(chat, true)}>Delete</button>
                    </div>
                  ))}
                  {reading && <details>
                    <summary>Read saved questions</summary>
                    {reading.turns.map((entry,i) => (
                      <button key={i} disabled={busy} onClick={() => { set(entry.reply); ask(entry.question); opt(false); }}>{entry.question}</button>
                    ))}
                  </details>}
                </>
              )}
            </div>
          )}
          <small>
            {caps.saved_chats ? "Only selected concept chats are saved. " : "Chats aren’t saved. "}
            Planning and feedback use your JEE Sense activity.
          </small>
        </section>
      )}
      <section ref={panel} aria-live="polite">
        {wait > 0 && <p>Try again in {wait} seconds.</p>}
        {failure && (
          <div role="alert">
            <p>
              {failure.status === 422
                ? "Check the question or session options and try again."
                : failure.message}
            </p>
            {failure.requestId && (
              <small>Request ID · {failure.requestId}</small>
            )}
            {failure.status === 409 ? (
              <a href="#history">Check unfinished sessions →</a>
            ) : (
              feedback && (
                <button disabled={!!wait || busy} onClick={() => send()}>
                  Retry
                </button>
              )
            )}
          </div>
        )}
        {busy && <p>Checking your study materials…</p>}
        {!r && !failure && !busy && !feedback && (
          <>
            <div className="tag">
              {plan ? <Clock3 /> : <Sparkles />}
              {plan ? "Your next session" : "Start with a study card"}
            </div>
            <h2>
              {plan ? "How much time do you have?" : "Try a quick question"}
            </h2>
            <p>
              {plan
                ? "Choose a subject and a time budget. Review the recommendation before you start."
                : "Pick a topic to see an example and test yourself before revealing the answer."}
            </p>
            {!plan &&
              [caps.topics[0], caps.topics[5], caps.topics[10]]
                .filter(Boolean)
                .map((v) => (
                  <button
                    key={v}
                    className="prompt"
                    onClick={() => choose("Explain " + v)}
                  >
                    Explain {v}
                    <ArrowRight />
                  </button>
                ))}
          </>
        )}
        {r && (
          <>
            {r.total && (
              <>
                <div className="tag">
                  Score · {r.score} / {r.maximum}
                </div>
                <h2>
                  {r.total.correct} correct · {r.total.wrong} incorrect ·{" "}
                  {r.total.skipped} skipped
                </h2>
                <p>
                  {r.due_checks} reviews due · {r.upcoming_checks} upcoming
                </p>
              </>
            )}
            {l && source(l.evidence_id) ? (
              <>
                <div className="tag">
                  {source(l.evidence_id)?.source} · {r.subject}
                </div>
                <h2>{l.topic}</h2>
                {r.chapter && <small>{r.chapter}</small>}
                <p>{l.explanation}</p>
                <aside>
                  <b>Example</b>
                  <p>{l.example}</p>
                </aside>
                <h3>Check yourself</h3>
                <p>{l.check}</p>
                <details key={l.evidence_id}>
                  <summary>Show answer</summary>
                  <p>{l.answer}</p>
                </details>
                {caps.saved_chats && r.chapterId && !p && (
                  <button className="lessonPractice" type="button" disabled={busy || !!wait}
                    onClick={() => send("preview")}>
                    Preview chapter practice <ArrowRight />
                  </button>
                )}
                {t &&
                  (t.status === "generated" &&
                  steps?.length &&
                  steps.length === t.steps?.length ? (
                    <>
                      <h3>AI-generated · unverified</h3>
                      {steps.map((s, i) => (
                        <aside key={i}>
                          <p>{s.explanation}</p>
                          <small>
                            {source(s.id)?.source} · “{s.quote}”
                          </small>
                        </aside>
                      ))}
                    </>
                  ) : (
                    <small>
                      Extra explanation unavailable. The original card is shown
                      above.
                    </small>
                  ))}
              </>
            ) : (
              <p>
                {l
                  ? "Couldn’t match the lesson to a source. Choose another topic."
                  : r.message}
              </p>
            )}
            {r.tip && <p>{r.tip}</p>}
            {r.suggestions?.map((v) => (
              <button key={v} disabled={busy || !!wait} onClick={() => choose("Explain " + v)}>
                {v}
              </button>
            ))}
            {r.refreshers?.map((v) => (
              <button key={v.topic} onClick={() => choose(v.question)}>
                {v.topic}
              </button>
            ))}
            {r.next_review && (
              <p>
                Next review · {r.next_review.chapter} · {r.next_review.state}
              </p>
            )}
            {p && (
              <aside className="lessonPlan">
                <h3>{r.chapter || r.subject || "Personal practice"}</h3>
                <p>
                  {p.count} questions · {p.reviews} reviews · {p.minutes} min
                </p>
                <p>{p.reason}</p>
                <button
                  className="go"
                  disabled={busy || !!wait || !p.count}
                  onClick={() => send("start")}
                >
                  Start session <ArrowRight />
                </button>
              </aside>
            )}
            {next ? (
              <a className="go" href={"#attempt/" + next}>
                Resume session →
              </a>
            ) : (
              link && (
                <a className="go" href={"#" + link[0]}>
                  {link[1]} →
                </a>
              )
            )}
            {feedback && (
              <>
                {r.mistakes?.map((m, i) => (
                  <aside key={m.rid}>
                    <a href={"#attempt/" + feedback + "/" + m.rid}>
                      {m.chapter || "Mistake " + (i + 1)} ↗
                    </a>
                    <p>
                      {m.reason || "Add a reason in your mistake notebook."}
                    </p>
                    {m.tip}
                    {m.chapterId && <p><a href={"#coach/review/" + m.chapterId}>Review chapter concepts →</a></p>}
                  </aside>
                ))}
                {r.skipped_ids?.map((v, i) => (
                  <a
                    className="prompt"
                    key={v}
                    href={"#attempt/" + feedback + "/" + v}
                  >
                    Skipped question {i + 1} ↗
                  </a>
                ))}
                <p>
                  <a href={"#attempt/" + feedback}>Back to results</a> ·{" "}
                  <a href="#coach">Study mentor</a>
                </p>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}
