import { LABEL, type Status } from "@/lib/group";

export const TONE: Record<Status, string> = {
  fail: "bg-red-100 text-red-800 ring-red-200",
  engine_error: "bg-purple-100 text-purple-800 ring-purple-200",
  warning: "bg-amber-100 text-amber-900 ring-amber-200",
  pass: "bg-emerald-100 text-emerald-800 ring-emerald-200",
  manual: "bg-sky-100 text-sky-800 ring-sky-200",
  not_checkable: "bg-slate-200 text-slate-700 ring-slate-300",
  na: "bg-slate-100 text-slate-600 ring-slate-200",
  not_implemented: "bg-slate-100 text-slate-600 ring-slate-200",
};

export default function StatusBadge({ status }: { status: Status }) {
  return (
    <span className={`inline-block shrink-0 rounded-md px-2 py-0.5 text-xs font-semibold ring-1 ring-inset ${TONE[status]}`}>
      {LABEL[status]}
    </span>
  );
}
