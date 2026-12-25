import Link from "next/link";

/** Tells the visitor that the page shows sample data and not their own building. */
export function SampleNotice() {
  return (
    <p className="mb-9 rounded-md bg-ink px-5 py-3.5 text-white print:hidden">
      This is a sample audit, made from 12 sample bills.{" "}
      <Link href="/audit" className="text-link">
        Start an audit of your building
      </Link>
    </p>
  );
}
