import { Fragment, type ReactNode } from "react";

const listItem = /^(?:([-*•])|(\d+)\.)[ \t]+(\S.*)$/;
const heading = /^#{1,3}[ \t]+(\S.*)$/;
const separator = /^(?:---|\*\*\*)$/;
const tableDivider = /^:?-{3,}:?$/;
const continuation = /^[ \t]+(\S.*)$/;
const listClassName = "list-outside space-y-1 pl-5";

function renderInline(text: string): ReactNode {
  const parts: ReactNode[] = [];
  let end = 0;

  // [texto](url) → texto; `código` → código; **negrita** → <strong>.
  for (const match of text.matchAll(/!?\[([^\]\n]*)\]\([^\n]*?\)|`([^`\n]+)`|\*\*([^*\n]+)\*\*/g)) {
    parts.push(text.slice(end, match.index));
    parts.push(match[3] === undefined ? (match[1] ?? match[2]) : (
      <strong key={match.index} className="font-semibold">{match[3]}</strong>
    ));
    end = match.index + match[0].length;
  }

  parts.push(text.slice(end));
  return parts;
}

function isTableRow(line: string) {
  return line.length > 1 && line.startsWith("|") && line.endsWith("|");
}

export function AssistantText({ text }: { text: string }) {
  const lines = text.split(/\r\n?|\n/);
  const blocks: ReactNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const start = index;
    const line = lines[index].trim();
    const title = line.match(heading);
    const item = line.match(listItem);

    if (!line || separator.test(line)) {
      index++;
    } else if (title) {
      blocks.push(<p key={start}><strong className="font-semibold">{renderInline(title[1])}</strong></p>);
      index++;
    } else if (isTableRow(line)) {
      const rows: ReactNode[] = [];
      index++;

      while (index < lines.length && isTableRow(lines[index].trim())) {
        const cells = lines[index].trim().slice(1, -1).split("|").map((cell) => cell.trim()).filter(Boolean);
        if (cells.length && !cells.every((cell) => tableDivider.test(cell))) {
          rows.push(
            <li key={index}>
              {cells.map((cell, cellIndex) => (
                <Fragment key={cellIndex}>
                  {cellIndex > 0 && " · "}
                  {renderInline(cell)}
                </Fragment>
              ))}
            </li>
          );
        }
        index++;
      }

      if (rows.length) {
        blocks.push(<ul key={start} className={`${listClassName} list-disc`}>{rows}</ul>);
      }
    } else if (item) {
      const ordered = item[2] !== undefined;
      const items: ReactNode[] = [];
      let nextItem: RegExpMatchArray | null = item;

      while (nextItem && (nextItem[2] !== undefined) === ordered) {
        const itemIndex = index++;
        const details: string[] = [];

        while (index < lines.length) {
          const detail = lines[index].match(continuation);
          if (!detail || listItem.test(detail[1]) || separator.test(detail[1].trim())) break;
          details.push(detail[1]);
          index++;
        }

        items.push(
          <li key={itemIndex}>
            {renderInline(nextItem[3])}
            {details.length > 0 && (
              <div className="whitespace-pre-wrap text-secondary">{renderInline(details.join("\n"))}</div>
            )}
          </li>
        );

        while (index < lines.length && !lines[index].trim()) index++;
        nextItem = lines[index]?.trim().match(listItem) ?? null;
      }

      blocks.push(ordered ? (
        <ol key={start} start={Number(item[2])} className={`${listClassName} list-decimal`}>{items}</ol>
      ) : (
        <ul key={start} className={`${listClassName} list-disc`}>{items}</ul>
      ));
    } else {
      index++;
      while (index < lines.length) {
        const next = lines[index].trim();
        if (!next || separator.test(next) || heading.test(next) || listItem.test(next) || isTableRow(next)) break;
        index++;
      }
      blocks.push(
        <p key={start} className="whitespace-pre-wrap">{renderInline(lines.slice(start, index).join("\n"))}</p>
      );
    }
  }

  return <div className="min-w-0 space-y-2 break-words text-sm text-copy [overflow-wrap:anywhere]">{blocks}</div>;
}
