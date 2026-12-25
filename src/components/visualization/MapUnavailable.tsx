/** Covers a map that did not load. The free map service does not guarantee that it is always available. */
export function MapUnavailable() {
  return (
    <div
      role="status"
      className="absolute inset-0 flex items-center justify-center bg-page px-6 text-center text-body"
    >
      The map is not available now. Your audit does not need it, so you can continue.
    </div>
  );
}
