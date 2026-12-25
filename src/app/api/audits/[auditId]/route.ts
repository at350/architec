import { NextResponse } from "next/server";

import { clearAuditAccessCookie, proxyToAudit } from "@/lib/audit-access";
import { passBackendResponse } from "@/lib/audit-response";

export async function DELETE(_request: Request, { params }: { params: Promise<{ auditId: string }> }) {
  const { auditId } = await params;
  const response = await proxyToAudit(auditId, "", { method: "DELETE" });
  if (!response.ok) {
    return passBackendResponse(response);
  }
  const deleted = new NextResponse(null, { status: 204 });
  clearAuditAccessCookie(deleted, auditId);
  return deleted;
}
