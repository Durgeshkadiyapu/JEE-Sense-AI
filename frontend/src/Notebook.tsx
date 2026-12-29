import { useSaveGuard } from "./useSaveGuard";
import { useLayoutEffect, useEffect, useState, useRef } from "react";
import {
  ArrowRight,
  Atom,
  BookOpen,
  ChartNoAxesCombined,
  Check,
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  List,
  Maximize2,
  PenLine,
  Radical,
  RotateCcw,
  Search,
  X,
} from "lucide-react";
import {
  api,
  base,
  useData,
  type Attempt,
  type Review,
  type Library,
} from "./api";
import { Design } from "./Design";
import { useStudent } from "./Workspace";
import { source } from "./questionSource";
import buddy from "./notebook-star.svg";
import styles from "./notebook.css?raw";

type Reflection = {
  note: string;
  resolved: boolean;
  reason: string | null;
  version: number;
};
type Entry = Reflection & {
  attempt_id: string;
  record_id: string;
  submitted: string;
  occurrences: number;
  question: Library["items"][number] | null;
};
type Page = {
  total: number;
  items: Entry[];
  reason_options: Record<string, [string, string]>;
};
const subjects = ["Physics", "Chemistry", "Mathematics"];
const key = (m: Entry) => m.attempt_id + "/" + m.record_id;
function Subject({ name, badge = false }: { name: string; badge?: boolean }) {
  const i = subjects.indexOf(name),
    Icon = [Atom, FlaskConical, Radical][i] || BookOpen;
  return (
    <span className={(badge ? "badge" : "tile") + " s" + i}>
      <Icon className="ic" />
      {badge && name}
    </span>
  );
}
export default function Notebook({ reduced }: { reduced: boolean }) {
  const user = useStudent();
  const [page, setPage] = useState<Page>(),
    [error, fail] = useState(""),
    [retry, refresh] = useState(0);
  const { data: library } = useData<Library>(
    "library?limit=1&supplemental=true",
  );
  const [selected, pick] = useState(""),
    [browse, index] = useState(false),
    [patterns, analyse] = useState(false);
  const [status, filter] = useState("open"),
    [query, search] = useState(""),
    [subject, change] = useState(""),
    [reason, classify] = useState(""),
    [repeat, recurring] = useState(false);
  const [draft, edit] = useState<Reflection>(),
    [saving, wait] = useState(false),
    [problem, issue] = useState(""),
    [pending, launch] = useState(false);
  const [zoom, enlarge] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null),
    list = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const c = new AbortController();
    async function load() {
      const items: Entry[] = [];
      let data: Page;
      do {
        data = await api<Page>(
          "mistakes?limit=100&offset=" + items.length,
          "GET",
          undefined,
          c.signal,
        );
        items.push(...data.items);
      } while (data.items.length && items.length < data.total);
      if (!c.signal.aborted) setPage({ ...data, items });
    }
    load().catch((e) => {
      if (!c.signal.aborted) fail(e.message);
    });
    return () => c.abort();
  }, [retry]);
  const all = page?.items || [],
    options = page?.reason_options || {};
  const chapters = new Map(library?.chapters.map((c) => [c.id, c.name]));
  function title(m: Entry) {
    return (
      chapters.get(m.question?.chapter_id ?? -1) ||
      (m.question
        ? m.question.subject + " · Q" + m.question.question_number
        : "Archived question")
    );
  }
  const label = (id: string | null) => options[id || ""]?.[0] || "Unclassified";
  const visible = all.filter(
    (m) =>
      (status === "all" || m.resolved === (status === "resolved")) &&
      (!subject || m.question?.subject === subject) &&
      (!reason || (m.reason || "unclassified") === reason) &&
      (!repeat || m.occurrences > 1) &&
      [title(m), m.note, m.question?.subject, m.record_id]
        .join(" ")
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  const pos = Math.max(
      0,
      visible.findIndex((m) => key(m) === selected),
    ),
    m = visible[pos];
  const id = m ? key(m) : "";
  const path = m ? "attempt/" + m.attempt_id : "";
  const attempt = useData<Attempt>(path);
  const answer = attempt.data?.result?.questions.find(
    (q) => q.record_id === m?.record_id,
  );
  const review = useData<Review>(path ? path + "/review" : "");
  const solution = review.data?.items?.[m?.record_id]?.explanation;
  const image = m ? base + path + "/image/" + m.record_id : "";
  const open = [
    ...new Set(
      all.filter((x) => !x.resolved && x.question).map((x) => x.record_id),
    ),
  ];
  const counts = [...Object.keys(options), "unclassified"]
    .map((k) => ({
      k,
      n: all.filter((x) => (x.reason || "unclassified") === k).length,
    }))
    .sort((a, b) => b.n - a.n);
  const retrySave = useSaveGuard(!!draft || saving, !!problem);
  const locked = !!draft || saving || pending;
  useEffect(() => {
    const parent = list.current,
      child = parent?.querySelector<HTMLElement>(".active");
    if (parent && child) {
      const top = child.offsetTop - parent.scrollTop;
      if (top < 0 || top + child.offsetHeight > parent.clientHeight)
        parent.scrollTop = child.offsetTop - parent.clientHeight / 2;
    }
  }, [id, browse]);
  function update(patch: Partial<Reflection>) {
    if (!m) return;
    const { note, reason, resolved, version } = m;
    edit({ ...{ note, reason, resolved, version }, ...draft, ...patch });
    issue("");
  }
  async function save() {
    if (!draft || saving || !page || !m) return;
    pendingSave.current = null;
    wait(true);
    issue("");
    try {
      const stored = await api<Reflection>("mistakes/" + id, "PUT", draft);
      setPage({
        ...page,
        items: all.map((x) => (key(x) === id ? { ...x, ...stored } : x)),
      });
      // Preserve keystrokes entered while the previous snapshot was in flight.
      edit((current) =>
        !current || current === draft
          ? undefined
          : { ...current, version: stored.version },
      );
    } catch (e) {
      issue((e as Error).message);
    } finally {
      wait(false);
    }
  }
  // Flush only on unmount. Cleaning up each keystroke must not submit a stale draft.
  const pendingSave = useRef<(() => void) | null>(null);
  useLayoutEffect(() => () => pendingSave.current?.(), []);
  useLayoutEffect(() => {
    pendingSave.current = draft && !saving && !problem ? save : null;
  });
  useEffect(() => {
    if (!draft) return;
    const t = setTimeout(() => pendingSave.current?.(), 500);
    const guard = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = true;
    };
    window.addEventListener("beforeunload", guard);
    return () => {
      clearTimeout(t);
      window.removeEventListener("beforeunload", guard);
    };
  }, [draft, saving, problem]);
  async function start(ids: string[]) {
    if (!ids.length || locked) return;
    launch(true);
    issue("");
    try {
      const result = await api<{ attempt_id: string }>("practice", "POST", {
        ids,
      });
      location.hash = "attempt/" + result.attempt_id;
    } catch (e) {
      issue((e as Error).message);
      launch(false);
    }
  }
  function reset(group = "") {
    filter("all");
    search("");
    change("");
    classify(group);
    recurring(false);
    pick("");
    analyse(false);
    index(!!group);
  }
  function go(entry: Entry) {
    pick(key(entry));
    index(false);
    analyse(false);
    issue("");
  }
  function show(full: boolean) {
    enlarge(full);
    dialog.current?.showModal();
  }
  const data = draft || m;
  return (
    <div className="notebookRoot">
      <Design style={styles}>
        <div className={"journal" + (reduced ? " still" : "")}>
          <header>
            <div className="wrap between">
              <a className="brand" href="#dashboard">
                ← Dashboard
              </a>
              <div className="flex">
                <button
                  className="yellow"
                  disabled={locked || !open.length}
                  onClick={() => start(open.slice(0, 100))}
                >
                  <RotateCcw className="ic" />
                  {open.length > 100
                    ? "Retry first 100"
                    : "Retry all (" + open.length + ")"}
                </button>
                <a
                  href="#settings"
                  className="avatar"
                  aria-label="Profile and settings"
                >
                  {user.initials}
                </a>
              </div>
            </div>
          </header>
          <div className="title wrap between">
            <div className="flex">
              <h1>
                Mistake{" "}
                <span>
                  notebook
                  <svg className="swash" viewBox="0 0 250 15">
                    <path
                      d="M2 11Q106 -3 249 7M28 13Q119 5 235 11"
                      fill="none"
                      stroke="#f5bd25"
                      strokeWidth="4"
                    />
                  </svg>
                </span>
              </h1>
              <img src={buddy} className="buddy" alt="" />
            </div>
            <div className="tabs">
              <button
                className={!patterns ? "on" : ""}
                aria-pressed={!patterns}
                disabled={locked}
                onClick={() => {
                  analyse(false);
                  index(false);
                }}
              >
                <BookOpen className="ic" />
                Notebook
              </button>
              <button
                className={patterns ? "on" : ""}
                aria-pressed={patterns}
                disabled={locked}
                onClick={() => {
                  analyse(true);
                  index(false);
                }}
              >
                <ChartNoAxesCombined className="ic" />
                Patterns
              </button>
            </div>
          </div>
          <main className={"book wrap" + (browse ? " browse" : "")}>
            <section className="leaf index">
              <div className="between">
                <h2>
                  {visible.length}{" "}
                  {visible.length === 1 ? "mistake" : "mistakes"}
                </h2>
                <select
                  disabled={locked}
                  aria-label="Retry status"
                  value={status}
                  onChange={(e) => filter(e.target.value)}
                >
                  <option value="open">To retry</option>
                  <option value="resolved">Resolved</option>
                  <option value="all">All entries</option>
                </select>
              </div>
              <label className="search">
                <Search className="ic" />
                <input
                  disabled={locked}
                  type="search"
                  placeholder="Search topics or notes"
                  aria-label="Search topics or notes"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
              </label>
              <div className="flex filters">
                <select
                  disabled={locked}
                  aria-label="Subject"
                  value={subject}
                  onChange={(e) => change(e.target.value)}
                >
                  <option value="">All subjects</option>
                  {subjects.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
                <select
                  disabled={locked}
                  aria-label="Filter by mistake type"
                  value={reason}
                  onChange={(e) => classify(e.target.value)}
                >
                  <option value="">All types</option>
                  {[...Object.keys(options), "unclassified"].map((k) => (
                    <option key={k} value={k}>
                      {label(k)}
                    </option>
                  ))}
                </select>
              </div>
              <button
                disabled={locked}
                className="repeat"
                aria-pressed={repeat}
                onClick={() => recurring(!repeat)}
              >
                Recurring only
              </button>
              <div className="list">
                <div className="inside" ref={list}>
                  {visible.map((x) => (
                    <button
                      className={
                        "item" + (x === m && !patterns ? " active" : "")
                      }
                      aria-pressed={x === m && !patterns}
                      disabled={locked}
                      key={key(x)}
                      onClick={() => go(x)}
                    >
                      <Subject name={x.question?.subject || "Question"} />
                      <span>
                        {title(x)}
                        <small>
                          {label(x.reason)} · {x.submitted.slice(0, 10)}
                          {x.occurrences > 1 ? " · ×" + x.occurrences : ""}
                        </small>
                      </span>
                      {x.resolved ? (
                        <Check className="ic" />
                      ) : (
                        <ChevronRight className="ic" />
                      )}
                    </button>
                  ))}
                  {!visible.length && page && (
                    <div className="empty">
                      <button onClick={() => reset()}>Show all entries</button>
                    </div>
                  )}
                </div>
              </div>
            </section>
            <div className="rings" aria-hidden="true">
              {Array.from({ length: 9 }, (_, i) => (
                <b key={i} />
              ))}
            </div>
            <section className="leaf detail">
              {problem && (
                <p role="alert">
                  {problem}{" "}
                  {draft && (
                    <>
                      <button ref={retrySave} onClick={save}>
                        Retry save
                      </button>{" "}
                      <button
                        onClick={() => {
                          edit(undefined);
                          issue("");
                        }}
                      >
                        Discard edit
                      </button>
                    </>
                  )}
                </p>
              )}
              {!page ? (
                <div className="empty" role="status">
                  {error || "Opening your notebook…"}
                  {error && (
                    <button
                      onClick={() => {
                        fail("");
                        refresh(retry + 1);
                      }}
                    >
                      Retry
                    </button>
                  )}
                </div>
              ) : patterns ? (
                <div className="turn" key="patterns">
                  <div className="between">
                    <h2>Mistake patterns</h2>
                    <small>All {all.length} entries</small>
                  </div>
                  <div className="box">
                    {all.length ? (
                      <>
                        <b>
                          {label(counts[0].k)} · {counts[0].n} of {all.length}
                        </b>
                        <p>
                          {options[counts[0].k]?.[1] ||
                            "Classify your mistakes to see which ones keep coming back."}
                        </p>
                      </>
                    ) : (
                      "Complete a practice session to see patterns here."
                    )}
                  </div>
                  {counts.map(({ k, n }) => (
                    <button
                      key={k}
                      className="pattern"
                      disabled={!n}
                      onClick={() => reset(k)}
                    >
                      <div className="between">
                        {label(k)}
                        <span>{n} →</span>
                      </div>
                      <div className="track">
                        <div
                          style={{
                            width: (n * 100) / Math.max(all.length, 1) + "%",
                          }}
                        />
                      </div>
                    </button>
                  ))}
                  <p>
                    {
                      new Set(
                        all
                          .filter((x) => x.occurrences > 1)
                          .map((x) => x.record_id),
                      ).size
                    }{" "}
                    questions missed more than once ·{" "}
                    {all.filter((x) => x.resolved).length} resolved entries
                  </p>
                </div>
              ) : m ? (
                <div className="turn" key={id}>
                  <div className="between">
                    <div className="meta">
                      <button
                        className="mobile"
                        disabled={locked}
                        onClick={() => index(true)}
                      >
                        <List className="ic" /> Index
                      </button>
                      <Subject name={m.question?.subject || "Question"} badge />
                      <span className="from">
                        {m.question
                          ? source(m.question)
                          : m.submitted.slice(0, 10)}
                      </span>
                    </div>
                    <div className="nav">
                      <button
                        aria-label="Previous entry"
                        disabled={locked || !pos}
                        onClick={() => go(visible[pos - 1])}
                      >
                        <ChevronLeft className="ic" />
                      </button>
                      {pos + 1} / {visible.length}
                      <button
                        aria-label="Next entry"
                        disabled={locked || pos === visible.length - 1}
                        onClick={() => go(visible[pos + 1])}
                      >
                        <ChevronRight className="ic" />
                      </button>
                    </div>
                  </div>
                  <h2>{title(m)}</h2>
                  {m.question ? (
                    <button
                      className="diagram"
                      onClick={() => show(true)}
                      aria-label="Enlarge original question"
                    >
                      <img src={image} alt={source(m.question)} />
                      <Maximize2 className="ic" />
                    </button>
                  ) : (
                    <p>Original scan unavailable.</p>
                  )}
                  <div className="answers">
                    <div className="answer wrong">
                      <X className="ic" />
                      Your answer <b>{answer?.response || "—"}</b>
                    </div>
                    <div className="answer right">
                      <Check className="ic" />
                      Correct answer <b>{answer?.printed_answer || "—"}</b>
                    </div>
                  </div>
                  {attempt.error && <p role="alert">{attempt.error}</p>}
                  <div className="line">
                    <label htmlFor="classify">Mistake type</label>
                    <select
                      disabled={saving}
                      id="classify"
                      aria-label="Mistake type"
                      value={data.reason || ""}
                      onChange={(e) =>
                        update({ reason: e.target.value || null })
                      }
                    >
                      <option value="">Unclassified</option>
                      {Object.keys(options).map((k) => (
                        <option key={k} value={k}>
                          {label(k)}
                        </option>
                      ))}
                    </select>
                    <button onClick={() => show(false)}>
                      {solution ? "See solution" : "Review answer"}{" "}
                      <ArrowRight className="ic" />
                    </button>
                  </div>
                  <div className="noteHead between">
                    <div className="flex">
                      <PenLine className="ic" /> My note
                    </div>
                    <small role="status">
                      {draft
                        ? problem
                          ? "Unsaved"
                          : "Saving…"
                        : data.version
                          ? "Saved"
                          : ""}
                    </small>
                  </div>
                  <textarea
                    aria-label="My note"
                    maxLength={4000}
                    value={data.note}
                    readOnly={
                      saving &&
                      (!!query.trim() ||
                        draft?.reason !== m.reason ||
                        draft?.resolved !== m.resolved)
                    }
                    placeholder="What will I do differently next time?"
                    onChange={(e) => update({ note: e.target.value })}
                  />
                  <div className="foot between">
                    <button
                      disabled={locked}
                      onClick={() => (location.hash = "attempt/" + id)}
                    >
                      Original attempt
                    </button>
                    <button
                      disabled={locked}
                      onClick={() => update({ resolved: !m.resolved })}
                    >
                      {m.resolved ? "Reopen" : "Mark resolved"}
                    </button>
                    <button
                      className="dark"
                      disabled={locked || !m.question}
                      onClick={() => start([m.record_id])}
                    >
                      <RotateCcw className="ic" />
                      Retry question
                    </button>
                  </div>
                </div>
              ) : (
                <div className="empty">
                  <h2>
                    {all.length
                      ? "No matching mistakes"
                      : "Your notebook is ready"}
                  </h2>
                  <p>
                    {all.length
                      ? "Try another filter or open all entries."
                      : "Incorrect answers from your practice sessions and mock tests will appear here."}
                  </p>
                  <button
                    className="dark"
                    onClick={() =>
                      all.length ? reset() : (location.hash = "practice")
                    }
                  >
                    {all.length ? "All entries" : "Start practice"}
                  </button>
                </div>
              )}
            </section>
          </main>
          <footer>
            <a href="#dashboard">Dashboard</a> ·{" "}
            <a href="#revision">Revision planner</a> ·{" "}
            <a href="#history">Attempt history</a>
          </footer>
          <dialog
            ref={dialog}
            aria-label="Question image"
            className={zoom ? "wide" : ""}
          >
            <div className="between">
              <h2>{m && title(m)}</h2>
              <button
                aria-label="Close"
                onClick={() => dialog.current?.close()}
              >
                <X className="ic" />
              </button>
            </div>
            {zoom ? (
              <img src={image} alt="Original question" />
            ) : (
              <>
                <p>Correct answer · {answer?.printed_answer || "—"}</p>
                <p>
                  {solution ||
                    review.error ||
                    "No worked solution is available for this question yet."}
                </p>
                <button
                  disabled={locked}
                  className="dark"
                  onClick={() =>
                    (location.hash = "assistant/" + id + "/review")
                  }
                >
                  Study assistant
                </button>
              </>
            )}
          </dialog>
        </div>
      </Design>
    </div>
  );
}
