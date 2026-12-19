import { useState } from "react";
import {
  ArrowRight,
  ChartNoAxesCombined,
  ChevronRight,
  RotateCcw,
  BookOpen,
  Target,
  CalendarDays,
} from "lucide-react";
import { useData } from "./api";
import { Title, Feedback, Art } from "./common";
import "./dashboard.css";

type Counts = {
  correct: number;
  wrong: number;
  skipped: number;
  repeats: number;
  guided: number;
  first_correct: number;
  first_wrong: number;
};
type Chapter = Counts & {
  id: number;
  name: string;
  subject: string;
  status: "focus" | "measured" | "collecting";
};
type Session = {
  date: string;
  id: string;
  mode: string;
  score: number;
  maximum: number;
};
type Summary = {
  completed: number;
  lifetime: number;
  days: number;
  overall: Counts;
  subjects: Record<string, Counts>;
  chapters: Chapter[];
  unmapped: number;
  daily: (Counts & { date: string })[];
  recent: Session[];
  exams: Session[];
  checks: Counts;
  reasons: Record<string, number>;
  minimum: number;
  threshold: number;
};
const first = (c: Counts) => c.first_correct + c.first_wrong;
const answered = (c: Counts) => c.correct + c.wrong;
const pct = (a: number, b: number) =>
  b
    ? ((100 * a) / b).toLocaleString("en-IN", { maximumFractionDigits: 1 }) +
      "%"
    : "—";
const day = (d: string) =>
  new Date(d + "T00:00:00").toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "2-digit",
  });
