"use client";

import { useEffect, useState } from "react";
import { pageUrl } from "@/lib/api";
import { pageName, type Result, type RuleInfo } from "@/lib/group";
import StatusBadge from "./StatusBadge";

interface Props {
  job: string;
  fileId: string;
  result: Result;
  rule?: RuleInfo;
  pageSizes: [number, number][];
  start: number;
  onClose: () => void;
}

/** Side panel (full screen on phones): the page image with the region boxed, clause, message and fix. */
export default function PageViewer({ job, fileId, result, rule, pageSizes, start, onClose }: Props) {
  const ev = result.evidence;
  const [i, setI] = useState(start);
  const [loaded, setLoaded] = useState(false);
  const e = ev[i];
  const size = e ? pageSizes[e.page_index] : undefined;

  useEffect(() => setI(start), [start, result]);
  useEffect(() => setLoaded(false), [i, result]);
  useEffect(() => {
    const key = (k: KeyboardEvent) => {
      if (k.key === "Escape") onClose();
      if (k.key === "ArrowRight") setI((x) => Math.min(x + 1, ev.length - 1));
      if (k.key === "ArrowLeft") setI((x) => Math.max(x - 1, 0));
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [ev.length, onClose]);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-ink/40 print:hidden" onClick={onClose}>
      <aside
        role="dialog"
        aria-label={`${result.rule} details`}
        className="h-full w-full sm:w-[min(760px,92vw)] bg-panel shadow-2xl flex flex-col"
        onClick={(x) => x.stopPropagation()}
      >
        <header className="flex items-start gap-3 border-b border-rule px-4 py-3">
          <div className="flex-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={result.status} />
              <span className="font-mono text-sm text-muted">{result.rule}</span>
              <span className="text-sm text-muted">clause {result.clause}</span>
            </div>
            <p className="mt-1.5 text-sm">{result.message}</p>
          </div>
          <button onClick={onClose} className="rounded-md px-2 py-1 text-muted hover:bg-parchment" aria-label="Close">✕</button>
        </header>

        <div className="border-b border-rule bg-parchment px-4 py-3 text-sm space-y-1.5">
          {rule && <p><span className="font-medium">Requirement:</span> {rule.text}</p>}
          {rule?.fix && result.status !== "pass" && <p><span className="font-medium text-brand">How to fix:</span> {rule.fix}</p>}
          {e?.note && <p className="text-muted">{e.note}</p>}
        </div>

        {ev.length > 0 ? (
          <>
            <div className="flex items-center gap-2 px-4 py-2 text-sm border-b border-rule">
              <button disabled={i === 0} onClick={() => setI(i - 1)} className="rounded-md border border-rule px-2.5 py-1 disabled:opacity-30">‹ Prev</button>
              <span className="flex-1 text-center">
                {pageName(e)} <span className="text-muted">({i + 1} of {ev.length})</span>
              </span>
              <button disabled={i === ev.length - 1} onClick={() => setI(i + 1)} className="rounded-md border border-rule px-2.5 py-1 disabled:opacity-30">Next ›</button>
            </div>
            <div className="flex-1 overflow-auto scroll-thin bg-slate-200 p-3 sm:p-5">
              <div className="relative mx-auto max-w-[620px] bg-white shadow-card">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={pageUrl(job, fileId, e.page_index)}
                  alt={`Page ${pageName(e)}`}
                  className="block w-full"
                  onLoad={() => setLoaded(true)}
                />
                {!loaded && <div className="absolute inset-0 grid place-items-center text-sm text-muted">Loading page…</div>}
                {size && e.bbox && (
                  <svg viewBox={`0 0 ${size[0]} ${size[1]}`} className="absolute inset-0 h-full w-full pointer-events-none">
                    <rect
                      x={e.bbox[0] - 3}
                      y={e.bbox[1] - 3}
                      width={e.bbox[2] - e.bbox[0] + 6}
                      height={e.bbox[3] - e.bbox[1] + 6}
                      fill="rgba(234,88,12,0.12)"
                      stroke="#ea580c"
                      strokeWidth={2}
                      rx={2}
                    />
                  </svg>
                )}
              </div>
              {!e.bbox && <p className="mt-2 text-center text-xs text-muted">This finding applies to the whole page.</p>}
            </div>
          </>
        ) : (
          <p className="p-4 text-sm text-muted">This finding is about the document as a whole, so there is no page to show.</p>
        )}
      </aside>
    </div>
  );
}
