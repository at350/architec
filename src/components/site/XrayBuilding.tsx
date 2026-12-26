/** The systems that the pictures show. "solid" is the building with its normal walls. */
export type BuildingSystem = "solid" | "air" | "heat" | "power" | "steam";

const SYSTEMS: BuildingSystem[] = ["solid", "air", "heat", "power", "steam"];

/** What the orange parts are. */
const LABELS: Record<BuildingSystem, string> = {
  solid: "Illustration of a typical building",
  air: "Air ducts",
  heat: "Boilers and flues",
  power: "Large electrical equipment",
  steam: "Steam pipes and radiators",
};

/** An example building. Its walls become clear and one system inside starts to glow. */
export function XrayBuilding({ system, className }: { system: BuildingSystem; className?: string }) {
  return (
    <div className={className} aria-hidden>
      {/* The dark ground in the pictures has the color of the page, and "lighten" removes the last difference. */}
      <div className="absolute inset-x-0 bottom-14 top-0 mix-blend-lighten">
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
      <p className="absolute inset-x-0 bottom-9 text-center text-sm text-white/80 lg:bottom-6">
        {system !== "solid" && <span className="mr-2 inline-block size-2.5 rounded-full bg-heat" />}
        {LABELS[system]}
      </p>
    </div>
  );
}
