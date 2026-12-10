"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { EDITIONS, editionName, recheck } from "@/lib/api";

/** The regulations a check used, and "Change regulations": the same files against the other edition (FR-46, FR-50). */
export default function EditionChip({ job, profile, file }: { job: string; profile: string; file?: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // thesis editions swap with each other; a research proposal has one format, so no "Change regulations"
  const isProposal = profile.endsWith("-proposal");
  const other = isProposal ? undefined : EDITIONS.find((e) => e.id !== profile && !e.id.endsWith("-proposal"));

  const change = async () => {
    if (!other) return;
    setBusy(true);
    setError(null);
    try {
      const { job: next } = await recheck(job, other.id);
      router.push(`/job/?id=${next}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-sm font-semibold text-amber-900">{isProposal ? `${editionName(profile)} format` : `${editionName(profile)} regulations`}</span>
      {other && (
        <button
          onClick={change}
          disabled={busy}
          title={`Check the same file${file ? "" : "s"} against the ${other.short} regulations, without uploading again`}
          className="rounded-full bg-slate-100 px-2.5 py-0.5 text-sm text-slate-700 hover:bg-slate-200 disabled:opacity-50 print:hidden"
        >
          {busy ? "Starting…" : `Change regulations ↻`}
        </button>
      )}
      {error && <span className="text-sm text-red-700">{error}</span>}
    </span>
  );
}
