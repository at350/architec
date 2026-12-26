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
          ? "pointer-events-none fixed inset-x-0 top-4 z-30 px-4 text-white sm:top-6 sm:px-6"
          : "border-b border-line bg-surface",
      ].join(" ")}
    >
      <div
        className={[
          "mx-auto flex h-16 items-center justify-between gap-6",
          onHome
            ? `pointer-events-auto rounded-full pl-5 pr-2.5 max-[360px]:gap-2 max-[360px]:pl-4 transition-[max-width,background-color] duration-500 ease-out ${isScrolled ? "max-w-3xl bg-ink" : "max-w-[120rem]"}`
            : "max-w-[80rem] px-5 sm:px-8",
        ].join(" ")}
      >
        <Link href="/" className="flex items-center gap-2.5 text-lg font-semibold tracking-tight">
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
                "min-h-11 whitespace-nowrap py-2 max-[360px]:px-4",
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
