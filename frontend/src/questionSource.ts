import type { Library } from "./api";
export function source(r: Library["items"][number]) {
  const preview = r.paper.match(/^PREVIEW_(\d{4})_S\d+$/i);
  if (preview)
    return "Original exercise · Set " + preview[1] + " · Q" + r.question_number;
  const match = r.paper.match(/^jeemain_(\d{4})_(\d{2})_(\d{2})_S(\d+)/i);
  if (match) {
    const [, y, m, d, s] = match;
    return (
      new Date(+y, +m - 1, +d).toLocaleDateString("en-IN", {
        day: "numeric",
        month: "short",
        year: "numeric",
      }) +
      " · Shift " +
      s +
      " · Q" +
      r.question_number
    );
  }
  return (
    r.paper
      .replace(/^jeemain_/i, "")
      .replace(/\.pdf$/i, "")
      .replaceAll("_", " ") +
    " · Q" +
    r.question_number
  );
}
