import { NextResponse } from "next/server";

import { setAuditAccessCookie } from "@/lib/audit-access";
import { proxyToBackend } from "@/lib/backend";

export async function POST(request: Request) {
  const body = await request.text();
  const response = await proxyToBackend("/audits", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
  });

  if (response.ok) {
    // The browser gets the token only as an HttpOnly cookie, not in the body.
    const { access_token: accessToken, ...audit } = await response.json();
    const created = NextResponse.json(audit, { status: response.status });
    setAuditAccessCookie(created, audit.audit_id, accessToken);
    return created;
  }

  const text = await response.text();
  return new NextResponse(text, {
    status: response.status,
    headers: { "Content-Type": response.headers.get("Content-Type") || "application/json" },
  });
}
