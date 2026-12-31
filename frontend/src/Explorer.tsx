import { useLayoutEffect, useState, useEffect, useRef } from "react";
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
import { api, base, useData, Library, originalPreview, original525 } from "./api";
import style from "./explorer.css?raw";
import polish from "./catalog.css?raw";
import pal from "./lens.svg";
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
  level: "",
  worked: "",
  figures: "",
  sort: "relevance",
  mode: "hybrid",
  saved: false,
  offset: 0,
};
const subjects = ["", "Physics", "Chemistry", "Mathematics"];
import { source } from "./questionSource";
// Retain the workspace when navigating through the sidebar, but keep browser
// history entries independent. No search terms are written to local storage.
type Snapshot = {
  scope: string;
  explore: typeof blank;
  ids: string[];
  cursor: number;
  y: number;
};
let recent: Snapshot | undefined;
export function Explorer({
  chapter,
  scope,
}: {
  chapter?: string;
  scope: string;
}) {
  const [restored] = useState<Snapshot | undefined>(() => {
    const entry: Snapshot | undefined =
      history.state?.scope === scope ? history.state : undefined;
    const last = recent?.scope === scope ? recent : undefined;
    if (entry) return { ...entry, ids: last?.ids ?? entry.ids };
    if (chapter) return;
    return last;
  });
  const restoreY = useRef(chapter ? 0 : restored?.y || 0);
  const [filters, change] = useState<typeof blank>(() =>
    chapter ? { ...blank, chapter } : restored?.explore || { ...blank },
  );
  const [query, setQuery] = useState(filters.q),
    [open, toggle] = useState(false),
    [items, set] = useState<string[]>(
      () => restored?.ids || (recent?.scope === scope ? recent.ids : []),
    ),
    [saved, save] = useState<string[]>([]),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const [current, view] = useState<Row>(),
    [zoom, resize] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null),
    input = useRef<HTMLInputElement>(null);
  const [marks, setMarks] = useState<"loading" | "ready" | "failed">("loading");
  const [requestMarks, reloadMarks] = useState(0);
  const [cursor, select] = useState<number>(restored?.cursor || 0);
  const drawer = useRef<HTMLDialogElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const [wide, layout] = useState(
    () => matchMedia("(min-width:801px)").matches,
  );
  useEffect(() => {
    const screen = matchMedia("(min-width:801px)");
    function sync() {
      layout(screen.matches);
      toggle(false);
    }
    screen.addEventListener("change", sync);
    return () => screen.removeEventListener("change", sync);
  }, []);
  useEffect(() => {
    if (open) drawer.current?.showModal();
    else drawer.current?.close();
  }, [open]);
  function filter(p: Partial<typeof blank>) {
    restoreY.current = 0;
    select(0);
    change((f) => ({ ...f, offset: 0, ...p }));
  }
  useEffect(() => {
    if (location.hash.split("/")[0] !== "#library") return;
    const snapshot = {
      scope,
      explore: filters,
      ids: items,
      cursor,
      y: restoreY.current || scrollY,
    };
    recent = snapshot;
    history.replaceState(snapshot, "");
    function track() {
      if (location.hash.split("/")[0] !== "#library" || restoreY.current)
        return;
      snapshot.y = scrollY;
    }
    let timer: number | undefined;
    function record() {
      track();
      window.clearTimeout(timer);
      timer = window.setTimeout(() => {
        if (location.hash.split("/")[0] === "#library" && recent === snapshot)
          history.replaceState(snapshot, "");
      }, 140);
    }
    window.addEventListener("scroll", record, { passive: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("scroll", record);
    };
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
        !e.ctrlKey &&
        !e.altKey &&
        !e.metaKey &&
        !(e.composedPath()[0] as Element)?.matches?.(
          "input,textarea,select,[contenteditable]",
        )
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
      if (live) {
        save(ids);
        setMarks("ready");
      }
    }
    load().catch(() => {
      if (live) setMarks("failed");
    });
    return () => {
      live = false;
      window.removeEventListener("keydown", shortcut);
    };
  }, [requestMarks]);
  const { saved: only, ...rest } = filters;
  const params = new URLSearchParams({ limit: "6", supplemental: "true" });
  for (const [k, v] of Object.entries(rest)) if (v) params.set(k, String(v));
  if (!original525 && /^20\d\d$/.test(filters.q)) {
    params.set("year", filters.q);
    params.delete("q");
  }
  if (only) {
    params.set("saved_only", "true");
    params.set("refresh", String(saved.length));
  }
  const { data, error: problem, retry } = useData<Library>("library?" + params);
  const [last, keep] = useState<Library>();
  useEffect(() => {
    if (data && data.total <= filters.offset && filters.offset) {
      filter({ offset: Math.max(0, Math.floor((data.total - 1) / 6) * 6) });
      return;
    }
    if (data && cursor >= data.items.length && cursor)
      select(Math.max(0, data.items.length - 1));
    if (data) keep(data);
  }, [data]);
  useLayoutEffect(() => {
    if (!data || !restoreY.current) return;
    const y = restoreY.current;
    // The scanned questions have variable heights. Restore after their layout
    // settles, unless the student has already begun to navigate the list.
    const controller = new AbortController();
    const cancel = () => {
      restoreY.current = 0;
      controller.abort();
    };
    for (const event of ["wheel", "touchstart", "keydown", "pointerdown"])
      window.addEventListener(event, cancel, {
        once: true,
        passive: true,
        signal: controller.signal,
      });
    const frame = requestAnimationFrame(async () => {
      const images = Array.from(list.current?.querySelectorAll("img") ?? []);
      await Promise.allSettled(images.map((img) => img.decode()));
      if (controller.signal.aborted || !restoreY.current) return;
      window.scrollTo({ top: y, behavior: "instant" });
      cancel();
    });
    return () => {
      controller.abort();
      cancelAnimationFrame(frame);
    };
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
        disabled={busy || marks !== "ready"}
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
  const pending = useRef(false);
  useEffect(() => {
    if (!data || !pending.current) return;
    pending.current = false;
    const card = list.current?.querySelectorAll("article")[cursor];
    card?.scrollIntoView({ block: "start" });
    card
      ?.querySelector<HTMLButtonElement>("button.question")
      ?.focus({ preventScroll: true });
  }, [data, cursor]);
  function jump(n: number) {
    if (!data || n < 0 || n >= data.total) return;
    const offset = n - (n % 6);
    pending.current = true;
    if (offset !== filters.offset) change({ ...filters, offset });
    select(n % 6);
    if (offset === filters.offset && cursor === n % 6) {
      pending.current = false;
      list.current?.querySelectorAll("article")[cursor]?.scrollIntoView();
    }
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
    filters.level,
  ].filter(Boolean).length;
  const facets = (
    <aside className={wide ? "" : "open"}>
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
              (c) =>
                (!originalPreview || c.count > 0) &&
                (!filters.subject || filters.subject === c.subject),
            )
            .map((c) => (
              <option value={c.id} key={c.id}>
                {c.name}
              </option>
            ))}
        </select>
      </label>
      {original525 ? (
        <label>Study level
          <select aria-label="Study level" value={filters.level || ""} onChange={e=>filter({level:e.target.value,chapter:""})}>
            <option value="">Both classes</option>
            <option value="11">Class 11</option>
            <option value="12">Class 12</option>
          </select>
        </label>
      ) : <fieldset>
        <legend>{originalPreview ? "Exercise set" : "Exam year"}</legend>
        <div id="years">
          {meta?.years.map((y) => (
            <button
              key={y}
              aria-pressed={years.includes(y)}
              onClick={() => filter({ years_in: flip(years, y).join(",") })}
            >
              {y}
            </button>
          ))}
        </div>
      </fieldset>}
      <fieldset>
        <legend>Question type</legend>
        {["MCQ", "NUMERICAL"].map((k) => (
          <label key={k}>
            <input
              type="checkbox"
              checked={filters.kind === k}
              onChange={(e) => filter({ kind: e.target.checked ? k : "" })}
            />
            {k === "MCQ" ? "Multiple choice" : "Numerical"}
          </label>
        ))}
      </fieldset>
      {(!originalPreview || original525) && (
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
      )}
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
  );
  return (
    <Design style={style + polish} page="explorer">
      <header>
        <div className="wrap line top">
          <span className="collection">Question bank</span>
          <button className="yellow" id="set" onClick={() => show()}>
            <Layers />
            My set <b>{items.length}</b>
          </button>
        </div>
        <div className="wrap intro">
          <h1>
            Question <em>explorer</em>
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
              placeholder={original525 ? "Search by chapter, concept or question ID…" : "Search by topic, concept or year…"}
              aria-label="Search questions"
              aria-keyshortcuts="/"
              maxLength={240}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <kbd>/</kbd>
          </form>
          <div className="tips">
            <span>Try</span>
            {(original525
              ? ["Projectile motion", "Limiting reagent", "Probability"]
              : originalPreview
              ? ["Water", "Resistor", "Determinant"]
              : ["Projectile motion", "Capacitors", "Probability"]
            ).map((s) => (
              <button key={s} onClick={() => search(s)}>
                {s}
              </button>
            ))}
          </div>
          <img className="pal" src={pal} alt="" />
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
          <button
            id="saved"
            aria-pressed={only}
            onClick={() => filter({ saved: !only })}
          >
            <Bookmark />
            Saved {marks === "ready" ? saved.length : "…"}
          </button>
        </div>
        <div className="layout">
          {wide ? (
            facets
          ) : (
            <dialog
              className="drawer"
              ref={drawer}
              onClose={() => toggle(false)}
              aria-label="Filters"
            >
              <button
                className="x"
                onClick={() => toggle(false)}
                aria-label="Close filters"
              >
                ×
              </button>
              {facets}
            </dialog>
          )}
          <div className="results">
            <div className="line bar">
              <h2 role="status">
                {data
                  ? data.total.toLocaleString("en-IN") + (data.total === 1 ? " question" : " questions") + (original525 && filters.q ? " · " + data.search_mode.toUpperCase() : "")
                  : problem || "Searching…"}
              </h2>
              <button
                disabled={!data?.total}
                onClick={() =>
                  jump(Math.floor(Math.random() * (data?.total || 1)))
                }
              >
                <Shuffle aria-label="Surprise me" />
                <span>Surprise me</span>
              </button>{" "}
              <label className="sort">
                <ArrowDownUp />
                <select
                  aria-label="Sort"
                  value={filters.sort}
                  onChange={(e) => filter({ sort: e.target.value })}
                >
                  <option value="relevance">Relevance</option>
                  <option value="newest">{original525?"Set order":"Newest"}</option>
                  {!original525 && <option value="oldest">Oldest</option>}
                </select>
              </label>
            </div>
            {marks === "failed" && (
              <p role="alert">
                Bookmarks unavailable.{" "}
                <button
                  onClick={() => {
                    setMarks("loading");
                    reloadMarks((n) => n + 1);
                  }}
                >
                  Retry bookmarks
                </button>
              </p>
            )}
            {error && <p role="alert">{error}</p>}
            {problem && <button onClick={retry}>Retry search</button>}
            {data?.total === 0 && original525 && filters.q && (
              <p role="status">
                No practice question matches this search{filters.subject || active || only ? " with your filters" : ""}.
                {" "}Try a broader chapter or clear the filters. Mock questions stay in their papers.
              </p>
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
              <div ref={list} className="list">
                {data?.items.map((r: Row, i) => {
                  const Icon =
                    r.subject === "Physics"
                      ? Atom
                      : r.subject === "Chemistry"
                        ? FlaskConical
                        : Radical;
                  return (
                    <article key={r.record_id}>
                      <div className="line">
                        <div className="meta">
                          <span
                            className={
                              r.subject === "Physics"
                                ? "s1"
                                : r.subject === "Chemistry"
                                  ? "s2"
                                  : "s3"
                            }
                          >
                            <Icon />
                            {r.subject}
                          </span>
                          <span>{r.type === "MCQ" ? "MCQ" : "Numerical"}</span>
                          <small>{r.level ? "Class " + r.level + " · " : ""}{source(r)}</small>
                        </div>
                        {controls(r.record_id)}
                      </div>
                      <button className="question" onClick={() => show(r)}>
                        <strong>
                          {r.practice_topic || r.study_topic ||
                            meta?.chapters.find((c) => c.id === r.chapter_id)
                              ?.name ||
                            r.subject}
                        </strong>
                        <img
                          loading={i && !restored?.y ? "lazy" : "eager"}
                          src={base + "library/" + r.record_id + "/image"}
                          alt={source(r)}
                        />
                      </button>
                      <div className="line bottom">
                        <button
                          disabled={!r.chapter_id}
                          onClick={() => {
                            setQuery("");
                            filter({
                              q: "",
                              chapter: String(r.chapter_id),
                              saved: false,
                            });
                          }}
                        >
                          Similar
                        </button>
                        <button onClick={() => show(r)}>
                          View question <ArrowRight />
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => start([r.record_id])}
                        >
                          Practice
                        </button>
                      </div>
                    </article>
                  );
                })}
                {data && data.total > 6 && (
                  <div id="pages">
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
            </div>
          </div>
        </div>
      </main>
      <dialog ref={dialog} aria-labelledby="set-heading">
        <div className="line">
          <h2 id="set-heading">
            {current ? source(current) : "My set · " + items.length}
          </h2>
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
