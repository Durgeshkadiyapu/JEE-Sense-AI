import { useState, useEffect, ReactNode } from "react";
import { api, useData, original525 } from "./api";
import { Feedback, Start } from "./common";

import ride from "./dashboard-ride.svg";

import garden from "./revision-garden.svg";
import buddy from "./study-star.svg";
const subjects = ["Physics", "Chemistry", "Mathematics"];
export type Profile = {
  version: number;
  avatar: number;
  city: string;
  motto: string;
  study_days: number;
  display_name: string;
  preferred_name?: string;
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
export function Today({ onSave }: { onSave: (p: Profile) => void }) {
  const [revision, refresh] = useState(0);
  const { data, error } = useData<Dash>("dashboard?refresh=" + revision);
  const [edit, set] = useState<Profile>(),
    [busy, wait] = useState(false),
    [err, fail] = useState("");
  if (!data) return <Feedback error={error} />;
  const p = edit || data.profile;
  return (
    <>
      <h1 className="mb-6">
        {p.display_name ? p.display_name + " · Study plan" : "Your study plan"}
      </h1>
      <div className="daily">
        <Banner
          title={original525 && (p.level==="11"||p.level==="12") ? "Class "+p.level+" practice" : "Recommended session"}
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
                  const updated = await api<Profile>("profile", "PUT", p);
                  onSave(updated);
                  set(undefined);
                  wait(false);
                  fail("");
                  refresh((v) => v + 1);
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
