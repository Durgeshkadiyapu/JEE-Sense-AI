import { GoogleSignIn } from "./GoogleSignIn";
import { useState, useEffect, useRef, ReactNode } from "react";
import { createPortal } from "react-dom";
import { Mail, Lock, Eye, EyeOff, UserRound } from "lucide-react";
import shared from "./shared.css?raw";
import css from "./launch.css?raw";
import sky from "./login-sky.html?raw";
import { api } from "./api";
export function Design({
  style,
  children,
  page,
}: {
  style: string;
  children: ReactNode;
  page?: string;
}) {
  const host = useRef<HTMLDivElement>(null),
    [root, set] = useState<ShadowRoot>();
  useEffect(() => {
    const el = host.current!;
    set(el.shadowRoot || el.attachShadow({ mode: "open" }));
  }, []);
  return (
    <div ref={host}>
      {root &&
        createPortal(
          <>
            <style>
              {style.replace(/\bbody\b/g, ".sheet")}
              {shared}
            </style>
            <div className="sheet" data-page={page}>
              {children}
            </div>
          </>,
          root,
        )}
    </div>
  );
}
export function Logo() {
  return (
    <a
      href="#home"
      className="brand"
      style={{ textDecoration: "none", color: "#fffdf4" }}
    >
      <img width="38" src="/learn/assets/home/mark.svg" alt="" /> JEE Sense{" "}
      <span>AI</span>
    </a>
  );
}
function Sky() {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = canvas.current!.getContext("2d")!,
      n = c.createImageData(800, 960);
    for (let i = 0; i < n.data.length; i += 4) {
      n.data[i] = n.data[i + 1] = n.data[i + 2] = Math.random() * 170;
      n.data[i + 3] = Math.random() * 195;
    }
    c.putImageData(n, 0, 0);
  }, []);
  return (
    <div className="sky" aria-hidden>
      <canvas ref={canvas} width="800" height="960" />
      <div dangerouslySetInnerHTML={{ __html: sky }} />
      {Array.from({ length: 145 }, (_, i) => (
        <i
          key={i}
          style={
            {
              left: ((i * 39.112) % 100) + "%",
              top: ((i * i * 2.3141) % 100) + "%",
              "--w": (i % 3) + 1 + "px",
              "--o": 0.15 + (i % 7) * 0.07,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
export function Launch({ expired = false }: { expired?: boolean }) {
  const [page, set] = useState("login"),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [visible, reveal] = useState(false);
  const [link, setLink] = useState<{ email: string; credential: string }>();
  const login = page === "login",
    reset = page === "reset-password";
  function change(p: string) {
    setLink(undefined);
    set(p);
    fail("");
    reveal(false);
  }
  async function complete() {
    // Registration or login already succeeded. Setup also checks onboarding on boot.
    const p = await api<{ onboarded: boolean }>("profile").catch(() => ({
      onboarded: false,
    }));
    history.replaceState(
      null,
      "",
      "#" +
        (p.onboarded
          ? sessionStorage.getItem("returnTo") || "dashboard"
          : "setup"),
    );
    sessionStorage.removeItem("returnTo");
    new BroadcastChannel("jee-identity").postMessage("changed");
    location.reload();
  }
  async function google(credential: string, current_password?: string) {
    if (busy) return;
    fail("");
    wait(true);
    try {
      const result = await api<{ link_email?: string }>(
        "account/google",
        "POST",
        { credential, current_password },
      );
      if (result.link_email) {
        setLink({ email: result.link_email, credential });
        reveal(false);
      } else await complete();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function send(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (link)
      return google(
        link.credential,
        String(new FormData(e.currentTarget).get("password")),
      );
    if (busy) return;
    wait(true);
    fail("");
    const fields = Object.fromEntries(new FormData(e.currentTarget)),
      name = String(fields.name).trim();
    delete fields.name;
    try {
      await api("account/" + page, "POST", {
        ...fields,
        [name.includes("@") ? "email" : "username"]: name,
      });
      if (reset) {
        change("login");
        fail("Password updated. Please log in.");
        return;
      }
      await complete();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <Design style={css} page={page}>
      <main>
        <Sky />
        <header>
          <Logo />
          <div className="toggle">
            <span id="prompt">
              {login ? "New to JEE Sense AI?" : "Already registered?"}
            </span>
            <button
              id="swap"
              disabled={busy}
              onClick={() => change(login ? "register" : "login")}
            >
              {login ? "Create account" : "Log in"}
            </button>
          </div>
        </header>
        <section className="panel" id="panel">
          <form className="screen" key={link ? "link" : page} onSubmit={send}>
            <h1>
              {link
                ? "Link Google"
                : login
                  ? "Welcome back"
                  : reset
                    ? "Reset password"
                    : "Create account"}
            </h1>
            <p>
              {link
                ? "Confirm your existing JEE Sense password to link " +
                  link.email +
                  " and keep your saved progress."
                : expired
                  ? "Session expired. Log in to continue."
                  : login
                    ? "Sign in to continue your JEE prep."
                    : reset
                      ? "Use your saved single-use recovery code."
                      : "Save your practice and revision progress."}
            </p>
            <div className="fields">
              {!link && (
                <div className="group">
                  <label htmlFor="name">Email or username</label>
                  <div className="input">
                    <Mail />
                    <input
                      id="name"
                      name="name"
                      placeholder="you@example.com"
                      required
                      autoComplete="username"
                    />
                  </div>
                </div>
              )}
              {reset && (
                <div className="group">
                  <label htmlFor="code">Recovery code</label>
                  <div className="input">
                    <input name="code" id="code" required />
                  </div>
                </div>
              )}
              <div className="group">
                <div className="passhead">
                  <label htmlFor="pw">
                    {reset ? "New password" : "Password"}
                  </label>
                  {!link && login && (
                    <button
                      className="text"
                      type="button"
                      onClick={() => change("reset-password")}
                    >
                      Forgot password?
                    </button>
                  )}
                </div>
                <div className="input">
                  <Lock />
                  <input
                    id="pw"
                    name={reset ? "new_password" : "password"}
                    type={visible ? "text" : "password"}
                    placeholder="Enter your password"
                    required
                    minLength={15}
                    maxLength={128}
                    autoComplete={
                      link || login ? "current-password" : "new-password"
                    }
                  />
                  <button
                    type="button"
                    className="eye"
                    aria-label="Show password"
                    aria-pressed={visible}
                    onClick={() => reveal(!visible)}
                  >
                    {visible ? <EyeOff /> : <Eye />}
                  </button>
                </div>
              </div>
            </div>
            {!link && !login && <small>Use 15–128 characters.</small>}
            <p role="alert" className="error">
              {error}
            </p>
            <button className="submit" disabled={busy}>
              {busy
                ? "Please wait…"
                : link
                  ? "Link and sign in"
                  : login
                    ? "Log in"
                    : reset
                      ? "Update password"
                      : "Create account"}
            </button>
            {link ? (
              <button
                type="button"
                className="guest"
                disabled={busy}
                onClick={() => change("login")}
              >
                Cancel
              </button>
            ) : (
              <>
                <div className="divider">or</div>
                {!reset && <GoogleSignIn busy={busy} onToken={google} />}
                <button
                  className="guest"
                  disabled={busy}
                  type="button"
                  onClick={async () => {
                    try {
                      if (expired) {
                        await api("account/logout", "POST");
                        location.hash = "setup";
                        location.reload();
                      } else {
                        const profile = await api<{ onboarded: boolean }>(
                          "profile",
                        );
                        location.hash = profile.onboarded
                          ? "dashboard"
                          : "setup";
                      }
                    } catch (e) {
                      fail((e as Error).message);
                    }
                  }}
                >
                  <UserRound />
                  Continue as guest
                </button>
              </>
            )}{" "}
          </form>
        </section>
        <footer aria-hidden="true" />
      </main>
    </Design>
  );
}
