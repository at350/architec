import type { NextConfig } from "next";

const securityHeaders = [
  // src/proxy.ts sets the Content-Security-Policy of the pages.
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
