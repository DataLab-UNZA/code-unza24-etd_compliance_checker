"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { annotatedUrl, type JobFile, type Rules } from "@/lib/api";
import EditionChip from "@/components/EditionChip";
import { TellUs } from "@/components/FeedbackDialog";
import { LABEL, PROGRAMMES, groupReport, pageName, type Result, type Status } from "@/lib/group";
import PageViewer from "./PageViewer";
import StatusBadge, { TONE } from "./StatusBadge";

const SHOWN: Status[] = ["fail", "warning", "pass", "manual", "not_checkable", "engine_error", "na", "not_implemented"];
const CHIPS = 10;

function useTicks(key: string) {
  const [ticks, setTicks] = useState<Record<string, boolean>>({});
  useEffect(() => {
    try { setTicks(JSON.parse(localStorage.getItem(key) ?? "{}")); } catch { setTicks({}); }
  }, [key]);
  const toggle = (rule: string) =>
    setTicks((cur) => {
      const next = { ...cur, [rule]: !cur[rule] };
      try { localStorage.setItem(key, JSON.stringify(next)); } catch { /* storage unavailable: keep in memory */ }
      return next;
    });
  return [ticks, toggle] as const;
}

export default function ReportView({ job, file, rules, profile, programme }: { job: string; file: JobFile; rules: Rules; profile?: string; programme?: string }) {
  const report = file.report!;
  const g = useMemo(() => groupReport(report.results, rules.categories), [report, rules]);
  const ruleInfo = useMemo(() => new Map(rules.rules.map((r) => [r.id, r])), [rules]);
  const [open, setOpen] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(g.categories.map((c) => [c.category.id, c.counts.fail > 0])),
  );
  const [view, setView] = useState<{ result: Result; start: number } | null>(null);
  const [ticks, toggle] = useTicks(`etdcheck:${job}:${file.id}`);
  const close = useCallback(() => setView(null), []);
  const s = report.summary;
  const done = g.manual.filter((r) => ticks[r.rule]).length;
  const allOpen = g.categories.every((c) => open[c.category.id]);

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-rule bg-panel p-4 sm:p-5 shadow-card">
        <div className="flex flex-wrap items-start gap-x-4 gap-y-2">
          <div className="flex-1 min-w-0">
            <h1 className="text-xl font-semibold break-words">{report.file}</h1>
            <p className="text-sm text-muted">
              {report.pages} pages · {PROGRAMMES[report.programme ?? ""] ?? report.programme} · {rules.title} · checker v{report.engine_version}
            </p>
            <div className="mt-2">
              <EditionChip job={job} profile={report.profile} file={file.id} />
            </div>
          </div>
          <div className="flex flex-wrap gap-2 print:hidden">
            <Link href={`/job/?id=${job}&file=${file.id}&view=document`} className="rounded-lg bg-brand px-3 py-1.5 text-sm font-medium text-white hover:opacity-90">
              View in document
            </Link>
            <a href={annotatedUrl(job, file.id)} className="rounded-lg border border-rule px-3 py-1.5 text-sm hover:bg-parchment">
              Download annotated PDF
            </a>
            <button onClick={() => window.print()} className="rounded-lg border border-rule px-3 py-1.5 text-sm hover:bg-parchment">
              Print summary
            </button>
          </div>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {SHOWN.filter((k) => s[k]).map((k) => (
            <span key={k} className={`rounded-lg px-2.5 py-1 text-sm ring-1 ring-inset ${TONE[k]}`}>
              <b>{s[k]}</b> {LABEL[k].toLowerCase()}
            </span>
          ))}
        </div>
        {report.scanned && (
          <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
            This looks like a scanned (image-only) PDF, so text and layout could not be read. Upload the PDF exported from your word processor instead.
          </p>
        )}
        {report.notes.map((n) => (
          <p key={n} className="mt-3 rounded-lg bg-sky-50 px-3 py-2 text-sm text-sky-900">{n}</p>
        ))}
      </section>

      <section className="print:hidden">
        <div className="mb-2 flex items-center gap-3">
          <h2 className="text-lg font-semibold">Findings by section of the regulations</h2>
          <button
            className="ml-auto text-sm text-brand hover:underline"
            onClick={() => setOpen(Object.fromEntries(g.categories.map((c) => [c.category.id, !allOpen])))}
          >
            {allOpen ? "Collapse all" : "Expand all"}
          </button>
        </div>
        <div className="space-y-2">
          {g.categories.map(({ category: c, results, counts }) => (
            <div key={c.id} className="rounded-xl border border-rule bg-panel shadow-card overflow-hidden">
              <button
                onClick={() => setOpen({ ...open, [c.id]: !open[c.id] })}
                aria-expanded={!!open[c.id]}
                className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-parchment"
              >
                <span className={`text-muted transition ${open[c.id] ? "rotate-90" : ""}`}>›</span>
                <span className="flex-1 font-medium">
                  {c.name} <span className="text-sm font-normal text-muted">s{c.clause}</span>
                </span>
                {counts.fail > 0 && <span className="rounded-md bg-red-100 px-2 text-sm font-semibold text-red-800">{counts.fail} fail</span>}
                {counts.warning > 0 && <span className="rounded-md bg-amber-100 px-2 text-sm font-semibold text-amber-900">{counts.warning} warn</span>}
                {counts.pass > 0 && <span className="rounded-md bg-emerald-100 px-2 text-sm text-emerald-800">{counts.pass} pass</span>}
              </button>
              {open[c.id] && (
                <ul className="divide-y divide-rule border-t border-rule">
                  {results.map((r) => {
                    const info = ruleInfo.get(r.rule);
                    const act = r.status === "fail" || r.status === "warning" || r.status === "engine_error";
                    return (
                      <li key={r.rule} className="px-4 py-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <StatusBadge status={r.status} />
                          <span className="font-mono text-xs text-muted">{r.rule} · {r.clause}</span>
                          <button onClick={() => setView({ result: r, start: 0 })} className="ml-auto text-sm text-brand hover:underline">
                            Details
                          </button>
                        </div>
                        <p className="mt-1 text-sm">{r.message}</p>
                        {act && info?.fix && <p className="mt-1 text-sm text-muted"><span className="font-medium text-brand">Fix:</span> {info.fix}</p>}
                        {act && (
                          <TellUs className="mt-1" ctx={{ job, file: file.name, rule: r.rule, clause: r.clause, status: r.status, message: r.message,
                            page: r.evidence[0] ? pageName(r.evidence[0]) : undefined, profile, programme }} />
                        )}
                        {r.evidence.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5">
                            {r.evidence.slice(0, CHIPS).map((e, k) => (
                              <button
                                key={k}
                                onClick={() => setView({ result: r, start: k })}
                                className="rounded-md border border-rule bg-parchment px-2 py-0.5 text-xs hover:border-rust hover:text-rust"
                              >
                                {pageName(e)}
                              </button>
                            ))}
                            {r.evidence.length > CHIPS && (
                              <button onClick={() => setView({ result: r, start: CHIPS })} className="px-1 text-xs text-muted hover:text-rust">
                                +{r.evidence.length - CHIPS} more
                              </button>
                            )}
                          </div>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          ))}
        </div>
      </section>

      {g.manual.length > 0 && (
        <section className="rounded-xl border border-sky-200 bg-panel p-4 shadow-card print:hidden">
          <div className="flex items-baseline gap-3">
            <h2 className="text-lg font-semibold">Needs your check</h2>
            <span className="text-sm text-muted">{done} of {g.manual.length} confirmed</span>
          </div>
          <p className="text-sm text-muted">These requirements cannot be read from the file. Tick each one once you have confirmed it (ticks stay in this browser).</p>
          <ul className="mt-3 space-y-2">
            {g.manual.map((r) => {
              const info = ruleInfo.get(r.rule);
              return (
                <li key={r.rule}>
                  <label className="flex items-start gap-3 cursor-pointer">
                    <input type="checkbox" checked={!!ticks[r.rule]} onChange={() => toggle(r.rule)} className="mt-1 h-4 w-4 accent-teal-700" />
                    <span className={`text-sm ${ticks[r.rule] ? "text-muted line-through" : ""}`}>
                      {info?.text ?? r.message} <span className="font-mono text-xs text-muted">({r.rule}, {r.clause})</span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {g.notChecked.length > 0 && (
        <details className="rounded-xl border border-rule bg-panel px-4 py-3 shadow-card print:hidden">
          <summary className="cursor-pointer font-medium">Not checked ({g.notChecked.length})</summary>
          <ul className="mt-2 space-y-1.5 text-sm">
            {g.notChecked.map((r) => (
              <li key={r.rule} className="flex gap-2">
                <StatusBadge status={r.status} />
                <span><span className="font-mono text-xs text-muted">{r.rule}</span> {r.message}</span>
              </li>
            ))}
          </ul>
        </details>
      )}

      {/* One-page summary for printing / saving as PDF (supervisor email) */}
      <section className="hidden print:block text-[11pt]">
        <h2 className="font-semibold mt-2">To fix</h2>
        <ol className="list-decimal pl-5">
          {g.categories.flatMap((c) => c.results)
            .filter((r) => r.status === "fail" || r.status === "warning")
            .map((r) => (
              <li key={r.rule}>
                <b>{LABEL[r.status]}</b> {r.rule} ({r.clause}): {r.message}
                {r.evidence.length > 0 && ` [${r.evidence.slice(0, 6).map(pageName).join(", ")}${r.evidence.length > 6 ? ", …" : ""}]`}
              </li>
            ))}
        </ol>
        {g.manual.length > 0 && (
          <>
            <h2 className="font-semibold mt-3">Self-confirmed</h2>
            <ul className="pl-5">
              {g.manual.map((r) => <li key={r.rule}>{ticks[r.rule] ? "☑" : "☐"} {ruleInfo.get(r.rule)?.text}</li>)}
            </ul>
          </>
        )}
      </section>

      {view && (
        <PageViewer
          job={job}
          fileId={file.id}
          result={view.result}
          rule={ruleInfo.get(view.result.rule)}
          pageSizes={file.page_sizes ?? []}
          start={view.start}
          onClose={close}
        />
      )}
    </div>
  );
}
