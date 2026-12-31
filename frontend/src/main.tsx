import { currentTheme, syncLanding } from "./appearance";
import { useLayoutEffect, useContext } from "react";
import { RouteBoundary } from "./RouteBoundary";
const Coach = lazy(() => import("./Coach"));
import { lazy, Suspense } from "react";
import { navigate } from "./navigation";
const Notebook = lazy(() => import("./Notebook"));
const Settings = lazy(() => import("./profile/Settings"));
const Setup = lazy(() =>
  import("./onboarding/Setup").then((m) => ({ default: m.Setup })),
);
const Mentor = lazy(() =>
  import("./Mentor").then((m) => ({ default: m.Mentor })),
);
import { Workspace, PageHead, StudentContext } from "./Workspace";
import "./results.css";
import "./mentor.css";
const SelectedDashboard = lazy(() => import("./dashboard/SelectedDashboard"));
import projector from "./history-projector.svg";
import { source } from "./questionSource";
const Explorer = lazy(() =>
  import("./Explorer").then((m) => ({ default: m.Explorer })),
);
const Launch = lazy(() =>
  import("./Design").then((m) => ({ default: m.Launch })),
);
import { Today, Security, Profile, Banner, garden, buddy } from "./Student";
import { Account, Identity } from "./Account";
import { Dashboard } from "./Dashboard";

