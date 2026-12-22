import { useLayoutEffect, useRef } from "react";

// Let the editor's own autosave finish before the hash router unmounts it.
// A failed write cancels navigation so the student can retry or discard.
export function useSaveGuard(dirty: boolean, failed: boolean) {
  const destination = useRef("");
  const retry = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => {
    if (failed) {
      if (destination.current) retry.current?.focus();
      destination.current = "";
    }
    if (!dirty) {
      const target = destination.current;
      destination.current = "";
      if (target) location.assign(target);
      return;
    }
    function defer(url: string) {
      if (failed) retry.current?.focus();
      else destination.current = url;
    }
    function click(e: MouseEvent) {
      if (
        e.defaultPrevented ||
        e.button ||
        e.ctrlKey ||
        e.metaKey ||
        e.shiftKey ||
        e.altKey
      )
        return;
      const link = e
        .composedPath()
        .find(
          (node): node is HTMLAnchorElement =>
            node instanceof HTMLAnchorElement,
        );
      if (
        !link?.hash ||
        link.target ||
        link.origin !== location.origin ||
        link.pathname !== location.pathname
      )
        return;
      e.preventDefault();
      e.stopPropagation();
      defer(link.href);
    }
    function route(e: HashChangeEvent) {
      if (e.newURL !== location.href) return;
      e.stopImmediatePropagation();
      history.replaceState(history.state, "", e.oldURL);
      defer(e.newURL);
    }
    document.addEventListener("click", click, true);
    window.addEventListener("hashchange", route, true);
    return () => {
      document.removeEventListener("click", click, true);
      window.removeEventListener("hashchange", route, true);
    };
  }, [dirty, failed]);
  return retry;
}
