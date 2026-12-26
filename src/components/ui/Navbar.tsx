"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { useAudit } from "@/context/AuditContext";

export function Navbar() {
  const pathname = usePathname();
  const { analysisResults } = useAudit();
  const onHome = pathname === "/";
  const [isScrolled, setIsScrolled] = useState(false);

  useEffect(() => {
    const update = () => setIsScrolled(window.scrollY > 24);
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);

  const showResults = analysisResults !== null && !pathname.startsWith("/results");

  return (
    <header
      className={[
        "print:hidden",
        onHome
          ? `fixed inset-x-0 top-0 z-30 border-b text-white transition-colors duration-300 ${isScrolled ? "border-white/12 bg-ink" : "border-transparent"}`
          : "border-b border-line bg-surface",
      ].join(" ")}
    >
      <div className="mx-auto flex h-16 max-w-[80rem] items-center justify-between gap-6 px-5 sm:px-8">
        <Link href="/" className="flex items-center gap-2.5 text-lg font-semibold [font-stretch:118%]">
          <LogoMark />
          Architec
        </Link>

        <nav aria-label="Main" className="flex items-center gap-5 sm:gap-7">
          <Link href="/#how-it-works" className="hidden hover:underline hover:underline-offset-4 md:block">
            How it works
          </Link>
          <Link href="/results?demo=1" className="hidden hover:underline hover:underline-offset-4 sm:block">
            Example audit
          </Link>
          {showResults && (
            <Link href="/results" className="whitespace-nowrap hover:underline hover:underline-offset-4">
              Your results
            </Link>
          )}
          {pathname !== "/audit" && (
            <Link
              href="/audit"
              className={[
                onHome && !isScrolled ? "btn-secondary" : "btn-primary",
                "min-h-10 whitespace-nowrap py-2",
                // A phone has no space for both links.
                showResults ? "max-sm:hidden" : "",
              ].join(" ")}
            >
              Start an audit
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}

function LogoMark() {
  return (
    <svg viewBox="0 0 24 24" className="h-6 w-6" fill="none" strokeWidth="1.6" strokeLinejoin="round" aria-hidden>
      <path d="M2.5 15 12 19.8 21.5 15M2.5 11.5 12 16.3l9.5-4.8" stroke="currentColor" />
      <path d="M12 3.2 21.5 8 12 12.8 2.5 8z" stroke="var(--heat)" />
    </svg>
  );
}