import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Atom,
  FlaskConical,
  FunctionSquare,
  Timer,
  RotateCcw,
  Search,
  ChevronLeft,
  ChevronRight,
  Layers,
  ArrowUpRight,
  ArrowRight,
  Clock3,
} from "lucide-react";
import "@fontsource-variable/dm-sans/index.css";
import "./style.css";
import "./frame.css";
import {
  api,
  originalPreview,
  useData,
  date,
  type History,
  type Task,
  type Library,
} from "./api";
import { Start, Title, Crop, Feedback, Art } from "./common";
const Session = lazy(() =>
  import("./session").then((m) => ({ default: m.Session })),
);
import { Rail } from "./Rail";
import { Horizon } from "./Horizon";
import {
  ListOrdered,
  SlidersHorizontal,
  LayoutGrid,
  Orbit,
  Hourglass,
} from "lucide-react";
import "./studio.css";
import "./student.css";
import "./submit.css";
import "./rooms.css";
import "./folio.css";
const subjects = [
  ["", "All subjects", Layers],
  ["Mathematics", "Mathematics", FunctionSquare],
  ["Physics", "Physics", Atom],
  ["Chemistry", "Chemistry", FlaskConical],
] as const;
function Bank({ chapter }: { chapter?: string }) {
  useEffect(() => {
    function hotkey(e: KeyboardEvent) {
      if (
        e.key === "/" &&
        !e.altKey &&
        !e.ctrlKey &&
        !e.metaKey &&
        !document.querySelector("dialog[open]") &&
        !(e.target as HTMLElement)?.matches("input,textarea,select,button")
      ) {
        e.preventDefault();
        document.querySelector<HTMLInputElement>(".search input")?.focus();
      }
    }
    window.addEventListener("keydown", hotkey);
    return () => window.removeEventListener("keydown", hotkey);
  }, []);
  const [expanded, expand] = useState(false);
  const [filters, update] = useState({
    subject: "",
    year: "",
    worked: "",
    chapter: chapter || "",
    kind: "",
    q: "",
  });
  const [mode, setMode] = useState("auto");
  const [search, type] = useState(""),
    [offset, page] = useState(0);
  function filter(values: Partial<typeof filters>) {
    page(0);
    update((f) => ({ ...f, ...values }));
  }
  useEffect(() => {
    const id = setTimeout(() => {
      if (search.trim() !== filters.q) filter({ q: search.trim() });
    }, 350);
    return () => clearTimeout(id);
  }, [search, filters.q]);
  const params = new URLSearchParams({ offset: String(offset), limit: "6" });
  for (const [k, v] of Object.entries(filters)) if (v) params.set(k, v);
  const requested =
    mode === "auto" ? (/\s/.test(filters.q) ? "hybrid" : "bm25") : mode;
  if (filters.q) params.set("mode", requested);
  const { data, error } = useData<Library>("library?" + params);
  const [meta, keep] = useState<Library>();
  useEffect(() => {
    if (data) keep(data);
  }, [data]);
  const info = data || meta;
  const reset = () => {
    setMode("auto");
    type("");
    filter({ worked: "", subject: "", year: "", kind: "", chapter: "", q: "" });
  };
  return (
    <>
      <section className="landscape">
        <Horizon />
        <button
          className="sun-button"
          aria-label="Change sky and theme"
          title="Change sky and theme"
          onClick={() => window.dispatchEvent(new Event("sense-sky"))}
        />
        <div className="intro">
          <div className="kicker">
            JEE Main <i /> Paper 1
          </div>
          <h1>
            Question bank<span>.</span>
          </h1>
          <p>
            {info
              ? info.bank_total.toLocaleString() +
                " questions across " +
                info.years.length +
                " exam years"
              : "Explore past exam questions"}
          </p>
          <a className="btn primary" href="#practice">
            Start a session <ArrowUpRight />
          </a>
        </div>
      </section>
      <section
        className={
          "panel filters" +
          (expanded ? " expanded" : "") +
          (filters.q ? " searching" : "")
        }
      >
        <div className="tabs">
          {subjects.map(([key, label, Icon]) => (
            <button
              key={key}
              aria-pressed={filters.subject === key}
              onClick={() => filter({ subject: key, chapter: "" })}
            >
              <Icon />
              {label}
              <span>
                {(key
                  ? info?.subjects[key]
                  : info?.bank_total
                )?.toLocaleString()}
              </span>
            </button>
          ))}
        </div>
        <div className="filtergrid">
          <label className="search">
            <Search />
            <input
              type="search"
              aria-keyshortcuts="/"
              value={search}
              onChange={(e) => type(e.target.value)}
              maxLength={240}
              placeholder="Search a topic or question ID"
              aria-label="Search questions"
            />
            {!search && <kbd>/</kbd>}
          </label>
          <button
            className="filter-button"
            aria-expanded={expanded}
            onClick={() => expand(!expanded)}
          >
            <SlidersHorizontal />
            Filters
            {[
              filters.chapter,
              filters.year,
              filters.kind,
              filters.worked,
            ].filter(Boolean).length || ""}
          </button>
          <select
            aria-label="Chapter"
            value={filters.chapter}
            onChange={(e) => filter({ chapter: e.target.value })}
          >
            <option value="">All chapters</option>
            {info?.chapters
              .filter((c) => !filters.subject || c.subject === filters.subject)
              .map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.count})
                </option>
              ))}
          </select>
          <select
            aria-label="Year"
            value={filters.year}
            onChange={(e) => filter({ year: e.target.value })}
          >
            <option value="">All years</option>
            {info?.years.map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
          <select
            aria-label="Type"
            value={filters.kind}
            onChange={(e) => filter({ kind: e.target.value })}
          >
            <option value="">All types</option>
            <option value="MCQ">MCQ</option>
            <option value="NUMERICAL">Numerical</option>
          </select>
        </div>
        <div className="retrieval">
          <label>
            <input
              type="checkbox"
              style={{ width: "auto" }}
              checked={!!filters.worked}
              onChange={(e) =>
                filter({ worked: e.target.checked ? "true" : "" })
              }
            />
            Worked solution after submission
          </label>
          <label className="mode">
            <SlidersHorizontal />
            Search mode
            <select
              value={mode}
              onChange={(e) => {
                page(0);
                setMode(e.target.value);
              }}
            >
              <option value="auto">Automatic</option>
              <option value="hybrid">Hybrid</option>
              <option value="bm25">Keywords</option>
              <option value="semantic">Similar meaning</option>
              <option value="exact">All words</option>
            </select>
          </label>
          <span className="muted">
            {data && filters.q
              ? data.search_mode === "exact"
                ? "All words or ID · newest first"
                : data.search_mode === "bm25"
                  ? requested === "bm25"
                    ? "Keywords · most relevant first"
                    : "Semantic index unavailable · showing keyword matches"
                  : (data.search_mode === "hybrid"
                      ? "Hybrid"
                      : "Similar meaning") + " · up to 50 related questions"
              : ""}
          </span>
        </div>
      </section>
      <div className="between my-5">
        <strong role="status">
          {data
            ? data.total.toLocaleString() + " questions"
            : "Finding questions…"}
        </strong>
        {mode !== "auto" || Object.values(filters).some(Boolean) ? (
          <button className="link" onClick={reset}>
            Clear filters
          </button>
        ) : (
          <span className="muted line">
            <ListOrdered />
            Newest papers first
          </span>
        )}
      </div>
      {!data ? (
        <Feedback error={error} />
      ) : !data.items.length ? (
        <div className="panel p-8">
          No matching questions. Try fewer keywords or{" "}
          <button className="link" onClick={reset}>
            reset filters
          </button>
          .
        </div>
      ) : (
        <>
          <div className="stack">
            {data.items.map((q) => {
              const chapter = data.chapters.find((c) => c.id === q.chapter_id);
              const [, year, month, day, shift] = q.paper
                .split(".")[0]
                .split("_");
              const label = [
                day,
                month &&
                  new Date(2000, +month - 1).toLocaleString("en", {
                    month: "short",
                  }),
                year,
                shift?.replace("S", "· Shift "),
              ]
                .filter(Boolean)
                .join(" ");
              return (
                <article key={q.record_id} className="panel question">
                  <div className="between">
                    <div className="line">
                      <span className={"badge " + q.subject}>{q.subject}</span>
                      <strong>{chapter?.name || "Chapter unavailable"}</strong>
                    </div>
                    <span className="muted">
                      {label} · Q{q.question_number}
                    </span>
                  </div>
                  <Crop
                    path={"library/" + q.record_id + "/image"}
                    label={q.subject + " question " + q.question_number}
                  />
                  <div className="between">
                    <small>
                      {q.type === "MCQ" ? "Multiple choice" : "Numerical"} · +4
                      / −1
                    </small>
                    <Start
                      url={"library/" + q.record_id + "/practice"}
                      secondary
                    >
                      Practise <ArrowUpRight />
                    </Start>
                  </div>
                </article>
              );
            })}
          </div>
          <div className="line justify-center mt-6">
            <button
              aria-label="Previous page"
              disabled={!offset}
              onClick={() => {
                page(offset - 6);
                scrollTo(0, 0);
              }}
            >
              <ChevronLeft />
            </button>
            Page {1 + offset / 6} of {Math.ceil(data.total / 6)}
            <button
              aria-label="Next page"
              disabled={offset + 6 >= data.total}
              onClick={() => {
                page(offset + 6);
                scrollTo(0, 0);
              }}
            >
              <ChevronRight />
            </button>
          </div>
        </>
      )}
    </>
  );
}
function Practice() {
  const [subject, set] = useState("");
  const [offset, move] = useState(0);
  const [worked, only] = useState(false);
  const [count, size] = useState(1);
  const { data, error } = useData<Library>(
    "library?limit=1&supplemental=true&subject=" +
      subject +
      "&offset=" +
      offset +
      "&worked=" +
      worked,
  );
  const recent = useData<{ items: { attempt_id: string; total: number }[] }>(
    "history?mode=practice&status=pending&limit=1",
  );
  const pending = recent.data?.items[0];
  const q = data?.items[0] as
    (Library["items"][number] & { study_topic?: string }) | undefined;
  const topics = useData<{ rid: string; title: string }[]>("revision/topics");
  return (
    <>
      <div className="between mb-6 flex-wrap gap-3">
        <h1>Practice</h1>
        <a className="link inline-flex items-center gap-2" href="#library">
          Choose from explorer <ArrowUpRight />
        </a>
      </div>
      <div className="roomGrid">
        <section className="panel tile min-w-0">
          <div className="line mb-5">
            {subjects.map(([value, label]) => (
              <button
                key={value}
                aria-pressed={subject === value}
                onClick={() => {
                  set(value);
                  move(0);
                }}
              >
                {label}
              </button>
            ))}
          </div>
          {!data ? (
            <Feedback error={error} />
          ) : q ? (
            <>
              <h2>{q.study_topic || q.subject}</h2>
              <p className="mt-2">
                {source(q)} ·{" "}
                {q.type === "MCQ" ? "Multiple choice" : "Numerical"}
              </p>
              <Crop
                key={"crop-" + q.record_id}
                label={source(q)}
                path={"library/" + q.record_id + "/image"}
              />
              <div className="between flex-wrap gap-3">
                <button
                  disabled={data.total < 2}
                  onClick={() => move((offset + 1) % data.total)}
                >
                  Another question
                </button>
                <Start
                  key={q.record_id}
                  url="practice"
                  body={{ ids: [q.record_id] }}
                >
                  Practise this question
                </Start>
              </div>
            </>
          ) : (
            <p>No matching questions.</p>
          )}
        </section>
        <div className="grid gap-4 content-start min-w-0">
          {pending && (
            <a className="btn primary" href={"#attempt/" + pending.attempt_id}>
              Resume practice <ArrowRight />
            </a>
          )}
          <section className="panel tile grid gap-4">
            <h2>Your session</h2>
            {originalPreview ? (
              <p>Original preview exercises</p>
            ) : (
              <label>
                <input
                  type="checkbox"
                  checked={worked}
                  onChange={(e) => {
                    only(e.target.checked);
                    move(0);
                  }}
                />{" "}
                Worked solutions only
              </label>
            )}
            <p>
              Previewing {subject || "all subjects"} ·{" "}
              {data?.total?.toLocaleString() ?? "…"} questions
            </p>
            <hr />
            <label>
              Mixed practice
              <select
                className="w-full mt-2"
                value={count}
                onChange={(e) => size(Number(e.target.value))}
              >
                <option value="1">One random question</option>
                <option value="30">30 questions · 10 per subject</option>
                <option value="75">75 questions · 25 per subject</option>
              </select>
            </label>
            <Start key={count} url={"attempts?num_questions=" + count}>
              Start mixed practice
            </Start>
          </section>
          <details className="panel tile">
            <summary>Guided practice</summary>
            <div className="grid gap-2 mt-3">
              {topics.data?.map((t) => (
                <Start
                  secondary
                  key={t.rid}
                  url={"library/" + t.rid + "/practice"}
                >
                  {t.title}
                </Start>
              ))}
              {!topics.data && <Feedback error={topics.error} />}
            </div>
          </details>
        </div>
      </div>
    </>
  );
}
function Brief() {
  const { data: c, error } = useData<{
    questions: number;
    seconds: number;
    maximum: number;
    subjects: string[];
    per_subject: Record<string, number>;
    marks: Record<string, number>;
    rotation?: { number: number; papers: number; active: boolean; repeating: boolean };
  }>("exams/config");
  if (!c) return <Feedback error={error} />;
  return (
    <>
      <div className="examGuide">
        <section className="examCover">
          <p>JEE MAIN &nbsp; / &nbsp; MOCK TEST {c.rotation && (c.rotation.number+" OF "+c.rotation.papers)}</p>
          <h1>
            Full-length <em>mock</em>
          </h1>
          <div className="stopwatch" aria-hidden="true">
            <Timer />
            <strong>
              {c.seconds / 60}
              <small> minutes</small>
            </strong>
          </div>
          <h2>Before you start</h2>
          <p>
            Keep rough paper and a pen nearby. Your timer keeps running if you
            leave. You can return through Attempt history.
          </p>
        </section>
        <section className="panel tile space-y-5 briefing">
          <div className="line">
            <Clock3 />
            {c.seconds / 60} minutes · {c.questions} questions · {c.maximum}{" "}
            marks
          </div>
          <p>
            Use the question palette to switch subjects or revisit a flagged
            question.
          </p>
          {c.subjects.map((s) => (
            <div key={s} className="between border-b border-slate-200 pb-3">
              <strong>{s}</strong>
              <span>
                {Object.entries(c.per_subject)
                  .map(
                    ([k, v]) =>
                      v +
                      " " +
                      (k === "MCQ"
                        ? "MCQs"
                        : k === "NUMERICAL"
                          ? "numerical"
                          : k),
                  )
                  .join(" + ")}
              </span>
            </div>
          ))}
          <p>
            <strong>Marking scheme</strong>
            <br />
            Correct +{c.marks.correct} · Incorrect {c.marks.incorrect} · Blank
            0. Saved answers count even when flagged.
          </p>
          <p>
            Enter whole numbers for numerical questions. Check that your answers
            are saved before time runs out.
          </p>
          {c.rotation && <p>{c.rotation.repeating ? "You’ve reached the end of the five papers. This is a retake." : "Each of the five papers uses a separate set of original questions. Practice questions stay separate."}</p>}
          <Start url="exams">{c.rotation?.active?"Resume exam":"Start "+c.seconds/60+"-minute exam"}</Start>
        </section>
      </div>
    </>
  );
}
function Attempts() {
  const [offset, set] = useState(0);
  const [mode, filter] = useState(""),
    [status, select] = useState("");
  const { data, error, retry } = useData<{
    total: number;
    items: (History["items"][number] & { mode: string; status: string })[];
  }>(
    "history?limit=10&offset=" +
      offset +
      (mode ? "&mode=" + mode : "") +
      (status ? "&status=" + status : ""),
  );
  const unfinished = useData<{ items: History["items"] }>(
    "history?status=pending&limit=1",
  );
  const pending = unfinished.data?.items[0];
  const scored = data?.items.filter((x) => x.score !== null) || [];
  return (
    <>
      <Banner
        art={projector}
        title="Attempt history"
        copy={
          data
            ? "Resume a session or review a submitted paper."
            : "Loading your attempts…"
        }
      />
      <div className="archiveGrid">
        <section className="pastList">
          <h2>All attempts</h2>
          <div className="line mb-5">
            <select
              aria-label="Attempt type"
              value={mode}
              onChange={(e) => {
                filter(e.target.value);
                set(0);
              }}
            >
              <option value="">All types</option>
              {["practice", "exam", "revision"].map((m) => (
                <option key={m} value={m}>
                  {m === "exam" ? "Mock test" : m[0].toUpperCase() + m.slice(1)}
                </option>
              ))}
            </select>
            <select
              aria-label="Attempt status"
              value={status}
              onChange={(e) => {
                select(e.target.value);
                set(0);
              }}
            >
              <option value="">All states</option>
              {["pending", "expired", "completed"].map((m) => (
                <option key={m} value={m}>
                  {m === "pending"
                    ? "In progress"
                    : m[0].toUpperCase() + m.slice(1)}
                </option>
              ))}
            </select>
          </div>
          {mode && scored.length > 1 && (
            <div className="panel tile mb-4">
              Two most recent scores on this page ·{" "}
              {scored
                .slice(0, 2)
                .map(
                  (x) =>
                    x.score +
                    "/" +
                    4 * x.total +
                    " (" +
                    Math.round((25 * x.score!) / x.total) +
                    "%)",
                )
                .join(" vs ")}
            </div>
          )}
          <p className="mb-5">
            {data
              ? data.total +
                (data.total === 1 ? " matching attempt" : " matching attempts")
              : error
                ? "History unavailable"
                : "Loading history…"}
          </p>
          {error ? (
            <p role="alert">
              {error}{" "}
              <button className="btn" onClick={retry}>
                Retry history
              </button>
            </p>
          ) : !data ? (
            <Feedback />
          ) : (
            <>
              {!data.items.length &&
                (mode || status ? (
                  <div role="status" className="panel tile space-y-4">
                    <h3>No sessions match these filters</h3>
                    <button
                      onClick={() => {
                        filter("");
                        select("");
                        set(0);
                      }}
                    >
                      Clear filters
                    </button>
                  </div>
                ) : (
                  <Empty />
                ))}
              {data.items.map((i) => (
                <a
                  key={i.attempt_id}
                  className="panel between tile mb-3 past"
                  href={"#attempt/" + i.attempt_id}
                >
                  <div>
                    <h3>
                      {i.mode === "revision"
                        ? "Revision"
                        : i.deadline
                          ? "Timed exam"
                          : i.total === 1
                            ? "Single question"
                            : "Practice · " + i.total + " questions"}
                    </h3>
                    <small>
                      {date(
                        new Date(
                          i.updated.replace(" ", "T") +
                            (/Z$|[+-]\d\d:?\d\d$/.test(i.updated) ? "" : "Z"),
                        ),
                      )}
                    </small>
                  </div>
                  <strong className="line">
                    {i.score === null
                      ? i.status === "expired"
                        ? "Finalize expired"
                        : "Resume"
                      : i.score + " / " + i.total * 4}
                    <ChevronRight />
                  </strong>
                </a>
              ))}
              <div className="between">
                {offset > 0 && (
                  <button onClick={() => set(offset - 10)}>Newer</button>
                )}
                {offset + 10 < data.total && (
                  <button onClick={() => set(offset + 10)}>Older</button>
                )}
              </div>
            </>
          )}
        </section>
        <aside className="recentCard">
          <div className="continueCard">
            <h2>
              {!unfinished.data
                ? "Unfinished sessions"
                : pending
                  ? "Continue preparing"
                  : "Ready to practise?"}
            </h2>
            {unfinished.error ? (
              <p role="alert">
                {unfinished.error}{" "}
                <button className="btn" onClick={unfinished.retry}>
                  Retry
                </button>
              </p>
            ) : !unfinished.data ? (
              <p role="status">Checking saved sessions…</p>
            ) : pending ? (
              <>
                <p>
                  {pending.deadline ? "Timed mock" : "Practice"} ·{" "}
                  {pending.total}{" "}
                  {pending.total === 1 ? "question" : "questions"}
                </p>
                <a
                  className="btn primary"
                  href={"#attempt/" + pending.attempt_id}
                >
                  Resume session <ArrowRight />
                </a>
              </>
            ) : (
              <a className="btn primary" href="#practice">
                Start practice <ArrowRight />
              </a>
            )}
          </div>
          <div className="paperTile">
            <h2>Score trend</h2>
            <p>
              {mode
                ? "Up to five scores on this page, oldest to newest"
                : "Filter by session type to compare scores."}
            </p>
            {mode && scored.length > 0 ? (
              <div className="trend">
                {scored
                  .slice(0, 5)
                  .reverse()
                  .map((x) => (
                    <a href={"#attempt/" + x.attempt_id} key={x.attempt_id}>
                      <b>{Math.round((25 * x.score!) / x.total)}%</b>
                      <i
                        style={{
                          height:
                            Math.max(2, Math.round((25 * x.score!) / x.total)) +
                            "px",
                        }}
                      />
                    </a>
                  ))}
              </div>
            ) : null}
            <a className="link" href="#performance">
              View performance ↗
            </a>
          </div>
        </aside>
      </div>
    </>
  );
}
function Empty({ revision = false }: { revision?: boolean }) {
  return (
    <section className="panel tile space-y-4">
      <h3>{revision ? "You’re all caught up" : "No sessions here yet"}</h3>
      <a className="btn primary" href="#practice">
        Start practising <ArrowRight />
      </a>
    </section>
  );
}
import { Suggestions } from "./Suggestions";

