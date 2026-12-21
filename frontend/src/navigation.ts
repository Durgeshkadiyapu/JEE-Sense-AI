import { flushSync } from "react-dom";
import "./navigation.css";

// Keep hash navigation synchronous, including when leaving a timed session.
// Animate just the visual change, never the timer or the save request.
let animation: ViewTransition | undefined;
export function navigate(render: () => void) {
  const doc = document.documentElement;
  const root = document.getElementById("root");
  animation?.skipTransition();
  root?.classList.remove("routeIn");
  if (
    matchMedia("(prefers-reduced-motion: reduce)").matches ||
    doc.dataset.reduce === "true" ||
    document.hidden
  ) {
    render();
    return;
  }
  if (typeof document.startViewTransition === "function") {
    const next = document.startViewTransition(() => flushSync(render));
    animation = next;
    void next.ready.catch(() => {}); // A second navigation may skip this snapshot.
    void next.finished.finally(() => {
      if (animation === next) animation = undefined;
    });
  } else {
    flushSync(render);
    if (root) {
      void root.offsetWidth;
      root.classList.add("routeIn");
    }
  }
}
