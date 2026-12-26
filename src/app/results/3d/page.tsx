import type { Metadata } from "next";

import { SavedAuditGate } from "@/components/ui/SavedAuditGate";
import Audit3DView from "@/components/visualization/Audit3DView";

export const metadata: Metadata = { title: "3D view" };

export default function Results3DPage() {
  return (
    <SavedAuditGate>
      <Audit3DView />
    </SavedAuditGate>
  );
}
