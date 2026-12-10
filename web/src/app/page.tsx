"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { EDITIONS, createJob } from "@/lib/api";
import { PROGRAMMES, formatBytes } from "@/lib/group";

const MAX_BYTES = 50 * 1024 * 1024;
const MAX_FILES = 20;
const MAX_TOTAL = 200 * 1024 * 1024;
const OK = /\.(pdf|docx)$/i;

export default function UploadPage() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [programme, setProgramme] = useState("");
  const [profile, setProfile] = useState("unza-2024");
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const problems = files.flatMap((f) =>
    !OK.test(f.name) ? [`${f.name}: only PDF and Word (.docx) files can be checked`] : f.size > MAX_BYTES ? [`${f.name}: larger than 50 MB`] : [],
  );
  if (files.length > MAX_FILES) problems.push(`At most ${MAX_FILES} files per check (you chose ${files.length})`);
  const total = files.reduce((n, f) => n + f.size, 0);
  if (total > MAX_TOTAL) problems.push(`The files come to ${formatBytes(total)}; up to 200 MB can be checked at once, so check them in smaller groups`);
  const ready = files.length > 0 && programme && problems.length === 0 && !busy;
  const proposal = profile === "unza-2024-proposal"; // wording follows the choice (mock-up 0.8.3 r1, SRS FR-55)

  const add = (list: FileList | null) => {
    if (!list) return;
    const incoming = Array.from(list);
    setFiles((cur) => [...cur.filter((c) => !incoming.some((n) => n.name === c.name)), ...incoming]);
    setError(null);
  };

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      const { job } = await createJob(files, programme, profile);
      router.push(`/job/?id=${job}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <div className="max-w-3xl w-full mx-auto px-4 py-8 sm:py-12">
      <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">
        {proposal ? "Check your research proposal" : "Check your thesis or dissertation"}
      </h1>
      <p className="mt-2 text-muted">
        {proposal
          ? "Upload your proposal (PDF or Word .docx) to see how it measures up against the proposal requirements in the UNZA postgraduate regulations (sections 23 and 24): cover page, length, typography, the sections of the summarised format, objectives, references and appendices."
          : "Upload the final PDF (or Word .docx) to see how it measures up against the format requirements in the UNZA postgraduate regulations: title page, copyright page, declaration, abstract, typography, margins, pagination, referencing and length."}
      </p>

      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files); }}
        onClick={() => input.current?.click()}
        className={`mt-6 cursor-pointer rounded-xl border-2 border-dashed px-6 py-10 text-center transition ${
          drag ? "border-brand bg-teal-50" : "border-slate-300 bg-panel hover:border-brand"
        }`}
      >
        <input ref={input} type="file" accept=".pdf,.docx" multiple className="hidden" onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
        <p className="font-medium">Drop PDF or Word files here, or click to choose</p>
        <p className="text-sm text-muted mt-1">Up to {MAX_FILES} files, 50 MB each and 200 MB together.{" "}
          {proposal ? "Coordinators can check a whole cohort's proposals at once." : "Supervisors can check a whole cohort at once."}
        </p>
      </div>

      {files.length > 0 && (
        <ul className="mt-4 divide-y divide-rule rounded-xl border border-rule bg-panel shadow-card">
          {files.map((f) => (
            <li key={f.name} className="flex items-center gap-3 px-4 py-2.5 text-sm">
              <span className="rounded bg-parchment px-1.5 py-0.5 text-xs font-mono uppercase text-muted">{f.name.split(".").pop()}</span>
              <span className="flex-1 truncate">{f.name}</span>
              <span className={f.size > MAX_BYTES ? "text-red-700" : "text-muted"}>{formatBytes(f.size)}</span>
              <button className="text-muted hover:text-red-700" aria-label={`Remove ${f.name}`} onClick={() => setFiles(files.filter((x) => x !== f))}>
                ✕
              </button>
            </li>
          ))}
        </ul>
      )}

      <fieldset className="mt-6">
        <legend className="font-medium">Which regulations?</legend>
        <span className="block text-sm text-muted">Check a thesis against the edition that applied when it was submitted, or check a research proposal.</span>
        <div className="mt-2 grid gap-3 sm:grid-cols-2">
          {EDITIONS.map((e) => (
            <label
              key={e.id}
              className={`flex cursor-pointer gap-3 rounded-xl border p-3.5 ${
                profile === e.id ? "border-2 border-brand bg-teal-50" : "border-slate-300 bg-panel hover:border-brand"
              }`}
            >
              <input type="radio" name="profile" value={e.id} checked={profile === e.id} onChange={() => setProfile(e.id)} className="mt-1 accent-teal-700" />
              <span>
                <b className="block">{e.short}{e.id === "unza-2024" && " (current)"}</b>
                <span className="block text-sm text-muted">
                  <em>{e.title}</em>. {e.blurb}
                </span>
              </span>
            </label>
          ))}
        </div>
        {profile === "unza-2015" && (
          <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            The 2015 regulations require a Certificate of Approval; the title page, copyright declaration and word limits differ from 2024.
          </p>
        )}
        {proposal && (
          <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
            How well the title, problem statement, objectives, literature review and research design are written, and the separate summary
            (one, three or five pages), are for you to check; the results list them.
          </p>
        )}
      </fieldset>

      <label className="block mt-6">
        <span className="font-medium">Programme type</span>
        <span className="block text-sm text-muted">
          {proposal
            ? "The submission statement, the number of specific objectives (three for Master's, five for PhD) and whether a theoretical or conceptual framework is required depend on it."
            : "Word limits and the THESIS / DISSERTATION designation depend on it."}
        </span>
        <select
          value={programme}
          onChange={(e) => setProgramme(e.target.value)}
          className="mt-2 w-full rounded-lg border border-slate-300 bg-panel px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-brand"
        >
          <option value="">Choose…</option>
          {Object.entries(PROGRAMMES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>

      {(problems.length > 0 || error) && (
        <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {[...problems, ...(error ? [error] : [])].map((p) => <p key={p}>{p}</p>)}
        </div>
      )}

      <button
        disabled={!ready}
        onClick={submit}
        className="mt-6 w-full sm:w-auto rounded-lg bg-brand px-6 py-3 font-medium text-white shadow-card disabled:opacity-40 hover:bg-teal-800"
      >
        {busy ? "Uploading…" : files.length > 1 ? `Check ${files.length} files` : "Check"}
      </button>

      <div className="mt-8 grid gap-3 sm:grid-cols-3 text-sm">
        {[
          ["Private", "No account needed. Your file and results are deleted 24 hours after upload and are not used for anything else."],
          ["Clause by clause", "Each finding names the regulation clause, shows where on the page it is, and says how to fix it."],
          proposal
            ? ["Not an approval", "It is a self-check before the proposal goes to your supervisor or the departmental presentation."]
            : ["Not an approval", "It is a self-check before submission. Some requirements (paper, binding) need your own check."],
        ].map(([h, t]) => (
          <div key={h} className="rounded-xl border border-rule bg-panel p-4 shadow-card">
            <p className="font-medium">{h}</p>
            <p className="mt-1 text-muted">{t}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
