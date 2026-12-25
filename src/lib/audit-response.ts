import { NextResponse } from "next/server";

/**
 * Pass the backend's answer to the browser. The answer belongs to one visitor, so no browser
 * or server between them can keep a copy.
 */
export async function passBackendResponse(response: Response) {
  return new NextResponse(await response.text(), {
    status: response.status,
    headers: {
      "Content-Type": response.headers.get("Content-Type") || "application/json",
      "Cache-Control": "no-store",
    },
  });
}
