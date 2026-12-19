import { useEffect, useState, useRef, type ReactNode } from "react";
import {
  LayoutDashboard,
  BookOpen,
  RotateCcw,
  Timer,
  ChartNoAxesCombined,
  ListChecks,
  CircleHelp,
  ChevronsUpDown,
  Menu,
  Sparkles,
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  ChevronDown,
  Atom,
  FlaskConical,
  Radical,
  Clock,
  Layers,
} from "lucide-react";
import {
  score,
  checkPlan,
  type Actions,
  type DashboardData,
  type Chapter,
  type Plan,
  type Destination,
} from "./model";
import { TimeDial } from "./TimeDial";

type Props = Actions & { data: DashboardData; headerControl?: ReactNode };
const symbols = {
  Physics: Atom,
  Chemistry: FlaskConical,
  Mathematics: Radical,
};
function Badge({ chapter: c }: { chapter: Chapter }) {
  const Icon = symbols[c.subject];
  return (
    <i className={"s" + Object.keys(symbols).indexOf(c.subject)}>
      <Icon />
    </i>
  );
}
const nav = [
  ["practice", "Practice", BookOpen],
  ["revision", "Revision", RotateCcw],
  ["mock", "Mock tests", Timer],
  ["performance", "Performance", ChartNoAxesCombined],
  ["plan", "Study plan", ListChecks],
] as const;
const qty = (n: number, word = "question") =>
  n + " " + word + (n === 1 ? "" : "s");
