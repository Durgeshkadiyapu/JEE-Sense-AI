import { Book } from "./Book";
import { useEffect, useState, useRef, type ReactNode } from "react";
import {
  BookOpen,
  RotateCcw,
  Timer,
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

  const [plan, setPlan] = useState<Plan | null>(null);
  const [failed, fail] = useState(false);
  const [retry, reload] = useState(0);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState(false);
  const [changed, stale] = useState(false);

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
  const greetingName = (d.preferredName?.trim() || d.name.trim()).replace(
    /\s+/g,
    " ",
  );
  const longest = Math.max(
    ...greetingName.split(" ").map((part) => Array.from(part).length),
  );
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
  }, [chapterId, minutes, preview, retry, timed]);
  useEffect(() => {
    const dialog = modal.current!;
    if (panel && !dialog.open) dialog.showModal();
    if (!panel && dialog.open) dialog.close();
  }, [panel]);
  const choose = (key: string | null) => {
    pick(key);
    open(null);
  };
  function visit(dest: Destination, key?: string) {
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
      <main>
        <div className="dawn">
          <header className="line">
            <div className="flex">
              <strong>Dashboard</strong>
              <span className="date">{d.dateLabel}</span>
            </div>
            {headerControl}
          </header>
          <div className="wrap">
            <section className="hero">
              <div className="copy">
                <h1>
                  {d.returning ? "Welcome back" : "Welcome"}
                  {greetingName ? (
                    <>
                      {", "}
                      <span
                        className="greetingName"
                        style={{
                          fontSize:
                            "clamp(1.35rem, " +
                            Math.min(
                              150 / (longest + 1),
                              greetingName.length > 16 ? 8 : 15,
                            ) +
                            "cqi, 1em)",
                        }}
                      >
                        {greetingName}!
                      </span>
                    </>
                  ) : (
                    "!"
                  )}
                </h1>
                {d.resume && (
                  <button
                    className="resumeRow"
                    onClick={() => visit("resume", d.resume?.id)}
                  >
                    Resume {d.resume.title}
                    <ArrowRight />
                  </button>
                )}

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
                        : (active?.reason?.replace(
                            /\b1 retries\b/g,
                            "1 retry",
                          ) ?? "Checking available questions…")}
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
              <Book />
            </section>
          </div>
        </div>
        <div className="wrap">
          <div className="grid">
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
                  {active.count - active.reviews - (active.repeats || 0)} new
                  {!!active.repeats && ` · ${active.repeats} repeat`}
                </p>
                <small>{active.reason}</small>
                {active.priorityNote && <small>{active.priorityNote}</small>}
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
