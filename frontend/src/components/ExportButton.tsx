"use client";

import { Download, Printer } from "lucide-react";
import type { AnalyzeResponse } from "@/types/analysis";

interface ExportButtonProps {
  result: AnalyzeResponse;
}

export function ExportButton({ result }: ExportButtonProps) {
  const handleDownloadMarkdown = () => {
    const blob = new Blob([result.markdown_report], {
      type: "text/markdown;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const baseName = result.filename.replace(/\.[^.]+$/, "");
    link.href = url;
    link.download = `${baseName}-papercheck-report.md`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="no-print flex flex-wrap items-center gap-2">
      <button
        type="button"
        onClick={handleDownloadMarkdown}
        className="inline-flex items-center gap-1.5 rounded-lg border border-stone-300 bg-white px-3.5 py-2 text-xs font-medium text-stone-800 shadow-sm transition-colors hover:bg-stone-100"
      >
        <Download className="h-3.5 w-3.5" />
        Export Markdown
      </button>
      <button
        type="button"
        onClick={() => window.print()}
        className="inline-flex items-center gap-1.5 rounded-lg border border-stone-300 bg-white px-3.5 py-2 text-xs font-medium text-stone-800 shadow-sm transition-colors hover:bg-stone-100"
      >
        <Printer className="h-3.5 w-3.5" />
        Print / Save PDF
      </button>
    </div>
  );
}
