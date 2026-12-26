import Link from "next/link";

/** Tells the visitor that the page shows sample data and not their own building. */
export function SampleNotice() {
  return (
    <p className="mb-9 rounded-md bg-ink px-5 py-3.5 text-white print:hidden">
      This is an example audit, made from 12 example bills.{" "}
      <Link href="/audit" className="text-link">
        Start an audit of your building
      </Link>
    </p>
  );
}
