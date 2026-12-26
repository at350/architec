import { Check, FileText, MapPin } from "lucide-react";

export type StepName = "address" | "bills" | "results";

/** A small picture of the real form for each step. The text next to it says the same, so it is only decoration. */
export function StepPreview({ name }: { name: StepName }) {
  return (
    <div
      className="flex h-64 flex-col justify-center overflow-hidden rounded-[1.125rem] bg-page px-6 lg:h-80 lg:px-10"
      aria-hidden
    >
      {PREVIEWS[name]}
    </div>
  );
}

const FIELD = "flex items-center justify-between rounded-xl bg-surface px-4 py-3";

const PREVIEWS: Record<StepName, React.ReactNode> = {
  address: (
    <>
      <p className={`${FIELD} ring-2 ring-ink`}>233 S Wacker Dr</p>
      <p className="mt-2 flex items-center gap-2.5 rounded-xl bg-surface px-4 py-3 shadow-[0_6px_20px_rgb(18_24_27/0.1)]">
        <MapPin className="size-4 shrink-0 text-heat-text" />
        <span>
          <span className="block font-medium">Willis Tower</span>
          <span className="block text-body">Chicago, Illinois</span>
        </span>
      </p>
    </>
  ),
  bills: (
    <div className="space-y-2">
      {["electric-january.pdf", "gas-january.pdf", "electric-february.jpg"].map((file) => (
        <p key={file} className={FIELD}>
          <span className="flex min-w-0 items-center gap-2">
            <FileText className="size-4 shrink-0 text-muted" />
            <span className="truncate">{file}</span>
          </span>
          <Check className="size-4 shrink-0 text-[var(--chart-base)]" />
        </p>
      ))}
    </div>
  ),
  results: (
    <div className="rounded-2xl bg-surface p-5">
      <p className="font-medium">What to fix first</p>
      <div className="mt-3.5 space-y-3">
        {[
          ["Fan schedules", "100%"],
          ["Boilers", "46%"],
          ["Peak demand", "23%"],
        ].map(([label, width], index) => (
          <div key={label}>
            <p className="text-body">{label}</p>
            <div
              className={`mt-1 h-1.5 rounded-full ${index === 0 ? "bg-heat" : "bg-[var(--chart-base)]"}`}
              style={{ width }}
            />
          </div>
        ))}
      </div>
    </div>
  ),
};
