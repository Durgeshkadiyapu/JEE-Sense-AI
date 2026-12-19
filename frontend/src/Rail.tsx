import { useRef, useState, useEffect } from "react";
import {
  LibraryBig,
  NotebookPen,
  Settings,
  PencilLine,
  Timer,
  RotateCcw,
  ChartNoAxesCombined,
  Sparkles,
  History,
  UserRound,
  Search,
  Moon,
  Sun,
  ArrowUpRight,
  Play,
  Pause,
  X,
  CornerDownLeft,
} from "lucide-react";
const links = [
  ["dashboard", "Dashboard", ChartNoAxesCombined],
  ["library", "Question explorer", LibraryBig],
  ["practice", "Practice", PencilLine],
  ["exam", "Mock tests", Timer],
  ["assistant", "Study assistant", Sparkles],
  ["mistakes", "Mistake notebook", NotebookPen],
  ["revision", "Revision planner", RotateCcw],
  ["history", "Attempt history", History],
  ["settings", "Settings", Settings],
] as const;
function read(key: string) {
  try {
    return localStorage.getItem("sense-" + key) === "1";
  } catch {
    return false;
  }
}
export function Rail({
  active,
  name,
  dark,
  night,
}: {
  active: string;
  name: string;
  dark: boolean;
  night: (value: boolean) => void;
}) {
  const [paused, pause] = useState(() => read("paused"));
  const [search, query] = useState("");
  const [index, choose] = useState(0);
  useEffect(() => {
    const swap = () => night(!dark);
    window.addEventListener("sense-sky", swap);
    return () => window.removeEventListener("sense-sky", swap);
  }, [dark, night]);
  const popup = useRef<HTMLDialogElement>(null);
  const field = useRef<HTMLInputElement>(null);
  const options = links.filter(([, n]) =>
    n.toLowerCase().includes(search.trim().toLowerCase()),
  );
  function open() {
    query("");
    choose(0);
    popup.current?.showModal();
    field.current?.focus();
  }
  useEffect(() => {
    document.documentElement.dataset.motion = paused ? "off" : "on";
    try {
      localStorage.setItem("sense-paused", paused ? "1" : "0");
    } catch {}
  }, [paused]);
  useEffect(() => {
    function shortcut(e: KeyboardEvent) {
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key.toLowerCase() === "k" &&
        !document.querySelector("dialog[open]")
      ) {
        e.preventDefault();
        open();
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  useEffect(() => {
    popup.current?.close();
    document.title =
      "JEE Sense · " + (links.find((l) => l[0] === active)?.[1] || "Account");
  }, [active]);
  return (
    <header>
      <div className="shell">
        <a className="brand" href="#home" aria-label="JEE Sense AI">
          <img width="34" src="/learn/assets/home/mark.svg" alt="" /> JEE Sense{" "}
          <b>AI</b>
        </a>
        <button
          className="jump"
          onClick={open}
          title="Quick navigation (Ctrl + K)"
          aria-label="Quick navigation"
        >
          <Search />
          <span>Jump to</span>
          <kbd>Ctrl K</kbd>
        </button>
        <nav aria-label="Study">
          {links.map(([key, label, Icon]) => (
            <a
              key={key}
              href={"#" + key}
              aria-current={active === key ? "page" : undefined}
            >
              <Icon />
              <span>{label}</span>
            </a>
          ))}
        </nav>
        <div className="prefs">
          <button
            aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}
            title={dark ? "Light mode" : "Dark mode"}
            onClick={() => night(!dark)}
          >
            {dark ? <Sun /> : <Moon />}
            <span>{dark ? "Light mode" : "Dark mode"}</span>
          </button>
          <button
            aria-label={paused ? "Enable animations" : "Pause animations"}
            title={paused ? "Enable animations" : "Pause animations"}
            onClick={() => pause(!paused)}
          >
            {paused ? <Play /> : <Pause />}
          </button>
        </div>
        <a
          className="identity"
          href="#account"
          aria-current={active === "account" ? "page" : undefined}
        >
          <UserRound />
          <span>{name}</span>
          <ArrowUpRight />
        </a>
      </div>
      <dialog
        className="quick"
        ref={popup}
        aria-label="Quick navigation"
        onClick={(e) => {
          if (e.target === popup.current) popup.current?.close();
        }}
      >
        <div>
          <div className="line">
            <Search />
            <input
              placeholder="Jump to a page"
              aria-label="Find a page"
              ref={field}
              value={search}
              onChange={(e) => {
                query(e.target.value);
                choose(0);
              }}
              onKeyDown={(e) => {
                if (!options.length) return;
                if (e.key === "ArrowDown" || e.key === "ArrowUp") {
                  e.preventDefault();
                  choose(
                    (index +
                      (e.key === "ArrowDown" ? 1 : -1) +
                      options.length) %
                      options.length,
                  );
                }
                if (e.key === "Enter") {
                  location.hash = options[index][0];
                  popup.current?.close();
                }
              }}
            />
            <button
              aria-label="Close navigation"
              onClick={() => popup.current?.close()}
            >
              <X />
            </button>
          </div>
          {options.map(([key, label, Icon], i) => (
            <a
              key={key}
              href={"#" + key}
              className={index === i ? "selected" : ""}
              onClick={() => popup.current?.close()}
            >
              <Icon />
              {label}
              {index === i && <CornerDownLeft />}
            </a>
          ))}
          {!options.length && <p>No page found. Try another name.</p>}
        </div>
      </dialog>
    </header>
  );
}
