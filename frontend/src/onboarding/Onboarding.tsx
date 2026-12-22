import { useEffect, useRef, useState } from "react";
import { icons, pictures, Chalk, Brand, Art, Pocket } from "./Illustrations";
import { steps, topics, samples } from "./content";

const stages = ["Class 11", "Class 12", "Drop year", "General prep"] as const;
const subjects = [
  "Physics",
  "Chemistry",
  "Mathematics",
  "Balanced mix",
] as const;
const labels = ["Stage", "Focus", "Time"];
const durations = [10, 20, 30, 45] as const;
const counts = [4, 8, 12, 18];
const reasons = [
  "Start with Class 11 foundations",
  "Start with Class 12 topics that also support board prep",
  "Start with a revision set for your next attempt",
  "Start with a general warm-up",
];
export type Preferences = {
  stage: (typeof stages)[number];
  focus: (typeof subjects)[number];
  minutes: (typeof durations)[number];
};
export type Plan = {
  parts: { topic: string; count: number }[];
  reviewMinutes: number;
  token?: string;
};
type Props = {
  preview: (choices: Preferences, signal: AbortSignal) => Promise<Plan>;
  confirm: (
    choices: Preferences,
    plan: Plan,
    requestId: string,
  ) => Promise<void>;
  onContinue?: () => void;
};
type Answers = [number | null, number | null, number | null];
function Icon({ name, n = 24 }: { name: string; n?: number }) {
  return (
    <svg
      aria-hidden="true"
      width={n}
      height={n}
      viewBox="0 0 24 24"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      fill="none"
    >
      <path d={icons[name as keyof typeof icons]} />
    </svg>
  );
}
function preferences([s, f, t]: Answers): Preferences {
  return {
    stage: stages[s ?? 3],
    focus: subjects[f ?? 3],
    minutes: durations[t ?? 1],
  };
}
export default function Onboarding({ preview, confirm, onContinue }: Props) {
  const [a, set] = useState<Answers>([null, null, null]);
  const [s, f, t] = a,
    one = f != null && f < 3;
  const [step, go] = useState(0);
  const [editing, edit] = useState<Answers | null>(null);
  const [sample, show] = useState<number | null>(null);
  const [visible, reveal] = useState(false);
  const [plan, save] = useState<Plan | null>(null);
  const [retry, refresh] = useState(0);
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const lock = useRef(false),
    key = useRef("");
  const heading = useRef<HTMLHeadingElement>(null),
    dialog = useRef<HTMLDialogElement>(null);
  const choices = preferences(a);
  const values = [choices.stage, choices.focus, choices.minutes + " minutes"];
  const title = one
    ? topics[s ?? 3][f]
    : s === null
      ? "My practice cards"
      : choices.stage +
        " · " +
        (t !== null
          ? counts[t] + " questions"
          : f === null
            ? "3 topics"
            : "Mixed practice");
  const n = plan?.parts.reduce((sum, p) => sum + p.count, 0) ?? 0;
  const count = plan ? n : t == null ? 0 : counts[t];
  const group = steps[step] as (typeof steps)[number] | undefined;
  const j = sample ?? 0,
    stage = s ?? (j ? 3 : 1);
  const [question, solution] = samples[stage][j];
  function display(k: number) {
    show(one ? f : k);
    reveal(false);
  }
  useEffect(() => {
    if (sample !== null && !dialog.current?.open) dialog.current?.showModal();
  }, [sample]);
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }, [step]);
  useEffect(() => {
    if (step !== 3) return;
    const c = new AbortController();
    const prefs = preferences(a);
    async function load() {
      try {
        const next = await preview(prefs, c.signal);
        if (c.signal.aborted) return;
        if (
          !next.parts.length ||
          next.parts.some(
            (x) => !x.topic || !Number.isInteger(x.count) || x.count < 1,
          ) ||
          !Number.isFinite(next.reviewMinutes) ||
          next.reviewMinutes < 0 ||
          next.reviewMinutes >= prefs.minutes
        )
          throw Error();
        key.current = crypto.randomUUID();
        save(next);
      } catch {
        if (!c.signal.aborted)
          fail("Your plan could not be loaded. Try again or change a choice.");
      }
    }
    load();
    return () => c.abort();
  }, [step, a, preview, retry]);
  function restart() {
    set([null, null, null]);
    save(null);
    edit(null);
    fail("");
    go(0);
  }
  function select(i: number) {
    const next: Answers = [...a];
    next[step] = i;
    set(next);
  }
  async function finish() {
    if (!plan || lock.current) return;
    lock.current = true;
    wait(true);
    fail("");
    try {
      await confirm(choices, plan, key.current);
      go(4);
    } catch {
      fail(
        "Could not save your plan. Retry or reload to check your latest settings.",
      );
    } finally {
      lock.current = false;
      wait(false);
    }
  }
  return (
    <div className="jeeCards">
      <main>
        <div className="grain" aria-hidden="true" />
        <Chalk />
        <header>
          <Brand />
          <button
            hidden={step >= 3 || !!editing}
            onClick={() => {
              set([s ?? 3, f ?? 3, t ?? 1]);
              go(3);
            }}
          >
            Skip for now
          </button>
        </header>
        <div className="center">
          <div className="book">
            <aside>
              <h2>My JEE plan</h2>
              <div id="deck" aria-label="Preview a practice question">
                <Art />
                {["Physics", "Chemistry", "Maths"].map((sub, i) => (
                  <button
                    key={sub}
                    className={
                      "card " + (one ? (i === f ? "front" : "side") : "")
                    }
                    data-id={i}
                    disabled={one && i !== f}
                    aria-description={"Preview a " + subjects[i] + " question"}
                    onClick={() => display(i)}
                  >
                    <span className="face">
                      <b>{sub}</b>
                      <svg
                        aria-hidden="true"
                        viewBox="0 0 112 106"
                        fill="none"
                        stroke="#143d33"
                        strokeWidth="2.6"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        fontSize="21"
                      >
                        {pictures[i][s ?? (i ? 3 : 1)]}
                      </svg>
                    </span>
                  </button>
                ))}
                <div className="pocket">
                  <Pocket />
                  <div id="slip">
                    <strong className={title.length > 19 ? "long" : ""}>
                      {!one && plan
                        ? choices.stage + " · " + n + " questions"
                        : title}
                    </strong>
                    <span>
                      {one
                        ? "Tap the card to preview"
                        : count &&
                            count % 3 === 0 &&
                            (!plan ||
                              (plan.parts.length === 3 &&
                                plan.parts.every((x) => x.count === count / 3)))
                          ? count / 3 + " per subject · Tap to preview"
                          : "Tap a card to preview"}
                    </span>
                  </div>
                </div>
                <div className="stamp" hidden={!count || !one}>
                  <b>{count}</b>questions
                </div>
              </div>
              <div id="notes">
                {labels.map((name, i) => (
                  <div key={name} className="line">
                    <span>
                      <Icon name={["cap", "target", "time"][i]} n={19} />
                      {name}
                    </span>
                    <b className={a[i] === null ? "empty" : ""}>
                      {a[i] === null ? "—" : values[i]}
                    </b>
                  </div>
                ))}
              </div>
            </aside>
            <div className="rings" aria-hidden="true">
              {Array.from({ length: 12 }, (_, i) => (
                <i key={i} />
              ))}
            </div>
            <section
              className="page"
              aria-label="Set up your first study session"
            >
              <button
                className="mini"
                aria-label="Preview sample questions"
                onClick={() => display(0)}
              >
                <Icon name="book" n={27} />
              </button>
              {step < 4 ? (
                <div className="progress">
                  <span>
                    {step === 3
                      ? "Review your plan"
                      : editing
                        ? "Edit " + labels[step].toLowerCase()
                        : "Step " + (step + 1) + " of 3"}
                  </span>
                  <div className="meter" aria-hidden="true">
                    {labels.map((l, i) => (
                      <i key={l} className={i <= step ? "on" : ""} />
                    ))}
                  </div>
                </div>
              ) : (
                <div className="badge">
                  <Icon name="check" n={32} />
                </div>
              )}
              <h1 key={step} tabIndex={-1} ref={heading}>
                {group
                  ? group[1]
                  : step === 3
                    ? "Your first session"
                    : "Your plan is ready!"}
              </h1>
              {group ? (
                <>
                  <p>{group[2]}</p>
                  <div
                    role="group"
                    aria-label={group[0]}
                    className={"choices " + ["", "grid", "duration"][step]}
                  >
                    {group[3].map((opt, i) => (
                      <button
                        className="choice"
                        key={opt[0]}
                        aria-pressed={a[step] === i}
                        onClick={() => select(i)}
                      >
                        {opt.length === 3 && (
                          <span className="mark">
                            <Icon name={opt[2]} />
                          </span>
                        )}
                        <span>
                          {opt[0]}
                          {opt[1] && <small>{opt[1]}</small>}
                        </span>
                        <i />
                      </button>
                    ))}
                  </div>
                  <div className="foot">
                    {(step > 0 || editing) && (
                      <button
                        className="back"
                        onClick={() => {
                          if (editing) {
                            set(editing);
                            edit(null);
                            go(3);
                          } else go(step - 1);
                        }}
                      >
                        {editing ? "Cancel" : "Back"}
                      </button>
                    )}
                    <button
                      className="action"
                      disabled={a[step] === null || (step === 0 && s === 3)}
                      onClick={() => {
                        go(editing ? 3 : step + 1);
                        edit(null);
                      }}
                    >
                      {editing
                        ? "Save changes"
                        : step === 2
                          ? "Review my plan"
                          : "Continue"}
                    </button>
                  </div>
                </>
              ) : (
                <>
                  {step === 3 ? (
                    <>
                      <p>
                        {reasons[s ?? 3]}.{" "}
                        {one
                          ? "Focus on " + subjects[f] + " for this session."
                          : "Split the set evenly across all three subjects."}
                      </p>
                      <div className="review">
                        {values.map((v, i) => (
                          <button
                            key={i}
                            className="edit"
                            aria-label={"Edit " + labels[i] + ", " + v}
                            disabled={busy}
                            onClick={() => {
                              edit(a);
                              save(null);
                              fail("");
                              go(i);
                            }}
                          >
                            <span>{v}</span>
                            <small>Edit</small>
                          </button>
                        ))}
                      </div>
                    </>
                  ) : (
                    <>
                      <p>
                        {values[0]} · {values[1]}
                      </p>
                      <div className="summary">
                        {plan?.parts.map((x, i) => (
                          <div key={i} className="row">
                            <span>{x.topic}</span>
                            <b>
                              {x.count}{" "}
                              {x.count === 1 ? "question" : "questions"}
                            </b>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                  {plan ? (
                    <>
                      <div className="note">
                        <strong>
                          {n} questions · {choices.minutes} minutes
                        </strong>
                        {choices.minutes - plan.reviewMinutes} min to solve ·{" "}
                        {plan.reviewMinutes} min to review
                      </div>
                      <p style={{ fontSize: 14, marginBottom: 20 }}>
                        {step === 3
                          ? (one
                              ? "Subject · "
                              : plan.parts.every((x) => x.count === n / 3)
                                ? n / 3 + " per subject · "
                                : "") +
                            plan.parts.map((x) => x.topic).join(", ") +
                            ". Time estimates include review."
                          : onContinue
                            ? "Your preferences are saved. Open your dashboard to get started."
                            : "Preview complete. Your choices last until you refresh this page."}
                      </p>
                    </>
                  ) : (
                    !error && <p role="status">Preparing your plan…</p>
                  )}
                  {error && (
                    <p className="error" role="alert">
                      {error}
                    </p>
                  )}
                  <div className="foot">
                    {!(step === 4 && onContinue) && (
                      <button
                        className="back"
                        disabled={busy}
                        onClick={restart}
                      >
                        Start over
                      </button>
                    )}
                    {step === 4 ? (
                      <button
                        className="action"
                        onClick={onContinue ?? (() => go(3))}
                      >
                        {onContinue ? "Continue" : "Review plan"}
                      </button>
                    ) : !plan && error ? (
                      <button
                        className="action"
                        onClick={() => {
                          fail("");
                          refresh((x) => x + 1);
                        }}
                      >
                        Retry
                      </button>
                    ) : (
                      <button
                        className="action"
                        disabled={!plan || busy}
                        onClick={finish}
                      >
                        {busy ? "Confirming…" : "Confirm plan"}
                      </button>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        </div>
        <div className="sr" role="status">
          {step < 3 && a[step] !== null ? values[step] + " selected" : ""}
        </div>
      </main>
      <dialog
        id="sample"
        ref={dialog}
        aria-labelledby="preview-title"
        onClose={() => show(null)}
      >
        <div className="row">
          <small>Sample · {subjects[j]}</small>
          <button
            className="close"
            aria-label="Close preview"
            onClick={() => dialog.current?.close()}
          >
            ×
          </button>
        </div>
        <div className="row tabs" hidden={one}>
          {["Physics", "Chemistry", "Maths"].map((name, i) => (
            <button
              key={name}
              aria-pressed={i === j}
              onClick={() => display(i)}
            >
              {name}
            </button>
          ))}
        </div>
        <h2 id="preview-title">{topics[stage][j]}</h2>
        <p>{question}</p>
        <p className="answer" hidden={!visible}>
          {solution}
        </p>
        <button
          className="action"
          aria-expanded={visible}
          onClick={() => reveal(!visible)}
        >
          {visible ? "Hide solution" : "Show solution"}
        </button>
      </dialog>
    </div>
  );
}
