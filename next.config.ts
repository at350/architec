import type { NextConfig } from "next";

const securityHeaders = [
  // No other site can show Architec in a frame and trick a visitor into a click.
  { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Only the voice assistant uses a device feature: the microphone.
  { key: "Permissions-Policy", value: "camera=(), geolocation=(), payment=(), microphone=(self)" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // The Docker image uses a small server of its own. "next start" does not support this output.
  output: process.env.STANDALONE_BUILD ? "standalone" : undefined,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
