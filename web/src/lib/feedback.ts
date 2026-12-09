/** What a "Report a wrong result" message carries (FR-51); the thesis itself is never sent. */
export interface FeedbackContext {
  job?: string; file?: string; rule?: string; clause?: string; status?: string;
  message?: string; page?: string; profile?: string; programme?: string;
}
export type FeedbackKind = "wrong" | "missed" | "unclear" | "other";
export const KINDS: { id: FeedbackKind; label: string }[] = [
  { id: "wrong", label: "The check is wrong (my thesis complies)" },
  { id: "missed", label: "It missed a problem" },
  { id: "unclear", label: "The message or fix is unclear" },
  { id: "other", label: "Something else" },
];
export const MAX_TEXT = 2000;
export const FAIL_TEXT = "We could not send this now. Please email lighton.phiri@unza.ac.zm.";
const EVENT = "etdcheck:feedback";

/** Open the form from anywhere (header, issue panel, summary); the dialog in the layout listens. */
export function openFeedback(ctx: FeedbackContext = {}) {
  window.dispatchEvent(new CustomEvent<FeedbackContext>(EVENT, { detail: ctx }));
}
export function onOpenFeedback(fn: (ctx: FeedbackContext) => void): () => void {
  const h = (e: Event) => fn((e as CustomEvent<FeedbackContext>).detail ?? {});
  window.addEventListener(EVENT, h);
  return () => window.removeEventListener(EVENT, h);
}

export interface FeedbackForm { kind: FeedbackKind | ""; text: string; email: string; include: boolean; website: string }

/** Client-side checks mirror the API's (it checks again). Returns an error message or null. */
export function validate(f: FeedbackForm): string | null {
  if (!f.kind) return "Choose what is wrong.";
  if (!f.text.trim()) return "Tell us more about the problem.";
  if (f.text.length > MAX_TEXT) return `Please keep the message to ${MAX_TEXT.toLocaleString("en-GB")} characters.`;
  if (f.email.trim() && !/^[^@\s<>,;"]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(f.email.trim())) return "The email address does not look right.";
  return null;
}

export function payload(f: FeedbackForm, ctx: FeedbackContext, pageUrl = "") {
  return { ...(f.include ? ctx : {}), kind: f.kind, text: f.text, email: f.email.trim(), include: f.include, website: f.website, page_url: pageUrl };
}
