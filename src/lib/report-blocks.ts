export type ReportBlock =
  /** The level is the depth in the report: a heading is at most one level below the heading that contains it. */
  | { kind: "heading"; level: 1 | 2 | 3; text: string }
  | { kind: "bullets"; items: string[] }
  | { kind: "numbers"; start: number; items: string[] }
  | { kind: "table"; header: string[]; rows: string[][] }
  | { kind: "paragraph"; lines: string[] };

const HEADING = /^(#{1,6})\s+(.*)$/;
const BULLET = /^\s*[-*]\s+(.*)$/;
const NUMBERED = /^\s*(\d+)\.\s+(.*)$/;
const RULE = /^\s*([-*_])(\s*\1){2,}\s*$/;
const TABLE_DIVIDER = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;

function tableCells(line: string) {
  return line
    .trim()
    .replace(/^\||(?<!\\)\|$/g, "")
    .split(/(?<!\\)\|/)
    .map((cell) => cell.trim().replaceAll("\\|", "|"));
}

function startsTable(lines: string[], index: number) {
  const next = lines[index + 1];
  return (
    lines[index].includes("|") &&
    next !== undefined &&
    next.includes("|") &&
    TABLE_DIVIDER.test(next) &&
    tableCells(lines[index]).length === tableCells(next).length
  );
}

/** Divides the report text into the parts that the page can show. Unknown syntax stays plain text. */
export function parseReport(markdown: string): ReportBlock[] {
  const lines = markdown.split(/\r?\n/);
  const blocks: ReportBlock[] = [];
  // The number of "#" characters of each heading that contains the current line.
  const openHeadings: number[] = [];
  let index = 0;

  function takeItems(pattern: RegExp, group: number) {
    const items: string[] = [];
    for (let match; index < lines.length && !RULE.test(lines[index]) && (match = lines[index].match(pattern)); index += 1) {
      items.push(match[group]);
    }
    return items;
  }

  while (index < lines.length) {
    const line = lines[index];
    const heading = line.match(HEADING);

    if (!line.trim() || RULE.test(line)) {
      index += 1;
    } else if (heading) {
      while (openHeadings.length > 0 && openHeadings[openHeadings.length - 1] >= heading[1].length) {
        openHeadings.pop();
      }
      openHeadings.push(heading[1].length);
      blocks.push({ kind: "heading", level: Math.min(openHeadings.length, 3) as 1 | 2 | 3, text: heading[2] });
      index += 1;
    } else if (BULLET.test(line)) {
      blocks.push({ kind: "bullets", items: takeItems(BULLET, 1) });
    } else if (NUMBERED.test(line)) {
      blocks.push({ kind: "numbers", start: Number(line.match(NUMBERED)?.[1]), items: takeItems(NUMBERED, 2) });
    } else if (startsTable(lines, index)) {
      const header = tableCells(line);
      const rows: string[][] = [];
      for (index += 2; index < lines.length && lines[index].includes("|"); index += 1) {
        const cells = tableCells(lines[index]);
        rows.push(header.map((_, column) => cells[column] ?? ""));
      }
      blocks.push({ kind: "table", header, rows });
    } else {
      const text: string[] = [];
      do {
        text.push(lines[index]);
        index += 1;
      } while (
        index < lines.length &&
        lines[index].trim() &&
        !HEADING.test(lines[index]) &&
        !BULLET.test(lines[index]) &&
        !NUMBERED.test(lines[index]) &&
        !RULE.test(lines[index]) &&
        !startsTable(lines, index)
      );
      blocks.push({ kind: "paragraph", lines: text });
    }
  }
  return blocks;
}
