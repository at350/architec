import type { ReactNode } from "react";

/** Bold and italic. Everything else, HTML tags included, stays plain text. */
function renderInline(text: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)/g).map((part, index) => {
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    if (part.length > 2 && part.startsWith("*") && part.endsWith("*")) {
      return <em key={index}>{part.slice(1, -1)}</em>;
    }
    return part;
  });
}

const HEADING = /^(#{1,6})\s+(.*)$/;
const BULLET = /^\s*[-*]\s+(.*)$/;
const NUMBERED = /^\s*(\d+)\.\s+(.*)$/;

/**
 * Shows the AI-written report. The text can contain content from an uploaded bill, so it is
 * not trusted: it becomes React elements, never HTML.
 */
export function ReportMarkdown({ markdown }: { markdown: string }) {
  const lines = markdown.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    const key = blocks.length;
    const heading = line.match(HEADING);

    if (!line.trim()) {
      index += 1;
    } else if (heading) {
      const Tag = (["h1", "h2", "h3"] as const)[Math.min(heading[1].length, 3) - 1];
      blocks.push(<Tag key={key}>{renderInline(heading[2])}</Tag>);
      index += 1;
    } else if (BULLET.test(line)) {
      const items: string[] = [];
      for (let match; index < lines.length && (match = lines[index].match(BULLET)); index += 1) {
        items.push(match[1]);
      }
      blocks.push(<ul key={key}>{items.map((item, i) => <li key={i}>{renderInline(item)}</li>)}</ul>);
    } else if (NUMBERED.test(line)) {
      const start = Number(line.match(NUMBERED)?.[1]);
      const items: string[] = [];
      for (let match; index < lines.length && (match = lines[index].match(NUMBERED)); index += 1) {
        items.push(match[2]);
      }
      blocks.push(<ol key={key} start={start}>{items.map((item, i) => <li key={i}>{renderInline(item)}</li>)}</ol>);
    } else {
      const text: ReactNode[] = [];
      for (
        ;
        index < lines.length &&
        lines[index].trim() &&
        !HEADING.test(lines[index]) &&
        !BULLET.test(lines[index]) &&
        !NUMBERED.test(lines[index]);
        index += 1
      ) {
        if (text.length > 0) {
          text.push(<br key={`br-${index}`} />);
        }
        text.push(<span key={index}>{renderInline(lines[index])}</span>);
      }
      blocks.push(<p key={key}>{text}</p>);
    }
  }

  return <div className="markdown-report mt-4">{blocks}</div>;
}
