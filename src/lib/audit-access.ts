import "server-only";

import type { NextResponse } from "next/server";
import { cookies } from "next/headers";

import { proxyToBackend } from "@/lib/backend";

const COOKIE_NAME = "architec_audit_access";
const MAX_AGE_SECONDS = 60 * 60 * 24 * 30;

function auditPath(auditId: string) {
  return `/audits/${encodeURIComponent(auditId)}`;
}

/**
 * Keep the audit's access token in a cookie that page scripts cannot read. The path limits
 * the cookie to the routes of this one audit, so each audit in the browser has its own.
 */
export function setAuditAccessCookie(response: NextResponse, auditId: string, accessToken: string) {
  response.cookies.set(COOKIE_NAME, accessToken, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "strict",
    path: `/api${auditPath(auditId)}`,
    maxAge: MAX_AGE_SECONDS,
  });
}

export function clearAuditAccessCookie(response: NextResponse, auditId: string) {
  response.cookies.delete({ name: COOKIE_NAME, path: `/api${auditPath(auditId)}` });
}

/** Call a backend route of one audit with the access token from the caller's cookie. */
export async function proxyToAudit(auditId: string, subpath: string, init?: RequestInit, timeoutMs?: number) {
  const token = (await cookies()).get(COOKIE_NAME)?.value;
  const headers = new Headers(init?.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  return proxyToBackend(`${auditPath(auditId)}${subpath}`, { ...init, headers }, timeoutMs);
}
