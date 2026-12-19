import { useState, useEffect, ReactNode } from "react";
import { api, useData } from "./api";
import { Feedback, Crop, Start } from "./common";
import flight from "./03.svg";
import ride from "./04.svg";
import notebook from "./10.svg";
import garden from "./11.svg";
import buddy from "./07.svg";
const subjects = ["Physics", "Chemistry", "Mathematics"];
export type Profile = {
  version: number;
  display_name: string;
  target_year: number | null;
  target_score: number | null;
  level: string | null;
  subjects: string[];
  minutes: number;
  theme: string;
  reduced_motion: boolean;
  text_scale: number;
  onboarded: boolean;
};
export function Banner({
  title,
  copy,
  art,
  children,
}: {
  title: string;
  copy: string;
  art?: string;
  children?: ReactNode;
}) {
  return (
    <section className="board">
      <div>
        <h1>{title}</h1>
        <p>{copy}</p>
        {children}
      </div>
      {art && <img src={art} alt="" />}
    </section>
  );
}
export { garden, buddy };
function Choices({ p, set }: { p: Profile; set: (p: Profile) => void }) {
  return (
    <div className="line">
      {subjects.map((s) => (
        <button
          type="button"
          key={s}
          aria-pressed={p.subjects.includes(s)}
          disabled={p.subjects.length === 1 && p.subjects[0] === s}
          onClick={() =>
            set({
              ...p,
              subjects: p.subjects.includes(s)
                ? p.subjects.filter((v) => v !== s)
                : [...p.subjects, s],
            })
          }
        >
          {s}
        </button>
      ))}
    </div>
  );
}
function Budget({ p, set }: { p: Profile; set: (p: Profile) => void }) {
  return (
    <label>
      Time available · {p.minutes} minutes
      <input
        type="range"
        min="5"
        max="240"
        step="5"
        value={p.minutes}
        onChange={(e) => set({ ...p, minutes: +e.target.value })}
      />
    </label>
  );
}
export function Preferences({
  initial,
  setup = false,
}: {
  initial: Profile;
  setup?: boolean;
}) {
  const [p, set] = useState(initial),
    [step, go] = useState(0),
    [err, fail] = useState(""),
    [busy, wait] = useState(false);
  async function save(profile: Profile) {
    wait(true);
    try {
      await api("profile", "PUT", { ...profile, onboarded: true });
      history.replaceState(null, "", setup ? "#dashboard" : "#settings");
      location.reload();
    } catch (e) {
      fail((e as Error).message);
      wait(false);
    }
  }
  return (
    <div className={setup ? "planBook" : "settingsBook"}>
      <div className="cover">
        <div className="studentTicket">
          <h2>{setup ? "My JEE plan" : "Student pass"}</h2>
          <img src={setup ? flight : buddy} alt="" />
          <strong>{p.display_name || "JEE Sense AI"}</strong>
          <p>
            {p.level && "Stage · " + p.level} {p.target_year}
          </p>
          <p>
            {p.minutes} min · {p.subjects.join(" / ")}
          </p>
        </div>
      </div>
      <div>
        <Banner
          title={
            setup
              ? [
                  "Where are you in your prep?",
                  "Choose your focus",
                  "Make time for practice",
                ][step]
              : "Profile & settings"
          }
          copy={
            setup
              ? "Your study plan · Step " + (step + 1) + " of 3"
              : "Set your goals and reading preferences."
          }
        />
        <form
          className="panel tile grid gap-5"
          onSubmit={(e) => {
            e.preventDefault();
            if (setup && step < 2) go(step + 1);
            else save(p);
          }}
        >
          {(!setup || step === 0) && (
            <>
              <label>
                Display name
                <input
                  maxLength={64}
                  value={p.display_name}
                  onChange={(e) => set({ ...p, display_name: e.target.value })}
                />
              </label>
              <label>
                Preparation stage
                <select
                  value={p.level || ""}
                  onChange={(e) => set({ ...p, level: e.target.value || null })}
                >
                  <option value="">Choose later</option>
                  <option value="11">Class 11</option>
                  <option value="12">Class 12</option>
                  <option value="dropper">Drop year</option>
                  <option value="other">Other</option>
                </select>
              </label>
              <label>
                Exam year
                <input
                  type="number"
                  min="2024"
                  max="2100"
                  value={p.target_year ?? ""}
                  onChange={(e) =>
                    set({ ...p, target_year: +e.target.value || null })
                  }
                />
              </label>
              <label>
                Target marks out of 300
                <input
                  type="number"
                  min="1"
                  max="300"
                  value={p.target_score ?? ""}
                  onChange={(e) =>
                    set({ ...p, target_score: +e.target.value || null })
                  }
                />
              </label>
            </>
          )}
          {(!setup || step === 1) && <Choices p={p} set={set} />}
          {(!setup || step === 2) && (
            <>
              <Budget p={p} set={set} />
              <p>
                {p.subjects.join(" · ")} · {Math.floor((p.minutes * 2) / 5)}{" "}
                questions
              </p>
            </>
          )}
          {!setup && (
            <>
              <label>
                Appearance
                <select
                  value={p.theme}
                  onChange={(e) => set({ ...p, theme: e.target.value })}
                >
                  {["system", "light", "dark"].map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </label>
              <label>
                Text size · {p.text_scale}%
                <input
                  type="range"
                  min="80"
                  max="200"
                  value={p.text_scale}
                  onChange={(e) => set({ ...p, text_scale: +e.target.value })}
                />
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={p.reduced_motion}
                  onChange={(e) =>
                    set({ ...p, reduced_motion: e.target.checked })
                  }
                />{" "}
                Reduce motion
              </label>
            </>
          )}
          {err && (
            <p role="alert">
              {err}{" "}
              <button type="button" onClick={() => location.reload()}>
                Reload saved version
              </button>
            </p>
          )}
          <div className="line">
            {setup && step > 0 && (
              <button type="button" onClick={() => go(step - 1)}>
                Back
              </button>
            )}
            <button disabled={busy} className="primary">
              {setup ? (step < 2 ? "Next" : "See my plan") : "Save changes"}
            </button>
            {setup && (
              <button
                type="button"
                disabled={busy}
                onClick={() => save(initial)}
              >
                Skip setup
              </button>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
export function Security() {
  const [passwordMode, mode] = useState(false);
  const [result, set] = useState(""),
    [busy, wait] = useState(false);
  return (
    <form
      className="panel tile mt-5 grid gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        const form = e.currentTarget,
          values = Object.fromEntries(new FormData(form)),
          change = passwordMode;
        wait(true);
        set("");
        try {
          if (change) {
            await api("account/password", "PUT", values);
            new BroadcastChannel("jee-identity").postMessage("changed");
            location.hash = "account";
            location.reload();
          } else {
            const r = await api<{ code: string }>(
              "account/recovery-code",
              "POST",
              { current_password: values.current_password },
            );
            set("Save this single-use code privately. " + r.code);
          }
          form.reset();
        } catch (e) {
          set((e as Error).message);
        } finally {
          wait(false);
        }
      }}
    >
      <h2>Account security</h2>
      <label>
        Current password
        <input
          type="password"
          required
          autoComplete="current-password"
          name="current_password"
        />
      </label>
      <div className="line">
        <button
          type="button"
          aria-pressed={!passwordMode}
          onClick={() => {
            mode(false);
            set("");
          }}
        >
          Recovery code
        </button>
        <button
          type="button"
          aria-pressed={passwordMode}
          onClick={() => {
            mode(true);
            set("");
          }}
        >
          Change password
        </button>
      </div>
      {passwordMode ? (
        <label>
          New password
          <input
            type="password"
            minLength={15}
            maxLength={128}
            autoComplete="new-password"
            name="new_password"
            required
          />
        </label>
      ) : (
        <p>Generating a new single-use code invalidates your previous code.</p>
      )}
      <button disabled={busy}>
        {passwordMode ? "Update password" : "Generate recovery code"}
      </button>
      <p role="status" className="break-all">
        {result}
      </p>
    </form>
  );
}
type Dash = {
  plan: Record<string, number>;
  profile: Profile;
  bookmarks: number;
  due: number;
  resume: null | { attempt_id: string };
};
export function Today() {
  const { data, error } = useData<Dash>("dashboard");
  const [edit, set] = useState<Profile>(),
    [busy, wait] = useState(false),
    [err, fail] = useState("");
  if (!data) return <Feedback error={error} />;
  const p = edit || data.profile;
  return (
    <>
      <h1 className="mb-6">
        {p.display_name
          ? p.display_name + " · Study plan"
          : "Your study plan"}
      </h1>
      <div className="daily">
        <Banner
          title="Recommended session"
          copy={
            data.due + " reviews ready · " + data.bookmarks + " saved questions"
          }
          art={ride}
        >
          <p>
            {edit
              ? "Save your choices to update the plan."
              : Object.entries(data.plan)
                  .map(([k, v]) => k + " · " + v)
                  .join("   /   ")}
          </p>
          {!edit && (
            <Start url="practice" body={{ use_plan: true }}>
              Start my session
            </Start>
          )}
          <div className="line mt-4">
            {data.resume && (
              <a className="btn" href={"#attempt/" + data.resume.attempt_id}>
                Resume session
              </a>
            )}
            <a className="btn" href="#exam">
              Take a mock
            </a>
            <a className="btn" href="#revision">
              Review queue
            </a>
          </div>
        </Banner>
        <section className="panel tile grid gap-4 mb-6">
          <div
            className="dial"
            style={{
              background:
                "conic-gradient(#ffdb57 " +
                Math.min(100, (p.minutes / 240) * 100) +
                "%, #e6eadf 0)",
            }}
          >
            <b>
              {p.minutes}
              <small>min</small>
            </b>
          </div>
          <Budget p={p} set={set} />
          <Choices p={p} set={set} />
          {edit ? (
            <button
              disabled={busy}
              onClick={async () => {
                wait(true);
                try {
                  await api("profile", "PUT", p);
                  location.reload();
                } catch (e) {
                  fail((e as Error).message);
                  wait(false);
                }
              }}
            >
              Update plan
            </button>
          ) : null}
          {err && <p role="alert">{err}</p>}
        </section>
      </div>
    </>
  );
}
type Mistake = {
  submitted: string;
  attempt_id: string;
  record_id: string;
  question: { subject: string; question_number: number } | null;
  occurrences: number;
  reason: string | null;
  note: string;
  resolved: boolean;
  version: number;
};
type Options = Record<string, [string, string]>;
function Entry({
  m,
  options,
  refresh,
}: {
  m: Mistake;
  options: Options;
  refresh: () => void;
}) {
  const [p, set] = useState(m),
    [err, fail] = useState(""),
    [busy, wait] = useState(false);
  return (
    <section className="panel tile mb-4 grid gap-3">
      <div className="between">
        <h2>
          {m.question?.subject} · Q{m.question?.question_number}
        </h2>
        <a
          className="link"
          href={"#attempt/" + m.attempt_id + "/" + m.record_id}
        >
          Original attempt
        </a>
      </div>
      <Crop
        path={"attempt/" + m.attempt_id + "/image/" + m.record_id}
        label="Original question"
      />
      <label>
        My mistake · {m.occurrences} in this view
        <select
          value={p.reason || ""}
          onChange={(e) => set({ ...p, reason: e.target.value || null })}
        >
          <option value="">Unclassified</option>
          {Object.entries(options).map(([k, v]) => (
            <option key={k} value={k}>
              {v[0]}
            </option>
          ))}
        </select>
      </label>
      <label>
        My notes
        <textarea
          maxLength={4000}
          value={p.note}
          onChange={(e) => set({ ...p, note: e.target.value })}
        />
      </label>
      <label>
        <input
          type="checkbox"
          checked={p.resolved}
          onChange={(e) => set({ ...p, resolved: e.target.checked })}
        />{" "}
        Resolved
      </label>
      <div className="line">
        <button
          disabled={busy}
          onClick={async () => {
            wait(true);
            try {
              const { version, note, reason, resolved } = p;
              await api("mistakes/" + m.attempt_id + "/" + m.record_id, "PUT", {
                version,
                note,
                reason,
                resolved,
              });
              refresh();
            } catch (e) {
              fail((e as Error).message);
              wait(false);
            }
          }}
        >
          Save reflection
        </button>
        <Start url="practice" body={{ ids: [m.record_id] }}>
          Retry question
        </Start>
      </div>
      {err && <p role="alert">{err}</p>}
    </section>
  );
}
export function Notebook() {
  const [selected, pick] = useState(0),
    [reason, choose] = useState(""),
    [offset, page] = useState(0),
    [resolved, filter] = useState(""),
    [version, refresh] = useState(0),
    [repeats, toggle] = useState(false);
  const { data, error } = useData<{
    items: Mistake[];
    total: number;
    reason_options: Options;
    distinct_records: number;
  }>(
    "mistakes?limit=10&offset=" +
      offset +
      (resolved ? "&resolved=" + resolved : "") +
      (reason ? "&reason=" + reason : "") +
      "&refresh=" +
      version,
  );
  const rows = data?.items.filter((m) => !repeats || m.occurrences > 1) || [];
  const active = rows[selected] || rows[0];
  return (
    <>
      <Banner
        title="Mistake notebook"
        copy={
          data
            ? data.total +
              " mistakes across " +
              data.distinct_records +
              " questions"
            : "Review your mistakes"
        }
        art={notebook}
      />
      <div className="line mb-5">
        <select
          aria-label="Show mistakes"
          value={resolved}
          onChange={(e) => {
            filter(e.target.value);
            page(0);
          }}
        >
          <option value="">All mistakes</option>
          <option value="false">Open</option>
          <option value="true">Resolved</option>
        </select>
        <select
          aria-label="Mistake type"
          value={reason}
          onChange={(e) => {
            choose(e.target.value);
            page(0);
            pick(0);
          }}
        >
          <option value="">All types</option>
          {Object.entries(data?.reason_options || {}).map(([k, v]) => (
            <option key={k} value={k}>
              {v[0]}
            </option>
          ))}
        </select>
        <button aria-pressed={repeats} onClick={() => toggle(!repeats)}>
          Recurring only
        </button>
      </div>
      {!data ? (
        <Feedback error={error} />
      ) : (
        <>
          {active && (
            <section className="notebook">
              <div className="indexList">
                <h2>{rows.length} on this page</h2>
                {rows.map((m, j) => (
                  <button
                    key={m.attempt_id + m.record_id}
                    aria-pressed={m === active}
                    onClick={() => pick(j)}
                  >
                    {m.question?.subject || "Question"} · Q
                    {m.question?.question_number}
                    <small>
                      {m.reason
                        ? data.reason_options[m.reason]?.[0]
                        : "Unclassified"}{" "}
                      · {m.submitted.slice(0, 10)}
                    </small>
                  </button>
                ))}
              </div>
              <Entry
                key={active.attempt_id + active.record_id + active.version}
                m={active}
                options={data.reason_options}
                refresh={() => refresh(version + 1)}
              />
            </section>
          )}
          {!data.items.some((m) => !repeats || m.occurrences > 1) && (
            <p>No matching mistakes on this page.</p>
          )}
          <div className="line">
            <button disabled={!offset} onClick={() => page(offset - 10)}>
              Previous
            </button>
            <button
              disabled={offset + 10 >= data.total}
              onClick={() => page(offset + 10)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </>
  );
}
