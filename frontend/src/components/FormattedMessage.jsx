import React from "react";

function renderInline(text) {
  const cleaned = String(text || "").replace(/<br\s*\/?>/gi, " · ");
  const parts = cleaned.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded-md bg-black/5 font-mono text-[12px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

/**
 * Cleanly formats assistant/log text so raw markdown pipes, asterisks, and <br>
 * tags never render as unformatted syntax.
 */
export default function FormattedMessage({ text }) {
  const raw = String(text || "").replace(/<br\s*\/?>/gi, "\n");
  const lines = raw.split(/\r?\n/);

  const blocks = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();
    if (!line) {
      i++;
      continue;
    }

    // Parse any residual markdown table into a clean structured card list
    if (line.startsWith("|") && line.includes("|", 1)) {
      const tableLines = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        tableLines.push(lines[i].trim());
        i++;
      }
      const rows = tableLines
        .filter((l) => !/^\|[\s:-]+\|/.test(l.replace(/\s/g, "")))
        .map((l) =>
          l
            .split("|")
            .slice(1, -1)
            .map((cell) => cell.trim())
        )
        .filter((r) => r.length > 0);

      if (rows.length >= 2) {
        const headers = rows[0];
        const bodyRows = rows.slice(1);
        blocks.push(
          <div key={`tbl-${i}`} className="my-2 space-y-2">
            {bodyRows.map((r, rIdx) => (
              <div
                key={rIdx}
                className="p-3 rounded-xl bg-white/80 border border-black/8 space-y-1 text-xs"
              >
                {r.map((cell, cIdx) => (
                  <div key={cIdx} className="flex flex-wrap gap-1.5">
                    <span className="font-semibold text-[#6B7280]">
                      {headers[cIdx] || `Field ${cIdx + 1}`}:
                    </span>
                    <span className="text-[#141519]">{renderInline(cell)}</span>
                  </div>
                ))}
              </div>
            ))}
          </div>
        );
        continue;
      }
    }

    if (line.startsWith("- ") || line.startsWith("* ")) {
      const bullets = [];
      while (
        i < lines.length &&
        (lines[i].trim().startsWith("- ") || lines[i].trim().startsWith("* "))
      ) {
        bullets.push(lines[i].trim().slice(2));
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="list-disc pl-5 space-y-1 my-1">
          {bullets.map((b, bIdx) => (
            <li key={bIdx}>{renderInline(b)}</li>
          ))}
        </ul>
      );
      continue;
    }

    if (line.startsWith("### ") || line.startsWith("## ")) {
      blocks.push(
        <div key={`h-${i}`} className="font-bold text-[14px] mt-2 mb-1">
          {renderInline(line.replace(/^#{2,3}\s+/, ""))}
        </div>
      );
      i++;
      continue;
    }

    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed">
        {renderInline(line)}
      </p>
    );
    i++;
  }

  return <div className="space-y-1.5">{blocks}</div>;
}
