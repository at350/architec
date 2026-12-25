/** Covers a map that did not load. The free map service does not guarantee that it is always available. */
export function MapUnavailable() {
  return (
    <div
      role="status"
      className="absolute inset-0 flex items-center justify-center bg-[rgba(240,244,248,0.92)] px-6 text-center text-sm text-[var(--text-secondary)]"
    >
      The map is not available now. Your audit does not need it, so you can continue.
    </div>
  );
}
