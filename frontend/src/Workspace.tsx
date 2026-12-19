import { useState, useRef, useEffect, ReactNode } from "react";
import {
  LayoutDashboard,
  BookOpen,
  RotateCcw,
  Timer,
  ChartNoAxesCombined,
  ListChecks,
  CircleHelp,
  ChevronsUpDown,
  Menu,
  History,
  ArrowUpRight,
  NotebookPen,
  Sparkles,
  LibraryBig,
  Settings,
} from "lucide-react";
import { useData } from "./api";
export function Brand() {
  return (
    <a className="wordmark" href="#dashboard">
      <img width="34" src="/learn/assets/home/mark.svg" alt="" />
      JEE Sense <span>AI</span>
    </a>
  );
}
export function useStudent() {
  const p = useData<{ display_name: string; level: string }>("profile").data;
  const user = useData<{ username: string | null }>("account/me").data;
  const name = p?.display_name || user?.username?.split("@")[0] || "Guest";
  return {
    name,
    initials: name
      .split(/\s+/)
      .slice(0, 2)
      .map((a) => a[0])
      .join("")
      .toUpperCase(),
    label: user?.username
      ? p?.level
        ? "Class " + p.level + " · JEE Main"
        : "Student account"
      : "Guest · Sign in",
    href: user?.username ? "#settings" : "#account",
  };
}
export function PageHead({
  label = "Attempt history",
  href = "#history",
  icon = <History />,
}: {
  label?: string;
  href?: string;
  icon?: ReactNode;
}) {
  const s = useStudent();
  return (
    <div className="pagehead">
      <div>
        <Brand />
        <a className="headAction" href={href}>
          {icon}
          {label}
        </a>
        <a className="avatar" aria-label={s.name} href={s.href}>
          {s.initials}
        </a>
      </div>
    </div>
  );
}
export const symbols = ["Physics", "Chemistry", "Mathematics"];
export function Workspace({ active = "practice" }: { active?: string }) {
  const [menu, show] = useState(false);
  const s = useStudent();
  const due = useData<{ dueCount: number }>("dashboard/home").data?.dueCount;
  const toggle = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    function escape(e: KeyboardEvent) {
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
      <button
        className="openSpace"
        ref={toggle}
        aria-label="Open navigation"
        aria-expanded={menu}
        onClick={() => show(!menu)}
      >
        <Menu />
      </button>
      {menu && (
        <button
          className="spaceShade"
          aria-label="Close navigation"
          onClick={() => show(false)}
        />
      )}
      <aside className={"workspace " + (menu ? "expanded" : "")}>
        <Brand />
        <small>Workspace</small>
        {(
          [
            ["dashboard", "Dashboard", LayoutDashboard],
            ["practice", "Practice", BookOpen],
            ["revision", "Revision", RotateCcw],
            ["exam", "Mock tests", Timer],
            ["performance", "Performance", ChartNoAxesCombined],
            ["study-plan", "Study plan", ListChecks],
          ] as const
        ).map(([key, label, Icon]) => (
          <div key={key}>
            {key === "performance" && <small>My progress</small>}
            <a
              className="workspaceLink"
              aria-current={active === key ? "page" : undefined}
              href={"#" + key}
            >
              <Icon />
              {label}
              {key === "revision" && !!due && <b>{due}</b>}
            </a>
          </div>
        ))}
        <a className="workspaceLink about" href="#assistant">
          <CircleHelp />
          Help & tips
        </a>
        <a href={s.href} className="who">
          <b className="avatar">{s.initials}</b>
          <span>
            {s.name}
            <small>{s.label}</small>
          </span>
          <ChevronsUpDown />
        </a>
      </aside>
    </>
  );
}
export function More() {
  return (
    <div className="moreLinks">
      {(
        [
          ["library", "Explorer", LibraryBig],
          ["assistant", "Study assistant", Sparkles],
          ["mistakes", "Mistake notebook", NotebookPen],
          ["history", "History", History],
          ["settings", "Settings", Settings],
        ] as const
      ).map(([key, label, Icon]) => (
        <a key={key} href={"#" + key}>
          <Icon />
          {label}
        </a>
      ))}
    </div>
  );
}
