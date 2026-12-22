import { StudentContext } from "../Workspace";
import { useContext, useEffect, useState, useRef } from "react";
import { createPortal } from "react-dom";
import { History, ArrowUpRight } from "lucide-react";
import { api, useData, originalPreview } from "../api";
import type { Identity } from "../Account";
import Dashboard from "./Dashboard";
import type { Actions, DashboardData, Plan } from "./model";
import "./fonts.css";
import shared from "../shared.css?raw";
import css from "./dashboard.css?inline";

const preview: Actions["preview"] = (selection, signal) =>
  api<Plan>("dashboard/preview", "POST", selection, signal);
const start: Actions["start"] = async (
  { chapterId, minutes, token },
  requestId,
) => {
  const body = { chapterId, minutes, token, requestId };
  const send = () =>
    api<{ attempt_id: string }>("dashboard/start", "POST", body);
  let receipt;
  try {
    receipt = await send();
  } catch (e) {
    if ((e as { status?: number }).status || !(e instanceof TypeError)) throw e;
    // The same key recovers the original receipt after a lost response.
    receipt = await send();
  }
  location.hash = "attempt/" + encodeURIComponent(receipt.attempt_id);
};
function Home({ identity }: { identity: Identity }) {
  const [revision, refresh] = useState(0);
  const { data, error, retry } = useData<DashboardData>(
    "dashboard/home" + (revision ? "?refresh=" + revision : ""),
  );
  useEffect(() => {
    const refreshData = () => refresh((n) => n + 1);
    const channel = new BroadcastChannel("jee-exam");
    channel.onmessage = refreshData;
    const left = data?.mock?.remaining;
    const timer = left ? setTimeout(refreshData, left * 1000 + 500) : undefined;
    return () => {
      channel.close();
      clearTimeout(timer);
    };
  }, [data]);
  const { setDue } = useContext(StudentContext);
  useEffect(() => {
    if (data) setDue?.(data.dueCount);
  }, [data, setDue]);
  const host = useRef<HTMLDivElement>(null);
  const [root, set] = useState<ShadowRoot>();
  useEffect(() => {
    const el = host.current!;
    set(el.shadowRoot || el.attachShadow({ mode: "open" }));
    document.title = "Dashboard · JEE Sense AI";
  }, []);
  const go: Actions["go"] = (dest, id) => {
    if ((dest === "resume" || dest === "mock") && id) {
      location.hash = "attempt/" + encodeURIComponent(id);
      return;
    }
    const targets = {
      practice: "practice",
      library: "library",
      revision: "revision",
      mock: "exam",
      performance: "performance",
      plan: "study-plan",
      help: originalPreview && identity.username ? "coach" : "assistant",
      profile: "settings",
      mistakes: "mistakes",
      resume: "history",
    };
    location.hash = targets[dest];
  };
  return (
    <div ref={host} className="selectedDash">
      {root && data
        ? createPortal(
            <>
              <style>
                {css}
                {shared}
              </style>
              <Dashboard
                data={{
                  ...data,
                  name:
                    data.name.trim() ||
                    identity.username?.split("@")[0] ||
                    "Guest",
                  profileLabel: identity.username
                    ? "Student account"
                    : "Guest · Settings",
                }}
                headerControl={
                  <button
                    className="accountLink"
                    onClick={() => (location.hash = "history")}
                  >
                    <History />
                    Attempt history
                    <ArrowUpRight />
                  </button>
                }
                go={go}
                preview={preview}
                start={start}
              />
            </>,
            root,
          )
        : null}
      {!data && <Opening retry={retry} error={error} />}
    </div>
  );
}
function Opening({ error, retry }: { error?: string; retry?: () => void }) {
  return (
    <section className="opening" role="status">
      {error ? (
        <>
          {error}
          <button onClick={retry}>Retry dashboard</button>
        </>
      ) : (
        <span className="routeWait">Opening dashboard…</span>
      )}
    </section>
  );
}
export default function SelectedDashboard({
  identity,
  failure,
}: {
  identity?: Identity;
  failure?: string;
}) {
  if (!identity || identity.expired)
    return (
      <div className="selectedDash">
        <Opening error={failure} />
      </div>
    );
  return <Home identity={identity} key={identity.username || "guest"} />;
}
