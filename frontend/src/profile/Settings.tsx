import { useSaveGuard } from "../useSaveGuard";
import { useState, useRef, useEffect, type CSSProperties } from "react";
import {
  UserRound,
  Target,
  Sun,
  ShieldCheck,
  Download,
  RotateCw,
  Check,
  X,
} from "lucide-react";
import type { Profile } from "../Student";
import type { Identity } from "../Account";
import { Design } from "../Design";
import { api, originalPreview, supportsMint } from "../api";
import book from "../dashboard/assets/observatory.png";
import css from "./profile.css?raw";
import { rememberMint } from "../appearance";
import { avatars, chalk } from "./art";

const looks = ["Headphones", "Scholar", "Graduate", "Sunglasses", "Classic"];
const colors = ["#d2f0df", "#ffdfbd", "#e3ddff", "#ccebf6", "#fff0ad"];
const stages: Record<string, string> = {
  "10": "Class 10",
  "11": "Class 11",
  "12": "Class 12",
  dropper: "Drop year",
  other: "Other",
};
const subjects = ["Physics", "Chemistry", "Mathematics"];
const sections = ["Profile", "Goals", "Appearance", "Account"];
const themes = [
  ["light", "Cream", "#fffcf0"],
  ["mint", "Mint", "#d7f3e1"],
  ["dark", "Night", "#143830"],
];
const custom = (key: string, color: string) =>
  ({ [key]: color }) as CSSProperties;
function Toggle({
  title,
  copy,
  value,
  change,
}: {
  title: string;
  copy: string;
  value: boolean;
  change: () => void;
}) {
  return (
    <div className="between row">
      <div>
        <h3>{title}</h3>
        <p className="mut">{copy}</p>
      </div>
      <button
        className="switch"
        role="switch"
        aria-label={title}
        aria-checked={value}
        onClick={change}
      />
    </div>
  );
}

