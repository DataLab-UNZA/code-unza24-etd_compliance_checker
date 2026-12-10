import type { Metadata } from "next";
import Link from "next/link";
import FeedbackDialog, { ReportProblemButton } from "@/components/FeedbackDialog";
import "./globals.css";

export const metadata: Metadata = {
  title: "ETD Compliance Checker · DataLab Research Group",
  description: "Check a thesis or dissertation against the UNZA postgraduate format regulations (2024) before submission",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body className="bg-paper text-ink font-sans min-h-screen flex flex-col">
        <nav className="sticky top-0 h-14 shrink-0 bg-ink text-white px-4 sm:px-5 flex items-center gap-3 shadow-sm z-40 print:hidden">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="grid place-items-center w-8 h-8 rounded-lg bg-rust text-white font-bold text-sm">EC</span>
            <span className="font-semibold tracking-tight">
              <span className="sm:hidden">ETD Checker</span>
              <span className="hidden sm:inline">ETD Compliance Checker</span>
            </span>
          </Link>
          <span className="hidden md:inline text-slate-400 text-sm border-l border-slate-700 pl-3 ml-1">DataLab Research Group</span>
          <div className="ml-auto flex items-center gap-3 sm:gap-5 whitespace-nowrap text-sm">
            <Link href="/" className="text-slate-300 hover:text-white">New check</Link>
            <Link href="/about/" className="text-slate-300 hover:text-white">About</Link>
            <ReportProblemButton />
          </div>
        </nav>
        <main className="flex-1 flex flex-col">{children}</main>
        <FeedbackDialog />
        <footer className="text-xs text-muted text-center py-4 print:hidden">
          A self-check against the format regulations; it does not approve a thesis. Files are deleted 24 hours after upload.
        </footer>
      </body>
    </html>
  );
}
