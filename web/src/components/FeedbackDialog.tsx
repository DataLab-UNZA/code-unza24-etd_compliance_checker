"use client";

import { useEffect, useRef, useState } from "react";
import { API, editionName } from "@/lib/api";
import { PROGRAMMES } from "@/lib/group";
import { FAIL_TEXT, KINDS, MAX_TEXT, onOpenFeedback, openFeedback, payload, validate, type FeedbackContext, type FeedbackForm } from "@/lib/feedback";

async function sendFeedback(f: FeedbackForm, ctx: FeedbackContext, pageUrl = ""): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API}/feedback`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload(f, ctx, pageUrl)) });
  } catch {
    throw new Error(FAIL_TEXT);
  }
  if (res.ok) return;
  let detail = FAIL_TEXT;
  if (res.status === 422 || res.status === 429) {
    try { const d = (await res.json()).detail; if (typeof d === "string") detail = d; } catch { /* keep the default */ }
  }
  throw new Error(detail);
}

const EMPTY: FeedbackForm = { kind: "", text: "", email: "", include: true, website: "" };

/** "Tell us about a wrong result" (FR-51, mock-up 0.8.0 r1). Mounted once in the layout. */
export default function FeedbackDialog() {
  const [ctx, setCtx] = useState<FeedbackContext | null>(null);
  const [form, setForm] = useState<FeedbackForm>(EMPTY);
  const [state, setState] = useState<"edit" | "sending" | "sent">("edit");
  const [error, setError] = useState<string | null>(null);
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => onOpenFeedback((c) => {
    setCtx(c);
    setForm({ ...EMPTY, kind: c.rule ? "wrong" : "" });
    setState("edit");
    setError(null);
  }), []);
  useEffect(() => { if (ctx) setTimeout(() => first.current?.focus(), 0); }, [ctx]);
  useEffect(() => {
    if (!ctx) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setCtx(null); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [ctx]);

  if (!ctx) return null;
  const close = () => setCtx(null);
  const hasFinding = !!(ctx.rule || ctx.file);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const bad = validate(form);
    if (bad) { setError(bad); return; }
    setError(null);
    setState("sending");
    try {
      await sendFeedback(form, ctx, window.location.href);
      setState("sent");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setState("edit");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-ink/50 p-0 sm:p-4 print:hidden" onClick={close}>
      <div role="dialog" aria-modal="true" aria-labelledby="fb-title" data-testid="feedback-dialog"
        className="w-full sm:max-w-lg max-h-[95vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl bg-panel p-5 shadow-2xl"
        onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start gap-3">
          <div className="flex-1">
            <h2 id="fb-title" className="text-lg font-semibold">{ctx.rule ? "Tell us about a wrong result" : "Report a problem"}</h2>
            <p className="text-sm text-muted">Your message goes to the DataLab team. It helps us correct the checker.</p>
          </div>
          <button onClick={close} className="rounded-md px-1.5 text-muted hover:bg-parchment" aria-label="Close">✕</button>
        </div>

        {state === "sent" ? (
          <div className="mt-4">
            <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900" role="status">
              Thank you. Your message has been sent to the DataLab team.
            </p>
            <div className="mt-4 flex justify-end"><button onClick={close} className="rounded-lg bg-ink px-4 py-2 text-sm font-medium text-white">Close</button></div>
          </div>
        ) : (
          <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
            {hasFinding && (
              <div className="rounded-lg border border-rule bg-parchment p-3 text-sm">
                {ctx.rule && (
                  <p className="font-mono text-xs text-muted">{[ctx.rule, ctx.clause && `clause ${ctx.clause}`, ctx.status, ctx.page].filter(Boolean).join(" · ")}</p>
                )}
                {ctx.message && <p className="mt-0.5">{ctx.message}</p>}
                <p className="mt-1 text-xs text-muted">
                  {[ctx.file, ctx.profile && `${editionName(ctx.profile)} regulations`, ctx.programme && (PROGRAMMES[ctx.programme] ?? ctx.programme)].filter(Boolean).join(" · ")}
                </p>
              </div>
            )}

            <fieldset>
              <legend className="text-sm font-medium">What is wrong?</legend>
              <div className="mt-1.5 grid gap-1.5">
                {KINDS.map((k, i) => (
                  <label key={k.id} className="flex items-center gap-2 text-sm">
                    <input ref={i === 0 ? first : undefined} type="radio" name="kind" value={k.id} checked={form.kind === k.id}
                      onChange={() => setForm({ ...form, kind: k.id })} className="accent-rust" />
                    {k.label}
                  </label>
                ))}
              </div>
            </fieldset>

            <label className="block text-sm">
              <span className="font-medium">Tell us more</span> <span className="text-muted">(required, up to 2,000 characters)</span>
              <textarea value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} rows={4} maxLength={MAX_TEXT}
                className="mt-1 w-full rounded-lg border border-rule bg-white p-2 text-sm focus:border-rust focus:outline-none" />
              <span className="block text-right text-xs text-muted">{form.text.length.toLocaleString("en-GB")} / 2,000</span>
            </label>

            <label className="block text-sm">
              <span className="font-medium">Your email</span> <span className="text-muted">(optional, only if you would like a reply)</span>
              <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} autoComplete="email"
                className="mt-1 w-full rounded-lg border border-rule bg-white p-2 text-sm focus:border-rust focus:outline-none" />
            </label>

            {/* Trap field: hidden from people, filled in by bots (NFR-17) */}
            <div aria-hidden="true" className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
              <label>Website <input tabIndex={-1} autoComplete="off" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} name="website" /></label>
            </div>

            {hasFinding && (
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" checked={form.include} onChange={(e) => setForm({ ...form, include: e.target.checked })} className="mt-0.5 accent-rust" />
                <span>Include this finding and the file name with my message. <span className="text-muted">Your thesis itself is never sent.</span></span>
              </label>
            )}
            {!hasFinding && <p className="text-xs text-muted">Your thesis is never sent.</p>}

            {error && <p className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-sm text-red-800" role="alert">{error}</p>}

            <div className="flex justify-end gap-2">
              <button type="button" onClick={close} className="rounded-lg border border-rule px-4 py-2 text-sm hover:bg-parchment">Cancel</button>
              <button type="submit" disabled={state === "sending"} className="rounded-lg bg-rust px-4 py-2 text-sm font-medium text-white disabled:opacity-60">
                {state === "sending" ? "Sending…" : "Send"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

/** "Report a problem" in the header (no finding filled in). */
export function ReportProblemButton() {
  return (
    <button onClick={() => openFeedback()} className="text-slate-300 hover:text-white" aria-label="Report a problem">
      <span className="sm:hidden">Report</span>
      <span className="hidden sm:inline">Report a problem</span>
    </button>
  );
}

/** "Is this wrong? Tell us" under a finding. */
export function TellUs({ ctx, className = "" }: { ctx: FeedbackContext; className?: string }) {
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); openFeedback(ctx); }}
      className={`text-xs text-muted underline decoration-dotted hover:text-rust ${className}`}>
      Is this wrong? Tell us
    </button>
  );
}

/** "report a problem" as an inline link (About page). */
export function ReportProblemLink() {
  return <button onClick={() => openFeedback()} className="text-brand underline">report a problem</button>;
}
