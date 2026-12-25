import { deflateSync } from "node:zlib";

const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
const KWH = [138517, 124003, 126953, 132606, 148862, 160459, 187260, 170700, 155350, 125640, 134312, 135246];
const THERMS = [2152, 1847, 1469, 689, 392, 105, 149, 159, 276, 814, 1261, 2283];

/** The total of all bills, to compare with the results page. */
export const YEAR_COST =
  KWH.reduce((sum, kwh) => sum + kwh * 0.11, 0) + THERMS.reduce((sum, therms) => sum + therms * 0.95, 0);

function ascii85(data: Buffer) {
  let text = "";
  for (let start = 0; start < data.length; start += 4) {
    const chunk = data.subarray(start, start + 4);
    let value = Buffer.concat([chunk, Buffer.alloc(4 - chunk.length)]).readUInt32BE();
    const digits = new Array<string>(5);
    for (let place = 4; place >= 0; place -= 1) {
      digits[place] = String.fromCharCode(33 + (value % 85));
      value = Math.floor(value / 85);
    }
    const isZero = chunk.length === 4 && chunk.every((byte) => byte === 0);
    text += isZero ? "z" : digits.slice(0, chunk.length + 1).join("");
  }
  return `${text}~>`;
}

function billPdf(month: string, kwh: number, therms: number) {
  const electric = kwh * 0.11;
  const gas = therms * 0.95;
  const lines = [
    "Utility Statement", "100 Example Street", "Billing Month", month, "Usage (kWh)", String(kwh),
    "Peak Demand (kW)", String(Math.round(kwh / 500)), "Electric Total ($)", electric.toFixed(2),
    "Gas Usage (Therms)", String(therms), "Gas Total ($)", gas.toFixed(2),
    `Total Charges: $${(electric + gas).toFixed(2)}`,
  ];
  const text = lines.map((line) => `(${line.replace(/[\\()]/g, "\\$&")}) Tj`).join("\n");
  const stream = ascii85(deflateSync(Buffer.from(text, "latin1")));
  return Buffer.from(
    `%PDF-1.4\n1 0 obj\n<< /Filter [/ASCII85Decode /FlateDecode] >>\nstream\n${stream}endstream\nendobj\n%%EOF`,
    "latin1",
  );
}

/** One PDF bill for each month of 2025, in the layout that the backend reads without AI. */
export function yearOfBills() {
  return MONTHS.map((month, index) => ({
    name: `bill_${month.toLowerCase()}_2025.pdf`,
    mimeType: "application/pdf",
    buffer: billPdf(month, KWH[index], THERMS[index]),
  }));
}