type Panel = "topic" | "preview" | "time" | null;
export default function Dashboard({
  data: d,
  headerControl,
  go,
  preview,
  start,
}: Props) {
  const [choice, pick] = useState<string | null | undefined>(undefined);
  const [minutes, change] = useState(
    Math.max(10, Math.min(60, Math.round(d.minutes / 5) * 5)),
  );
  const [panel, open] = useState<Panel>(null);
  const [menu, setMenu] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [failed, fail] = useState(false);
  const [retry, reload] = useState(0);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState(false);
  const [changed, stale] = useState(false);
  const drawer = useRef<HTMLElement>(null);
  const timed = d.mock?.status === "In progress";
  const modal = useRef<HTMLDialogElement>(null);
  const lock = useRef(false);
  const request = useRef("");
  const id = choice === undefined ? d.recommendedId : choice;
  const focus = d.chapters.find((c) => c.id === id);
  const chapterId = focus?.id ?? null;
  const title = focus?.name ?? "Mixed practice";
  const Icon = focus ? symbols[focus.subject] : Layers;
  const featured = d.featuredIds
    .map((key) => d.chapters.find((c) => c.id === key))
    .filter((c): c is Chapter => !!c);
  const active =
    plan?.minutes === minutes && plan.chapterId === chapterId ? plan : null;
  const first = d.name.trim().split(/\s+/)[0] || "there";
  const initials = d.name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((s) => s[0])
    .join("")
    .toUpperCase();
  useEffect(() => {
    if (timed) return;
    const controller = new AbortController();
    const selection = { chapterId, minutes };
    stale(false);
    setPlan(null);
    fail(false);
    setStartError(false);
    const timer = setTimeout(async () => {
      try {
        const result = checkPlan(
          await preview(selection, controller.signal),
          selection,
        );
        if (!controller.signal.aborted) {
          request.current = crypto.randomUUID();
          setPlan(result);
        }
      } catch {
        if (!controller.signal.aborted) fail(true);
      }
    }, 120);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [chapterId, minutes, preview, retry]);
  useEffect(() => {
    const dialog = modal.current!;
    if (panel && !dialog.open) dialog.showModal();
    if (!panel && dialog.open) dialog.close();
  }, [panel]);
  useEffect(() => {
    if (!menu) return;
    const dismiss = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMenu(false);
        drawer.current?.parentElement
          ?.querySelector<HTMLButtonElement>("#menu")
          ?.focus();
      }
    };
    document.addEventListener("keydown", dismiss);
    drawer.current?.querySelector<HTMLButtonElement>("#home")?.focus();
    return () => document.removeEventListener("keydown", dismiss);
  }, [menu]);
  const choose = (key: string | null) => {
    pick(key);
    open(null);
  };
  function visit(dest: Destination, key?: string) {
    setMenu(false);
    go(dest, key);
  }
  async function begin() {
    if (lock.current || !active?.count) return;
    lock.current = true;
    setStarting(true);
    setStartError(false);
    try {
      await start(active, request.current);
      open(null);
      reload((n) => n + 1);
    } catch (e) {
      stale((e as { status?: number }).status === 409);
      setStartError(true);
    } finally {
      lock.current = false;
      setStarting(false);
    }
  }
  return (
    <div className="jeeDash">
      <aside ref={drawer} className={menu ? "open" : ""}>
        <div className="brand">
          <svg viewBox="0 0 44 44" fill="currentColor" aria-hidden="true">
            <path d="M2 13Q12 14 20 22V40Q12 33 2 33ZM42 13Q32 14 24 22V40Q32 33 42 33ZM22 0Q23 9 32 10Q23 11 22 20Q21 11 12 10Q21 9 22 0" />
          </svg>
          JEE Sense<span>AI</span>
        </div>
        <nav aria-label="Workspace">
          <small>Workspace</small>
          <button
            id="home"
            aria-current="page"
            onClick={() => {
              setMenu(false);
              window.scrollTo(0, 0);
            }}
          >
            <LayoutDashboard />
            Dashboard
          </button>
          {nav.map(([dest, label, Symbol]) => (
            <div key={dest}>
              {dest === "performance" && (
                <small className="subhead">My progress</small>
              )}
              <button onClick={() => visit(dest)}>
                <Symbol />
                {label}
                {dest === "revision" && d.dueCount > 0 && <b>{d.dueCount}</b>}
              </button>
            </div>
          ))}
        </nav>
        <div className="foot">
          <button onClick={() => visit("help")}>
            <CircleHelp />
            Help &amp; tips
          </button>
          <button className="profile" onClick={() => visit("profile")}>
            <i>{initials}</i>
            <span>
              {d.name}
              <small>{d.profileLabel}</small>
            </span>
            <ChevronsUpDown />
          </button>
        </div>
      </aside>
      <button
        id="veil"
        aria-label="Close menu"
        onClick={() => setMenu(false)}
      />
      <main>
        <header className="line">
          <div className="flex">
            <button
              id="menu"
              aria-label="Toggle navigation"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              <Menu />
            </button>
            <strong>Dashboard</strong>
            <span className="date">{d.dateLabel}</span>
          </div>
          {headerControl}
        </header>
        <div className="wrap">
          <div className="line greeting">
            <h1>
              <span>
                {d.returning ? "Welcome back" : "Welcome"}, {first}!
              </span>
              <svg
                viewBox="0 0 40 40"
                width="35"
                stroke="#f6b325"
                strokeLinecap="round"
                strokeWidth="4"
                aria-hidden="true"
              >
                <path d="M5 17L9 4M15 22L30 8M22 33L37 30" />
              </svg>
            </h1>
          </div>
          {d.resume && (
            <button
              className="resumeRow"
              onClick={() => visit("resume", d.resume?.id)}
            >
              Resume {d.resume.title}
              <ArrowRight />
            </button>
          )}
          <div className="grid">
            <section className="hero">
              <div className="copy">
                <div className="tag">
                  <Sparkles />
                  {focus
                    ? focus.id === d.recommendedId
                      ? "Recommended for you"
                      : "Your chosen focus"
                    : "Try this first"}
                </div>
                <h2>{title}</h2>
                <div id="meta" className="flex">
                  <Icon />
                  {focus?.subject ?? "Mixed"}
                  <b />
                  <BookOpen />
                  {timed
                    ? "Paused"
                    : active
                      ? qty(active.count)
                      : failed
                        ? "Unavailable"
                        : "Planning…"}
                  <b />
                  <Clock />
                  {minutes} min
                </div>
                <p id="reason" aria-live="polite">
                  {timed
                    ? "Return to your timed mock to finish it before practising."
                    : failed
                      ? "Couldn’t load your session."
                      : active?.count === 0
                        ? "No available questions. Choose another topic."
                        : (active?.reason ?? "Checking available questions…")}
                </p>
                <div className="actions flex">
                  {timed ? (
                    <button
                      className="primary"
                      onClick={() => visit("mock", d.mock?.id)}
                    >
                      Resume mock <ArrowRight />
                    </button>
                  ) : failed ? (
                    <button
                      className="primary"
                      onClick={() => reload((n) => n + 1)}
                    >
                      Try again
                    </button>
                  ) : (
                    <button
                      className="primary"
                      disabled={!active?.count}
                      onClick={() => open("preview")}
                    >
                      Preview session <ArrowRight />
                    </button>
                  )}
                  <button disabled={timed} onClick={() => open("topic")}>
                    Change topic <ChevronDown />
                  </button>
                </div>
              </div>
              <div className="ride" aria-hidden="true" />
            </section>
            <TimeDial
              minutes={minutes}
              change={change}
              help={() => open("time")}
            />
            <section className="sheet">
              <div className="line">
                <h3>
                  {d.returning ? "Chapter performance" : "Explore chapters"}
                </h3>
                <button className="link" onClick={() => visit("performance")}>
                  Details <ArrowUpRight />
                </button>
              </div>
              <p>
                {d.returning
                  ? "Accuracy across up to 5 recent attempts per chapter"
                  : "Pick a topic to build your first session."}
              </p>
              <div id="performance">
                {featured.map((c) => {
                  const { right, total, percent } = score(c);
                  return (
                    <button
                      key={c.id}
                      disabled={timed}
                      className={percent !== null && percent < 60 ? "weak" : ""}
                      onClick={() => {
                        choose(c.id);
                        open("preview");
                      }}
                    >
                      <Badge chapter={c} />
                      <span>
                        {c.name}
                        <small>{c.subject}</small>
                      </span>
                      {total > 0 && (
                        <span className="blocks" aria-hidden="true">
                          {Array.from({ length: total }, (_, i) => (
                            <i className={i < right ? "filled" : ""} key={i} />
                          ))}
                        </span>
                      )}
                      <b>{percent === null ? "Choose" : percent + "%"}</b>
                      <ChevronRight />
                    </button>
                  );
                })}
                {!featured.length && (
                  <button disabled={timed} onClick={() => open("topic")}>
                    Choose a topic <ChevronRight />
                  </button>
                )}
              </div>
            </section>
            <section className="up">
              <h3>Up next</h3>
              <div id="reviews">
                <button onClick={() => visit("revision")}>
                  <i>
                    <RotateCcw />
                  </i>
                  <span>
                    Revision queue
                    <small>
                      {d.dueCount
                        ? qty(d.dueCount) +
                          " · " +
                          qty(d.dueChapters, "chapter")
                        : "You’re all caught up."}
                    </small>
                    {d.dueCount > 0 && <em>Due today</em>}
                  </span>
                  <ChevronRight />
                </button>
              </div>
              <button
                className="mock"
                onClick={() => visit("mock", d.mock?.id)}
              >
                <i>
                  <Timer />
                </i>
                <span>
                  {d.mock?.title ?? "Mock tests"}
                  <small>
                    {d.mock?.description ?? "Explore available tests"}
                  </small>
                  {d.mock && <em>{d.mock.status}</em>}
                </span>
                <ArrowUpRight />
              </button>
            </section>
          </div>
        </div>
      </main>
      <dialog
        ref={modal}
        aria-labelledby="dialogTitle"
        onCancel={(e) => {
          e.preventDefault();
          if (!starting) open(null);
        }}
      >
        <div className="line">
          <h3 id="dialogTitle">
            {panel === "topic"
              ? "Change topic"
              : panel === "time"
                ? "Time available"
                : "Session preview"}
          </h3>
          <button
            id="close"
            disabled={starting}
            aria-label="Close"
            onClick={() => open(null)}
          >
            ×
          </button>
        </div>
        {panel === "topic" && (
          <>
            <button className="option" onClick={() => choose(null)}>
              <Layers />
              Mixed practice
            </button>
            {d.chapters.map((c) => (
              <button
                key={c.id}
                className="option"
                onClick={() => choose(c.id)}
              >
                <Badge chapter={c} />
                <span>
                  {c.name}
                  <small>
                    {c.subject}
                    {c.due > 0 ? " · " + c.due + " due" : ""}
                  </small>
                </span>
                <ChevronRight />
              </button>
            ))}
          </>
        )}
        {panel === "time" && (
          <p>
            Drag the dial or use the arrow keys to set 10–60 minutes. Preview
            the mix of review and new questions before starting.
          </p>
        )}
        {panel === "preview" &&
          (failed ? (
            <button onClick={() => reload((n) => n + 1)}>Retry preview</button>
          ) : !active ? (
            <p role="status">Loading session…</p>
          ) : (
            <>
              <div className="preview">
                <h2>{title}</h2>
                {qty(active.count)} · {active.minutes} min
                <p>
                  {active.reviews} due for review ·{" "}
                  {active.count - active.reviews} new
                </p>
                <small>{active.reason}</small>
                {active.reviews > 0 && (
                  <small>
                    These are practice repeats. Complete scheduled checks in
                    Revision.
                  </small>
                )}
              </div>
              {startError && (
                <p role="alert">
                  {changed
                    ? "Availability changed. Refresh the plan."
                    : "Couldn’t confirm the session. Retry to check its status."}
                </p>
              )}
              <button
                className="primary"
                disabled={!active.count || starting}
                onClick={changed ? () => reload((n) => n + 1) : begin}
              >
                {changed
                  ? "Refresh plan"
                  : starting
                    ? "Starting…"
                    : "Start session"}{" "}
                <ArrowRight />
              </button>
              <button
                className="plain"
                disabled={starting || timed}
                onClick={() => open("topic")}
              >
                Change topic
              </button>
            </>
          ))}
      </dialog>
    </div>
  );
}
