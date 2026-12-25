import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import { connection } from "next/server";

import "./globals.css";
import { Navbar } from "@/components/ui/Navbar";
import { AuditProvider } from "@/context/AuditContext";

const archivo = Archivo({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--font-archivo",
});

export const metadata: Metadata = {
  // Chats and social media need the full address of the preview image.
  metadataBase: process.env.SITE_URL ? new URL(process.env.SITE_URL) : undefined,
  openGraph: { siteName: "Architec", type: "website" },
  twitter: { card: "summary_large_image" },
  title: { default: "Architec: free building energy audits", template: "%s | Architec" },
  description:
    "Upload 12 months of utility bills. Architec compares your building with similar buildings and ranks the upgrades that save the most money.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // A page made at build time cannot have the nonce that src/proxy.ts makes for each page view.
  await connection();

  return (
    <html lang="en" className={archivo.variable} data-scroll-behavior="smooth">
      <body>
        <a href="#main" className="skip-link">
          Skip to content
        </a>
        <AuditProvider>
          <Navbar />
          <div id="main">{children}</div>
        </AuditProvider>
      </body>
    </html>
  );
}
