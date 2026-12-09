"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { annotatedUrl, pageUrl, type JobFile, type Rules } from "@/lib/api";
import { LABEL, pageName } from "@/lib/group";
import { TellUs } from "@/components/FeedbackDialog";
import type { FeedbackContext } from "@/lib/feedback";
import {
  ALL_LAYERS, ISSUE_STATUSES, flagPositions, layerQuery, marksByPage, numberIssues, selectIssues, stepIssue, wholeDocument,
  type Issue, type IssueStatus, type Layers, type Mark,
} from "@/lib/issues";

const FILL: Record<IssueStatus, string> = { fail: "rgba(220,38,38,0.18)", warning: "rgba(245,158,11,0.22)" };
const STROKE: Record<IssueStatus, string> = { fail: "#dc2626", warning: "#f59e0b" };
const ZOOMS = [0.6, 0.8, 1, 1.25, 1.5, 2];
const BASE_WIDTH = 720; // CSS px of a page at 100 %

function Flag({ n, status, className = "" }: { n: number; status: IssueStatus; className?: string }) {
  return (
    <span
      className={`inline-grid h-6 min-w-[1.5rem] shrink-0 place-items-center rounded-full px-1 text-xs font-bold text-white ${className}`}
      style={{ background: STROKE[status] }}
    >
      {n}
    </span>
  );
}

