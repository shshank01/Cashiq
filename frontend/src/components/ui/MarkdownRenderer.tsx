import React from 'react';

interface MarkdownRendererProps {
  content: string;
  className?: string;
}

export function MarkdownRenderer({ content, className = '' }: MarkdownRendererProps) {
  if (!content) return null;

  // Helper to format inline elements: bold, italic, code
  const formatInline = (text: string): React.ReactNode[] => {
    // Split by inline code, bold, italic
    const parts: React.ReactNode[] = [];
    let remaining = text;
    let keyIdx = 0;

    // Regex for bold (**text**), italic (*text*), inline code (`code`)
    const regex = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
    let match: RegExpExecArray | null;
    let lastIndex = 0;

    while ((match = regex.exec(remaining)) !== null) {
      if (match.index > lastIndex) {
        parts.push(remaining.substring(lastIndex, match.index));
      }
      const raw = match[0];
      if (raw.startsWith('**') && raw.endsWith('**')) {
        parts.push(
          <strong key={keyIdx++} className="font-semibold text-stone-900">
            {raw.slice(2, -2)}
          </strong>
        );
      } else if (raw.startsWith('*') && raw.endsWith('*')) {
        parts.push(
          <em key={keyIdx++} className="italic text-stone-700">
            {raw.slice(1, -1)}
          </em>
        );
      } else if (raw.startsWith('`') && raw.endsWith('`')) {
        parts.push(
          <code key={keyIdx++} className="px-1.5 py-0.5 bg-stone-200/70 text-stone-900 rounded font-mono text-xs">
            {raw.slice(1, -1)}
          </code>
        );
      }
      lastIndex = regex.lastIndex;
    }

    if (lastIndex < remaining.length) {
      parts.push(remaining.substring(lastIndex));
    }

    return parts.length > 0 ? parts : [text];
  };

  // Split into lines and group into blocks
  const lines = content.split('\n');
  const elements: React.ReactNode[] = [];
  let inCodeBlock = false;
  let codeBlockLines: string[] = [];
  let inTable = false;
  let tableRows: string[][] = [];

  const flushTable = (idx: number) => {
    if (tableRows.length > 0) {
      const header = tableRows[0];
      const rows = tableRows.slice(1).filter(r => !r.every(c => c.match(/^[-:]+$/)));
      elements.push(
        <div key={`table-${idx}`} className="my-3 overflow-x-auto rounded-lg border border-stone-200">
          <table className="min-w-full divide-y divide-stone-200 text-xs">
            <thead className="bg-stone-100">
              <tr>
                {header.map((col, cIdx) => (
                  <th key={cIdx} className="px-3 py-2 text-left font-semibold text-stone-800">
                    {col.trim()}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-200 bg-white">
              {rows.map((r, rIdx) => (
                <tr key={rIdx} className={rIdx % 2 === 0 ? 'bg-white' : 'bg-stone-50/50'}>
                  {r.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-1.5 text-stone-700">
                      {formatInline(cell.trim())}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      tableRows = [];
      inTable = false;
    }
  };

  lines.forEach((line, i) => {
    // Code block check
    if (line.trim().startsWith('```')) {
      if (inCodeBlock) {
        elements.push(
          <pre key={`code-${i}`} className="my-2.5 p-3 bg-stone-900 text-stone-100 rounded-lg text-xs font-mono overflow-x-auto">
            <code>{codeBlockLines.join('\n')}</code>
          </pre>
        );
        codeBlockLines = [];
        inCodeBlock = false;
      } else {
        flushTable(i);
        inCodeBlock = true;
      }
      return;
    }

    if (inCodeBlock) {
      codeBlockLines.push(line);
      return;
    }

    // Markdown Table Check
    if (line.trim().startsWith('|') && line.trim().endsWith('|')) {
      inTable = true;
      const cells = line.split('|').slice(1, -1);
      tableRows.push(cells);
      return;
    } else if (inTable) {
      flushTable(i);
    }

    const trimmed = line.trim();

    // Headers
    if (trimmed.startsWith('### ')) {
      elements.push(
        <h4 key={`h4-${i}`} className="text-sm font-bold text-stone-900 mt-3 mb-1">
          {formatInline(trimmed.slice(4))}
        </h4>
      );
    } else if (trimmed.startsWith('## ')) {
      elements.push(
        <h3 key={`h3-${i}`} className="text-base font-bold text-stone-900 mt-3.5 mb-1.5">
          {formatInline(trimmed.slice(3))}
        </h3>
      );
    } else if (trimmed.startsWith('# ')) {
      elements.push(
        <h2 key={`h2-${i}`} className="text-lg font-bold text-stone-900 mt-4 mb-2">
          {formatInline(trimmed.slice(2))}
        </h2>
      );
    }
    // Blockquote
    else if (trimmed.startsWith('> ')) {
      elements.push(
        <blockquote key={`bq-${i}`} className="pl-3 border-l-2 border-teal-500 text-stone-600 my-1.5 italic text-xs">
          {formatInline(trimmed.slice(2))}
        </blockquote>
      );
    }
    // Bullet list
    else if (trimmed.startsWith('• ') || trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      elements.push(
        <div key={`li-${i}`} className="flex items-start gap-2 my-1 pl-1">
          <span className="text-teal-600 font-bold shrink-0 leading-normal">•</span>
          <span className="flex-1 text-stone-800 leading-relaxed">{formatInline(trimmed.slice(2))}</span>
        </div>
      );
    }
    // Numbered list
    else if (/^\d+\.\s/.test(trimmed)) {
      const match = trimmed.match(/^(\d+)\.\s(.*)$/);
      if (match) {
        elements.push(
          <div key={`ol-${i}`} className="flex items-start gap-2 my-1 pl-1">
            <span className="text-stone-500 font-medium shrink-0 text-xs w-4">{match[1]}.</span>
            <span className="flex-1 text-stone-800 leading-relaxed">{formatInline(match[2])}</span>
          </div>
        );
      }
    }
    // Empty line
    else if (!trimmed) {
      elements.push(<div key={`sp-${i}`} className="h-2" />);
    }
    // Paragraph
    else {
      elements.push(
        <p key={`p-${i}`} className="my-1 text-stone-800 leading-relaxed">
          {formatInline(line)}
        </p>
      );
    }
  });

  if (inTable) {
    flushTable(lines.length);
  }

  return <div className={`space-y-0.5 ${className}`}>{elements}</div>;
}

export default MarkdownRenderer;
