import { test } from "node:test";
import assert from "node:assert/strict";
import { categoryCounts, groupReport, pageName, type Result } from "../src/lib/group.ts";

const cats = [
  { id: "TTL", name: "Title page", clause: "25.1(a)" },
  { id: "ABS", name: "Abstract", clause: "25.1(d)" },
  { id: "PRD", name: "Typography", clause: "25.6" },
  { id: "SUB", name: "Submission", clause: "23.12" },
];
const r = (rule: string, status: Result["status"]): Result => ({
  rule, clause: "", category: rule.split("-")[0], severity: "error", status, message: "", evidence: [],
});

test("categories follow regulation order, fails first, numeric rule order", () => {
  const g = groupReport(
    [r("PRD-02", "pass"), r("TTL-10", "fail"), r("TTL-02", "pass"), r("TTL-03", "warning"), r("ABS-01", "fail"), r("PRD-01", "fail")],
    cats,
  );
  assert.deepEqual(g.categories.map((c) => c.category.id), ["TTL", "ABS", "PRD"]);
  assert.deepEqual(g.categories[0].results.map((x) => x.rule), ["TTL-10", "TTL-03", "TTL-02"]);
  assert.deepEqual(g.categories[0].counts, { fail: 1, warning: 1, pass: 1, other: 0 });
});

test("manual rules go to the tick list; na and not_implemented to Not checked", () => {
  const g = groupReport([r("SUB-01", "manual"), r("PRD-07", "manual"), r("TTL-04", "na"), r("ABS-02", "not_implemented")], cats);
  assert.equal(g.categories.length, 0);
  assert.deepEqual(g.manual.map((x) => x.rule), ["PRD-07", "SUB-01"]);
  assert.deepEqual(g.notChecked.map((x) => x.rule), ["TTL-04", "ABS-02"]);
});

test("engine errors count as fails; unknown categories are kept at the end", () => {
  const g = groupReport([r("XYZ-01", "fail"), r("TTL-01", "engine_error")], cats);
  assert.deepEqual(g.categories.map((c) => c.category.id), ["TTL", "XYZ"]);
  assert.equal(g.categories[0].counts.fail, 1);
  assert.deepEqual(categoryCounts([r("TTL-01", "fail"), r("TTL-02", "pass"), r("ABS-01", "warning")]), {
    TTL: { fail: 1, warning: 0, pass: 1 },
    ABS: { fail: 0, warning: 1, pass: 0 },
  });
});

test("page names prefer the printed label", () => {
  assert.equal(pageName({ page_index: 4, page_label: "iv", bbox: null }), "p. iv");
  assert.equal(pageName({ page_index: 0, page_label: "", bbox: null }), "page 1 of the file");
  assert.equal(pageName({ page_index: 0, page_label: "p.1", bbox: null }), "page 1 of the file"); // not "p. p.1"
});
