import { useEffect, useRef } from "react";
import { RotateCcw } from "lucide-react";
import poster from "./assets/observatory.png";

export function Book() {
  const host = useRef<HTMLDivElement>(null),
    control = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const stage = host.current!,
      replay = control.current!,
      root = document.documentElement;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let dispose: (() => void) | undefined,
      version = 0;
    function refresh() {
      const id = ++version;
      dispose?.();
      dispose = undefined;
      replay.hidden = true;
      if (motion.matches || root.dataset.reduce === "true") return;
      import("./observatory.js")
        .then(({ mount }) => {
          if (id !== version) return;
          dispose = mount(stage, replay);
          replay.hidden = false;
        })
        .catch(() => {
          stage.replaceChildren();
          stage.classList.remove("ready");
        });
    }
    const watch = new MutationObserver(refresh);
    watch.observe(root, { attributes: true, attributeFilter: ["data-reduce"] });
    motion.addEventListener("change", refresh);
    refresh();
    return () => {
      version++;
      watch.disconnect();
      motion.removeEventListener("change", refresh);
      dispose?.();
    };
  }, []);
  return (
    <div className="observatory">
      <div
        ref={host}
        role="img"
        aria-label="A pop-up book opens into a starlit observatory"
        style={{ backgroundImage: "url(" + poster + ")" }}
      />
      <button
        ref={control}
        hidden
        type="button"
        aria-label="Replay book animation"
        title="Replay animation"
      >
        <RotateCcw size={16} />
      </button>
    </div>
  );
}
