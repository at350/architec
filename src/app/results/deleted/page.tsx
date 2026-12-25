import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Audit deleted", robots: { index: false } };

export default function AuditDeletedPage() {
  return (
    <main className="mx-auto max-w-2xl px-5 py-16 sm:px-8 lg:py-24">
      <h1 className="title">Your audit is deleted</h1>
      <p className="mt-4 text-lg text-body">Architec no longer has your bills, your results or your report.</p>
      <Link href="/audit" className="btn-primary mt-8">
        Start a new audit
      </Link>
    </main>
  );
}
