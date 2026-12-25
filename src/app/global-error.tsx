"use client";

/** Replaces the full page when the root layout fails, so it cannot use the site's layout or styles. */
export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", margin: "0 auto", maxWidth: "40rem", padding: "6rem 1.25rem" }}>
        <title>Error | Architec</title>
        <h1>Architec stopped because of an error.</h1>
        <p>Try again. If the error continues, come back later.</p>
        <button type="button" onClick={() => retry()} style={{ font: "inherit", padding: "0.75rem 1.25rem" }}>
          Try again
        </button>
      </body>
    </html>
  );
}
