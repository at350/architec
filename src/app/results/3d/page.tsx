import { SavedAuditGate } from "@/components/ui/SavedAuditGate";
import Audit3DView from "@/components/visualization/Audit3DView";

export default function Results3DPage() {
  return (
    <SavedAuditGate>
      <Audit3DView />
    </SavedAuditGate>
  );
}
