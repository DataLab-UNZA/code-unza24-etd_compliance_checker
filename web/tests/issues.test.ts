import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ALL_LAYERS, flagPositions, layerQuery, marksByPage, numberIssues, selectIssues, stepIssue, wholeDocument } from "../src/lib/issues.ts";

// Shared with tests/test_annotate.py so the web view and the annotated PDF number issues alike.
const fx = JSON.parse(readFileSync(new URL("../../tests/fixtures/issues_report.json", import.meta.url), "utf8"));
const issues = numberIssues(fx.report.results, fx.categories);

test("numbering matches the Python annotator", () => {
  assert.deepEqual(issues.map((i) => [i.n, i.rule]), fx.expected);
});

test("layers filter by status and category but keep numbers", () => {
  const warn = selectIssues(issues, { statuses: ["warning"], categories: [] });
  assert.ok(warn.length && warn.every((i) => i.status === "warning"));
  assert.deepEqual(warn.map((i) => i.n), issues.filter((i) => i.status === "warning").map((i) => i.n));
  const prd = selectIssues(issues, { statuses: ["fail", "warning"], categories: ["PRD"] });
  assert.deepEqual([...new Set(prd.map((i) => i.category))], ["PRD"]);
  assert.equal(selectIssues(issues, ALL_LAYERS).length, issues.length);
});

test("page <-> issue mapping: one flag per issue per page", () => {
  const m = marksByPage(issues, 10);
  const p0 = m.get(0)!.map((x) => [x.issue.rule, x.first]);
  assert.ok(p0.some(([r, f]) => r === "PRD-05" && f === true));
  const prd05 = [...m.values()].flat().filter((x) => x.issue.rule === "PRD-05");
  assert.equal(prd05.length, 3);
  assert.deepEqual(wholeDocument(issues).map((i) => i.rule).sort(), ["ABS-01", "LEN-01"]);
  assert.equal(marksByPage(issues, 1).get(2), undefined); // evidence past the last page is ignored
});

test("prev/next wraps round the visible issues", () => {
  assert.equal(stepIssue(issues, null, 1), 1);
  assert.equal(stepIssue(issues, 1, -1), issues.at(-1)!.n);
  assert.equal(stepIssue(issues, issues.at(-1)!.n, 1), 1);
  assert.equal(stepIssue([], 3, 1), null);
});

test("flags do not overlap", () => {
  const marks = marksByPage(issues, 10).get(0)!;
  const pos = [...flagPositions(marks, 842).values()];
  for (let a = 0; a < pos.length; a++)
    for (let b = a + 1; b < pos.length; b++)
      assert.ok(Math.abs(pos[a].y - pos[b].y) >= 15 || Math.abs(pos[a].x - pos[b].x) >= 15);
});

test("download query follows the layers", () => {
  assert.equal(layerQuery(ALL_LAYERS), "");
  assert.equal(layerQuery({ statuses: ["fail"], categories: ["TTL", "PRD"] }), "?statuses=fail&categories=TTL%2CPRD");
});
