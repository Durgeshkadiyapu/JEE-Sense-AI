import { useState, useEffect, useRef } from "react";
import {
  Layers,
  Bookmark,
  Plus,
  Search,
  SlidersHorizontal,
  ArrowDownUp,
  Atom,
  FlaskConical,
  FunctionSquare,
} from "lucide-react";
import { Design, Logo } from "./Design";
import { api, base, useData, Library } from "./api";
import style from "./exploreSplit.css?raw";
import pal from "./scout.svg";
import { ArrowRight, Shuffle, LayoutGrid, Radical, Check } from "lucide-react";
export type Paper = {
  version: number;
  bookmarked: boolean;
  note: string;
  strokes: number[][][];
};
type Row = Library["items"][number] & { study_topic?: string };
const blank = {
  q: "",
  subject: "",
  chapter: "",
  kind: "",
  years_in: "",
  worked: "",
  figures: "",
  sort: "relevance",
  mode: "hybrid",
  saved: false,
  offset: 0,
};
const subjects = ["", "Physics", "Chemistry", "Mathematics"];
export function source(r: Row) {
  const match = r.paper.match(/^jeemain_(\d{4})_(\d{2})_(\d{2})_S(\d+)/i);
  if (match) {
    const [, y, m, d, s] = match;
    return (
      new Date(+y, +m - 1, +d).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      }) +
      " · Shift " +
      s +
      " · Q" +
      r.question_number
    );
  }
  return (
    r.paper
      .replace(/^jeemain_/i, "")
      .replace(/\.pdf$/i, "")
      .replaceAll("_", " ") +
    " · Q" +
    r.question_number
  );
}
export function Explorer({
  chapter,
  scope,
}: {
  chapter?: string;
  scope: string;
}) {
  const restored = history.state?.scope === scope ? history.state : null;
  const [filters, change] = useState<typeof blank>(
    () => restored?.explore || { ...blank, chapter: chapter || "" },
  );
  const [query, setQuery] = useState(filters.q),
    [open, toggle] = useState(false),
    [items, set] = useState<string[]>(() => restored?.ids || []),
    [saved, save] = useState<string[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const [current, view] = useState<Row>(),
    [zoom, resize] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null);
  const [cursor, select] = useState<number>(restored?.cursor || 0);
  const drawer = useRef<HTMLDialogElement>(null);
  const preview = useRef<HTMLElement>(null);
  useEffect(() => {
    if (open) drawer.current?.showModal();
    else drawer.current?.close();
  }, [open]);
  function filter(p: Partial<typeof blank>) {
    select(0);
    change((f) => ({ ...f, offset: 0, ...p }));
  }
  useEffect(() => {
    history.replaceState({ scope, explore: filters, ids: items, cursor }, "");
  }, [filters, items, cursor]);
  useEffect(() => {
    if (query.trim() === filters.q) return;
    const t = setTimeout(() => filter({ q: query.trim() }), 330);
    return () => clearTimeout(t);
  }, [query]);
  useEffect(() => {
    const shortcut = (e: KeyboardEvent) => {
      if (
        e.key === "/" &&
        !dialog.current?.open &&
        e.composedPath()[0] !== input.current
      ) {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", shortcut);
    let live = true;
    async function load() {
      const ids: string[] = [];
      while (live) {
        const r = await api<{ total: number; items: Row[] }>(
          "papers?limit=100&offset=" + ids.length,
        );
        ids.push(...r.items.map((x) => x.record_id));
        if (ids.length >= r.total || !r.items.length) break;
      }
      if (live) save(ids);
    }
    load().catch((e) => fail(e.message));
    return () => {
      live = false;
      window.removeEventListener("keydown", shortcut);
    };
  }, []);
  const { saved: only, ...rest } = filters;
  const params = new URLSearchParams({ limit: "6", supplemental: "true" });
  for (const [k, v] of Object.entries(rest)) if (v) params.set(k, String(v));
  if (/^20\d\d$/.test(filters.q)) {
    params.set("year", filters.q);
    params.delete("q");
  }
  if (only) {
    params.set("saved_only", "true");
    params.set("refresh", String(saved.length));
  }
  const { data, error: problem } = useData<Library>("library?" + params);
  const [last, keep] = useState<Library>();
  useEffect(() => {
    if (data) keep(data);
  }, [data]);
  const meta = data || last;
  const years = filters.years_in.split(",").filter(Boolean);
  function flip(list: string[], x: string) {
    return list.includes(x) ? list.filter((y) => y !== x) : [...list, x];
  }
  async function run(action: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await action();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function mark(id: string) {
    run(async () => {
      const path = "papers/" + id,
        p = await api<Paper>(path);
      await api(path, "PUT", { ...p, bookmarked: !saved.includes(id) });
      save(flip(saved, id));
    });
  }
  function start(ids: string[]) {
    run(async () => {
      const a = await api<{ attempt_id: string }>("practice", "POST", { ids });
      dialog.current?.close();
      location.hash = "attempt/" + a.attempt_id;
    });
  }
  function show(row?: Row) {
    view(row);
    resize(false);
    dialog.current?.showModal();
  }
  const controls = (id: string) => (
    <div className="tools">
      <button
        aria-label="Bookmark"
        className="save"
        aria-pressed={saved.includes(id)}
        disabled={busy}
        onClick={() => mark(id)}
      >
        <Bookmark />
      </button>
      <button
        aria-label={items.includes(id) ? "Remove from set" : "Add to set"}
        className="add"
        aria-pressed={items.includes(id)}
        disabled={items.length >= 100 && !items.includes(id)}
        onClick={() => set(flip(items, id))}
      >
        {items.includes(id) ? <Check /> : <Plus />}
        <span>{items.includes(id) ? "In set" : "Add to set"}</span>
      </button>
    </div>
  );
  const pos = Math.min(cursor, Math.max(0, (data?.items.length || 0) - 1));
  const row: Row | undefined = data?.items[pos];
  const index = filters.offset + pos;
  function jump(n: number, focus = false) {
    if (!data || n < 0 || n >= data.total) return;
    const offset = n - (n % 6);
    if (offset !== filters.offset) change({ ...filters, offset });
    select(n % 6);
    if (focus && matchMedia("(max-width:840px)").matches)
      preview.current?.scrollIntoView({ block: "start" });
  }
  const search = (q: string) => {
    setQuery(q);
    filter({ q: q.trim() });
  };
  const active = [
    filters.kind,
    filters.chapter,
    filters.figures,
    filters.worked,
    filters.years_in,
  ].filter(Boolean).length;
  return (
    <Design style={style}>
      <header>
        <div className="wrap line top">
          <a className="brand" href="#dashboard">
            <img width="34" src="/learn/assets/home/mark.svg" alt="" />
            JEE Sense <span>AI</span>
          </a>
          <button
            id="saved"
            aria-pressed={only}
            onClick={() => filter({ saved: !only })}
          >
            <Bookmark />
            Saved {saved.length}
          </button>
          <button className="yellow" id="set" onClick={() => show()}>
            <Layers />
            My set <b>{items.length}</b>
          </button>
        </div>
        <div className="wrap intro">
          <h1>
            Question <em>Explorer</em>
          </h1>
          <form
            className="search"
            onSubmit={(e) => {
              e.preventDefault();
              search(query);
            }}
          >
            <Search />
            <input
              type="search"
              ref={input}
              placeholder="Search by topic, concept or year…"
              aria-label="Search questions"
              aria-keyshortcuts="/"
              maxLength={240}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button className="yellow">
              Search <ArrowRight />
            </button>
          </form>
          <div className="tips">
            <span>Try</span>
            {["Projectile motion", "Capacitors", "Probability"].map((s) => (
              <button key={s} onClick={() => search(s)}>
                {s}
              </button>
            ))}
          </div>
          <img className="scout" src={pal} alt="" />
        </div>
      </header>
      <main className="wrap">
        <div className="line tabs">
          {" "}
          <div id="subjects">
            {subjects.map((s, i) => {
              const Icon = [LayoutGrid, Atom, FlaskConical, Radical][i];
              return (
                <button
                  key={s}
                  aria-pressed={filters.subject === s}
                  onClick={() => filter({ subject: s, chapter: "" })}
                >
                  <Icon />
                  {s || "All subjects"}
                </button>
              );
            })}
          </div>
          <button
            id="filters"
            aria-expanded={open}
            onClick={() => toggle(true)}
          >
            <SlidersHorizontal /> Filters {active || ""}
          </button>{" "}
          <label className="sort">
            <ArrowDownUp />
            <select
              aria-label="Sort"
              value={filters.sort}
              onChange={(e) => filter({ sort: e.target.value })}
            >
              <option value="relevance">Relevance</option>
              <option value="newest">Newest</option>
              <option value="oldest">Oldest</option>
            </select>
          </label>
        </div>
        <dialog ref={drawer} onClose={() => toggle(false)} aria-label="Filters">
          <button
            className="x"
            onClick={() => toggle(false)}
            aria-label="Close filters"
          >
            ×
          </button>
          <aside>
            {" "}
            <div className="line">
              <h2>
                <SlidersHorizontal /> Filters
              </h2>
              <button
                onClick={() => {
                  setQuery("");
                  select(0);
                  change(blank);
                }}
              >
                Reset
              </button>
            </div>
            <label>
              Chapter
              <select
                value={filters.chapter}
                onChange={(e) => filter({ chapter: e.target.value })}
              >
                <option value="">All chapters</option>
                {meta?.chapters
                  .filter(
                    (c) => !filters.subject || filters.subject === c.subject,
                  )
                  .map((c) => (
                    <option value={c.id} key={c.id}>
                      {c.name}
                    </option>
                  ))}
              </select>
            </label>
            <fieldset>
              <legend>Exam year</legend>
              <div id="years">
                {meta?.years.map((y) => (
                  <button
                    key={y}
                    aria-pressed={years.includes(y)}
                    onClick={() =>
                      filter({ years_in: flip(years, y).join(",") })
                    }
                  >
                    {y}
                  </button>
                ))}
              </div>
            </fieldset>
            <fieldset>
              <legend>Question type</legend>
              {["MCQ", "NUMERICAL"].map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    checked={filters.kind === k}
                    onChange={(e) =>
                      filter({ kind: e.target.checked ? k : "" })
                    }
                  />
                  {k === "MCQ" ? "Multiple choice" : "Numerical"}
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>Show only</legend>
              {(["worked", "figures"] as const).map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    checked={!!filters[k]}
                    onChange={(e) =>
                      filter({ [k]: e.target.checked ? "true" : "" })
                    }
                  />
                  {k === "worked" ? "Worked solutions" : "Tagged figures"}
                </label>
              ))}
            </fieldset>
            <label>
              Search mode
              <select
                value={filters.mode}
                onChange={(e) => filter({ mode: e.target.value })}
              >
                {["hybrid", "exact", "bm25", "semantic"].map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <button className="green" id="apply" onClick={() => toggle(false)}>
              Show results
            </button>
          </aside>
        </dialog>
        <div className="line count">
          <h2 role="status">
            {data
              ? data.total.toLocaleString("en-IN") + " questions"
              : problem || "Searching…"}
          </h2>
          <button
            disabled={!data?.total}
            onClick={() =>
              jump(Math.floor(Math.random() * (data?.total || 1)), true)
            }
          >
            <Shuffle />
            Surprise me
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        {problem && (
          <button onClick={() => location.reload()}>Retry search</button>
        )}
        {data?.total === 0 && (
          <button
            onClick={() => {
              select(0);
              change(blank);
              setQuery("");
            }}
          >
            No results · Reset search
          </button>
        )}
        <div className="split">
          <div className="list">
            {data?.items.map((r: Row, i) => {
              const Icon =
                r.subject === "Physics"
                  ? Atom
                  : r.subject === "Chemistry"
                    ? FlaskConical
                    : Radical;
              return (
                <article key={r.record_id} data-active={i === pos}>
                  <button
                    className="rowpick"
                    aria-current={i === pos}
                    onClick={() => jump(filters.offset + i, true)}
                  >
                    <i className={r.subject}>
                      <Icon />
                    </i>
                    <span className="meta">
                      <small>
                        <strong className={r.subject}>{r.subject}</strong> ·{" "}
                        {source(r)}
                      </small>
                      <b>{r.study_topic || r.subject}</b>
                      <small>{r.type === "MCQ" ? "MCQ" : "Numerical"}</small>
                    </span>
                  </button>
                  {controls(r.record_id)}
                </article>
              );
            })}
            {data && data.total > 6 && (
              <div className="line pages">
                <button
                  disabled={!filters.offset}
                  onClick={() => jump(filters.offset - 6)}
                >
                  ← Previous
                </button>
                <span>
                  {filters.offset / 6 + 1} / {Math.ceil(data.total / 6)}
                </span>
                <button
                  disabled={filters.offset + 6 >= data.total}
                  onClick={() => jump(filters.offset + 6)}
                >
                  Next →
                </button>
              </div>
            )}
          </div>
          <section ref={preview}>
            {row && data && (
              <div className="preview">
                <div className="line">
                  <b className="chip">{row.study_topic || row.subject}</b>
                  <small>{row.type}</small>
                  <button
                    aria-label="Previous question"
                    disabled={!index}
                    onClick={() => jump(index - 1)}
                  >
                    ‹
                  </button>
                  <span>
                    {index + 1}/{data.total}
                  </span>
                  <button
                    aria-label="Next question"
                    disabled={index + 1 >= data.total}
                    onClick={() => jump(index + 1)}
                  >
                    ›
                  </button>
                </div>
                <button
                  className="scan"
                  onClick={() => show(row)}
                  aria-label="Enlarge question"
                >
                  <img
                    key={row.record_id}
                    src={base + "library/" + row.record_id + "/image"}
                    alt={source(row)}
                  />
                </button>
                <div className="line bottom">
                  <button
                    disabled={!row.chapter_id}
                    onClick={() => {
                      setQuery("");
                      filter({
                        q: "",
                        chapter: String(row.chapter_id),
                        saved: false,
                      });
                    }}
                  >
                    Similar
                  </button>
                  {controls(row.record_id)}
                  <button
                    className="green"
                    disabled={busy}
                    onClick={() => start([row.record_id])}
                  >
                    Practice <ArrowRight />
                  </button>
                </div>
              </div>
            )}
          </section>
        </div>
      </main>
      <dialog ref={dialog}>
        <div className="line">
          <h2>{current ? source(current) : "My set · " + items.length}</h2>
          <button id="close" onClick={() => dialog.current?.close()}>
            Close
          </button>
        </div>
        {current ? (
          <>
            <button
              className={"paper " + (zoom ? "large" : "")}
              aria-label="Zoom question"
              onClick={() => resize(!zoom)}
            >
              <img
                src={base + "library/" + current.record_id + "/image"}
                alt={source(current)}
              />
            </button>
            {controls(current.record_id)}
          </>
        ) : items.length ? (
          items.map((x, i) => (
            <div key={x} className="entry">
              <img
                width="170"
                src={base + "library/" + x + "/image"}
                alt={"Question " + (i + 1)}
              />
              <button onClick={() => set(flip(items, x))}>Remove</button>
            </div>
          ))
        ) : (
          <p>Add questions to build your own session.</p>
        )}
        {error && <p role="alert">{error}</p>}
        <button
          className="green"
          disabled={busy || (!current && !items.length)}
          onClick={() => start(current ? [current.record_id] : items)}
        >
          Start practice
        </button>
      </dialog>
    </Design>
  );
}
