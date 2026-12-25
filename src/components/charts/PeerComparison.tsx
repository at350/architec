type Props = {
  /** Site energy use for one year, in kBtu for each square foot. */
  siteEUI: number;
  median: number;
  topQuartile: number;
};

/** Compares the building with similar buildings. Three bars, one scale. */
export function PeerComparison({ siteEUI, median, topQuartile }: Props) {
  const max = Math.max(siteEUI, median, topQuartile, 1);
  const rows = [
    { label: "This building", value: siteEUI, color: siteEUI > median ? "var(--chart-flag)" : "var(--chart-base)" },
    { label: "Typical similar building", value: median, color: "var(--chart-base)" },
    { label: "Best quarter of similar buildings", value: topQuartile, color: "var(--chart-base)" },
  ];

  return (
    <figure>
      <dl className="space-y-5">
        {rows.map((row) => (
          <div key={row.label} className="grid grid-cols-[1fr_auto] items-baseline gap-x-4">
            <dt className="text-body">{row.label}</dt>
            <dd className="contents">
              <span className="tabular font-semibold">{row.value.toFixed(0)}</span>
              <span
                className="col-span-2 mt-1.5 block h-3 rounded-r-[3px]"
                style={{ width: `${(row.value / max) * 100}%`, background: row.color }}
              />
            </dd>
          </div>
        ))}
      </dl>
      <figcaption className="mt-5 text-sm text-muted">
        Energy for one year, in kBtu for each square foot. A shorter bar is better.
      </figcaption>
    </figure>
  );
}
