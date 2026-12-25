import { notFound } from "next/navigation";

/** The roof calibration page is a tool for developers. It is not part of the public site. */
export default function DeveloperLayout({ children }: { children: React.ReactNode }) {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }
  return children;
}
