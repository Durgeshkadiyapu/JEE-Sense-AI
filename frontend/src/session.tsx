import { Workspace, Brand, symbols } from "./Workspace";
import { Scratch } from "./Tutor";
import {
  PencilLine,
  ArrowRight,
  ArrowLeft,
  Atom,
  FlaskConical,
  Radical,
  Lightbulb,
  Info,
  List,
  Pause,
  Play,
} from "lucide-react";
import star from "./study-star.svg";
import { Tutor } from "./Tutor";
import { submission } from "./finish";
import { Climb } from "./Climb";
import { useEffect, useState, useRef } from "react";
import {
  Flag,
  ChevronRight,
  ChevronLeft,
  Clock3,
  RotateCcw,
} from "lucide-react";
import {
  api,
  useData,
  clock,
  type Attempt,
  type Review,
  type Result,
  originalPreview,
} from "./api";
import { Start, Crop, Title, Feedback } from "./common";

export function Session({ id, focus }: { id: string; focus?: string }) {
  const { data, error } = useData<Attempt>("attempt/" + id);
  if (!data) return <Feedback error={error} />;
  return data.result ? (
    <Report data={data} result={data.result} focus={focus} />
  ) : (
    <Runner data={data} />
  );
}

function Runner({ data }: { data: Attempt }) {
  const { questions, exam, guidance } = data;
  const path = "attempt/" + data.attempt_id;
  const savedPlace = data.navigation;
  const [draft, update] = useState(() => ({
    answers: data.answers,
    visited: exam?.visited ||
      (savedPlace?.visited as number[] | undefined) || [0],
    flagged:
      exam?.flagged || (savedPlace?.flagged as number[] | undefined) || [],
    position: exam?.position ?? savedPlace?.position ?? 0,
  }));
  const latest = useRef(draft),
    saved = useRef(draft),
    rev = useRef(data.revision),
    pending = useRef<Promise<boolean> | null>(null);
  const [status, setStatus] = useState("Saved"),
    [conflict, setConflict] = useState(false),
    [busy, setBusy] = useState(false);
  const [left, time] = useState(exam ? exam.deadline - exam.server_time : 0);
  const leaving = useRef(false);
  const confirm = useRef<HTMLDialogElement>(null);

  const [checked, check] = useState("");
  const [hint, setHint] = useState("");
  const [fetching, loading] = useState(false);
  const [elapsed, clockTime] = useState(0);
  useEffect(() => {
    if (exam) return;
    const start = Date.now();
    const id = setInterval(
      () => clockTime(Math.floor((Date.now() - start) / 1000)),
      1000,
    );
    return () => clearInterval(id);
  }, [exam]);
  async function quickHint() {
    loading(true);
    try {
      const info = await api<{ hint: string; scope: string }>(
        path + "/tutor/" + rid + "?stage=hint",
      );
      setHint(info.scope + " · " + info.hint);
      check(rid);
    } catch (e) {
      setHint((e as Error).message);
      check(rid);
    } finally {
      loading(false);
    }
  }
  const [invalid, bad] = useState("");
  const expired = !!exam && left <= 0;
  const locked = busy || conflict || expired;
  const { answers, position: i, flagged, visited } = draft;
  const q = questions[i],
    rid = q.record_id;
  const wholeNumber = !!exam || !!q.prompt;
  const count = Object.keys(answers).length;
  const finished = useRef(false);
  const mounted = useRef(true);
  const submitting = useRef(false);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const end = useRef(performance.now() + 1000 * left);
  const syncClock = (serverTime?: number) => {
    if (!exam || serverTime === undefined) return;
    end.current = performance.now() + 1000 * (exam.deadline - serverTime);
    time(Math.max(0, exam.deadline - serverTime));
  };
  function receipt(r: Result) {
    if (!mounted.current || finished.current) return;
    finished.current = true;
    confirm.current?.close();
    history.replaceState(null, "", "#attempt/" + data.attempt_id);
    scrollTo(0, 0);
    if (!r.exam) {
      reload();
      return;
    }
    setBusy(true);
    submission({
      auto: r.exam.expired,
      answered: r.questions.filter(
        (x) =>
          x.response !== null && x.response !== undefined && x.response !== "",
      ).length,
      total: r.questions.length,
      onScore: reload,
    });
  }
  function fail(e: unknown) {
    const err = e as Error & { status?: number };
    if (err.status === 409 || err.status === 404) setConflict(true);
    setStatus("Unsaved · " + err.message);
  }
  // A dropped response is ambiguous. Verify the complete snapshot before
  // acknowledging it, without overwriting a different tab's newer answers.
  async function persist(snap: typeof draft) {
    const revision = rev.current;
    try {
      return await api<{ revision: number; server_time?: number }>(
        exam ? "exams/" + data.attempt_id : path + "/practice-draft",
        "PUT",
        { ...snap, revision },
      );
    } catch (error) {
      const code = (error as { status?: number }).status;
      if (code && code < 500 && code !== 409) throw error;
      const stored = await api<Attempt>(path).catch(() => null);
      if (!stored) throw error;
      if (stored.result) {
        receipt(stored.result);
        return null;
      }
      const nav = stored.exam || stored.navigation;
      const same = (a: number[] | undefined, b: number[]) =>
        a?.length === b.length && b.every((i) => a.includes(i));
      if (
        (stored.revision === revision + 1 || stored.revision === revision) &&
        nav?.position === snap.position &&
        same(nav.flagged, snap.flagged) &&
        same(nav.visited, snap.visited) &&
        Object.keys(stored.answers).length ===
          Object.keys(snap.answers).length &&
        Object.entries(snap.answers).every(
          ([id, value]) => stored.answers[id] === value,
        )
      )
        return {
          revision: stored.revision,
          server_time: stored.exam?.server_time,
        };
      throw error;
    }
  }
  function flush() {
    if (pending.current) return pending.current;
    if (conflict || expired) return Promise.resolve(false);
    if (saved.current === latest.current) return Promise.resolve(true);
    pending.current = (async () => {
      while (saved.current !== latest.current) {
        const snap = latest.current;
        setStatus("Saving…");
        const res = await persist(snap);
        if (!res || finished.current || !mounted.current) return false;
        syncClock(res.server_time);
        rev.current = res.revision;
        saved.current = snap;
      }
      setStatus("Saved");
      return true;
    })()
      .catch((e) => {
        fail(e);
        return false;
      })
      .finally(() => (pending.current = null));
    return pending.current;
  }
  function change(patch: Partial<typeof draft>) {
    const next = { ...latest.current, ...patch };
    latest.current = next;
    update(next);
    setStatus("Unsaved");
  }
  useEffect(() => {
    if (locked || latest.current === saved.current) return;
    const t = setTimeout(flush, 250);
    return () => clearTimeout(t);
  }, [draft, locked]);
  useEffect(() => {
    const dirty = () => latest.current !== saved.current || !!invalid;
    // Back and Forward can change the hash without clicking a link.
    function beforeRoute(event: HashChangeEvent) {
      if (!dirty() || event.newURL !== location.href) return;
      event.stopImmediatePropagation();
      history.replaceState(null, "", event.oldURL);
      if (invalid) {
        setStatus("Correct or clear the invalid number before leaving.");
        return;
      }
      void flush().then((ok) => {
        if (ok) location.assign(event.newURL);
      });
    }
    function unload(e: BeforeUnloadEvent) {
      if (dirty() && !leaving.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    }
    function stop(e: MouseEvent) {
      if (!dirty() || !(e.target as HTMLElement).closest("a")) return;
      e.preventDefault();
      if (invalid) {
        setStatus("Correct or clear the invalid number before leaving.");
        return;
      }
      const href = (e.target as HTMLElement).closest("a")!.href;
      void flush().then((ok) => {
        if (ok) location.assign(href);
      });
    }
    function online() {
      if (dirty() && !invalid) void flush();
    }
    window.addEventListener("hashchange", beforeRoute, true);
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", stop, true);
    window.addEventListener("online", online);
    return () => {
      window.removeEventListener("hashchange", beforeRoute, true);
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", stop, true);
      window.removeEventListener("online", online);
    };
  }, [locked, invalid]);
  function reload() {
    // Dropping an invalid partial entry must not block the expiry redirect.
    leaving.current = true;
    saved.current = latest.current;
    location.reload();
  }
  useEffect(() => {
    if (!exam) return;
    let nextCheck = 0,
      backoff = 1000;
    let running = false,
      alive = true;
    async function tick() {
      const seconds = Math.max(
        0,
        Math.ceil((end.current - performance.now()) / 1000),
      );
      time(seconds);
      if (
        !seconds &&
        !running &&
        !finished.current &&
        performance.now() >= nextCheck
      ) {
        confirm.current?.close();
        running = true;
        try {
          const check = await api<Attempt>(path);
          if (alive && check.result) receipt(check.result);
          else if (alive && check.exam && check.revision >= rev.current)
            syncClock(check.exam.server_time);
        } catch {
          nextCheck = performance.now() + backoff;
          backoff = Math.min(15000, backoff * 2);
          if (alive) setStatus("Reconnecting to load your score…");
        } finally {
          running = false;
        }
      }
    }
    const t = setInterval(tick, 1000);
    const reconcile = async () => {
      if (document.hidden || finished.current || running) return;
      if (performance.now() >= end.current) {
        nextCheck = 0;
        void tick();
        return;
      }
      try {
        const check = await api<Attempt>(path);
        if (alive && check.result) receipt(check.result);
        else if (
          alive &&
          check.exam &&
          check.revision >= rev.current &&
          !pending.current
        ) {
          syncClock(check.exam.server_time);
          if (check.revision > rev.current) {
            setConflict(true);
            setStatus("Another tab saved changes. Reload to continue.");
          } else if (saved.current === latest.current)
            setStatus((s) => (s === "Reconnecting…" ? "Saved" : s));
        }
      } catch {
        if (alive) setStatus((s) => (s === "Saved" ? "Reconnecting…" : s));
      }
    };
    document.addEventListener("visibilitychange", reconcile);
    window.addEventListener("online", reconcile);
    void tick();
    return () => {
      alive = false;
      clearInterval(t);
      document.removeEventListener("visibilitychange", reconcile);
      window.removeEventListener("online", reconcile);
    };
  }, []);
  async function submit() {
    if (submitting.current || finished.current || locked) return;
    submitting.current = true;
    setBusy(true);
    try {
      if (!(await flush())) return;
      receipt(
        await api<Result>(path + "/submit?revision=" + rev.current, "POST"),
      );
    } catch (e) {
      try {
        const check = await api<Attempt>(path);
        if (check.result) {
          receipt(check.result);
          return;
        }
      } catch {}
      const code = (e as { status?: number }).status;
      if (code === 409 || code === 404) fail(e);
      else if (!finished.current) {
        // Draft persistence succeeded. Retrying flush() would be a no-op.
        setStatus("Submission unconfirmed · " + (e as Error).message);
      }
    } finally {
      confirm.current?.close();
      submitting.current = false;
      if (!finished.current) setBusy(false);
    }
  }
  function answer(v: string) {
    const values = { ...answers };
    if (v) values[rid] = v;
    else delete values[rid];
    bad("");
    change({ answers: values });
  }
  function go(n: number) {
    if (invalid) return;
    change({ position: n, visited: [...new Set([...visited, n])] });
    scrollTo(0, 0);
  }
  const flaggedHere = flagged.includes(i);
  const multi = questions.length > 1;

  const [padOpened, markOpened] = useState(false);
  const [panel, popup] = useState<"pad" | "rules" | "review" | "pause" | null>(
    null,
  );
  const extra = useRef<HTMLDialogElement>(null);
  const [pausedAt, freeze] = useState(0);
  const [pausedFor, totalPause] = useState(0);
  useEffect(() => {
    if (panel && !extra.current?.open) extra.current?.showModal();
    if (!panel) extra.current?.close();
  }, [panel]);
  function dismiss() {
    if (panel === "pause") {
      totalPause((v) => v + elapsed - pausedAt);
    }
    popup(null);
  }
  useEffect(() => {
    if (expired || finished.current) extra.current?.close();
  }, [expired]);
  const [chunk, browse] = useState<number | null>(null);
  const info = useData<{ items: { study_topic?: string }[] }>(
    "library?limit=1&q=" + encodeURIComponent(rid) + "&supplemental=true",
  );
  const title = info.data?.items[0]?.study_topic || q.subject;
  const group = (s: string) =>
    questions.map((r, n) => ({ r, n })).filter((x) => x.r.subject === s);
  const topics = symbols.filter((s) => group(s).length);
  const part = exam ? group(q.subject) : questions.map((r, n) => ({ r, n }));
  const local = part.findIndex((x) => x.n === i);
  const flags = part.filter((x) => flagged.includes(x.n)).length;
  const done = part.filter((x) => answers[x.r.record_id]).length;
  const percent = Math.round((100 * done) / part.length);
  const category = (n: number) =>
    flagged.includes(n)
      ? answers[questions[n].record_id]
        ? "both"
        : "marked"
      : answers[questions[n].record_id]
        ? "answered"
        : visited.includes(n)
          ? "skipped"
          : "fresh";
  const pages = Math.ceil(part.length / 25);
  const currentChunk = chunk ?? Math.floor(local / 25);
  const navigate = (n: number) => {
    if (locked || invalid || n < 0 || n >= questions.length) return;
    browse(null);
    go(n);
    if (panel) dismiss();
  };
  const subjectIcon = (subject: string) => {
    const Icon =
      subject === "Physics"
        ? Atom
        : subject === "Chemistry"
          ? FlaskConical
          : Radical;
    return <Icon />;
  };
  function palette(list: typeof part) {
    return (
      <div className="numbers">
        {list.map(({ n }) => (
          <button
            key={n}
            className={category(n)}
            aria-current={i === n ? "step" : undefined}
            disabled={locked || !!invalid}
            aria-label={
              "Question " +
              (part.findIndex((x) => x.n === n) + 1) +
              " " +
              category(n)
            }
            onClick={() => navigate(n)}
          >
            {part.findIndex((x) => x.n === n) + 1}
          </button>
        ))}
      </div>
    );
  }
  const numberField = useRef<HTMLInputElement>(null);
  const submitButton = () => confirm.current?.showModal();
  const timerText = clock(
    Math.max(0, (panel === "pause" ? pausedAt : elapsed) - pausedFor),
  );
  const state = (
    <div className="draftInfo">
      {" "}
      <span role="status">
        {expired
          ? status.startsWith("Reconnecting")
            ? status
            : "Time up · Loading score…"
          : invalid
            ? "Unsaved · Invalid number"
            : status}
      </span>
      {conflict ? (
        <button
          onClick={() => {
            if (
              window.confirm(
                "Discard local edits and reload the saved version?",
              )
            )
              reload();
          }}
        >
          Reload
        </button>
      ) : status.startsWith("Submission unconfirmed") && !expired ? (
        <button disabled={locked || !!invalid} onClick={submitButton}>
          Review & submit
        </button>
      ) : (
        status.startsWith("Unsaved ·") && (
          <button onClick={() => flush()}>Retry</button>
        )
      )}
    </div>
  );
  const head = (
    <div className="sessionTop">
      {exam ? (
        <>
          <Brand />
          <strong>JEE Main · Mock</strong>
        </>
      ) : (
        <>
          <strong>Practice</strong>
          <span>/</span>
          <span>{guidance ? "Revision" : "Practice session"}</span>
        </>
      )}
      <div className="spacer" />
      {exam ? (
        <b className="examTime" role="timer">
          <Clock3 />
          {clock(left)}
        </b>
      ) : (
        <button
          className="watch"
          aria-label="Pause session"
          onClick={() => {
            freeze(elapsed);
            popup("pause");
          }}
        >
          <Clock3 />
          {timerText.startsWith("00:") ? timerText.slice(3) : timerText}
          <Pause />
        </button>
      )}
      <button
        disabled={locked || !!invalid}
        className={exam ? "sun" : ""}
        onClick={submitButton}
      >
        {exam ? "Submit test" : "End session"}
      </button>
    </div>
  );
  const padButton = (
    <button
      disabled={locked}
      onClick={() => {
        markOpened(true);
        popup("pad");
      }}
    >
      <PencilLine />
      {exam ? "Rough work" : "Scratchpad"}
    </button>
  );
  return (
    <div className={"studyRoom " + (exam ? "sim" : "drill")}>
      {!exam && <Workspace />}
      <div className="sessionBand">{head}</div>
      <div className="sessionBody">
        {exam ? (
          <div className="subjectLine">
            {topics.map((s) => {
              const g = group(s);
              return (
                <button
                  key={s}
                  disabled={!!invalid || locked}
                  aria-pressed={q.subject === s}
                  onClick={() => navigate(g[0].n)}
                >
                  {subjectIcon(s)}
                  {s}
                  <small>
                    {g.filter((x) => answers[x.r.record_id]).length}/{g.length}
                  </small>
                </button>
              );
            })}
            <div className="spacer" />
            <button onClick={() => popup("rules")}>
              <Info />
              Instructions
            </button>
            {padButton}
          </div>
        ) : (
          <div className="unit">
            <div>
              <b>
                {subjectIcon(q.subject)} {q.subject}
              </b>
              <h1>{title}</h1>
            </div>
            {padButton}
          </div>
        )}
        {guidance?.hint && <p>{guidance.hint}</p>}
        <div className="examColumns">
          <fieldset className="questionPanel" disabled={locked}>
            {exam && (
              <div className="sections">
                {["MCQ", "NUMERICAL"].map((k, j) => {
                  const first = part.find((x) => x.r.type === k);
                  return (
                    first && (
                      <button
                        disabled={!!invalid}
                        key={k}
                        aria-pressed={q.type === k}
                        onClick={() => navigate(first.n)}
                      >
                        Section {j ? "B" : "A"}
                      </button>
                    )
                  );
                })}
                <div className="spacer" />
                {q.type === "MCQ" ? "MCQ" : "Integer"} <b>+4</b>
                <b>−1</b>
              </div>
            )}
            <div className="questionBody">
              <div className="qTop">
                <strong>Question {local + 1}</strong> of {part.length}{" "}
                {q.repeat && <span>Repeat practice</span>}
                <span>{q.type === "MCQ" ? "Single correct" : "Numerical"}</span>
                <div className="spacer" />
                <button
                  aria-pressed={flaggedHere}
                  onClick={() =>
                    change({
                      flagged: flaggedHere
                        ? flagged.filter((n) => n !== i)
                        : [...flagged, i],
                    })
                  }
                >
                  <Flag />
                  {flaggedHere
                    ? "Remove flag"
                    : exam
                      ? "Mark for review"
                      : "Flag"}
                </button>
              </div>
              {q.prompt && !q.prompt.diagram ? (
                <p className="originalStem">{q.prompt.stem}</p>
              ) : (
                <Crop
                  key={"crop" + rid}
                  path={path + "/image/" + rid}
                  label={"Question " + (local + 1) + " · " + title}
                  alt={q.prompt?.stem}
                  promptHeight={q.prompt?.prompt_height}
                />
              )}
              <div className={"answerGrid" + (q.prompt ? " originalChoices" : "")}>
                {q.type === "MCQ" ? (
                  [1, 2, 3, 4].map((n) => (
                    <button
                      className="choice"
                      key={n}
                      aria-pressed={answers[rid] === String(n)}
                      onClick={() => answer(String(n))}
                    >
                      <span>{q.prompt ? n : String.fromCharCode(64 + n)}</span>
                      {q.prompt?.choices[n - 1] || "Option " + n}
                    </button>
                  ))
                ) : (
                  <input
                    ref={numberField}
                    key={rid}
                    aria-label="Numerical answer"
                    defaultValue={answers[rid] || ""}
                    placeholder={wholeNumber ? "Enter an integer" : "Enter a number"}
                    maxLength={80}
                    onChange={(e) => {
                      const v = e.target.value.trim();
                      if (
                        v &&
                        !(
                          wholeNumber
                            ? /^[+-]?[0-9]+$/
                            : /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i
                        ).test(v)
                      ) {
                        bad(
                          wholeNumber
                            ? "Enter a whole number. Edit not saved."
                            : "Enter a number. Edit not saved.",
                        );
                        return;
                      }
                      answer(v);
                    }}
                  />
                )}
              </div>
              {invalid && <p role="alert">{invalid}</p>}
            </div>
            <div className="questionActions">
              <button
                disabled={i === 0 || !!invalid}
                onClick={() => navigate(i - 1)}
              >
                <ArrowLeft />
                Previous
              </button>
              <div className="spacer" />
              <button
                disabled={!answers[rid] && !invalid}
                onClick={() => {
                  if (numberField.current) numberField.current.value = "";
                  answer("");
                }}
              >
                Clear response
              </button>
              {!exam && i + 1 < questions.length && !answers[rid] && (
                <button disabled={!!invalid} onClick={() => navigate(i + 1)}>
                  Skip
                </button>
              )}
              <button
                className="pine"
                disabled={!!invalid}
                onClick={() => {
                  if (i + 1 < questions.length) navigate(i + 1);
                  else if (multi || exam) submitButton();
                  else submit();
                }}
              >
                {i + 1 < questions.length
                  ? "Save & next"
                  : exam
                    ? "Review test"
                    : multi
                      ? "Finish session"
                      : "Check answer"}
                <ArrowRight />
              </button>
            </div>
          </fieldset>
          <div className="sessionTools">
            <section className="paletteCard">
              <div className="toolTitle">
                <h2>{exam ? "Question palette" : "Your session"}</h2>
                <span>
                  {exam ? q.subject : done + "/" + part.length + " done"}
                </span>
              </div>
              {exam ? (
                <>
                  <div className="toolTitle">
                    {done} of {part.length} answered <b>{percent}%</b>
                  </div>
                  <progress max="100" value={percent} />
                  {["MCQ", "NUMERICAL"].map((k, j) => (
                    <div key={k}>
                      <h4>
                        {j
                          ? "Section B · Numerical"
                          : "Section A · Multiple choice"}
                      </h4>
                      {palette(part.filter((x) => x.r.type === k))}
                    </div>
                  ))}
                  <div className="legend">
                    {[
                      ["answered", "Answered"],
                      ["skipped", "Skipped"],
                      ["fresh", "Not visited"],
                      ["marked", "For review"],
                      ["both", "Answered & marked"],
                      ["current", "Current"],
                    ].map(([key, label]) => (
                      <span key={key}>
                        <i className={key} />
                        {key === "current"
                          ? 1
                          : part.filter(
                              (x) => x.n !== i && category(x.n) === key,
                            ).length}{" "}
                        {label}
                      </span>
                    ))}
                  </div>
                  <button className="outline" onClick={() => popup("review")}>
                    <List />
                    Review all subjects
                  </button>
                </>
              ) : (
                <>
                  {pages > 1 && (
                    <div className="toolTitle">
                      <button
                        disabled={!currentChunk}
                        onClick={() => browse(currentChunk - 1)}
                      >
                        ←
                      </button>
                      {currentChunk + 1} / {pages}
                      <button
                        disabled={currentChunk >= pages - 1}
                        onClick={() => browse(currentChunk + 1)}
                      >
                        →
                      </button>
                    </div>
                  )}
                  {palette(
                    part.slice(currentChunk * 25, currentChunk * 25 + 25),
                  )}
                  <div className="summaryLine">
                    <span>{done} answered</span>
                    <span>{flags} flagged</span>
                    <span>{part.length - done} left</span>
                  </div>
                </>
              )}
            </section>
            {!exam && (
              <section className="clue">
                <img src={star} alt="" />
                <h2>Need a hint?</h2>
                <p>
                  {checked === rid
                    ? hint
                    : "Get a clue without seeing the answer."}
                </p>
                <button
                  disabled={fetching}
                  className="outline"
                  onClick={quickHint}
                >
                  <Lightbulb />
                  {fetching ? "Checking…" : "Get a hint"}
                </button>
                <a href={"#assistant/" + data.attempt_id + "/" + rid}>
                  Open study assistant <ArrowRight />
                </a>
              </section>
            )}
            {state}
            <a className="leave" href="#history">
              {exam ? "Exit · timer continues" : "Pause & exit"}
            </a>
          </div>
        </div>
      </div>
      <dialog
        className="roomDialog"
        ref={extra}
        aria-labelledby="tool-heading"
        onCancel={(e) => {
          e.preventDefault();
          dismiss();
        }}
      >
        <div className="toolTitle">
          <h2 id="tool-heading">
            {panel === "pad"
              ? "Scratchpad"
              : panel === "rules"
                ? "Instructions"
                : panel === "pause"
                  ? "Session paused"
                  : "Review all subjects"}
          </h2>
          <button onClick={dismiss} aria-label="Close">
            ×
          </button>
        </div>
        {panel === "pause" && (
          <button className="pine" onClick={dismiss}>
            <Play />
            Resume practice
          </button>
        )}
        {panel === "rules" && (
          <p>
            Each correct answer earns 4 marks. A wrong response loses 1. Blank
            answers score 0. Flagged answers count. Use whole numbers in Section
            B. The timer continues when you leave and the server grades saved
            answers at expiry.
          </p>
        )}
        {exam ? (
          <textarea
            hidden={panel !== "pad"}
            aria-label="Rough work"
            placeholder="Temporary working · clears on reload"
          />
        ) : (
          <div hidden={panel !== "pad"}>
            {padOpened && <Scratch key={rid} rid={rid} transcript="" />}
          </div>
        )}
        {panel === "review" &&
          topics.map((s) => (
            <button
              key={s}
              className="outline"
              onClick={() =>
                navigate(
                  group(s).find((x) => !answers[x.r.record_id])?.n ??
                    group(s)[0].n,
                )
              }
            >
              {s} · {group(s).filter((x) => answers[x.r.record_id]).length}/
              {group(s).length} answered ·{" "}
              {group(s).filter((x) => flagged.includes(x.n)).length} flagged
            </button>
          ))}
      </dialog>
      <dialog
        className="roomDialog"
        ref={confirm}
        aria-labelledby="submit-heading"
      >
        <div className="tile space-y-4">
          <h2 id="submit-heading">Submit your answers?</h2>
          <p>
            {count} answered · {questions.length - count} blank.{" "}
            {exam && "Flagged answers count."} This is final.
          </p>
          <div className="line">
            <button disabled={busy} onClick={() => confirm.current?.close()}>
              Go back
            </button>
            <button className="primary" disabled={locked} onClick={submit}>
              Confirm submission
            </button>
          </div>
        </div>
      </dialog>
    </div>
  );
}
function Reason({
  path,
  item,
  reasons,
}: {
  path: string;
  item: Review["items"][string];
  reasons: Review["reasons"];
}) {
  const [reason, set] = useState(item.reason || ""),
    [busy, wait] = useState(false),
    [err, fail] = useState("");
  return (
    <div className="mt-4">
      <label>
        What happened?{" "}
        <select
          value={reason}
          disabled={busy}
          onChange={async (e) => {
            const val = e.target.value;
            wait(true);
            fail("");
            try {
              await api(path + "?reason=" + encodeURIComponent(val), "PUT");
              set(val);
            } catch {
              fail("Could not save. Try again.");
            } finally {
              wait(false);
            }
          }}
        >
          <option value="">Choose a reason</option>
          {Object.entries(reasons).map(([id, [name]]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <p role="status">{err || reasons[reason]?.[1]}</p>
    </div>
  );
}
function Report({
  data,
  result,
  focus,
}: {
  data: Attempt;
  result: Result;
  focus?: string;
}) {
  const path = "attempt/" + data.attempt_id;
  const { data: review, error } = useData<Review>(path + "/review");
  const [filter, set] = useState("All");
  const correct = result.questions.filter((q) => q.marks === 4).length,
    wrong = result.questions.filter((q) => q.marks === -1).length;
  const [index, choose] = useState(
    Math.max(
      0,
      result.questions.findIndex((q) => q.record_id === focus),
    ),
  );
  const rows = result.questions
    .map((q, i) => ({ ...q, i }))
    .filter(
      (q) =>
        filter === "All" ||
        data.questions[q.i].subject === filter ||
        (filter === "Flagged" && q.flagged) ||
        (filter === "Incorrect" && q.marks === -1) ||
        (filter === "Skipped" && q.marks === 0),
    );
  const q = rows.find((r) => r.i === index) || rows[0];
  const item = q && review?.items[q.record_id];
  return (
    <Climb
      data={data}
      result={result}
      focus={focus}
      pick={(s) => {
        set(s || "All");
        choose(-1);
      }}
    >
      <Breakdown path={path} />
      {result.exam && (
        <p className="mb-4">
          {result.exam.expired ? "Time expired" : "Submitted"} ·{" "}
          {clock(result.exam.elapsed)} ·{" "}
          {result.questions.filter((q) => q.flagged).length} flagged
        </p>
      )}
      <div className="tabs mb-4">
        {[
          "All",
          "Incorrect",
          "Skipped",
          "Flagged",
          ...new Set(data.questions.map((x) => x.subject)),
        ].map((t) => (
          <button
            key={t}
            aria-pressed={filter === t}
            onClick={() => {
              set(t);
              choose(-1);
            }}
          >
            {t}
          </button>
        ))}
      </div>
      {q ? (
        <article className="panel tile">
          <div className="between">
            <h3>{item?.chapter || data.questions[q.i].subject}</h3>
            <select
              aria-label="Review question"
              value={q.i}
              onChange={(e) => choose(+e.target.value)}
            >
              {rows.map((r) => (
                <option key={r.i} value={r.i}>
                  Question {r.i + 1} · {r.marks === 4 ? "+4" : r.marks}
                </option>
              ))}
            </select>
          </div>
          <Crop
            key={q.record_id}
            label={"Question " + (q.i + 1)}
            path={path + "/image/" + q.record_id}
          />
          <div className="line">
            <strong>Your answer {q.response || "—"}</strong>
            <span>{originalPreview ? "Correct answer" : "Printed answer"} {q.printed_answer}</span>
            <b className="badge">
              {q.marks === 4 ? "+4" : q.marks} marks{" "}
              {q.flagged ? "· Flagged" : ""}
            </b>
          </div>
          {error && <p className="error">{error}</p>}
          <Tutor
            key={"help-" + q.record_id}
            path={path}
            rid={q.record_id}
            done
          />
          <Start url="practice" body={{ ids: [q.record_id] }}>
            Retry question
          </Start>
          {item?.explanation ? (
            <div className="solution">
              <strong>Worked solution{originalPreview ? " · JEE Sense original" : ""}</strong>
              <p>{item.explanation}</p>
            </div>
          ) : (
            review &&
            q.marks < 0 && (
              <p className="mt-4">No worked solution available yet.</p>
            )
          )}
          {review && item?.can_reflect && (
            <Reason
              key={"reason-" + q.record_id}
              item={item}
              reasons={review.reasons}
              path={path + "/review/" + q.record_id}
            />
          )}
        </article>
      ) : (
        <p>No questions in this group.</p>
      )}
    </Climb>
  );
}

type Mark = { score: number; maximum: number; accuracy: number | null };
function Breakdown({ path }: { path: string }) {
  const { data, error } = useData<{
    chapters: (Mark & { name: string | null })[];
    subjects: Record<string, Mark>;
  }>(path + "/results");
  if (!data) return <Feedback error={error} />;
  return (
    <details className="panel tile mb-4">
      <summary>Subject & chapter performance</summary>
      {[
        ...Object.entries(data.subjects).map(([name, s]) => ({ ...s, name })),
        ...data.chapters,
      ].map((x, i) => (
        <p key={i}>
          {x.name || "Unclassified"} · {x.score} / {x.maximum} ·{" "}
          {x.accuracy === null
            ? "No answers"
            : x.accuracy + "% correct among answered"}
        </p>
      ))}
    </details>
  );
}
