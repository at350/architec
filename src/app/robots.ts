import type { MetadataRoute } from "next";

/** Search engines can list the public pages. The other addresses show one visitor's audit or are for the API. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/api/", "/results", "/report"],
    },
  };
}
