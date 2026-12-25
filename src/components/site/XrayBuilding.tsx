/** The systems that the pictures show. "solid" is the building with its normal walls. */
export type BuildingSystem = "solid" | "air" | "heat" | "power" | "steam";

const SYSTEMS: BuildingSystem[] = ["solid", "air", "heat", "power", "steam"];

/** The sample building. Its walls become clear and one system inside starts to glow. */
export function XrayBuilding({ system, className }: { system: BuildingSystem; className?: string }) {
  return (
    <div className={className} aria-hidden>
      {/* The dark ground in the pictures has the color of the page, and "lighten" removes the last difference. */}
      <div className="absolute inset-0 mix-blend-lighten">
        {SYSTEMS.map((name) => (
          // The files are small already, and all of them must have the same size and position.
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={name}
            src={`/landing/building-${name}.webp`}
            alt=""
            width={1120}
            height={1400}
            loading="lazy"
            decoding="async"
            className={[
              "absolute inset-0 h-full w-full object-contain transition-opacity duration-700 ease-out motion-reduce:transition-none lg:object-cover",
              // The solid building stays below the others, so the picture does not become dark during a change.
              name === "solid" || name === system ? "opacity-100" : "opacity-0",
            ].join(" ")}
          />
        ))}
      </div>
    </div>
  );
}
