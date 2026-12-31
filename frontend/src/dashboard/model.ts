export type Subject = "Physics" | "Chemistry" | "Mathematics";
export type Chapter = {
  id: string;
  name: string;
  subject: Subject;
  recent: boolean[]; // latest first, correct = true
  due: number;
};
export type DashboardData = {
  name: string;
  preferredName?: string;
  profileLabel: string;
  dateLabel: string;
  minutes: number;
  returning: boolean;
  chapters: Chapter[];
  featuredIds: string[];
  recommendedId?: string;
  dueCount: number;
  dueChapters: number;
  mock?: {
    remaining?: number;
    id?: string;
    title: string;
    description: string;
    status: string;
  };
  resume?: { id: string; title: string };
};
export type Destination =
  | "practice"
  | "library"
  | "mistakes"
  | "revision"
  | "mock"
  | "performance"
  | "plan"
  | "help"
  | "profile"
  | "resume";
export type Selection = { chapterId: string | null; minutes: number };
export type Plan = Selection & {
  count: number;
  reviews: number;
  repeats?: number;
  reason: string;
  priorityNote?: string;
  token?: string;
};
export type Actions = {
  go: (destination: Destination, id?: string) => void;
  preview: (selection: Selection, signal: AbortSignal) => Promise<Plan>;
  start: (plan: Plan, requestId: string) => Promise<void>;
};
export function score(chapter: Chapter) {
  const recent = chapter.recent.slice(0, 5);
  const right = recent.filter(Boolean).length;
  return {
    right,
    total: recent.length,
    percent: recent.length ? Math.round((100 * right) / recent.length) : null,
  };
}
export function checkPlan(plan: Plan, selection: Selection) {
  if (
    plan.chapterId !== selection.chapterId ||
    plan.minutes !== selection.minutes ||
    !Number.isInteger(plan.count) ||
    !Number.isInteger(plan.reviews) ||
    plan.count < 0 ||
    plan.reviews < 0 ||
    !Number.isInteger(plan.repeats ?? 0) ||
    (plan.repeats ?? 0) < 0 ||
    plan.reviews + (plan.repeats ?? 0) > plan.count
  )
    throw Error("Invalid plan");
  return plan;
}
