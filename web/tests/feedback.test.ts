import { test } from "node:test";
import assert from "node:assert/strict";
import { payload, validate, type FeedbackForm } from "../src/lib/feedback.ts";

const ok: FeedbackForm = { kind: "wrong", text: "Split over two lines.", email: "", include: true, website: "" };
const ctx = { rule: "TTL-06", file: "thesis.pdf", job: "abc", profile: "unza-2024" };

test("validate mirrors the API", () => {
  assert.equal(validate(ok), null);
  assert.match(validate({ ...ok, kind: "" })!, /Choose/);
  assert.match(validate({ ...ok, text: "  " })!, /Tell us more/);
  assert.match(validate({ ...ok, text: "x".repeat(2001) })!, /2,000/);
  assert.match(validate({ ...ok, email: "nope" })!, /email/);
  assert.equal(validate({ ...ok, email: "a@b.co" }), null);
});

test("payload carries the finding only when the box is ticked, never a file", () => {
  const p = payload(ok, ctx, "https://x/");
  assert.equal(p.rule, "TTL-06");
  assert.equal(p.file, "thesis.pdf");
  const q = payload({ ...ok, include: false }, ctx) as Record<string, unknown>;
  assert.equal(q.rule, undefined);
  assert.equal(q.file, undefined);
  assert.equal(q.include, false);
});
