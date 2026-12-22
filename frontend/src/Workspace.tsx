import {
  createContext,
  useContext,
  useState,
  useRef,
  useEffect,
  useLayoutEffect,
  ReactNode,
} from "react";
import {
  PanelLeftClose,
  PanelLeftOpen,
  LayoutDashboard,
  BookOpen,
  RotateCcw,
  Timer,
  ChartNoAxesCombined,
  ListChecks,
  ChevronsUpDown,
  Menu,
  History,
  NotebookPen,
  Sparkles,
  LibraryBig,
} from "lucide-react";
import { createPortal } from "react-dom";
import "./sidebar.css";
import { originalPreview } from "./api";
export function Brand() {
  return (
    <a className="wordmark" href="#dashboard">
      <img width="34" src="/learn/assets/home/mark.svg" alt="" />
      JEE Sense <span>AI</span>
    </a>
  );
}
export const StudentContext = createContext<{
  profile?: {
    display_name: string;
    preferred_name?: string;
    level: string | null;
  };
  user?: { username: string | null };
  due?: number;
  setDue?: (v: number) => void;
}>({});
export function useStudent() {
  const { profile: p, user } = useContext(StudentContext);
  const name =
    p?.display_name.trim() ||
    p?.preferred_name?.trim() ||
    (user?.username ? "Student" : "Guest");
  return {
    name,
    signedIn: !!user?.username,
    initials: name
      .split(/\s+/)
      .slice(0, 2)
      .map((a) => a[0])
      .join("")
      .toUpperCase(),
    label: user?.username
      ? p?.level
        ? (p.level === "dropper"
            ? "Drop year"
            : p.level === "other"
              ? "General prep"
              : "Class " + p.level) + " · JEE Main"
        : "Student account"
      : "Guest · Settings",
    href: "#settings",
  };
}
export function PageHead({
  label = "Attempt history",
  href = "#history",
  icon = <History />,
  section = "Workspace",
}: {
  label?: string;
  href?: string;
  icon?: ReactNode;
  section?: string;
}) {
  const s = useStudent();
  return (
    <div className="pagehead">
      <div>
        <Brand />
        <a className="returnHome" href="#dashboard">
          Dashboard <span aria-hidden="true">/</span> {section}
        </a>
        <a className="headAction" href={href}>
          {icon}
          {label}
        </a>
        <a
          className="avatar"
          aria-label={s.name + " · Profile and settings"}
          href={s.href}
        >
          {s.initials}
        </a>
      </div>
    </div>
  );
}
export const symbols = ["Physics", "Chemistry", "Mathematics"];
const compactKey = "jee:compact-sidebar";
function readCompact() {
  try {
    return localStorage.getItem(compactKey) === "1";
  } catch {
    return false;
  }
}

