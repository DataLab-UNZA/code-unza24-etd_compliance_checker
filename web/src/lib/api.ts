import type { Category, Report, RuleInfo } from "./group";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
export const API = process.env.NEXT_PUBLIC_API_URL ?? `${BASE}/api`;

export interface JobFile {
  id: string; name: string; format: "pdf" | "docx"; bytes: number;
  status: "queued" | "running" | "done" | "error"; error: string | null;
  queue_position?: number; report?: Report; page_sizes?: [number, number][];
}
export interface Job { job: string; programme: string; profile: string; created: number; expires: number; done: boolean; files: JobFile[] }
export interface Rules { profile: string; title: string; programmes: string[]; categories: Category[]; rules: RuleInfo[] }

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try { detail = (await res.json()).detail ?? detail; } catch {
      // not JSON: the web server answered (e.g. Apache's 413 page when the upload is over its limit)
      if (res.status === 413) detail = "The upload is too large: up to 50 MB per file and 200 MB together. Check the files in smaller groups.";
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const getRules = (profile = "unza-2024") => fetch(`${API}/rules?profile=${encodeURIComponent(profile)}`).then((r) => json<Rules>(r));

/** Regulation editions (FR-46); the API's /profiles gives the same list with rule counts. */
export const EDITIONS: { id: string; short: string; title: string; blurb: string }[] = [
  {
    id: "unza-2024", short: "February 2024", title: "Regulations and Guidelines for Postgraduate Studies",
    blurb: "Sections 25 and 26. Use this for any thesis you are submitting now.",
  },
  {
    id: "unza-2015", short: "March 2015", title: "Regulations for Postgraduate Training",
    blurb: "Section 26. For older theses, e.g. checking repository copies or theses submitted before 2024.",
  },
  {
    id: "unza-2024-proposal", short: "Research proposal", title: "Postgraduate Research Proposal Format (February 2024)",
    blurb: "Sections 23 and 24. Check a Master's or PhD research proposal before you submit it to the department.",
  },
];
export const editionName = (id: string) => EDITIONS.find((e) => e.id === id)?.short ?? id;

export async function recheck(job: string, profile: string): Promise<{ job: string }> {
  const fd = new FormData();
  fd.append("profile", profile);
  return json(await fetch(`${API}/jobs/${encodeURIComponent(job)}/recheck`, { method: "POST", body: fd }));
}
export const getJob = (id: string) => fetch(`${API}/jobs/${encodeURIComponent(id)}`, { cache: "no-store" }).then((r) => json<Job>(r));
export const pageUrl = (job: string, file: string, index: number) => `${API}/jobs/${job}/files/${file}/pages/${index}.png`;
export const annotatedUrl = (job: string, file: string, query = "") => `${API}/jobs/${job}/files/${file}/annotated.pdf${query}`;
export const downloadUrl = (job: string, kind: "csv" | "json") => `${API}/jobs/${job}/results.${kind}`;

export async function createJob(files: File[], programme: string, profile = "unza-2024"): Promise<{ job: string }> {
  const fd = new FormData();
  for (const f of files) fd.append("files", f, f.name);
  fd.append("programme", programme);
  fd.append("profile", profile);
  return json(await fetch(`${API}/jobs`, { method: "POST", body: fd }));
}
