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

export const getRules = () => fetch(`${API}/rules`).then((r) => json<Rules>(r));
export const getJob = (id: string) => fetch(`${API}/jobs/${encodeURIComponent(id)}`, { cache: "no-store" }).then((r) => json<Job>(r));
export const pageUrl = (job: string, file: string, index: number) => `${API}/jobs/${job}/files/${file}/pages/${index}.png`;
export const annotatedUrl = (job: string, file: string, query = "") => `${API}/jobs/${job}/files/${file}/annotated.pdf${query}`;
export const downloadUrl = (job: string, kind: "csv" | "json") => `${API}/jobs/${job}/results.${kind}`;

export async function createJob(files: File[], programme: string): Promise<{ job: string }> {
  const fd = new FormData();
  for (const f of files) fd.append("files", f, f.name);
  fd.append("programme", programme);
  return json(await fetch(`${API}/jobs`, { method: "POST", body: fd }));
}
