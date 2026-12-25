import { Fragment, type ReactNode } from "react";

import { parseReport, type ReportBlock } from "@/lib/report-blocks";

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

function renderBlock(block: ReportBlock): ReactNode {
  switch (block.kind) {
    case "heading": {
      // The page has the title (h1) and the name of this section (h2).
      const Tag = (["h3", "h4", "h5"] as const)[block.level - 1];
      return <Tag>{renderInline(block.text)}</Tag>;
    }
    case "bullets":
      return <ul>{block.items.map((item, i) => <li key={i}>{renderInline(item)}</li>)}</ul>;
    case "numbers":
      return <ol start={block.start}>{block.items.map((item, i) => <li key={i}>{renderInline(item)}</li>)}</ol>;
    case "table":
      return (
        <div className="my-5 overflow-x-auto" tabIndex={0} role="region" aria-label={`Table: ${block.header.join(", ")}`}>
          <table className="w-full border-collapse text-left text-[0.95rem]">
            <thead>
              <tr>
                {block.header.map((cell, i) => (
                  <th key={i} scope="col" className="border-b border-current py-2 pr-5 align-bottom">
                    {renderInline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, i) => (
                <tr key={i}>
                  {row.map((cell, column) => (
                    <td key={column} className="border-b border-black/15 py-2 pr-5 align-top">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "paragraph":
      return (
        <p>
          {block.lines.map((line, i) => (
            <Fragment key={i}>
              {i > 0 && <br />}
              {renderInline(line)}
            </Fragment>
          ))}
        </p>
      );
  }
}

/**
 * Shows the AI-written report. The text can contain content from an uploaded bill, so it is
 * not trusted: it becomes React elements, never HTML.
 */
export function ReportMarkdown({ markdown }: { markdown: string }) {
  return (
    <div className="markdown-report mt-4">
      {parseReport(markdown).map((block, i) => (
        <Fragment key={i}>{renderBlock(block)}</Fragment>
      ))}
    </div>
  );
}
