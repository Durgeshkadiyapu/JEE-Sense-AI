import { useState } from "react";
import { api } from "./api";
import { UserRound, ShieldCheck } from "lucide-react";
export type Identity = {
  username: string | null;
  google?: boolean;
  password_enabled?: boolean;
  available: number;
  expired?: boolean;
};
export function Account({
  identity,
  failure,
}: {
  identity?: Identity;
  failure?: string;
}) {
  const [register, toggle] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState(false);
  async function send(action: string, body?: unknown) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await api<{ imported?: number }>(
        "account/" + action,
        "POST",
        body,
      );
      if (result.imported === 0)
        throw Error("No guest sessions found. Refresh this page.");
      history.replaceState(
        null,
        "",
        action === "import" ? "#history" : "#account",
      );
      new BroadcastChannel("jee-identity").postMessage("changed");
      location.reload();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <section className="account-card">
      <div className="line font-semibold text-emerald-800">
        <UserRound /> Student account
      </div>
      <h1 className="break-all">
        {identity?.username || (register ? "Create account" : "Sign in")}
      </h1>
      {(failure || error) && (
        <p role="alert" className="error">
          {failure || error}
        </p>
      )}
      {!identity && !failure && <p>Checking session…</p>}
      {identity &&
        (identity.username ? (
          <>
            <p>
              Your attempts, mock drafts and revision progress are saved to your
              account. Sign in on another device to continue.
            </p>
            {identity.google && (
              <p>
                {identity.password_enabled
                  ? "Google and password sign-in are linked."
                  : "You sign in with Google. Manage your password and recovery through your Google account."}
              </p>
            )}
            {identity.available > 0 && (
              <div className="solution grid gap-3">
                <strong>
                  Guest sessions on this browser · {identity.available}
                </strong>
                <p>
                  Only import your own work. This links all guest attempts to
                  this account once and starts a fresh guest history. Active
                  exam timers keep running.
                </p>
                {confirm ? (
                  <>
                    <button
                      disabled={busy}
                      className="primary"
                      onClick={() => send("import")}
                    >
                      Confirm import
                    </button>
                    <button disabled={busy} onClick={() => setConfirm(false)}>
                      Cancel
                    </button>
                  </>
                ) : (
                  <button disabled={busy} onClick={() => setConfirm(true)}>
                    Import guest history
                  </button>
                )}
              </div>
            )}
            <a className="btn primary" href="#history">
              View history
            </a>
            <div className="line">
              <button disabled={busy} onClick={() => send("logout")}>
                Sign out
              </button>
              <button
                disabled={busy}
                onClick={() => send("logout?everywhere=true")}
              >
                Sign out everywhere
              </button>
            </div>
          </>
        ) : (
          <>
            {identity.expired && (
              <>
                <p>Your session expired. Sign in again to resume.</p>
                <button disabled={busy} onClick={() => send("logout")}>
                  Return to guest mode
                </button>
              </>
            )}
            <p>
              Keep your practice, exams and revision together across browsers on
              this server.
            </p>
            <form
              key={String(register)}
              className="grid gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                send(
                  register ? "register" : "login",
                  Object.fromEntries(new FormData(e.currentTarget)),
                );
              }}
            >
              <label>
                Username
                <input
                  required
                  name="username"
                  autoComplete="username"
                  pattern="[A-Za-z0-9_]{3,32}"
                  title="3–32 letters, digits or underscores"
                  maxLength={32}
                />
              </label>
              <label>
                Password
                <input
                  required
                  type="password"
                  name="password"
                  minLength={15}
                  maxLength={128}
                  autoComplete={register ? "new-password" : "current-password"}
                />
              </label>
              {register && (
                <small>
                  Use 3–32 letters, digits or underscores for your username and
                  at least 15 characters for your password. Save it safely.
                  Password recovery is unavailable locally.
                </small>
              )}
              <button className="primary" disabled={busy}>
                {busy
                  ? "Please wait…"
                  : register
                    ? "Create account"
                    : "Sign in"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  toggle(!register);
                  setError("");
                }}
              >
                {register ? "Use an existing account" : "Create a new account"}
              </button>
            </form>
            <small className="line">
              <ShieldCheck />
              Guest history stays separate until you import it.
            </small>
          </>
        ))}
    </section>
  );
}
