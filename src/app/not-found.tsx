import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <main className="mx-auto max-w-2xl px-5 pb-24 pt-32 sm:px-8">
      <h1 className="text-3xl font-bold">There is no page at this address.</h1>
      <p className="mt-4 leading-relaxed">The link can be old, or the address can have a typing error.</p>
      <div className="mt-8 flex flex-wrap gap-3">
        <Link href="/audit" className="btn-primary">
          Start an audit
        </Link>
        <Link href="/" className="btn-secondary">
          Go to the home page
        </Link>
      </div>
    </main>
  );
}
