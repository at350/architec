import { NextResponse } from "next/server";

import { proxyToAudit } from "@/lib/audit-access";
import { UPLOAD_TIMEOUT_MS } from "@/lib/backend-request";
import { maxUploadBytes } from "@/lib/upload-limit";

export async function POST(request: Request, { params }: { params: Promise<{ auditId: string }> }) {
  const { auditId } = await params;

  const length = Number(request.headers.get("content-length"));
  if (!request.body || !length) {
    return NextResponse.json({ detail: "The upload has no files or no known size." }, { status: 411 });
  }
  if (length > maxUploadBytes()) {
    return NextResponse.json(
      { detail: "The files are too large together. Upload fewer or smaller files." },
      { status: 413 },
    );
  }

  // Send the upload on as it arrives, so that it does not fill this server's memory.
  const upload = {
    method: "POST",
    headers: {
      "Content-Type": request.headers.get("content-type") ?? "",
    },
    body: request.body,
    duplex: "half",
  } as RequestInit;
  const response = await proxyToAudit(auditId, "/files", upload, UPLOAD_TIMEOUT_MS);
  const text = await response.text();
  return new NextResponse(text, {
    status: response.status,
    headers: { "Content-Type": response.headers.get("Content-Type") || "application/json" },
  });
}
