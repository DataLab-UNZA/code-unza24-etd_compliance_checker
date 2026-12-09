"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import BatchTable from "@/components/BatchTable";
import DocumentView from "@/components/DocumentView";
import ReportView from "@/components/ReportView";
import { getJob, getRules, type Job, type Rules } from "@/lib/api";

function JobPage() {
  const params = useSearchParams();
  const id = params.get("id") ?? "";
  const fileParam = params.get("file");
  const view = params.get("view") === "document" ? "document" : "summary";
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [rules, setRules] = useState<Rules | null>(null);
  const [error, setError] = useState<string | null>(null);

  const profile = job?.profile;
  useEffect(() => {
    if (!profile) return;
    getRules(profile).then(setRules).catch((e) => setError(String(e.message ?? e)));
  }, [profile]);

  useEffect(() => {
    if (!id) return;
    let stop = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const j = await getJob(id);
        if (stop) return;
        setJob(j);
        if (!j.done) timer = setTimeout(poll, 2000);
      } catch (e) {
        if (!stop) setError(e instanceof Error ? e.message : String(e));
      }
    };
    poll();
    return () => { stop = true; clearTimeout(timer); };
  }, [id]);

  if (error) {
    return (
      <div className="max-w-xl mx-auto px-4 py-12 text-center">
        <p className="text-red-700">{error}</p>
        <Link href="/" className="mt-4 inline-block text-brand hover:underline">Start a new check</Link>
      </div>
    );
  }
  if (!id) return <p className="p-8 text-center text-muted">No check selected. <Link href="/" className="text-brand">Upload a file</Link>.</p>;
  if (!job || !rules) return <p className="p-8 text-center text-muted">Loading…</p>;

  const single = job.files.length === 1 ? job.files[0] : null;
  const chosen = fileParam ? job.files.find((f) => f.id === fileParam) : single;
  const expires = new Date(job.expires * 1000).toLocaleString("en-GB", { dateStyle: "long", timeStyle: "short" });

  return (
    <div className={`${view === "document" && chosen?.status === "done" ? "max-w-7xl" : "max-w-5xl"} w-full mx-auto px-4 py-6 space-y-4`}>
      {fileParam && job.files.length > 1 && (
        <Link href={`/job/?id=${job.job}`} className="text-sm text-brand hover:underline print:hidden">‹ All {job.files.length} files</Link>
      )}
      {chosen ? (
        chosen.status === "done" ? (
          <>
            <div role="tablist" className="flex gap-1 border-b border-rule print:hidden">
              {(["summary", "document"] as const).map((v) => (
                <button
                  key={v}
                  role="tab"
                  aria-selected={view === v}
                  onClick={() => {
                    const q = new URLSearchParams({ id: job.job });
                    if (fileParam) q.set("file", fileParam);
                    if (v === "document") q.set("view", "document");
                    router.replace(`/job/?${q.toString()}`);
                  }}
                  className={`-mb-px rounded-t-lg border px-4 py-2 text-sm font-medium ${view === v ? "border-rule border-b-paper bg-paper text-ink" : "border-transparent text-muted hover:text-ink"}`}
                >
                  {v === "summary" ? "Summary" : "Document view"}
                </button>
              ))}
            </div>
            {view === "document" ? (
              <DocumentView job={job.job} file={chosen} rules={rules} profile={job.profile} programme={job.programme} />
            ) : (
              <ReportView job={job.job} file={chosen} rules={rules} profile={job.profile} programme={job.programme} />
            )}
          </>
        ) : chosen.status === "error" ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-5">
            <p className="font-medium text-red-800">{chosen.name} could not be checked.</p>
            <p className="mt-1 text-sm text-red-800">{chosen.error}</p>
            <p className="mt-2 text-sm text-muted">If the file opens normally on your computer, try exporting it again as PDF.</p>
          </div>
        ) : (
          <div className="rounded-xl border border-rule bg-panel p-8 text-center shadow-card">
            <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-brand" />
            <p className="mt-4 font-medium">{chosen.status === "running" ? `Checking ${chosen.name}…` : `${chosen.name} is waiting in the queue`}</p>
            <p className="mt-1 text-sm text-muted">
              {chosen.status === "running"
                ? chosen.format === "docx" ? "Word files are converted first, which takes a little longer." : "This usually takes under a minute."
                : `${chosen.queue_position ?? 0} file(s) ahead.`}{" "}
              This page updates by itself.
            </p>
          </div>
        )
      ) : (
        <BatchTable job={job} rules={rules} />
      )}
      <p className="text-xs text-muted print:hidden">
        Bookmark this page to come back to the results. They are deleted on {expires}.
      </p>
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<p className="p-8 text-center text-muted">Loading…</p>}>
      <JobPage />
    </Suspense>
  );
}
