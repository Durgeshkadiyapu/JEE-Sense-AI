import { Design } from "../Design";
import { api, original525 } from "../api";
import type { Profile } from "../Student";
import Onboarding, { type Preferences, type Plan } from "./Onboarding";
import styles from "./cards.css?inline";

const levels = {
  "Class 11": "11",
  "Class 12": "12",
  "Drop year": "dropper",
  "General prep": "other",
};
function selection(p: Preferences) {
  return {
    minutes: p.minutes,
    subjects:
      p.focus === "Balanced mix"
        ? ["Physics", "Chemistry", "Mathematics"]
        : [p.focus],
  };
}
// Retain the estimate for servers that predate the class-aware preview route.
export async function estimate(p: Preferences): Promise<Plan> {
  const { subjects, minutes } = selection(p);
  const total = Math.floor((minutes * 2) / 5);
  return {
    reviewMinutes: Math.floor(minutes / 5),
    parts: subjects.map((topic, i) => ({
      topic,
      count:
        Math.floor(total / subjects.length) +
        Number(i < total % subjects.length),
    })),
  };
}
export function Setup({ initial }: { initial: Profile }) {
  return (
    <div className="selectedSetup">
      <Design style={styles}>
        <Onboarding
          preview={
            original525
              ? (p, signal) => api<Plan>("profile/preview", "POST", { ...selection(p), level: levels[p.stage] }, signal)
              : initial.avatar === undefined
              ? estimate
              : (p, signal) =>
                  api<Plan>("profile/preview", "POST", selection(p), signal)
          }
          confirm={async (p) => {
            const next = {
              ...initial,
              ...selection(p),
              level: levels[p.stage],
              onboarded: true,
            };
            await api("profile", "PUT", next);
          }}
          onContinue={() => {
            location.replace("#dashboard");
            location.reload();
          }}
        />
      </Design>
    </div>
  );
}