function Revision() {
  const {
    data: planner,
    error,
    retry,
  } = useData<{
    tasks: (Task & { date: string })[];
    now: number;
  }>("planner");
  const data = planner?.tasks;
  const { setDue } = useContext(StudentContext);
  useEffect(() => {
    if (data)
      setDue?.(
        new Set(
          data
            .filter((t) => t.ready && t.available && t.score === null)
            .map((t) => t.rid),
        ).size,
      );
  }, [data, setDue]);
  useEffect(() => {
    if (!planner) return;
    // Schedule against the server clock and the next India calendar day.
    let delay = 86400 - ((planner.now + 19800) % 86400);
    for (const t of planner.tasks)
      if (t.available && !t.ready && !t.child && t.due > planner.now)
        delay = Math.min(delay, t.due - planner.now);
    const timer = setTimeout(retry, delay * 1000 + 500);
    const resume = () => {
      if (!document.hidden) retry();
    };
    document.addEventListener("visibilitychange", resume);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", resume);
    };
  }, [planner, retry]);
  const today = planner
    ? new Date(planner.now * 1000 + 19800000).toISOString().slice(0, 10)
    : "";
  const [tab, choose] = useState(0);
  const [day, pickDay] = useState("");
  const tasks = data || [];
  const groups = [
    tasks.filter((t) => t.available && t.ready && t.score === null),
    tasks.filter((t) => t.available && !t.ready && !t.child),
    tasks.filter((t) => t.score !== null),
    tasks.filter((t) => !t.available && !t.child && t.day === 0),
    tasks.filter(
      (t) => t.ready && t.available && t.score === null && t.date < today,
    ),
    tasks.filter(
      (t) => t.ready && t.available && t.score === null && t.date === today,
    ),
    tasks.filter((t) => t.date === day),
  ];
  const checks = groups[2].filter((t) => t.day > 0 && t.scope === "skill");
  return (
    <>
      <Banner
        title="Revision planner"
        art={garden}
        copy={
          !data
            ? error
              ? "Couldn’t update your review schedule."
              : "Checking your review schedule…"
            : groups[0].filter((t) => t.date < today).length +
              " overdue · " +
              groups[0].filter((t) => t.date === today).length +
              " due today · IST"
        }
      />
      <div className="reviewGrid">
        <section className="planList">
          <h2>Your reviews</h2>
          {data && (
            <p>
              {groups[0].length} ready now · {groups[1].length} upcoming ·{" "}
              {groups[2].length} complete
            </p>
          )}
          {checks.length > 0 && (
            <p>
              {checks.filter((t) => t.score === 4).length} of {checks.length}{" "}
              delayed skill checks correct
            </p>
          )}
          <div className="line mt-5">
            <label>
              Review date{" "}
              <input
                type="date"
                value={day}
                onChange={(e) => {
                  pickDay(e.target.value);
                  choose(e.target.value ? 6 : 0);
                }}
              />
            </label>
            {[...new Set(tasks.map((t) => t.date))]
              .sort()
              .slice(0, 7)
              .map((d) => (
                <button
                  key={d}
                  aria-pressed={day === d && tab === 6}
                  onClick={() => {
                    pickDay(d);
                    choose(6);
                  }}
                >
                  {d === today
                    ? "Today"
                    : new Date(d + "T00:00:00").toLocaleDateString("en-GB", {
                        day: "numeric",
                        month: "short",
                      })}{" "}
                  · {tasks.filter((t) => t.date === d).length}
                </button>
              ))}
          </div>
          <div className="tabs my-5">
            {[
              "Ready",
              "Upcoming",
              "Completed",
              "Awaiting chapter",
              "Overdue",
              "Today",
            ].map((n, i) => (
              <button
                key={i}
                aria-pressed={i === tab}
                onClick={() => {
                  pickDay("");
                  choose(i);
                }}
              >
                {n} <span>{groups[i].length}</span>
              </button>
            ))}
          </div>
          {error ? (
            <p role="alert">
              {error}{" "}
              <button className="btn" onClick={retry}>
                Retry reviews
              </button>
            </p>
          ) : !data ? (
            <Feedback />
          ) : !tasks.length ? (
            <Empty revision />
          ) : !groups[tab].length ? (
            <p role="status">
              {tab === 6
                ? "No reviews scheduled for this date."
                : tab === 4
                  ? "No overdue reviews."
                  : tab === 0
                    ? "You’re all caught up for now."
                    : "No reviews in this view."}
            </p>
          ) : (
            groups[tab].map((t) => (
              <div
                key={t.source + t.rid + t.day}
                className="panel between tile mb-3"
              >
                <div>
                  <small>
                    {t.subject} · {t.day ? "Day " + t.day : "Guided practice"}{" "}
                    {t.reason ? "· " + t.reason : ""}
                  </small>
                  <h3>{t.chapter}</h3>
                  <a
                    className="link"
                    href={"#attempt/" + t.source + "/" + t.rid}
                  >
                    Original mistake
                  </a>
                </div>
                {t.child ? (
                  <a className="btn" href={"#attempt/" + t.child}>
                    {t.score === null
                      ? "Resume"
                      : t.score === 4
                        ? "Correct"
                        : t.score === 0
                          ? "Skipped"
                          : "Incorrect"}{" "}
                    · {t.scope}
                    <ArrowUpRight />
                  </a>
                ) : !t.available ? (
                  "Waiting for chapter"
                ) : !t.ready ? (
                  new Date(t.due * 1000).toLocaleString("en-IN", {
                    timeZone: "Asia/Kolkata",
                    day: "numeric",
                    month: "short",
                    hour: "numeric",
                    minute: "2-digit",
                  }) + " IST"
                ) : (
                  <Start
                    url={
                      "attempt/" + t.source + "/revision/" + t.rid + "/" + t.day
                    }
                  >
                    Start
                  </Start>
                )}
              </div>
            ))
          )}
        </section>
        <aside>
          <Calendar
            today={today}
            tasks={tasks}
            selected={day}
            select={(d) => {
              pickDay(d);
              choose(6);
            }}
          />
          <div className="continueCard">
            <h2>Spaced reviews</h2>
            <p>
              Retry a missed question, then check your understanding after one
              day and again after a week.
            </p>
            <a className="btn primary" href="#mistakes">
              View mistakes
            </a>
          </div>
        </aside>
      </div>
      <Suggestions />
    </>
  );
}
function App() {
  const { data: identity, error: accountError } =
    useData<Identity>("account/me");
  useEffect(() => {
    const channel = new BroadcastChannel("jee-identity");
    channel.onmessage = () => location.reload();
    const restore = (e: PageTransitionEvent) => {
      if (e.persisted) location.reload();
    };
    window.addEventListener("pageshow", restore);
    return () => {
      channel.close();
      window.removeEventListener("pageshow", restore);
    };
  }, []);
  const [hash, set] = useState(location.hash);
  useEffect(() => {
    const update = (event: HashChangeEvent) => {
      if (event.defaultPrevented || event.newURL !== location.href) return;
      const next = location.hash;
      navigate(() => {
        set(next);
        scrollTo(0, 0);
      });
    };
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const [route, id, rid] = hash.slice(1).split("/");
  useEffect(() => {
    const titles: Record<string, string> = {
      setup: "Study cards",
      account: "Account",
      library: "Question explorer",
      dashboard: "Dashboard",
      coach: "Study mentor",
      practice: "Practice",
      "study-plan": "Study plan",
      exam: "Mock test",
      assistant: "Study assistant",
      performance: "Performance",
      attempt: "Session",
      revision: "Revision planner",
      settings: "Profile & settings",
      mistakes: "Mistake notebook",
      history: "Attempt history",
    };
    document
      .getElementById("workspace-content")
      ?.focus({ preventScroll: true });
    document.title = titles[route]
      ? titles[route] + " · JEE Sense AI"
      : "JEE Sense AI";
  }, [route]);
  const profile = useData<Profile>("profile");
  const [savedProfile, saved] = useState<Profile>();
  const p = savedProfile ?? profile.data;
  const [override, night] = useState<boolean>();
  const [systemDark, follow] = useState(
    () => matchMedia("(prefers-color-scheme: dark)").matches,
  );
  useEffect(() => {
    const system = matchMedia("(prefers-color-scheme: dark)");
    const sync = () => follow(system.matches);
    system.addEventListener("change", sync);
    return () => system.removeEventListener("change", sync);
  }, []);
  const preference = currentTheme(p, identity);
  const dark =
    override ??
    (preference === "dark" || (preference === "system" && systemDark));
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = dark
      ? "dark"
      : preference === "mint" || preference === "system"
        ? "mint"
        : "light";
    if (p) {
      document.documentElement.style.fontSize = p.text_scale + "%";
      document.documentElement.dataset.reduce = String(p.reduced_motion);
    }
    syncLanding();
  }, [p, dark, preference]);
  useEffect(() => {
    if (identity?.expired && route && route !== "account" && route !== "home") {
      sessionStorage.setItem("returnTo", hash.slice(1));
      location.hash = "account";
    }
  }, [identity, route]);
  const shared =
    [
      "dashboard",
      "library",
      "practice",
      "performance",
      "study-plan",
      "history",
      "revision",
      "exam",
      "mistakes",
      "settings",
      "coach",
      "assistant",
    ].includes(route) ||
    (route === "account" && !!identity?.username) ||
    (route === "setup" && p?.onboarded);
  const [due, setDue] = useState<number>();
  const activePage =
    route === "setup"
      ? "dashboard"
      : route === "account"
        ? "settings"
        : route === "coach"
          ? "assistant"
          : route;
  useEffect(() => {
    if (
      (!shared && route !== "attempt") ||
      !identity ||
      route === "dashboard" ||
      route === "revision"
    )
      return;
    const controller = new AbortController();
    api<{ dueCount: number }>(
      "dashboard/due",
      "GET",
      undefined,
      controller.signal,
    )
      .then((d) => setDue(d.dueCount))
      .catch(() => {});
    return () => controller.abort();
  }, [
    !!shared,
    identity,
    route === "attempt",
    route === "revision",
    route === "dashboard",
  ]);
  return (
    <StudentContext.Provider
      value={{ profile: p, user: identity, due, setDue }}
    >
      {shared ? (
        <div className="appFrame" data-view={activePage}>
          <a
            href="#workspace-content"
            className="skipStudy"
            onClick={(event) => {
              event.preventDefault();
              document.getElementById("workspace-content")?.focus();
              window.scrollTo(0, 0);
            }}
          >
            Skip to content
          </a>
          <Workspace active={activePage} />
          <div className="frameBody" id="workspace-content" tabIndex={-1}>
            <RouteBoundary key={route}>{page()}</RouteBoundary>
          </div>
        </div>
      ) : (
        <RouteBoundary key={route}>{page()}</RouteBoundary>
      )}
    </StudentContext.Provider>
  );
  function page() {
    if (!route || route === "home")
      return (
        <iframe
          className="landing"
          onLoad={syncLanding}
          title="JEE Sense AI"
          src="/learn/assets/home/index.html"
        />
      );
    if (route === "coach")
      return (
        <Coach
          key={hash}
          signed={identity ? !!identity.username : undefined}
          error={accountError}
          feedback={id === "feedback" ? rid : undefined}
          reviewChapter={id === "review" ? rid : undefined}
        />
      );
    if (route === "dashboard")
      return <SelectedDashboard identity={identity} failure={accountError} />;
    if (route === "library")
      return (
        <div className="full">
          {identity ? (
            <Explorer
              scope={
                identity.username ? "account:" + identity.username : "guest"
              }
              key={hash}
              chapter={id}
            />
          ) : (
            <Feedback error={accountError} />
          )}
        </div>
      );
    if (route === "account" && !identity?.username)
      return (
        <div className="full">
          {identity ? (
            <Launch expired={identity.expired} />
          ) : (
            <Feedback error={accountError} />
          )}
        </div>
      );
    if (route === "setup") {
      if (!p) return <Feedback error={profile.error} />;
      if (p.onboarded)
        return <SelectedDashboard identity={identity} failure={accountError} />;
      return (
        <Suspense
          fallback={
            <p className="routeWait" role="status">
              Loading study cards…
            </p>
          }
        >
          <Setup initial={p} />
        </Suspense>
      );
    }
    if (["practice", "study-plan", "performance"].includes(route))
      return (
        <main key={hash} data-route={route}>
          <div className="withSpace">
            <div className="spaceContent">
              {route === "practice" ? (
                <Practice />
              ) : route === "study-plan" ? (
                <Today onSave={saved} />
              ) : (
                <Dashboard />
              )}
            </div>
          </div>
        </main>
      );
    if (route === "settings") {
      if (!p || !identity)
        return <Feedback error={profile.error || accountError} />;
      return (
        <Suspense
          fallback={
            <p className="routeWait" role="status">
              Opening profile…
            </p>
          }
        >
          <Settings
            initial={{ ...p, theme: preference }}
            identity={identity}
            onSave={(next) => {
              saved(next);
              night(undefined);
            }}
          />
        </Suspense>
      );
    }
    if (route === "mistakes")
      return (
        <Suspense
          fallback={
            <p className="routeWait" role="status">
              Opening notebook…
            </p>
          }
        >
          <Notebook reduced={!!p?.reduced_motion} />
        </Suspense>
      );
    if (["history", "exam", "revision"].includes(route)) {
      const action: Record<string, [string, string]> = {
        history: ["New session", "#practice"],
        exam: ["Mock history", "#history"],
        revision: ["Mistake notebook", "#mistakes"],
      };
      const [label, href] = action[route];
      return (
        <main key={hash} data-route={route}>
          <div className={"folio " + route + "Page"}>
            <PageHead
              section={
                route === "exam"
                  ? "Mock tests"
                  : route === "history"
                    ? "Attempt history"
                    : "Revision"
              }
              label={label}
              href={href}
            />
            <div className="folioBody">
              {route === "history" ? (
                <Attempts />
              ) : route === "exam" ? (
                <Brief />
              ) : (
                <Revision />
              )}
            </div>
          </div>
        </main>
      );
    }
    const active = route === "attempt" ? "practice" : route || "library";
    return (
      <>
        {!shared && (
          <Rail
            active={active}
            dark={dark}
            night={night}
            name={
              identity?.username ||
              (identity && !identity.expired ? "Sign in" : "Account")
            }
          />
        )}
        <main key={hash} data-route={route || "library"}>
          {route === "account" ? (
            <>
              <Account identity={identity} failure={accountError} />
              {identity?.username && identity.password_enabled !== false && (
                <Security />
              )}
            </>
          ) : route === "archive" ? (
            <Bank />
          ) : route === "attempt" && id ? (
            <Session id={encodeURIComponent(id)} focus={rid} />
          ) : route === "assistant" ? (
            <Suspense
              fallback={
                <p className="routeWait" role="status">
                  Opening study assistant…
                </p>
              }
            >
              <Mentor id={id} rid={rid} review={hash.endsWith("/review")} />
            </Suspense>
          ) : (
            <section className="panel tile">
              <h1>Page unavailable</h1>
              <p>
                This link may be incomplete. Your study progress is still
                available.
              </p>
              <a className="btn primary" href="#dashboard">
                Return to dashboard
              </a>
            </section>
          )}
        </main>
      </>
    );
  }
}
createRoot(document.getElementById("root")!).render(<App />);

