// Pure logic shared by the pages (no imports, so tests run with `node --test`).

export type Status = "pass" | "fail" | "warning" | "manual" | "na" | "not_checkable" | "not_implemented" | "engine_error";

export interface Evidence { page_index: number; page_label: string; bbox: number[] | null; note?: string }
export interface Result {
  rule: string; clause: string; category: string; severity: string; status: Status;
  message: string; measured?: Record<string, unknown>; evidence: Evidence[];
}
export interface Report {
  file: string; profile: string; programme: string | null; engine_version: string; pages: number; scanned: boolean;
  summary: Record<Status, number>; source_format: "pdf" | "docx"; notes: string[]; results: Result[];
}
export interface Category { id: string; name: string; clause: string }
export interface RuleInfo { id: string; clause: string; category: string; text: string; fix: string; check: string; severity: string }

// Order inside a category: what the student must act on first.
export const RANK: Record<Status, number> = {
  fail: 0, engine_error: 1, warning: 2, not_checkable: 3, pass: 4, manual: 5, na: 6, not_implemented: 7,
};

export const LABEL: Record<Status, string> = {
  fail: "Fail", warning: "Warning", pass: "Pass", manual: "Needs your check", na: "Does not apply",
  not_checkable: "Could not check", not_implemented: "Not checked yet", engine_error: "Checker error",
};

export const PROGRAMMES: Record<string, string> = {
  taught_masters: "Master's (taught)",
  masters_monograph: "Master's by research (monograph)",
  masters_publication: "Master's by publication",
  phd: "PhD (monograph)",
  phd_cumulative: "PhD by publications",
};

export interface CategoryGroup { category: Category; results: Result[]; counts: { fail: number; warning: number; pass: number; other: number } }
export interface Grouped { categories: CategoryGroup[]; manual: Result[]; notChecked: Result[] }

/** Categories in regulation order (profile order), fails first; manual and not-run rules set aside. */
export function groupReport(results: Result[], categories: Category[]): Grouped {
  const manual: Result[] = [];
  const notChecked: Result[] = [];
  const by = new Map<string, Result[]>();
  for (const r of results) {
    if (r.status === "manual") manual.push(r);
    else if (r.status === "na" || r.status === "not_implemented") notChecked.push(r);
    else (by.get(r.category) ?? by.set(r.category, []).get(r.category)!).push(r);
  }
  const order = (a: Result, b: Result) => RANK[a.status] - RANK[b.status] || a.rule.localeCompare(b.rule, "en", { numeric: true });
  const known = new Set(categories.map((c) => c.id));
  const cats = [...categories, ...[...by.keys()].filter((k) => !known.has(k)).map((id) => ({ id, name: id, clause: "" }))];
  const groups: CategoryGroup[] = [];
  for (const c of cats) {
    const rs = (by.get(c.id) ?? []).sort(order);
    if (!rs.length) continue;
    const counts = { fail: 0, warning: 0, pass: 0, other: 0 };
    for (const r of rs) {
      if (r.status === "fail" || r.status === "engine_error") counts.fail++;
      else if (r.status === "warning") counts.warning++;
      else if (r.status === "pass") counts.pass++;
      else counts.other++;
    }
    groups.push({ category: c, results: rs, counts });
  }
  const catIndex = new Map(cats.map((c, i) => [c.id, i]));
  const byCatThenRule = (a: Result, b: Result) =>
    (catIndex.get(a.category) ?? 99) - (catIndex.get(b.category) ?? 99) || a.rule.localeCompare(b.rule, "en", { numeric: true });
  return { categories: groups, manual: manual.sort(byCatThenRule), notChecked: notChecked.sort(byCatThenRule) };
}

/** Per file, per category: counts for the batch table. */
export function categoryCounts(results: Result[]): Record<string, { fail: number; warning: number; pass: number }> {
  const out: Record<string, { fail: number; warning: number; pass: number }> = {};
  for (const r of results) {
    const c = (out[r.category] ??= { fail: 0, warning: 0, pass: 0 });
    if (r.status === "fail" || r.status === "engine_error") c.fail++;
    else if (r.status === "warning") c.warning++;
    else if (r.status === "pass") c.pass++;
  }
  return out;
}

/** Printed page label for display, falling back to the physical page.
 * The engine labels an unnumbered page "p.N" (N = page in the file); that is shown as "page N of the file", not "p. p.N". */
export function pageName(e: Evidence): string {
  const label = e.page_label ?? "";
  if (!label || /^p\.\d+$/.test(label)) return `page ${e.page_index + 1} of the file`;
  return `p. ${label}`;
}

export function formatBytes(n: number): string {
  return n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
}
