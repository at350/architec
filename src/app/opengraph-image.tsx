import { ImageResponse } from "next/og";

export const alt = "Architec: free building energy audits";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function Image() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 80,
          background: "#12181b",
          color: "#ffffff",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 24, fontSize: 44 }}>
          <svg width="88" height="88" viewBox="0 0 32 32">
            <g fill="#12181b" strokeWidth="2" strokeLinejoin="round">
              <path d="M16 14l10 5-10 5-10-5z" stroke="#e6eced" />
              <path d="M16 10.5l10 5-10 5-10-5z" stroke="#e6eced" />
              <path d="M16 7l10 5-10 5-10-5z" stroke="#ff5b1f" />
            </g>
          </svg>
          Architec
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 88, lineHeight: 1.05 }}>Find where your building loses energy.</div>
          <div style={{ marginTop: 32, fontSize: 38, color: "#aab6ba" }}>
            A free energy audit from 12 months of utility bills.
          </div>
        </div>
      </div>
    ),
    size,
  );
}
