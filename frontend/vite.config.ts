import { globalAgent } from "node:https";
import { defineConfig, type ProxyOptions } from "vite";
import tailwind from "@tailwindcss/vite";

const render = "https://jee-sense-preview.onrender.com";

function apiProxy(target: string): ProxyOptions {
  return {
    target,
    agent: target === render ? globalAgent : undefined,
    changeOrigin: true,
    secure: true,
    // FastAPI checks both Origin and Sec-Fetch-Site. Only translate a
    // browser origin belonging to this dev server, never an external one.
    bypass(req) {
      const { origin, host } = req.headers;
      if (
        (origin && origin !== "http://" + host) ||
        ["same-site", "cross-site"].includes(
          String(req.headers["sec-fetch-site"]),
        )
      ) {
        return false;
      }
      if (origin) req.headers.origin = target;
      if (target === render) {
        // Local FastAPI and Render can share a browser hostname across ports.
        const cookies = (req.headers.cookie || "")
          .split(/;\s*/)
          .filter((v: string) =>
            /^render_jee_(session|practice_guest|google_nonce)=/.test(v),
          )
          .map((v: string) => v.slice(7))
          .join("; ");
        delete req.headers.cookie;
        if (cookies) req.headers.cookie = cookies;
      } else if (req.headers.cookie) {
        req.headers.cookie = req.headers.cookie
          .split(/;\s*/)
          .filter((v) => !v.startsWith("render_jee_"))
          .join("; ");
        if (!req.headers.cookie) delete req.headers.cookie;
      }
    },
    configure(proxy) {
      if (target !== render) return;
      proxy.on("proxyRes", (upstream) => {
        const cookies = upstream.headers["set-cookie"];
        if (cookies)
          upstream.headers["set-cookie"] = cookies
            .filter((v: string) => /^jee_(session|practice_guest|google_nonce)=/.test(v))
            .map((v: string) => "render_" + v);
      });
    },
  };
}

export default defineConfig(({ mode }) => {
  const preview = mode === "render";
  return {
    base: "/learn/",
    plugins: [tailwind()],
    server: {
      host: "localhost",
      port: preview ? 5174 : 5173,
      strictPort: true,
      cors: false,
      proxy: { "/api/": apiProxy(preview ? render : "http://127.0.0.1:8000") },
    },
  };
});
