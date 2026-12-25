const STATES: Record<string, string> = {
  AL: "Alabama", AK: "Alaska", AZ: "Arizona", AR: "Arkansas", CA: "California", CO: "Colorado",
  CT: "Connecticut", DE: "Delaware", DC: "District of Columbia", FL: "Florida", GA: "Georgia", HI: "Hawaii",
  ID: "Idaho", IL: "Illinois", IN: "Indiana", IA: "Iowa", KS: "Kansas", KY: "Kentucky", LA: "Louisiana",
  ME: "Maine", MD: "Maryland", MA: "Massachusetts", MI: "Michigan", MN: "Minnesota", MS: "Mississippi",
  MO: "Missouri", MT: "Montana", NE: "Nebraska", NV: "Nevada", NH: "New Hampshire", NJ: "New Jersey",
  NM: "New Mexico", NY: "New York", NC: "North Carolina", ND: "North Dakota", OH: "Ohio", OK: "Oklahoma",
  OR: "Oregon", PA: "Pennsylvania", RI: "Rhode Island", SC: "South Carolina", SD: "South Dakota",
  TN: "Tennessee", TX: "Texas", UT: "Utah", VT: "Vermont", VA: "Virginia", WA: "Washington",
  WV: "West Virginia", WI: "Wisconsin", WY: "Wyoming",
};

export interface RebateLink {
  state: string;
  url: string;
}

/** The DSIRE list of rebates and incentives for the state in the address, or null if there is no state. */
export function rebateLink(address: string): RebateLink | null {
  // The state is near the end. A street or a city can have the name of a different state.
  const parts = address.split(",").map((part) => part.replace(/\s+\d{5}(-\d{4})?$/, "").trim());
  // The first part is the street or the name of the building, never the state.
  for (const part of parts.slice(1).reverse()) {
    const match = Object.entries(STATES).find(
      ([code, name]) => part === code || part.toLowerCase() === name.toLowerCase(),
    );
    if (match) {
      const [code, state] = match;
      return { state, url: `https://programs.dsireusa.org/system/program/${code}` };
    }
  }
  return null;
}
