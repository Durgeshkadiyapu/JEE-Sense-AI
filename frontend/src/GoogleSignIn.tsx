import { useEffect, useRef, useState } from "react";
import { api } from "./api";

type Config = { client_id: string; nonce: string };
type GoogleIdentity = {
  initialize(
    options: Config & {
      callback: (r: { credential: string }) => void;
      ux_mode: "popup";
      auto_select: false;
    },
  ): void;
  renderButton(
    element: HTMLElement,
    options: Record<string, string | number>,
  ): void;
};
function sdk() {
  return (window as Window & { google?: { accounts: { id: GoogleIdentity } } })
    .google?.accounts.id;
}
let loading: Promise<GoogleIdentity> | undefined;
function loadGoogle() {
  const ready = sdk();
  if (ready) return Promise.resolve(ready);
  return (loading ??= new Promise<GoogleIdentity>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    const timer = window.setTimeout(failed, 12000);
    function failed() {
      clearTimeout(timer);
      script.remove();
      loading = undefined;
      reject(new Error("Google unavailable"));
    }
    script.onerror = failed;
    script.onload = () => {
      clearTimeout(timer);
      const id = sdk();
      if (id) resolve(id);
      else failed();
    };
    document.head.append(script);
  }));
}

export function GoogleSignIn({
  onToken,
  busy,
}: {
  onToken: (credential: string) => void;
  busy: boolean;
}) {
  const placeholder = useRef<HTMLDivElement>(null);
  const latest = useRef(onToken);
  latest.current = onToken;
  const [failed, fail] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    const box = placeholder.current!;
    const controller = new AbortController();
    let resize: ResizeObserver | undefined;
    // Project the official button into the design's shadow root while keeping
    // the GIS iframe in the main document for callback handling.
    const host = (box.getRootNode() as ShadowRoot).host;
    const target = document.createElement("div");
    target.slot = "google";
    target.style.cssText =
      "display:flex;justify-content:center;max-width:100%;min-height:40px";
    host.appendChild(target);
    const signal = controller.signal;
    // GIS checks the embedding origin on its button iframe. Send only the
    // origin while the button is mounted, never the page path or query.
    const referrer = document.querySelector<HTMLMetaElement>(
      'meta[name="referrer"]',
    );
    const previous = referrer?.content;
    if (referrer) referrer.content = "strict-origin";
    function restoreReferrer() {
      if (referrer && previous !== undefined) referrer.content = previous;
    }
    Promise.all([
      loadGoogle(),
      api<Config>("account/google", "GET", undefined, signal),
    ])
      .then(([id, config]) => {
        if (signal.aborted) return;
        id.initialize({
          ...config,
          ux_mode: "popup",
          auto_select: false,
          callback: (r) => {
            if (!signal.aborted && r.credential) latest.current(r.credential);
          },
        });
        let width = 0;
        function draw() {
          const next = Math.min(
            400,
            Math.floor(box.getBoundingClientRect().width),
          );
          if (signal.aborted || next === width || next < 1) return;
          width = next;
          target.replaceChildren();
          id.renderButton(target, {
            type: "standard",
            size: "large",
            text: "continue_with",
            theme: "outline",
            shape: "rectangular",
            width,
          });
        }
        draw();
        resize = new ResizeObserver(draw);
        resize.observe(box);
      })
      .catch(() => {
        if (!signal.aborted) {
          target.remove();
          restoreReferrer();
          fail(true);
        }
      });
    return () => {
      resize?.disconnect();
      controller.abort();
      target.remove();
      restoreReferrer();
    };
  }, [attempt]);
  return (
    <div className="googleSign" ref={placeholder} inert={busy}>
      {failed ? (
        <button
          type="button"
          className="text"
          onClick={() => {
            fail(false);
            retry((n) => n + 1);
          }}
        >
          Google unavailable · Retry
        </button>
      ) : (
        <slot name="google">
          <span role="status">Loading Google…</span>
        </slot>
      )}
    </div>
  );
}
