import { useState, useEffect, ReactNode, useRef } from "react";
import {
  Atom,
  FlaskConical,
  Radical,
  ArrowRight,
  RotateCcw,
  Sparkles,
  ChevronRight,
} from "lucide-react";
import { api, Attempt, Result, useData, originalPreview } from "./api";
import { Feedback, Start } from "./common";
import { Workspace, PageHead, symbols, useStudent } from "./Workspace";
import ridge from "./ridge.svg";
import pencil from "./pencil.svg";
import mascot from "./buddy.svg";
import flag from "./flag.svg";
type Mark = {
  score: number;
  maximum: number;
  correct: number;
  wrong: number;
  skipped: number;
  accuracy: number | null;
};
type Report = {
  overall: Mark;
  subjects: Record<string, Mark>;
  chapters: (Mark & { name: string | null; id: number | null })[];
  questions: {
    record_id: string;
    marks: number;
    chapter_id: number | null;
    available: boolean;
  }[];
};
type Point = {
  attempt_id: string;
  score: number;
  maximum: number;
  mode: string;
};
function Trail({ points, run }: { points: Point[]; run: number }) {
  const coords = points.map((p, i) => ({
    x: 79.9 - 13.4 * (points.length - 1 - i),
    y: 82 - (61 * (p.score / p.maximum + 0.25)) / 1.25,
  }));
  const end = coords.at(-1)!;
  return (
    <div className="ridge" key={run}>
      <img className="landscapeArt" src={ridge} alt="" />
      <svg
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        className="route"
        aria-hidden
      >
        {coords.slice(1).map((v, i) => {
          const u = coords[i],
            a = (u.x + v.x) / 2,
            d =
              "M" +
              u.x +
              " " +
              u.y +
              " C" +
              a +
              " " +
              u.y +
              " " +
              a +
              " " +
              v.y +
              " " +
              v.x +
              " " +
              v.y;
          return (
            <g key={i}>
              <path
                d={d}
                fill="none"
                stroke="#103d34"
                strokeWidth="8"
                vectorEffect="non-scaling-stroke"
              />
              <path
                d={d}
                pathLength={1}
                fill="none"
                stroke="#ffdb55"
                strokeWidth="4"
                vectorEffect="non-scaling-stroke"
                style={{ animationDelay: i * 0.24 + "s" }}
              />
            </g>
          );
        })}
      </svg>
      {points.map((v, i) => (
        <a
          className="summit"
          aria-label={"Review score " + v.score + " of " + v.maximum}
          key={v.attempt_id}
          href={"#attempt/" + v.attempt_id}
          style={{ left: coords[i].x + "%", top: coords[i].y + "%" }}
        >
          <b>{v.score}</b>
        </a>
      ))}
      <div className="peak" style={{ left: end.x + "%", top: end.y + "%" }}>
        <img src={mascot} alt="" />
        <img src={flag} alt="" />
      </div>
    </div>
  );
}
export function Climb({
  data,
  result,
  children,
  pick,
  focus,
}: {
  data: Attempt;
  result: Result;
  children: ReactNode;
  pick: (name: string) => void;
  focus?: string;
}) {
  const {
    data: d,
    error,
    retry: retryReport,
  } = useData<Report>("attempt/" + data.attempt_id + "/results");
  const [past, set] = useState<Point[]>([]),
    [run, replay] = useState(0);
  const review = useRef<HTMLDivElement>(null);
  const exam = !!result.exam;
  useEffect(() => {
    set([]);
    const controller = new AbortController();
    async function load() {
      const list: Point[] = [];
      for (let offset = 0; ; offset += 100) {
        const page = await api<{ items: Point[]; total: number }>(
          "history?status=completed&limit=100&offset=" + offset,
          "GET",
          undefined,
          controller.signal,
        );
        list.push(...page.items);
        if (list.length >= page.total || !page.items.length) break;
      }
      const current = list.findIndex((p) => p.attempt_id === data.attempt_id);
      if (current >= 0 && !controller.signal.aborted)
        set(
          list
            .slice(current + 1)
            .filter(
              (p) =>
                p.mode === list[current].mode && p.maximum === result.maximum,
            ),
        );
    }
    load().catch(() => {
      if (!controller.signal.aborted) set([]);
    });
    if (focus) review.current?.scrollIntoView();
    else scrollTo(0, 0);
    return () => controller.abort();
  }, [data.attempt_id]);
  const points = [
    ...past.slice(0, 4).reverse(),
    {
      attempt_id: data.attempt_id,
      score: result.score,
      maximum: result.maximum,
      mode: exam ? "exam" : "practice",
    },
  ];
  const best =
    exam && past.length > 0 && past.every((p) => p.score < result.score);
  const delta = past.length ? result.score - past[0].score : null;
  const weak = d?.chapters
    .filter((c) => c.wrong)
    .sort((a, b) => b.wrong - a.wrong)[0];
  const retry =
    d?.questions
      .filter((q) => q.available && q.marks < 0 && q.chapter_id === weak?.id)
      .slice(0, 3)
      .map((q) => q.record_id) || [];
  const student = useStudent();
  function open(s = "") {
    pick(s);
    requestAnimationFrame(() =>
      review.current?.scrollIntoView({ block: "start" }),
    );
  }
  return (
    <div className="appFrame">
      <Workspace active="performance" />
      <div className="frameBody resultView" data-attempt={data.attempt_id}>
        <PageHead
          section="Results"
          label={exam ? "Mock history" : "Attempt history"}
        />
        <section className="climbHero">
          <Trail points={points} run={run} />
          <div className="resultCopy">
            <strong>
              JEE Main　•　{exam ? "Mock exam" : "Practice"}　•　Results
            </strong>
            <h1>
              {best
                ? "New personal "
                : result.exam?.expired
                  ? "Time "
                  : exam
                    ? "Mock "
                    : "Practice "}
              <em>
                {best ? "best!" : result.exam?.expired ? "up" : "complete"}
              </em>
            </h1>
            <div className="scoreLine">
              <b>{result.score}</b> / {result.maximum}
              {delta !== null && (
                <small>
                  {delta > 0 ? "↗ +" : delta < 0 ? "↘ " : ""}
                  {delta} vs last {exam ? "mock" : "session of this length"}
                </small>
              )}
            </div>
            <div className="climbActions">
              <button className="sun" onClick={() => open()}>
                Review answers <ArrowRight />
              </button>
              <button className="replay" onClick={() => replay(run + 1)}>
                <RotateCcw />
                Replay climb
              </button>
            </div>
          </div>
        </section>
        {d ? (
          <div className="resultGrid">
            <div className="subjectReport">
              <div className="splitTitle">
                <h2>Subject breakdown</h2>
                <span>
                  <i />
                  Correct <i />
                  Incorrect <i />
                  Skipped
                </span>
              </div>
              {symbols
                .filter((s) => d.subjects[s])
                .map((s) => {
                  const x = d.subjects[s],
                    Icon = [Atom, FlaskConical, Radical][symbols.indexOf(s)];
                  return (
                    <button
                      className="subjectScores"
                      key={s}
                      onClick={() => open(s)}
                    >
                      <i className={"tile" + symbols.indexOf(s)}>
                        <Icon />
                      </i>
                      <strong>{s}</strong>
                      <span
                        className="bars"
                        aria-label={
                          x.correct +
                          " correct, " +
                          x.wrong +
                          " wrong, " +
                          x.skipped +
                          " skipped"
                        }
                      >
                        {[x.correct, x.wrong, x.skipped].map((n, i) => (
                          <i
                            key={i}
                            style={{ flex: n, display: n ? "block" : "none" }}
                          />
                        ))}
                      </span>
                      <b>
                        {x.score} <small>/ {x.maximum}</small>
                      </b>
                      <ChevronRight />
                    </button>
                  );
                })}
              <div className="scoreFooter">
                <span>
                  <b>{d.overall.correct}</b> correct
                </span>
                <span>
                  <b>{d.overall.wrong}</b> incorrect
                </span>
                <span>
                  <b>{d.overall.skipped}</b> skipped
                </span>
                <button onClick={() => open()}>
                  More stats <ArrowRight />
                </button>
              </div>
            </div>
            <div className="nextMove">
              <img src={pencil} alt="" />
              <strong>
                <Sparkles />
                Your next move
              </strong>
              <h2>
                {weak?.name
                  ? "Revisit " + weak.name
                  : weak
                    ? "Review your mistakes"
                    : d.overall.skipped
                      ? "Finish what you skipped"
                      : "Keep practising"}
              </h2>
              <p>
                {weak
                  ? weak.wrong +
                    " of your " +
                    d.overall.wrong +
                    " incorrect answers came from this topic."
                  : d.overall.skipped
                    ? "Review the unanswered questions in your paper."
                    : "Choose another topic to practise."}
              </p>
              {retry.length ? (
                <Start url="practice" body={{ ids: retry }}>
                  Try {retry.length}{" "}
                  {retry.length === 1 ? "question" : "questions"}
                </Start>
              ) : d.overall.skipped ? (
                <button className="pine" onClick={() => open("Skipped")}>
                  Review skipped
                </button>
              ) : (
                <a className="btn primary" href="#library">
                  Explore questions
                </a>
              )}
            </div>
          </div>
        ) : error ? (
          <p role="alert">
            {error}{" "}
            <button className="btn" onClick={retryReport}>
              Retry breakdown
            </button>
          </p>
        ) : (
          <Feedback />
        )}
        {originalPreview && student.signedIn && (
          <a
            className="mentorReview"
            href={"#coach/feedback/" + data.attempt_id}
          >
            <Sparkles /> Get feedback on this session <ArrowRight />
          </a>
        )}
        <div className="reviewBlock" ref={review}>
          <div className="splitTitle">
            <h2>Review answers</h2>
            <a className="btn" href="#revision">
              My revision
            </a>
          </div>
          {children}
        </div>
      </div>
    </div>
  );
}
