import { useRef, useState, type ReactNode } from "react";
import { ArrowRight, Expand, X, LoaderCircle } from "lucide-react";
import { api, base } from "./api";
export function Feedback({ error }: { error?: string }) {
  return (
    <div className="panel p-6 flex items-center gap-3" role="status">
      {error ? (
        <>
          {error}
          <button onClick={() => location.reload()}>Retry</button>
        </>
      ) : (
        <>
          <LoaderCircle className="animate-spin" />
          Loading…
        </>
      )}
    </div>
  );
}
export function Start({
  url,
  children,
  secondary = false,
  body,
}: {
  url: string;
  children: ReactNode;
  secondary?: boolean;
  body?: unknown;
}) {
  const [waiting, set] = useState(false),
    [error, fail] = useState("");
  return (
    <div>
      <button
        className={secondary ? "" : "primary"}
        disabled={waiting}
        onClick={async () => {
          set(true);
          fail("");
          try {
            const d = await api<{ attempt_id: string }>(url, "POST", body);
            if (url === "exams") {
              const channel = new BroadcastChannel("jee-exam");
              channel.postMessage("started");
              channel.close();
            }
            location.hash = "attempt/" + d.attempt_id;
          } catch (e) {
            fail((e as Error).message);
            set(false);
          }
        }}
      >
        {children}
        {waiting ? <LoaderCircle className="animate-spin" /> : <ArrowRight />}
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
export function Crop({ path, label, promptHeight, alt }: { path: string; label: string; promptHeight?: number | null; alt?: string }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [zoom, scale] = useState(100);
  const [bad, setBad] = useState(false);
  return (
    <div className="crop">
      {bad ? (
        <p role="alert">
          Image unavailable.{" "}
          <button onClick={() => setBad(false)}>Retry</button>
        </p>
      ) : (
        <div className="mediaPan"><button
          className="image"
          aria-label={"Enlarge " + label}
          onClick={() => {
            scale(window.innerWidth < 680 ? 200 : 100);
            dialog.current?.showModal();
            dialog.current?.querySelector(".zoomscroll")?.scrollTo(0, 0);
          }}
        >
          {promptHeight ? (
            <span className="promptWindow" style={{ aspectRatio: "1190 / " + promptHeight }}>
              <img alt={alt || label} src={base + path} onError={() => setBad(true)} />
            </span>
          ) : (
            <img alt={alt || label} src={base + path} onError={() => setBad(true)} />
          )}
          <Expand />
        </button></div>
      )}
      <dialog
        className="viewer"
        ref={dialog}
        aria-label={label}
        onClick={(e) => {
          if (e.target === dialog.current) dialog.current.close();
        }}
      >
        <div className="flex justify-between sticky left-0 top-0 bg-white p-2 items-center">
          <strong>{label}</strong>
          <div className="line">
            <button
              aria-label="Zoom out"
              disabled={zoom <= 50}
              onClick={() => scale(zoom - 25)}
            >
              −
            </button>
            <button aria-label="Reset zoom" onClick={() => scale(100)}>
              {zoom}%
            </button>
            <button
              aria-label="Zoom in"
              disabled={zoom >= 250}
              onClick={() => scale(zoom + 25)}
            >
              +
            </button>
            <button
              aria-label="Close image"
              onClick={() => dialog.current?.close()}
            >
              <X />
            </button>
          </div>
        </div>
        <div className="zoomscroll">
          <img
            style={{ width: zoom + "%" }}
            src={base + path}
            loading="lazy"
            className="max-w-none"
            alt={label}
          />
        </div>
      </dialog>
    </div>
  );
}
export function Title({
  tag,
  title,
  children,
}: {
  tag: string;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="title">
      <div>
        <div className="kicker">{tag}</div>
        <h1>{title}</h1>
      </div>
      {children}
    </div>
  );
}
import { Horizon } from "./Horizon";
export function Art() {
  return <Horizon />;
}
