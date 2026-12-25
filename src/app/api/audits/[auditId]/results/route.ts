import { proxyToAudit } from "@/lib/audit-access";
import { passBackendResponse } from "@/lib/audit-response";

export async function GET(_request: Request, { params }: { params: Promise<{ auditId: string }> }) {
  const { auditId } = await params;
  const response = await proxyToAudit(auditId, "/results", { method: "GET" });
  return passBackendResponse(response);
}
