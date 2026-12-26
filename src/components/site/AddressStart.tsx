"use client";

import { ArrowRight } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAudit } from "@/context/AuditContext";

/** The first step of an audit. The audit page searches for the address that the visitor types here. */
export function AddressStart({ className = "" }: { className?: string }) {
  const router = useRouter();
  const { setStartAddress, setBuildingInfo } = useAudit();
  const [address, setAddress] = useState("");

  return (
    <form
      action="/audit"
      onSubmit={(event) => {
        event.preventDefault();
        if (address.trim()) {
          // A building from an earlier audit must not stay selected if the search finds nothing.
          setBuildingInfo({ address: "", lat: 0, lng: 0 });
          setStartAddress(address.trim());
        }
        router.push("/audit");
      }}
      className={`flex w-full rounded-full bg-white p-1.5 text-ink focus-within:outline-2 focus-within:outline-offset-3 focus-within:outline-current ${className}`}
    >
      <input
        type="text"
        value={address}
        onChange={(event) => setAddress(event.target.value)}
        aria-label="Address of your building"
        placeholder="Building address"
        autoComplete="off"
        className="min-w-0 flex-1 rounded-full bg-transparent px-5 max-[360px]:px-3.5 outline-none placeholder:text-muted"
      />
      <button type="submit" className="btn-primary min-h-12 shrink-0 max-[360px]:px-4">
        Start audit
        <ArrowRight className="size-4 max-sm:hidden" aria-hidden />
      </button>
    </form>
  );
}