const labels = {
  focus: "Review",
  measured: "Tracked",
  collecting: "More data needed",
};
function Trends({ data }: { data: Summary }) {
  const [mode, choose] = useState("Daily accuracy");
  const exams = mode === "Timed scores";
  const points = exams
    ? data.exams.map((e) => ({
        date: e.date,
        value: e.score,
        detail: e.score + " / 300 marks",
        id: e.id,
      }))
    : data.daily.slice(-10).map((d) => ({
        date: d.date,
        value: answered(d) ? (d.correct * 100) / answered(d) : null,
        detail:
          pct(d.correct, answered(d)) +
          " · " +
          d.correct +
          " of " +
          answered(d) +
          " correct · " +
          d.skipped +
          " skipped",
        id: "",
      }));
  const [selected, focus] = useState(-1);
  const index = selected < 0 ? points.length - 1 : selected;
  const active = points[index];
  const low = exams ? -75 : 0,
    high = exams ? 300 : 100;
  const y = (v: number) => (100 * (high - v)) / (high - low);
  return (
    <section className="panel tile progress-chart">
      <div className="between">
        <h2>Progress</h2>
        <select
          aria-label="Progress measure"
          value={mode}
          onChange={(e) => {
            choose(e.target.value);
            focus(-1);
          }}
        >
          <option>Daily accuracy</option>
          <option>Timed scores</option>
        </select>
      </div>
      {!active ? (
        <div className="space-y-4 mt-6">
          <p>No timed exams completed in this period.</p>
          <a className="btn" href="#exam">
            View full mock <ArrowRight />
          </a>
        </div>
      ) : (
        <>
          <p className="muted mt-2">
            {exams ? "Latest 10 timed exams" : "Latest 10 active days · IST"} ·
            Select a bar for details
          </p>
          <div className="plot">
            {(exams ? [300, 225, 150, 75, 0, -75] : [100, 75, 50, 25, 0]).map(
              (t) => (
                <div key={t} className="tick" style={{ top: y(t) + "%" }}>
                  <span>
                    {t}
                    {exams ? "" : "%"}
                  </span>
                </div>
              ),
            )}
            {points.map((point, i) => (
              <button
                className="column"
                key={point.date + i}
                aria-label={day(point.date) + " · " + point.detail}
                aria-pressed={i === index}
                onClick={() => focus(i)}
              >
                {point.value === null ? (
                  <span className="na">—</span>
                ) : (
                  <span
                    className={"fill " + (point.value < 0 ? "loss" : "")}
                    style={{
                      top: Math.min(y(point.value), y(0)) + "%",
                      height: Math.abs(y(point.value) - y(0)) + "%",
                    }}
                  />
                )}
              </button>
            ))}
          </div>
          <div className="between">
            <small>{day(points[0].date)}</small>
            {points.length > 1 && <small>{day(points.at(-1)!.date)}</small>}
          </div>
          <div className="insight" aria-live="polite">
            <strong>{day(active.date)}</strong> · {active.detail}{" "}
            {active.id && (
              <a className="link" href={"#attempt/" + active.id}>
                Review exam
              </a>
            )}
          </div>
        </>
      )}
    </section>
  );
}
function Chapters({ data }: { data: Summary }) {
  const [subject, change] = useState("");
  const [expanded, expand] = useState(false);
  const chapters = data.chapters.filter(
    (c) => !subject || c.subject === subject,
  );
  return (
    <section className="panel tile">
      <div className="between">
        <h2>Chapter focus</h2>
        <select
          value={subject}
          aria-label="Filter chapter performance"
          onChange={(e) => {
            change(e.target.value);
            expand(false);
          }}
        >
          <option value="">All subjects</option>
          {Object.keys(data.subjects).map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </div>
      <p className="muted mt-2">
        Review appears below {data.threshold}% accuracy after at least{" "}
        {data.minimum} first-time answers. Chapters with the most first-time
        errors appear first within each group.
      </p>
      {!chapters.length && (
        <p className="mt-4">No mapped questions for this selection yet.</p>
      )}
      {chapters.slice(0, expanded ? undefined : 5).map((c) => (
        <div className="chapter-line" key={c.id}>
          <div>
            <small>{c.subject}</small>
            <h3>{c.name}</h3>
          </div>
          <span className={"tag " + c.status}>{labels[c.status]}</span>
          <div>
            <strong>{pct(c.first_correct, first(c))}</strong>
            <br />
            <small>
              {c.first_correct} / {first(c)} first tries
            </small>
          </div>
          <div>
            <small>
              {c.skipped} skipped · {c.repeats} repeated
              <br />
              {c.guided} guided
            </small>
          </div>
          <a
            className="btn"
            aria-label={"Find " + c.name + " questions"}
            href={"#library/" + c.id}
          >
            Practise <ChevronRight />
          </a>
        </div>
      ))}
      {chapters.length > 5 && (
        <button className="link mt-2" onClick={() => expand(!expanded)}>
          {expanded
            ? "Show fewer"
            : "Show all " + chapters.length + " chapters"}
        </button>
      )}
      {data.unmapped > 0 && (
        <p className="muted mt-3">
          {data.unmapped} question appearances have no matching current chapter.
          They still count in the session and subject totals.
        </p>
      )}
    </section>
  );
}
function Stats({ data }: { data: Summary }) {
  const c = data.overall;
  const checks = data.checks;
  const reasons = Object.entries(data.reasons);
  const sessions = data.completed;
  return (
    <>
      <div className="metrics-grid">
        <section className="metric lead">
          <span>
            <Target />
            Answer accuracy
          </span>
          <b>{pct(c.correct, answered(c))}</b>
          <small>
            {c.correct} correct · {c.wrong} incorrect
          </small>
        </section>
        <section className="metric">
          <span>
            <BookOpen />
            First-try accuracy
          </span>
          <b>{pct(c.first_correct, first(c))}</b>
          <small>
            {c.first_correct} correct out of {first(c)}
          </small>
        </section>
        <section className="metric">
          <span>
            <RotateCcw />
            Repeat answers
          </span>
          <b>{c.repeats}</b>
          <small>{c.guided} guided first answers</small>
        </section>
        <section className="metric">
          <span>
            <CalendarDays />
            Sessions completed
          </span>
          <b>{sessions}</b>
          <small>
            {answered(c)} answered · {c.skipped} skipped
          </small>
        </section>
      </div>
      <details className="definitions">
        <summary>How these numbers work</summary>
        <p>
          Accuracy divides correct answers by all answers, including repeats.
          Skips are counted separately. A dash means no answers yet. First tries
          count answers on the first graded appearance of a question ID across
          your entire history. Guided drills are excluded. A later answer
          after a skip is a repeat because the printed key was shown.
        </p>
        <p>
          Dates use Indian Standard Time. The selected period includes today.
          Changing the period keeps earlier question history for repeat
          detection. Results describe your saved practice. Different
          IDs may still represent similar problems.
        </p>
      </details>
      <div className="dash-pair">
        <Trends data={data} />
        <section className="panel tile">
          <h2>Subject accuracy</h2>
          <p className="muted mt-2">All answered questions</p>
          {Object.entries(data.subjects).map(([name, v]) => (
            <div className="subject-line" key={name}>
              <div className="between">
                <strong>{name}</strong>
                <b>{pct(v.correct, answered(v))}</b>
              </div>
              <div className="meter">
                <div
                  style={{
                    width:
                      (answered(v) ? (v.correct * 100) / answered(v) : 0) + "%",
                  }}
                />
              </div>
              <small>
                {v.correct} / {answered(v)} correct · {v.skipped} skipped ·{" "}
                {v.repeats} repeated
              </small>
            </div>
          ))}
        </section>
      </div>
      <Chapters data={data} />
      <div className="dash-pair">
        <section className="panel tile">
          <div className="between">
            <h2>Recent sessions</h2>
            <a className="link" href="#history">
              All history
            </a>
          </div>
          {data.recent.map((s) => (
            <a
              className="session-link between"
              key={s.id}
              href={"#attempt/" + s.id}
            >
              <div>
                <strong>{s.mode}</strong>
                <br />
                <small>{day(s.date)}</small>
              </div>
              <strong className="line">
                {s.score} / {s.maximum}
                <ChevronRight />
              </strong>
            </a>
          ))}
        </section>
        <section className="panel tile">
          <div className="between">
            <h2>Revision insights</h2>
            <a className="link" href="#revision">
              Open queue
            </a>
          </div>
          <div className="insight mt-4">
            {answered(checks) + checks.skipped ? (
              <>
                <strong>
                  {checks.correct} of {answered(checks) + checks.skipped}
                </strong>{" "}
                submitted delayed skill checks correct · {checks.skipped}{" "}
                skipped
              </>
            ) : (
              "No completed delayed skill checks yet."
            )}
          </div>
          <p className="muted mt-3">
            Day 1 and day 7 checks on a different problem family. Broader
            chapter matches are excluded.
          </p>
          <h3 className="mt-5 mb-2">Reasons you selected</h3>
          {reasons.length ? (
            reasons.map(([label, count]) => (
              <div className="between py-1" key={label}>
                <span>{label}</span>
                <strong>{count}</strong>
              </div>
            ))
          ) : (
            <p className="muted">
              Choose a reason after a mistake to see patterns here.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
export function Dashboard() {
  const [days, set] = useState(30);
  const { data, error } = useData<Summary>("performance?days=" + days);
  return (
    <div className="dashboard">
      <Title tag="Your progress" title="Performance">
        <select
          aria-label="Time period"
          value={days}
          onChange={(e) => set(+e.target.value)}
        >
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={0}>All time</option>
        </select>
      </Title>
      {!data ? (
        <Feedback error={error} />
      ) : data.completed ? (
        <Stats key={days} data={data} />
      ) : (
        <section className="panel tile">
          <div>
            <ChartNoAxesCombined />
            <h2 className="mt-4">
              {data.lifetime
                ? "No submissions in this period"
                : "See how your practice adds up"}
            </h2>
            {data.lifetime ? (
              <>
                <p>Try a longer date range to see previous attempts.</p>
                <button onClick={() => set(0)}>View all time</button>
              </>
            ) : (
              <>
                <p>
                  Finish a question or mock to see accuracy, chapter feedback
                  and progress over time.
                </p>
                <div className="line">
                  <a href="#practice" className="btn">
                    Start practice <ArrowRight />
                  </a>
                  <a className="link underline" href="#history">
                    Resume a session
                  </a>
                </div>
              </>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