export default function Settings({
  initial,
  identity,
  onSave,
}: {
  initial: Profile;
  identity: Identity;
  onSave: (next: Profile) => void;
}) {
  const basic = initial.avatar === undefined;
  const localKey =
    "jee-pass:" +
    (identity.username ? "account:" + identity.username : "guest");
  const [p, set] = useState<Profile>(() => {
      if (!basic) return initial;
      let extra;
      try {
        extra = JSON.parse(sessionStorage.getItem(localKey) || "null");
      } catch {}
      return {
        ...initial,
        avatar: looks[extra?.avatar] ? extra.avatar : 0,
        city: typeof extra?.city === "string" ? extra.city : "",
        motto: typeof extra?.motto === "string" ? extra.motto : "",
        study_days:
          Number.isInteger(extra?.study_days) &&
          extra.study_days >= 1 &&
          extra.study_days <= 7
            ? extra.study_days
            : 6,
      };
    }),
    [tab, choose] = useState(0),
    [back, flip] = useState(false);
  const [status, notice] = useState("Saved"),
    [problem, error] = useState("");
  const [importing, wait] = useState(false),
    [importError, report] = useState("");
  const dialog = useRef<HTMLDialogElement>(null);
  const latest = useRef(p),
    version = useRef(initial.version),
    busy = useRef(false),
    dirty = useRef(false);
  const timer = useRef<number | undefined>(undefined);
  // Serialize edits so each write uses the version returned by its predecessor.
  async function flush() {
    if (busy.current || !dirty.current) return;
    busy.current = true;
    error("");
    notice("Saving…");
    try {
      while (dirty.current) {
        const current = latest.current;
        const { avatar, city, motto, study_days, ...standard } = current;
        const result = await api<Profile>("profile", "PUT", {
          ...(basic
            ? {
                ...standard,
                theme:
                  !supportsMint && standard.theme === "mint"
                    ? "light"
                    : standard.theme,
              }
            : current),
          version: version.current,
        });
        version.current = result.version;
        if (basic) rememberMint(identity, supportsMint ? "" : current.theme);
        if (basic)
          sessionStorage.setItem(
            localKey,
            JSON.stringify({ avatar, city, motto, study_days }),
          );
        dirty.current = current !== latest.current;
        onSave(result);
      }
      notice("Saved");
    } catch (e) {
      notice("Unsaved");
      error((e as Error).message);
    } finally {
      busy.current = false;
    }
  }
  function edit(change: Partial<Profile>) {
    const next = { ...latest.current, ...change };
    latest.current = next;
    set(next);
    dirty.current = true;
    notice("Saving…");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(flush, 350);
  }
  useEffect(() => {
    const guard = (e: BeforeUnloadEvent) => {
      if (dirty.current) {
        e.preventDefault();
        e.returnValue = true;
      }
    };
    window.addEventListener("beforeunload", guard);
    return () => {
      window.removeEventListener("beforeunload", guard);
      window.clearTimeout(timer.current);
      void flush();
    };
  }, []);
  const [systemNight, follow] = useState(
    () => matchMedia("(prefers-color-scheme: dark)").matches,
  );
  useEffect(() => {
    const media = matchMedia("(prefers-color-scheme: dark)");
    const sync = () => follow(media.matches);
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);
  const theme =
    p.theme === "system" ? (systemNight ? "dark" : "mint") : p.theme;
  const name =
    p.display_name.trim() ||
    p.preferred_name?.trim() ||
    (identity.username ? "Student" : "Guest");
  const focus =
    p.subjects.length === 3 ? "All subjects" : p.subjects.join(" + ");
  const total = p.minutes * p.study_days;
  const year = new Date().getFullYear();
  const years = [
    ...new Set([
      ...(p.target_year ? [p.target_year] : []),
      ...Array.from({ length: 6 }, (_, i) => year + i),
    ]),
  ].sort();
  const foot = (
    <>
      <span className="tear" />
      <span className="foot">
        <span className="exam">JEE Main {p.target_year}</span>
        <span className="code" />
      </span>
    </>
  );
  function visit(hash: string) {
    if (dirty.current) {
      void flush();
      return;
    }
    location.hash = hash;
  }
  async function merge() {
    if (importing || dirty.current) return;
    wait(true);
    report("");
    try {
      const r = await api<{ imported: number }>("account/import", "POST");
      if (!r.imported) throw Error("No guest sessions available.");
      new BroadcastChannel("jee-identity").postMessage("changed");
      location.replace("#history");
      location.reload();
    } catch (e) {
      report((e as Error).message);
      wait(false);
    }
  }
  function download() {
    const url = URL.createObjectURL(
      new Blob([JSON.stringify({ ...p, version: version.current }, null, 2)], {
        type: "application/json",
      }),
    );
    const link = document.createElement("a");
    link.download = "jee-sense-profile.json";
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const locked = status !== "Saved";
  const retrySave = useSaveGuard(locked, !!problem);
  return (
    <div className="profileRoot">
      <Design style={css}>
        <div
          className={[
            "page",
            theme === "dark" ? "night" : theme,
            p.text_scale > 100 ? "bigtext" : "",
            p.reduced_motion ? "still" : "",
          ].join(" ")}
        >
          <header>
            <div className="wrap between">
              <a className="brand" href="#dashboard">
                ← Dashboard
              </a>
              <div className="flex">
                <button
                  className="guest"
                  onClick={() => dialog.current?.showModal()}
                >
                  <Download className="ic" />
                  <span>
                    Import<span className="hide"> guest</span> progress
                  </span>
                </button>
                <span className="user">
                  {name
                    .split(/\s+/)
                    .slice(0, 2)
                    .map((s) => s[0])
                    .join("")
                    .toUpperCase()}
                </span>
              </div>
            </div>
          </header>
          <div className="wrap heading between">
            <h1 className="title">
              Profile &amp; settings{" "}
              <svg
                viewBox="0 0 36 35"
                stroke="#efb522"
                strokeWidth="4"
                strokeLinecap="round"
              >
                <path d="M3 15L7 3M13 21L26 8M19 30L33 27" />
              </svg>
            </h1>
            <span className="flex" id="saved" role="status">
              {!locked && <Check className="ic" />}
              {status}
            </span>
          </div>
          <main className="wrap">
            <div className="stage">
              <span dangerouslySetInnerHTML={{ __html: chalk }} />
              <div className="swing">
                <div className="strap" />
                <div className="clip" />
                <button
                  className={"pass" + (back ? " flipped" : "")}
                  aria-pressed={back}
                  aria-description="Flip student pass to switch between your details and goals"
                  onClick={() => flip(!back)}
                >
                  <span className="face front" aria-hidden={back}>
                    <span className="caption">STUDENT PASS</span>
                    <span
                      key={p.avatar}
                      className="portrait renew"
                      style={{ background: colors[p.avatar] }}
                      dangerouslySetInnerHTML={{ __html: avatars[p.avatar] }}
                    />
                    <span
                      className="passname"
                      style={{
                        fontSize:
                          name.length > 44
                            ? 14
                            : name.length > 28
                              ? 17
                              : name.length > 16
                                ? 21
                                : 26,
                      }}
                    >
                      {name}
                    </span>
                    <span className="school">
                      {[stages[p.level || ""], p.city]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                    {foot}
                  </span>
                  <span className="face back" aria-hidden={!back}>
                    <span className="caption">MY GOALS</span>
                    <span className="big">
                      {p.target_score ?? "–"}
                      <b> / 300</b>
                    </span>
                    Target score
                    <span className="goals">
                      {p.minutes} min × {p.study_days} days/week · {focus}
                    </span>
                    <span className="motto">{p.motto}</span>
                    {foot}
                  </span>
                </button>
              </div>
              <button className="flip" onClick={() => flip(!back)}>
                <RotateCw className="ic" />
                Flip pass
              </button>
            </div>
            <section className="panel">
              <nav className="tabs" aria-label="Settings">
                {[UserRound, Target, Sun, ShieldCheck].map((Icon, i) => (
                  <button
                    key={i}
                    className={tab === i ? "active" : ""}
                    aria-pressed={tab === i}
                    onClick={() => {
                      choose(i);
                      flip(i === 1);
                    }}
                  >
                    <Icon className="ic" />
                    {sections[i]}
                  </button>
                ))}
              </nav>
              <div className="content">
                {problem && (
                  <div className="statusError" role="alert">
                    {problem}{" "}
                    <button ref={retrySave} className="btn" onClick={flush}>
                      Retry
                    </button>{" "}
                    <button className="btn" onClick={() => location.reload()}>
                      Reload saved version
                    </button>
                  </div>
                )}
                <div className="enter" key={tab}>
                  {tab === 0 && (
                    <>
                      <h2>Student profile</h2>
                      <p className="mut">
                        {basic
                          ? "Your avatar, city, motto and weekly study days stay in this tab. Other changes sync to your profile."
                          : "Personalise your student pass."}
                      </p>
                      <div className="block">
                        <div className="label">Choose your avatar</div>
                        <div className="avatars flex">
                          {avatars.map((svg, i) => (
                            <button
                              key={i}
                              aria-label={looks[i]}
                              aria-pressed={p.avatar === i}
                              className="avatar"
                              style={custom("--c", colors[i])}
                              onClick={() => {
                                edit({ avatar: i });
                                flip(false);
                              }}
                              dangerouslySetInnerHTML={{ __html: svg }}
                            />
                          ))}
                        </div>
                      </div>
                      <div className="block">
                        <label>
                          Full name
                          <input
                            value={p.display_name}
                            autoComplete="name"
                            maxLength={64}
                            onChange={(e) => {
                              edit({ display_name: e.target.value });
                              flip(false);
                            }}
                          />
                        </label>
                      </div>
                      {p.preferred_name !== undefined && (
                        <div className="block">
                          <label>
                            Preferred name (optional)
                            <input
                              value={p.preferred_name}
                              maxLength={32}
                              autoComplete="nickname"
                              aria-describedby="preferred-help"
                              onChange={(e) =>
                                edit({ preferred_name: e.target.value })
                              }
                            />
                          </label>
                          <p id="preferred-help" className="mut">
                            Used in your dashboard greeting. Leave blank to use
                            your full name.
                          </p>
                        </div>
                      )}
                      <div className="split block">
                        <label>
                          Current class
                          <select
                            value={p.level || ""}
                            onChange={(e) => {
                              edit({ level: e.target.value || null });
                              flip(false);
                            }}
                          >
                            <option value="">Choose later</option>
                            {Object.entries(stages)
                              .filter(([k]) => !basic || k !== "10")
                              .map(([k, v]) => (
                                <option key={k} value={k}>
                                  {v}
                                </option>
                              ))}
                          </select>
                        </label>
                        <label>
                          City
                          <input
                            value={p.city}
                            maxLength={35}
                            onChange={(e) => {
                              edit({ city: e.target.value });
                              flip(false);
                            }}
                          />
                        </label>
                      </div>
                      <div className="block">
                        <label>
                          Personal motto
                          <textarea
                            rows={2}
                            value={p.motto}
                            maxLength={75}
                            onChange={(e) => {
                              edit({ motto: e.target.value });
                              flip(true);
                            }}
                          />
                        </label>
                        <div className="between mut">
                          <span>Printed on the back of your pass.</span>
                          <button className="plain" onClick={() => flip(!back)}>
                            Flip pass ↻
                          </button>
                        </div>
                      </div>
                    </>
                  )}
                  {tab === 1 && (
                    <>
                      <h2>Preparation goals</h2>
                      <p className="mut">Set a weekly pace you can keep.</p>
                      <div className="block split">
                        <label>
                          JEE Main year
                          <select
                            value={p.target_year ?? ""}
                            onChange={(e) =>
                              edit({ target_year: +e.target.value || null })
                            }
                          >
                            <option value="">Choose later</option>
                            {years.map((y) => (
                              <option key={y}>{y}</option>
                            ))}
                          </select>
                        </label>
                        <label>
                          Priority subject
                          <select
                            value={focus}
                            onChange={(e) =>
                              edit({
                                subjects:
                                  e.target.value === "All subjects"
                                    ? subjects
                                    : e.target.value.split(" + "),
                              })
                            }
                          >
                            {[
                              ...subjects,
                              "All subjects",
                              "Physics + Chemistry",
                              "Physics + Mathematics",
                              "Chemistry + Mathematics",
                              focus,
                            ]
                              .filter((s, i, a) => a.indexOf(s) === i)
                              .map((s) => (
                                <option key={s}>{s}</option>
                              ))}
                          </select>
                        </label>
                      </div>
                      <div className="block">
                        <label>
                          <span className="between">
                            Target score <b>{p.target_score ?? "–"} / 300</b>
                          </span>
                          <input
                            aria-label="Target score"
                            type="range"
                            min="1"
                            max="300"
                            value={p.target_score ?? 1}
                            onChange={(e) =>
                              edit({ target_score: +e.target.value })
                            }
                          />
                        </label>
                        <div className="between mut">
                          <span>1</span>
                          {p.target_score && (
                            <button
                              className="plain"
                              onClick={() => edit({ target_score: null })}
                            >
                              Clear target
                            </button>
                          )}
                          <span>300</span>
                        </div>
                      </div>
                      <div className="block">
                        <label>
                          <span className="between">
                            Daily study time <b>{p.minutes} min</b>
                          </span>
                          <input
                            aria-label="Daily study minutes"
                            type="range"
                            min="5"
                            max="240"
                            step="5"
                            value={p.minutes}
                            onChange={(e) => edit({ minutes: +e.target.value })}
                          />
                        </label>
                      </div>
                      <div className="block">
                        <label>
                          Study days per week
                          <select
                            value={p.study_days}
                            onChange={(e) =>
                              edit({ study_days: +e.target.value })
                            }
                          >
                            {[1, 2, 3, 4, 5, 6, 7].map((i) => (
                              <option key={i}>{i}</option>
                            ))}
                          </select>
                        </label>
                      </div>
                      <div className="block hint">
                        {Math.floor(total / 60)} h {total % 60 || ""}
                        {total % 60 ? " min" : ""} per week · {focus}
                      </div>
                    </>
                  )}
                  {tab === 2 && (
                    <>
                      <h2>Appearance</h2>
                      <p className="mut">
                        {basic && !supportsMint
                          ? "Mint is saved in this browser. Cream, Night and device mode sync with your profile."
                          : "Choose a look for your study space. Your choice saves automatically."}
                      </p>
                      <div className="block">
                        <div className="label">Colour theme</div>
                        <div className="choices themes">
                          {themes.map(([id, label, color]) => (
                            <button
                              key={id}
                              aria-pressed={p.theme === id}
                              onClick={() => edit({ theme: id })}
                            >
                              <span
                                className={"mini sample-" + id}
                                style={custom("--base", color)}
                                aria-hidden="true"
                              >
                                <span className="railSample" />
                                <span className="greetingSample" />
                                <img src={book} alt="" />
                                <span className="cardSample" />
                              </span>
                              <span className="themeLabel">
                                {label}
                                {p.theme === id && (
                                  <Check size={14} aria-hidden="true" />
                                )}
                              </span>
                            </button>
                          ))}
                        </div>
                      </div>
                      <Toggle
                        title="Follow device theme"
                        copy="Use Mint in light mode and Night in dark mode."
                        value={p.theme === "system"}
                        change={() =>
                          edit({
                            theme: p.theme === "system" ? theme : "system",
                          })
                        }
                      />
                      <Toggle
                        title="Larger text"
                        copy="Enlarge labels and reading text."
                        value={p.text_scale > 100}
                        change={() =>
                          edit({ text_scale: p.text_scale > 100 ? 100 : 115 })
                        }
                      />
                      <label>
                        Text size · {p.text_scale}%
                        <input
                          type="range"
                          min="80"
                          max="200"
                          step="5"
                          value={p.text_scale}
                          onChange={(e) =>
                            edit({ text_scale: +e.target.value })
                          }
                        />
                      </label>
                      <Toggle
                        title="Reduce motion"
                        copy="Turn off the pass swing, flip animation and transitions."
                        value={p.reduced_motion}
                        change={() =>
                          edit({ reduced_motion: !p.reduced_motion })
                        }
                      />
                      <div className="block hint">
                        Your device’s reduced motion preference is always
                        respected.
                      </div>
                    </>
                  )}
                  {tab === 3 && (
                    <>
                      <h2>Account</h2>
                      <p className="mut">
                        {identity.username || "Guest profile"}
                      </p>
                      <div className="row between">
                        <div>
                          <h3>Account &amp; security</h3>
                          <p className="mut">
                            {identity.username
                              ? identity.password_enabled === false
                                ? "Google sign-in and sign out."
                                : "Password, recovery and sign out."
                              : "Sign in to sync your progress."}
                          </p>
                        </div>
                        <button
                          className="btn"
                          disabled={locked}
                          onClick={() => visit("account")}
                        >
                          {identity.username ? "Manage" : "Sign in"}
                        </button>
                      </div>
                      <div className="row between">
                        <div>
                          <h3>Saved progress</h3>
                          <p className="mut">
                            Practice sessions and mock exams.
                          </p>
                        </div>
                        <button
                          className="btn"
                          disabled={locked}
                          onClick={() => visit("history")}
                        >
                          View
                        </button>
                      </div>
                      <div className="row between">
                        <div>
                          <h3>Guest progress</h3>
                          <p className="mut">
                            Review guest activity before importing.
                          </p>
                        </div>
                        <button
                          className="btn"
                          onClick={() => dialog.current?.showModal()}
                        >
                          Import
                        </button>
                      </div>
                      <div className="row between">
                        <div>
                          <h3>Export a copy</h3>
                          <p className="mut">
                            Profile, goals and preferences as JSON.
                          </p>
                        </div>
                        <button className="btn" onClick={download}>
                          Export
                        </button>
                      </div>
                      {!originalPreview && (
                        <details className="block">
                          <summary>Classic interfaces</summary>
                          <a href="#archive">Classic bank</a> ·{" "}
                          <a href="/classic">Classic interface</a>
                        </details>
                      )}
                    </>
                  )}
                </div>
              </div>
            </section>
          </main>
          <dialog ref={dialog}>
            <div className="between">
              <h2>Import guest progress</h2>
              <button
                className="close"
                aria-label="Close"
                onClick={() => dialog.current?.close()}
              >
                <X />
              </button>
            </div>
            {!identity.username ? (
              <>
                <p>
                  Sign in on this device to review and import guest sessions.
                </p>
                <button
                  className="primary"
                  disabled={locked}
                  onClick={() => visit("account")}
                >
                  Sign in
                </button>
              </>
            ) : identity.available ? (
              <>
                <p>
                  Import all {identity.available} guest sessions into your
                  account? Only import your own work. Your guest history will
                  start fresh. Active timers keep running.
                </p>
                <button
                  className="primary"
                  disabled={locked || importing}
                  onClick={merge}
                >
                  {importing ? "Importing…" : "Confirm import"}
                </button>
              </>
            ) : (
              <p>No guest sessions are available on this device.</p>
            )}
            {importError && <p role="alert">{importError}</p>}
          </dialog>
        </div>
      </Design>
    </div>
  );
}
