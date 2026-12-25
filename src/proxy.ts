import { NextResponse, type NextRequest } from "next/server";

/**
 * Permits only the scripts that Architec sends. Each page view has a new secret (the nonce), and
 * Next.js adds it to its own scripts. The browser refuses a script that an attacker puts into the page.
 */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  // React uses eval for its error messages in development only.
  const development = process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : "";
  const policy = [
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${development}`,
    // The map does its calculations in a worker.
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    // No other site can show Architec in a frame and trick a visitor into a click.
    "frame-ancestors 'none'",
  ].join("; ");

  // Next.js reads the nonce from the header of the request.
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = {
  matcher: "/((?!api/|_next/static/|_next/image).*)",
};
