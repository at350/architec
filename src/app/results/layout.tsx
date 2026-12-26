import type { Metadata } from "next";

export const metadata: Metadata = { title: { default: "Audit results", template: "%s | Architec" } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
