import type { Metadata } from "next";
import Link from "next/link";
import counts from "./counts.json";

export const metadata: Metadata = {
  title: "About · ETD Compliance Checker · DataLab Research Group",
  description: "What the ETD Compliance Checker checks, which UNZA regulations it follows, and how uploaded files are handled",
};

// counts.json is checked against the profile by tests/test_coverage.py, so the table cannot drift.
const rows = counts.categories;
const sum = (k: "checked" | "manual" | "pending") => rows.reduce((n, r) => n + r[k], 0);
const checked = sum("checked"), manual = sum("manual"), pending = sum("pending");
const total = checked + manual + pending;

const VIEWS = [
  ["Summary", "Each group, with fails first, the clause, what was found and a one-line fix."],
  ["Document view", "The whole thesis with numbered marks on the pages, linked to the list of issues."],
  ["Annotated PDF", "Your file with the same marks and a note per issue, to keep or send to a supervisor."],
  ["Batch", "Up to 20 files at once, with a table you can download as CSV or JSON."],
];

export default function AboutPage() {
  return (
    <div className="max-w-3xl w-full mx-auto px-4 py-8 sm:py-12">
      <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight">About the checker</h1>
      <p className="mt-2 text-muted">
        A free self-check for postgraduate students and supervisors at the University of Zambia. Upload a thesis or dissertation and see,
        page by page, where it departs from the format requirements before you submit it.
      </p>

      <div className="mt-6 flex gap-3 rounded-xl border border-orange-200 bg-orange-50 px-4 py-3.5">
        <span className="grid place-items-center shrink-0 w-6 h-6 rounded-full bg-rust text-white text-sm font-bold" aria-hidden>!</span>
        <p>
          <b className="block">It does not approve a thesis.</b>
          The checker looks only at format, layout and the required parts. A clean report is not clearance: examiners and the University
          decide whether a thesis is accepted, and they judge its content, which this tool does not read for meaning.
        </p>
      </div>

      <h2 className="mt-9 mb-2 text-lg font-semibold">Which regulations</h2>
      <p>
        The University of Zambia <em>Regulations and Guidelines for Postgraduate Studies</em> (February 2024): sections 25 (format of
        theses and dissertations) and 26 (end matter), Appendix A (referencing) and the word limits for each programme type (3.4.3.3,
        3.6.3, 3.8.7.1 and 3.8.9.1).
      </p>

      <h2 className="mt-9 mb-2 text-lg font-semibold">What it checks</h2>
      <p>
        {total} requirements in {rows.length} groups. {checked} are checked automatically; {manual} cannot be seen in a file (binding,
        paper, signatures and so on) and are listed for you to tick off
        {pending > 0 && <>; {pending} that need a reading of the text are not checked yet</>}.
      </p>
      <div className="mt-3 overflow-x-auto rounded-xl border border-rule bg-panel shadow-card">
        <table className="w-full text-sm">
          <thead className="bg-parchment text-left text-[13px]">
            <tr>
              <th className="px-3 py-2 font-semibold">Group</th>
              <th className="px-3 py-2 font-semibold">Clause</th>
              <th className="px-3 py-2 font-semibold text-center">Checked</th>
              <th className="px-3 py-2 font-semibold text-center">You check</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-rule">
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="px-3 py-2">{r.name}</td>
                <td className="px-3 py-2">{r.clause}</td>
                <td className="px-3 py-2 text-center">{r.checked || "–"}</td>
                <td className="px-3 py-2 text-center">{r.manual || "–"}</td>
              </tr>
            ))}
          </tbody>
          <tfoot className="bg-parchment font-semibold">
            <tr>
              <td className="px-3 py-2" colSpan={2}>Total{pending > 0 && ` (plus ${pending} not yet checked)`}</td>
              <td className="px-3 py-2 text-center">{checked}</td>
              <td className="px-3 py-2 text-center">{manual}</td>
            </tr>
          </tfoot>
        </table>
      </div>

      <h2 className="mt-9 mb-2 text-lg font-semibold">How to read the results</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        {VIEWS.map(([t, d]) => (
          <div key={t} className="rounded-xl border border-rule bg-panel px-4 py-3.5">
            <h3 className="font-semibold">{t}</h3>
            <p className="text-[15px]">{d}</p>
          </div>
        ))}
      </div>
      <p className="mt-3 text-sm text-muted">
        Results are as good as the file. Scanned PDFs (pictures of pages) give only a few checks. Word files are converted to PDF with
        LibreOffice first, so line breaks and page numbers can differ slightly from Word&apos;s.
      </p>

      <h2 className="mt-9 mb-2 text-lg font-semibold">Privacy</h2>
      <ul className="list-disc pl-5 space-y-1">
        <li>Your files, the page images, the reports and the annotated PDFs are deleted automatically 24 hours after upload.</li>
        <li>Nothing is kept, read by people or used for research or to train any model. No account is needed.</li>
        <li>The checking runs on the DataLab server at the University of Zambia; files are not sent to any outside service.</li>
        <li>Anyone with the link to your results can open them until they are deleted, so share it only with your supervisor.</li>
      </ul>

      <h2 className="mt-9 mb-2 text-lg font-semibold">Who made it</h2>
      <p>
        The <a className="text-brand underline" href="https://datalab.unza.zm">DataLab Research Group</a>, Department of Computing and
        Informatics, University of Zambia. It grew out of a 2024 undergraduate capstone project,{" "}
        <a className="text-brand underline" href="https://datalab.unza.zm/publications/85">
          Automatic Electronic Thesis and Dissertation Guidelines Verification
        </a>
        , and was rebuilt from scratch in 2026 to cover every format requirement. It uses fixed rules, not artificial intelligence, so the
        same file always gets the same report.
      </p>
      <p className="mt-2">
        Found a wrong result? Email <a className="text-brand underline" href="mailto:lighton.phiri@unza.ac.zm">lighton.phiri@unza.ac.zm</a>{" "}
        with the rule number (for example TTL-03) and the page.
      </p>

      <Link href="/" className="inline-block mt-7 rounded-lg bg-brand px-6 py-3 font-medium text-white shadow-card hover:bg-teal-800">
        Check a thesis
      </Link>
    </div>
  );
}