/** One page: image loaded only when near the viewport, issue marks drawn over it in PDF points. */
function Page({ job, fileId, index, size, width, marks, selected, onPick, root }: {
  root: HTMLElement | null; job: string; fileId: string; index: number; size: [number, number]; width: number;
  marks: Mark[]; selected: number | null; onPick: (n: number, page: number, y: number) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setNear(true); io.disconnect(); } }, { root, rootMargin: "1500px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [root]);
  const [w, h] = size;
  const flags = useMemo(() => flagPositions(marks, h), [marks, h]);
  return (
    <div
      ref={ref}
      data-page={index}
      className="relative mx-auto bg-white shadow-card"
      style={{ width, height: (width * h) / w }}
    >
      {near && (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={pageUrl(job, fileId, index)} alt={`Page ${index + 1}`} className="block h-full w-full" onLoad={() => setLoaded(true)} />
      )}
      {!loaded && <div className="absolute inset-0 grid place-items-center text-sm text-muted">Page {index + 1}</div>}
      <svg viewBox={`0 0 ${w} ${h}`} className="absolute inset-0 h-full w-full">
        {marks.map((m, k) => {
          const on = m.issue.n === selected;
          const common = {
            className: `cursor-pointer ${on ? "mark-pulse" : ""}`,
            onClick: () => onPick(m.issue.n, index, m.bbox ? m.bbox[1] : 0),
            stroke: STROKE[m.issue.status],
          };
          return m.bbox ? (
            <rect key={k} {...common} x={m.bbox[0] - 2} y={m.bbox[1] - 2} width={m.bbox[2] - m.bbox[0] + 4} height={m.bbox[3] - m.bbox[1] + 4}
              fill={FILL[m.issue.status]} strokeWidth={on ? 2.5 : 1} rx={2}>
              <title>{`${m.issue.n}. ${m.issue.rule}: ${m.issue.message}`}</title>
            </rect>
          ) : (
            <rect key={k} {...common} x={4} y={4} width={w - 8} height={h - 8} fill="transparent" strokeWidth={on ? 3 : 1.5}
              strokeDasharray="6 4" style={{ pointerEvents: "stroke" }}>
              <title>{`${m.issue.n}. ${m.issue.rule}: ${m.issue.message}`}</title>
            </rect>
          );
        })}
        {marks.filter((m) => m.first).map((m) => {
          const p = flags.get(m.issue.n)!;
          return (
            <g key={`f${m.issue.n}`} data-flag={m.issue.n} className="cursor-pointer" onClick={() => onPick(m.issue.n, index, p.y)}>
              <circle cx={p.x} cy={p.y} r={m.issue.n === selected ? 9 : 7.5} fill={STROKE[m.issue.status]} stroke="#fff" strokeWidth={0.8} />
              <text x={p.x} y={p.y + 2.7} textAnchor="middle" fontSize={m.issue.n > 99 ? 6 : 7.5} fontWeight={700} fill="#fff">{m.issue.n}</text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

export default function DocumentView({ job, file, rules, profile, programme }: { job: string; file: JobFile; rules: Rules; profile?: string; programme?: string }) {
  const report = file.report!;
  const sizes = file.page_sizes ?? [];
  const issues = useMemo(() => numberIssues(report.results, rules.categories), [report, rules]);
  const fixes = useMemo(() => new Map(rules.rules.map((r) => [r.id, r.fix])), [rules]);
  const catName = useMemo(() => new Map(rules.categories.map((c) => [c.id, c.name])), [rules]);
  const [layers, setLayers] = useState<Layers>(ALL_LAYERS);
  const [showLayers, setShowLayers] = useState(false);
  const [zoom, setZoom] = useState(2); // index into ZOOMS
  const [selected, setSelected] = useState<number | null>(null);
  const [pop, setPop] = useState<{ n: number; page: number; y: number } | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [phone, setPhone] = useState(false); // one panel instance only: side panel, or bottom sheet on phones
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 767px)");
    const on = () => setPhone(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  const [pageBox, setPageBox] = useState("");
  const [current, setCurrent] = useState(0);
  const scroller = useRef<HTMLDivElement>(null);
  const [rootEl, setRootEl] = useState<HTMLElement | null>(null);
  useEffect(() => setRootEl(scroller.current), []);
  const items = useRef(new Map<number, HTMLLIElement>());

  const visible = useMemo(() => selectIssues(issues, layers), [issues, layers]);
  const marks = useMemo(() => marksByPage(visible, sizes.length), [visible, sizes.length]);
  const whole = useMemo(() => wholeDocument(visible), [visible]);
  const byCat = useMemo(() => {
    const out: { id: string; issues: Issue[] }[] = [];
    for (const i of visible.filter((x) => x.evidence.length)) {
      const last = out[out.length - 1];
      if (last?.id === i.category) last.issues.push(i);
      else out.push({ id: i.category, issues: [i] });
    }
    return out;
  }, [visible]);
  const catsPresent = useMemo(() => rules.categories.filter((c) => issues.some((i) => i.category === c.id)), [issues, rules]);
  const fitWidth = useRef(BASE_WIDTH);
  const [boxWidth, setBoxWidth] = useState(BASE_WIDTH);
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setBoxWidth(el.clientWidth - 24));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  fitWidth.current = Math.min(BASE_WIDTH, boxWidth);
  const width = Math.round(fitWidth.current * ZOOMS[zoom]);

  // Which page is in view (for the page box).
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    const on = () => {
      const pages = el.querySelectorAll<HTMLElement>("[data-page]");
      const mid = el.scrollTop + el.clientHeight / 3;
      let k = 0;
      for (const p of pages) { if (p.offsetTop <= mid) k = Number(p.dataset.page); else break; }
      setCurrent(k);
    };
    el.addEventListener("scroll", on, { passive: true });
    return () => el.removeEventListener("scroll", on);
  }, []);

  const scrollToPage = useCallback((page: number, yPt = 0) => {
    const el = scroller.current;
    const p = el?.querySelector<HTMLElement>(`[data-page="${page}"]`);
    if (!el || !p) return;
    const scale = p.clientWidth / (sizes[page]?.[0] || 595);
    el.scrollTo({ top: Math.max(0, p.offsetTop + yPt * scale - 80), behavior: "smooth" });
  }, [sizes]);

  const goTo = useCallback((n: number | null, evidence = 0) => {
    if (n == null) return;
    setSelected(n);
    setPop(null);
    const issue = issues.find((i) => i.n === n);
    const e = issue?.evidence[evidence];
    if (e) scrollToPage(e.page_index, e.bbox ? e.bbox[1] : 0);
    items.current.get(n)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [issues, scrollToPage]);

  const pick = useCallback((n: number, page: number, y: number) => {
    setSelected(n);
    setPop({ n, page, y });
    setSheetOpen(true);
    setTimeout(() => items.current.get(n)?.scrollIntoView({ block: "nearest", behavior: "smooth" }), 50);
  }, []);

  useEffect(() => {
    const key = (k: KeyboardEvent) => {
      if ((k.target as HTMLElement)?.tagName === "INPUT") return;
      if (k.key === "j") goTo(stepIssue(visible, selected, 1));
      if (k.key === "k") goTo(stepIssue(visible, selected, -1));
      if (k.key === "Escape") { setPop(null); setShowLayers(false); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [visible, selected, goTo]);

  const toggleStatus = (s: IssueStatus) =>
    setLayers((l) => ({ ...l, statuses: l.statuses.includes(s) ? l.statuses.filter((x) => x !== s) : ISSUE_STATUSES.filter((x) => x === s || l.statuses.includes(x)) }));
  const toggleCat = (id: string) =>
    setLayers((l) => {
      const all = catsPresent.map((c) => c.id);
      const cur = l.categories.length ? l.categories : all;
      const next = cur.includes(id) ? cur.filter((x) => x !== id) : all.filter((x) => x === id || cur.includes(x));
      return { ...l, categories: next.length === all.length ? [] : next };
    });
  const catOn = (id: string) => !layers.categories.length || layers.categories.includes(id);
  const popIssue = pop ? issues.find((i) => i.n === pop.n) : null;
  const layersChanged = layerQuery(layers) !== "";

  const tellCtx = (i: Issue): FeedbackContext => ({
    job, file: file.name, rule: i.rule, clause: i.clause, status: i.status, message: i.message,
    page: i.evidence[0] ? pageName(i.evidence[0]) : undefined, profile, programme,
  });
  const issueItem = (i: Issue) => {
    const on = i.n === selected;
    const pagesSeen: number[] = [];
    i.evidence.forEach((e, k) => { if (!pagesSeen.some((x) => i.evidence[x].page_index === e.page_index)) pagesSeen.push(k); });
    return (
      <li
        key={i.n}
        ref={(el) => { if (el) items.current.set(i.n, el); else items.current.delete(i.n); }}
        data-issue={i.n}
        className={`px-3 py-2.5 ${on ? "bg-orange-50" : "hover:bg-parchment"}`}
      >
        <button className="flex w-full items-start gap-2 text-left" onClick={() => goTo(i.n)} aria-expanded={on}>
          <Flag n={i.n} status={i.status} />
          <span className="min-w-0 flex-1">
            <span className="block text-xs text-muted">
              <b className={i.status === "fail" ? "text-red-700" : "text-amber-700"}>{LABEL[i.status]}</b> · <span className="font-mono">{i.rule}</span> · {i.clause}
            </span>
            <span className={`block text-sm ${on ? "" : "line-clamp-2"}`}>{i.message}</span>
          </span>
        </button>
        {on && (
          <div className="mt-1.5 pl-8 text-sm space-y-1.5">
            {fixes.get(i.rule) && <p><span className="font-medium text-brand">Fix:</span> {fixes.get(i.rule)}</p>}
            <TellUs ctx={tellCtx(i)} />
            {pagesSeen.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {pagesSeen.slice(0, 24).map((k) => (
                  <button key={k} onClick={() => goTo(i.n, k)} className="rounded-md border border-rule bg-white px-1.5 py-0.5 text-xs hover:border-rust hover:text-rust">
                    {pageName(i.evidence[k])}
                  </button>
                ))}
                {pagesSeen.length > 24 && <span className="px-1 text-xs text-muted">+{pagesSeen.length - 24} more pages</span>}
              </div>
            )}
          </div>
        )}
      </li>
    );
  };

  const panel = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 border-b border-rule px-3 py-2">
        <span className="text-sm font-semibold">{visible.length} issue{visible.length === 1 ? "" : "s"}</span>
        {visible.length !== issues.length && <span className="text-xs text-muted">of {issues.length}</span>}
        <div className="ml-auto flex gap-1">
          <button onClick={() => goTo(stepIssue(visible, selected, -1))} className="rounded-md border border-rule px-2 py-0.5 text-sm" aria-label="Previous issue" title="Previous issue (k)">‹</button>
          <button onClick={() => goTo(stepIssue(visible, selected, 1))} className="rounded-md border border-rule px-2 py-0.5 text-sm" aria-label="Next issue" title="Next issue (j)">›</button>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto scroll-thin" data-testid="issue-panel">
        {whole.length > 0 && (
          <section>
            <h3 className="sticky top-0 z-10 bg-parchment px-3 py-1 text-xs font-semibold uppercase tracking-wide text-muted">Whole document</h3>
            <ul className="divide-y divide-rule">{whole.map(issueItem)}</ul>
          </section>
        )}
        {byCat.map((g) => (
          <section key={g.id}>
            <h3 className="sticky top-0 z-10 bg-parchment px-3 py-1 text-xs font-semibold uppercase tracking-wide text-muted">{catName.get(g.id) ?? g.id}</h3>
            <ul className="divide-y divide-rule">{g.issues.map(issueItem)}</ul>
          </section>
        ))}
        {!visible.length && <p className="p-4 text-sm text-muted">{issues.length ? "No issues in the layers switched on." : "No fails or warnings: nothing to mark."}</p>}
      </div>
    </div>
  );

  return (
    <div className="space-y-2">
      <div className="relative flex flex-wrap items-center gap-2 rounded-xl border border-rule bg-panel px-3 py-2 shadow-card text-sm">
        <button onClick={() => setShowLayers(!showLayers)} aria-expanded={showLayers}
          className={`rounded-lg border px-3 py-1.5 ${layersChanged ? "border-brand text-brand" : "border-rule"} hover:bg-parchment`}>
          Layers{layersChanged ? " (filtered)" : ""} ▾
        </button>
        <div className="flex items-center gap-1">
          <button onClick={() => setZoom(Math.max(0, zoom - 1))} disabled={zoom === 0} className="rounded-md border border-rule px-2 py-1 disabled:opacity-30" aria-label="Zoom out">−</button>
          <span className="w-12 text-center tabular-nums">{Math.round(ZOOMS[zoom] * 100)}%</span>
          <button onClick={() => setZoom(Math.min(ZOOMS.length - 1, zoom + 1))} disabled={zoom === ZOOMS.length - 1} className="rounded-md border border-rule px-2 py-1 disabled:opacity-30" aria-label="Zoom in">+</button>
        </div>
        <form className="flex items-center gap-1" onSubmit={(e) => { e.preventDefault(); const n = parseInt(pageBox, 10); if (n >= 1 && n <= sizes.length) scrollToPage(n - 1); setPageBox(""); }}>
          <span className="text-muted">Page</span>
          <input value={pageBox} onChange={(e) => setPageBox(e.target.value)} placeholder={String(current + 1)} inputMode="numeric"
            className="w-14 rounded-md border border-rule px-2 py-1 text-center" aria-label="Go to page" />
          <span className="text-muted">of {sizes.length}</span>
        </form>
        <a href={annotatedUrl(job, file.id, layerQuery(layers))} className="ml-auto rounded-lg bg-brand px-3 py-1.5 font-medium text-white hover:opacity-90"
          title="The thesis with these marks and a numbered note per issue, plus a summary page">
          Download annotated PDF{layersChanged ? " (this view)" : ""}
        </a>
        {showLayers && (
          <div className="absolute left-2 top-full z-30 mt-1 w-72 rounded-xl border border-rule bg-panel p-3 shadow-2xl" data-testid="layers">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">Show</p>
            {ISSUE_STATUSES.map((s) => (
              <label key={s} className="mt-1 flex items-center gap-2">
                <input type="checkbox" checked={layers.statuses.includes(s)} onChange={() => toggleStatus(s)} style={{ accentColor: STROKE[s] }} />
                {LABEL[s]}s <span className="text-muted">({issues.filter((i) => i.status === s).length})</span>
              </label>
            ))}
            <p className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">Sections</p>
            <div className="max-h-64 overflow-y-auto scroll-thin">
              {catsPresent.map((c) => (
                <label key={c.id} className="mt-1 flex items-center gap-2">
                  <input type="checkbox" checked={catOn(c.id)} onChange={() => toggleCat(c.id)} className="accent-teal-700" />
                  <span className="flex-1">{c.name}</span>
                  <span className="text-muted">{issues.filter((i) => i.category === c.id).length}</span>
                </label>
              ))}
            </div>
            <div className="mt-3 flex justify-between">
              <button onClick={() => setLayers(ALL_LAYERS)} className="text-brand hover:underline">Show all</button>
              <button onClick={() => setShowLayers(false)} className="text-muted hover:underline">Close</button>
            </div>
          </div>
        )}
      </div>

      <div className="flex gap-3" style={{ height: "calc(100vh - 9rem)" }}>
        <div ref={scroller} className="relative flex-1 overflow-auto scroll-thin rounded-xl bg-slate-200 p-3" data-testid="pages">
          <div className={`space-y-3 ${phone ? "pb-[40vh]" : "pb-3"}`}>
            {sizes.map((size, k) => (
              <Page key={k} job={job} fileId={file.id} index={k} size={size} width={width} marks={marks.get(k) ?? []} selected={selected} onPick={pick} root={rootEl} />
            ))}
          </div>
          {popIssue && pop && (
            <PopOver issue={popIssue} fix={fixes.get(popIssue.rule)} tell={tellCtx(popIssue)} onClose={() => setPop(null)}
              top={(() => {
                const p = scroller.current?.querySelector<HTMLElement>(`[data-page="${pop.page}"]`);
                return p ? p.offsetTop + (pop.y * p.clientWidth) / (sizes[pop.page]?.[0] || 595) + 18 : 0;
              })()} />
          )}
        </div>
        {!phone && <aside className="w-[22rem] shrink-0 overflow-hidden rounded-xl border border-rule bg-panel shadow-card">{panel}</aside>}
      </div>

      {/* Phones: the issue panel is a bottom sheet over the pages */}
      {phone && <div className={`fixed inset-x-0 bottom-0 z-40 rounded-t-2xl border-t border-rule bg-panel shadow-2xl transition-[height] ${sheetOpen ? "h-[55vh]" : "h-14"}`} data-testid="sheet">
        <button onClick={() => setSheetOpen(!sheetOpen)} className="flex h-14 w-full flex-col items-center justify-center" aria-expanded={sheetOpen}>
          <span className="h-1 w-10 rounded-full bg-slate-300" />
          <span className="mt-1 text-sm font-medium">{visible.length} issues {sheetOpen ? "▾" : "▴"}</span>
        </button>
        {sheetOpen && <div className="h-[calc(55vh-3.5rem)]">{panel}</div>}
      </div>}
    </div>
  );
}

function PopOver({ issue, fix, tell, top, onClose }: { issue: Issue; fix?: string; tell: FeedbackContext; top: number; onClose: () => void }) {
  return (
    <div role="dialog" aria-label={`Issue ${issue.n}`} data-testid="popover"
      className="absolute left-1/2 z-20 w-[min(26rem,90%)] -translate-x-1/2 rounded-xl border border-rule bg-panel p-3 text-sm shadow-2xl"
      style={{ top }}>
      <div className="flex items-start gap-2">
        <Flag n={issue.n} status={issue.status} />
        <div className="min-w-0 flex-1">
          <p className="text-xs text-muted"><b>{LABEL[issue.status]}</b> · <span className="font-mono">{issue.rule}</span> · clause {issue.clause}</p>
          <p className="mt-0.5">{issue.message}</p>
          {fix && <p className="mt-1"><span className="font-medium text-brand">Fix:</span> {fix}</p>}
          <TellUs className="mt-1" ctx={tell} />
        </div>
        <button onClick={onClose} className="rounded-md px-1.5 text-muted hover:bg-parchment" aria-label="Close">✕</button>
      </div>
    </div>
  );
}
