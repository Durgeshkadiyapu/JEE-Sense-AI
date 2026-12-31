import { useData } from "./api";
import { Start } from "./common";

type SuggestionsData = {
  status: "ready" | "empty" | "exam" | "unavailable" | "exhausted";
  items: {
    rid: string;
    chapter: string;
    subject: string;
    missed: number;
    level?: string;
    reason?: string;
    total: number;
  }[];
  stats: Record<
    | "started"
    | "answered"
    | "correct"
    | "skipped"
    | "unfinished"
    | "mature"
    | "returned",
    number
  > | null;
};

export function Suggestions() {
  const { data, error } = useData<SuggestionsData>("recommendations");
  const stats = data?.stats;
  const message = {
    ready:
      "Try another question from a chapter where you recently made a mistake. Your scheduled checks stay in the queue above.",
    empty:
      "A recent mistake on a new question with a verified chapter can unlock extra practice here.",
    exam: "Finish your timed exam to see suggestions.",
    unavailable:
      "Suggestions are unavailable. Your revision queue still works.",
    exhausted:
      "No unused questions are available for these chapters right now.",
  };
  return (
    <section className="mt-8">
      <div className="kicker">Optional practice</div>
      <h2>Recommended for you</h2>
      <p className="muted">
        {error
          ? message.unavailable
          : data
            ? message[data.status]
            : "Checking recent answers..."}
      </p>
      <div className="cards">
        {data?.items.map((item) => (
          <article key={item.rid} className="panel tile">
            <small>{item.subject}{item.level && " · Class "+item.level}</small>
            <h3>{item.chapter}</h3>
            <p>
              {item.total === 1
                ? "You missed your first question here."
                : "You missed " +
                  item.missed +
                  " of your last " +
                  item.total +
                  " first attempts."}
            </p>
            {item.reason && <p className="muted">{item.reason}</p>}
            <Start secondary url={"recommendations/" + item.rid}>
              Try a fresh question
            </Start>
          </article>
        ))}
      </div>
      {stats && stats.started > 0 && (
        <div className="panel tile mt-4">
          <h3>Your suggested practice</h3>
          <p>
            {stats.started} started · {stats.answered} answered ·{" "}
            {stats.correct} correct · {stats.skipped} skipped ·{" "}
            {stats.unfinished} unfinished
          </p>
          {stats.mature > 0 && (
            <small>
              For {stats.returned} of {stats.mature} starts at least a week old,
              you began another suggestion 1 to 7 days later.
            </small>
          )}
        </div>
      )}
    </section>
  );
}
