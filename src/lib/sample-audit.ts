import type { AuditResultsBundle } from "@/lib/audit-api";

import sample from "./sample-audit.json";

/**
 * Output of the real audit pipeline for the 12 sample utility bills that shipped with the
 * first version of the project. The home page and the ?demo=1 pages show it.
 */
export const SAMPLE_AUDIT = sample as unknown as AuditResultsBundle;