function Calendar({
  today,
  tasks,
  selected,
  select,
}: {
  today: string;
  tasks: (Task & { date: string })[];
  selected: string;
  select: (d: string) => void;
}) {
  const [offset, move] = useState(0);
  if (!today) return null;
  const [y, m] = today.split("-").map(Number),
    date = new Date(y, m - 1 + offset, 1);
  const days = new Date(y, m + offset, 0).getDate();
  return (
    <section className="paperTile">
      <div className="toolTitle">
        <button aria-label="Previous month" onClick={() => move(offset - 1)}>
          ‹
        </button>
        <h3>
          {date.toLocaleDateString("en-IN", { month: "long", year: "numeric" })}
        </h3>
        <button aria-label="Next month" onClick={() => move(offset + 1)}>
          ›
        </button>
      </div>
      <div className="monthGrid">
        {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map((s) => (
          <b key={s}>{s}</b>
        ))}
        {Array.from({ length: date.getDay() }, (_, i) => (
          <i key={"space" + i} />
        ))}
        {Array.from({ length: days }, (_, n) => {
          const d =
            date.getFullYear() +
            "-" +
            String(date.getMonth() + 1).padStart(2, "0") +
            "-" +
            String(n + 1).padStart(2, "0");
          const count = tasks.filter(
            (t) => t.date === d && t.score === null,
          ).length;
          return (
            <button
              key={d}
              aria-current={d === today ? "date" : undefined}
              aria-label={
                new Date(d + "T12:00:00").toLocaleDateString("en-IN", {
                  day: "numeric",
                  month: "long",
                  year: "numeric",
                }) +
                " · " +
                count +
                " pending"
              }
              aria-pressed={selected === d}
              className={d === today ? "currentDay" : count ? "hasWork" : ""}
              onClick={() => select(d)}
            >
              {n + 1}
            </button>
          );
        })}
      </div>
    </section>
  );
}

import "./palette.css";
