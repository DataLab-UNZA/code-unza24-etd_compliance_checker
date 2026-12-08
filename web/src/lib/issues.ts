// Issue numbering, layers and page<->issue mapping for the document view.
// numberIssues must match etdcheck/annotate.py number_issues (shared fixture: tests/fixtures/issues_report.json).
import type { Category, Result } from "./group";

export type IssueStatus = "fail" | "warning";
export const ISSUE_STATUSES: IssueStatus[] = ["fail", "warning"];

export interface Issue extends Result { n: number; status: IssueStatus }
export interface Layers { statuses: IssueStatus[]; categories: string[] } // empty categories = all
export interface Mark { issue: Issue; bbox: number[] | null; first: boolean } // first: carries the numbered flag

const natural = (a: string, b: string) => a.localeCompare(b, "en", { numeric: true });

/** Fails and warnings in report order: categories in regulation order, fails first, then rule id. */
export function numberIssues(results: Result[], categories: Category[]): Issue[] {
  const order = new Map(categories.map((c, i) => [c.id, i]));
  return results
    .filter((r): r is Result & { status: IssueStatus } => r.status === "fail" || r.status === "warning")
    .sort((a, b) =>
      (order.get(a.category) ?? 99) - (order.get(b.category) ?? 99) ||
      ISSUE_STATUSES.indexOf(a.status) - ISSUE_STATUSES.indexOf(b.status) ||
      natural(a.rule, b.rule))
    .map((r, i) => ({ ...r, n: i + 1 }));
}

export const ALL_LAYERS: Layers = { statuses: [...ISSUE_STATUSES], categories: [] };

/** Issues in the layers switched on; numbers are kept so they stay the same as in the PDF. */
export function selectIssues(issues: Issue[], layers: Layers): Issue[] {
  return issues.filter((i) => layers.statuses.includes(i.status) && (!layers.categories.length || layers.categories.includes(i.category)));
}

/** page index -> marks on that page (one numbered flag per issue per page). */
export function marksByPage(issues: Issue[], pages: number): Map<number, Mark[]> {
  const out = new Map<number, Mark[]>();
  for (const issue of issues) {
    const flagged = new Set<number>();
    for (const e of issue.evidence) {
      if (e.page_index < 0 || e.page_index >= pages) continue;
      const list = out.get(e.page_index) ?? out.set(e.page_index, []).get(e.page_index)!;
      list.push({ issue, bbox: e.bbox ?? null, first: !flagged.has(e.page_index) });
      flagged.add(e.page_index);
    }
  }
  return out;
}

/** Issues with nothing on a page (length, totals): listed under "Whole document". */
export const wholeDocument = (issues: Issue[]) => issues.filter((i) => i.evidence.length === 0);

/** Next / previous visible issue (wraps round); null when nothing is visible. */
export function stepIssue(visible: Issue[], current: number | null, dir: 1 | -1): number | null {
  if (!visible.length) return null;
  const k = current == null ? -1 : visible.findIndex((i) => i.n === current);
  if (k < 0) return dir === 1 ? visible[0].n : visible[visible.length - 1].n;
  return visible[(k + dir + visible.length) % visible.length].n;
}

/** Flag positions in the left margin, pushed down when two would overlap (same idea as the PDF). */
export function flagPositions(marks: Mark[], pageHeight: number, r = 7.5): Map<number, { x: number; y: number }> {
  const out = new Map<number, { x: number; y: number }>();
  const taken: { x: number; y: number }[] = [];
  for (const m of marks) {
    if (!m.first) continue;
    let y = Math.min(Math.max(m.bbox ? m.bbox[1] + 6 : 20, r + 2), pageHeight - r - 2);
    let x = r + 3;
    while (taken.some((t) => Math.abs(t.y - y) < 2 * r + 1 && Math.abs(t.x - x) < 2 * r + 1)) {
      y += 2 * r + 2;
      if (y > pageHeight - r - 2) { y = r + 2; x += 2 * r + 3; }
    }
    taken.push({ x, y });
    out.set(m.issue.n, { x, y });
  }
  return out;
}

/** Query string for the annotated PDF of the current view (empty = all fails and warnings). */
export function layerQuery(layers: Layers): string {
  const p = new URLSearchParams();
  if (layers.statuses.length !== ISSUE_STATUSES.length) p.set("statuses", layers.statuses.join(","));
  if (layers.categories.length) p.set("categories", layers.categories.join(","));
  const s = p.toString();
  return s ? `?${s}` : "";
}