export function Workspace({ active = "practice" }: { active?: string }) {
  const [menu, show] = useState(false);
  const s = useStudent();
  const { due, user } = useContext(StudentContext);
  const rail = useRef<HTMLElement>(null);
  const [compact, setCompact] = useState(readCompact);
  const [hint, setHint] = useState<{ top: number; label: string } | null>(null);
  function toggleWidth() {
    setCompact(!compact);
    try {
      localStorage.setItem(compactKey, compact ? "0" : "1");
    } catch {
      /* Keep the current layout in memory. */
    }
  }
  function showHint(target: EventTarget) {
    const link = (target as Element).closest<HTMLElement>("[data-tip]");
    if (!compact || !link || !matchMedia("(min-width:1171px)").matches) {
      setHint(null);
      return;
    }
    const rect = link.getBoundingClientRect();
    setHint({
      label: link.dataset.tip!,
      top: Math.max(22, Math.min(innerHeight - 22, rect.top + rect.height / 2)),
    });
  }
  useEffect(() => {
    show(false);
    setHint(null);
  }, [active]);
  useLayoutEffect(() => {
    const nav = rail.current!;
    const current = nav.querySelector<HTMLElement>(
      ".workspaceLink[aria-current]",
    );
    const place = () => {
      if (!current || !current.offsetHeight) {
        nav.removeAttribute("data-marker");
        return;
      }
      nav.style.setProperty("--marker-top", current.offsetTop + "px");
      nav.style.setProperty("--marker-height", current.offsetHeight + "px");
      nav.setAttribute("data-marker", "");
    };
    place();
    const observer = new ResizeObserver(place);
    observer.observe(nav);
    for (const child of nav.children)
      if (!child.matches(".railMarker")) observer.observe(child);
    return () => observer.disconnect();
  }, [active, menu, compact, s.name]);
  useEffect(() => {
    if (!hint) return;
    const hide = () => setHint(null);
    window.addEventListener("resize", hide);
    return () => window.removeEventListener("resize", hide);
  }, [hint]);
  useEffect(() => {
    if (!menu) return;
    const body =
      rail.current?.parentElement?.querySelector<HTMLElement>(".frameBody");
    if (body) body.inert = true;
    rail.current
      ?.querySelector<HTMLElement>('[aria-current="page"],a')
      ?.focus();
    const screen = matchMedia("(max-width:1170px)");
    const close = () => show(false);
    screen.addEventListener("change", close);
    return () => {
      if (body) body.inert = false;
      screen.removeEventListener("change", close);
    };
  }, [menu]);
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    function escape(e: KeyboardEvent) {
      if (e.key === "Tab" && rail.current) {
        const links = rail.current.querySelectorAll<HTMLElement>("a,button");
        const first = links[0],
          last = links[links.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
      if (e.key === "Escape") {
        show(false);
        toggle.current?.focus();
      }
    }
    if (menu) document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [menu]);
  return (
    <>
      <div className="frameBar">
        <button
          className="openSpace"
          aria-controls="student-navigation"
          ref={toggle}
          aria-label="Open navigation"
          aria-expanded={menu}
          onClick={() => show(!menu)}
        >
          <Menu />
        </button>
        <Brand />
        <a
          className="avatar"
          aria-label="Profile and settings"
          href="#settings"
        >
          {s.initials}
        </a>
      </div>
      {menu && (
        <button
          className="spaceShade"
          aria-label="Close navigation"
          onClick={() => {
            show(false);
            toggle.current?.focus();
          }}
        />
      )}
      <aside
        id="student-navigation"
        ref={rail}
        aria-label="Student workspace"
        onClick={(e) => {
          if ((e.target as Element).closest("a")) show(false);
        }}
        className={"workspace " + (menu ? "expanded" : "")}
        data-compact={compact}
        onMouseOver={(e) => showHint(e.target)}
        onMouseLeave={() => setHint(null)}
        onFocus={(e) => showHint(e.target)}
        onBlur={() => setHint(null)}
        onScroll={() => setHint(null)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setHint(null);
        }}
      >
        <Brand />
        <span className="railMarker" aria-hidden="true" />
        <small className="railTitle">
          <span>Workspace</span>
          <button
            className="railToggle"
            type="button"
            onClick={toggleWidth}
            aria-label={compact ? "Expand sidebar" : "Collapse sidebar"}
            title={compact ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!compact}
            aria-controls="student-navigation"
          >
            {compact ? <PanelLeftOpen /> : <PanelLeftClose />}
          </button>
        </small>
        {(
          [
            ["dashboard", "Dashboard", LayoutDashboard],
            ["practice", "Practice", BookOpen],
            ["library", "Question explorer", LibraryBig],
            ["revision", "Revision", RotateCcw],
            ["exam", "Mock tests", Timer],
            ["performance", "Performance", ChartNoAxesCombined],
            ["mistakes", "Mistakes", NotebookPen],
            ["study-plan", "Study plan", ListChecks],
            ["history", "Attempt history", History],
          ] as const
        ).map(([key, label, Icon]) => (
          <div key={key}>
            {key === "performance" && <small>My progress</small>}
            <a
              className="workspaceLink"
              data-tip={label}
              aria-current={active === key ? "page" : undefined}
              href={"#" + key}
            >
              <Icon />
              <span className="railLabel">{label}</span>
              {key === "revision" && !!due && <b>{due}</b>}
            </a>
          </div>
        ))}
        <a
          className="workspaceLink about"
          data-tip="AI assistant"
          aria-current={active === "assistant" ? "page" : undefined}
          href={originalPreview && user?.username ? "#coach" : "#assistant"}
        >
          <Sparkles />
          <span className="railLabel">AI assistant</span>
        </a>
        <a
          href={s.href}
          aria-current={active === "settings" ? "page" : undefined}
          className="who"
          data-tip="Profile and settings"
          aria-label={
            compact
              ? s.initials + " · " + s.name + " · Profile and settings"
              : undefined
          }
          aria-description="Profile and settings"
        >
          <b className="avatar">{s.initials}</b>
          <span>
            {s.name}
            <small>{s.label}</small>
          </span>
          <ChevronsUpDown />
        </a>
      </aside>
      {compact &&
        hint &&
        createPortal(
          <div
            className="railHint"
            aria-hidden="true"
            style={{ top: hint.top }}
          >
            {hint.label}
          </div>,
          document.body,
        )}
    </>
  );
}
