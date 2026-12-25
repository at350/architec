import "server-only";

const MEGABYTE = 1024 * 1024;

/** The largest upload for one audit. The backend uses the same settings and the same defaults. */
export function maxUploadBytes() {
  const files = Number(process.env.AUDITAI_MAX_FILES_PER_AUDIT) || 24;
  const megabytes = Number(process.env.AUDITAI_MAX_FILE_MB) || 10;
  return (files * megabytes + 1) * MEGABYTE;
}
