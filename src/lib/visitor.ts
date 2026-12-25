import "server-only";

import { headers } from "next/headers";

/**
 * The address of the visitor, as the nearest proxy saw it. A visitor can send a false
 * X-Forwarded-For header, but the proxy adds the true address at the end of it.
 * Set VISITOR_IP_HEADER if the host uses a different header, such as do-connecting-ip on DigitalOcean.
 */
export async function getVisitorAddress() {
  const name = process.env.VISITOR_IP_HEADER || "x-forwarded-for";
  const value = (await headers()).get(name) ?? "";
  return value.split(",").at(-1)?.trim() ?? "";
}
