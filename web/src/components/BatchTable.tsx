"use client";

import Link from "next/link";
import EditionChip from "@/components/EditionChip";
import { annotatedUrl, downloadUrl, type Job, type Rules } from "@/lib/api";
import { categoryCounts, formatBytes } from "@/lib/group";

function Cell({ c }: { c?: { fail: number; warning: number; pass: number } }) {
  if (!c) return <td className="px-2 py-2 text-center text-muted">–</td>;
  const tone = c.fail ? "bg-red-100 text-red-800" : c.warning ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-800";
  const text = c.fail ? `${c.fail}` : c.warning ? `${c.warning}` : "✓";
  const title = `${c.fail} fail, ${c.warning} warning, ${c.pass} pass`;
  return (
    <td className="px-1.5 py-1.5 text-center">
      <span title={title} className={`inline-block min-w-[2rem] rounded-md px-1.5 py-0.5 text-sm font-semibold ${tone}`}>{text}</span>
    </td>
  );
}

export default function BatchTable({ job, rules }: { job: Job; rules: Rules }) {
  const done = job.files.filter((f) => f.status === "done").length;
  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">{job.files.length} files</h1>
        <EditionChip job={job.job} profile={job.profile} />
        <span className="text-sm text-muted">{done} checked{job.done ? "" : ", the rest are in the queue"}</span>
        <div className="ml-auto flex gap-2 text-sm">
          <a href={downloadUrl(job.job, "csv")} className="rounded-lg border border-rule bg-panel px-3 py-1.5 hover:bg-parchment">Download CSV</a>
          <a href={downloadUrl(job.job, "json")} className="rounded-lg border border-rule bg-panel px-3 py-1.5 hover:bg-parchment">Download JSON</a>
        </div>
      </div>
      <p className="mt-1 text-sm text-muted">
        Each cell shows the number of fails (red) or warnings (amber) in that section; ✓ means everything checked there passed. Click a file for its full report.
      </p>
      <div className="mt-3 overflow-x-auto rounded-xl border border-rule bg-panel shadow-card">
        <table className="min-w-full text-sm">
          <thead className="bg-parchment text-left">
            <tr>
              <th className="px-3 py-2 font-medium">File</th>
              {rules.categories.map((c) => (
                <th key={c.id} className="px-1.5 py-2 text-center font-medium" title={c.name}>{c.id}</th>
              ))}
              <th className="px-3 py-2 text-center font-medium">Fails</th>
              <th className="px-3 py-2 text-center font-medium">Marked PDF</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {job.files.map((f) => {
              const counts = f.report ? categoryCounts(f.report.results) : {};
              return (
                <tr key={f.id} className="hover:bg-parchment/60">
                  <td className="px-3 py-2 max-w-[18rem]">
                    {f.status === "done" ? (
                      <Link href={`/job/?id=${job.job}&file=${f.id}`} className="text-brand hover:underline break-words">{f.name}</Link>
                    ) : (
                      <span className="break-words">{f.name}</span>
                    )}
                    <span className="block text-xs text-muted">{f.format.toUpperCase()} · {formatBytes(f.bytes)}</span>
                  </td>
                  {f.status === "done" ? (
                    rules.categories.map((c) => <Cell key={c.id} c={counts[c.id]} />)
                  ) : (
                    <td colSpan={rules.categories.length} className="px-3 py-2 text-muted">
                      {f.status === "error" ? <span className="text-red-700">Could not be checked: {f.error}</span>
                        : f.status === "running" ? "Checking…" : `Waiting (${f.queue_position ?? 0} ahead)`}
                    </td>
                  )}
                  <td className="px-3 py-2 text-center font-semibold">{f.report ? f.report.summary.fail : ""}</td>
                  <td className="px-3 py-2 text-center">
                    {f.status === "done" && (
                      <a href={annotatedUrl(job.job, f.id)} className="text-brand hover:underline" title={`${f.name} with every issue marked`}>PDF</a>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-muted">{rules.categories.map((c) => `${c.id} = ${c.name}`).join(" · ")}</p>
    </div>
  );
}
