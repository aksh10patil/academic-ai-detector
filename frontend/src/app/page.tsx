"use client";

import {
  AlertCircle,
  BookOpen,
  ClipboardPaste,
  FileUp,
  Loader2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { DocumentViewer } from "@/components/DocumentViewer";
import { ExportButton } from "@/components/ExportButton";
import { FileDropzone } from "@/components/FileDropzone";
import { ScoreSummary } from "@/components/ScoreSummary";
import type {
  AnalyzeResponse,
  ChunkResult,
  ChunkStatus,
  HealthResponse,
} from "@/types/analysis";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type InputMode = "file" | "text";

function classifyClientProbability(
  probability: number,
  threshold: number
): ChunkStatus {
  if (probability >= threshold) return "review_recommended";
  if (probability >= 0.7) return "inconclusive";
  return "low_signal";
}

function buildClientMarkdownReport(result: AnalyzeResponse): string {
  const reviewChunks = result.chunks.filter(
    (c) => c.status === "review_recommended"
  );
  const inconclusiveChunks = result.chunks.filter(
    (c) => c.status === "inconclusive"
  );
  const lines = [
    "# PaperCheck Local — Pre-Submission Review Report",
    "",
    "> **Note:** This report highlights passages with strong AI-like statistical patterns for human review. It is **not** proof of authorship or misconduct.",
    "",
    "## Document Summary",
    "",
    `- **File:** \`${result.filename}\``,
    `- **Compute Device:** \`${result.device}\``,
    `- **Total Words (cleaned):** ${result.total_words.toLocaleString()}`,
    `- **Analyzed Words:** ${result.analyzed_words.toLocaleString()}`,
    `- **Flagged Words (>= ${result.threshold.toFixed(2)}):** ${result.flagged_word_percentage.toFixed(1)}%`,
    `- **Word-Weighted Average Probability:** ${result.average_probability.toFixed(3)}`,
    `- **References Stripped:** ${result.references_stripped ? "Yes" : "No"}`,
    "",
    `## Passages Recommended for Review (${reviewChunks.length})`,
    "",
  ];

  if (reviewChunks.length === 0) {
    lines.push(
      `No chunks met or exceeded the \`${result.threshold.toFixed(2)}\` review threshold.`,
      ""
    );
  } else {
    for (const chunk of reviewChunks) {
      const pct = ((chunk.ai_probability ?? 0) * 100).toFixed(1);
      const sec = chunk.section ? ` (${chunk.section})` : "";
      lines.push(
        `### Chunk #${chunk.id}${sec} — ${pct}% AI-like pattern (${chunk.word_count} words)`,
        "",
        `> ${chunk.text}`,
        ""
      );
    }
  }

  if (inconclusiveChunks.length > 0) {
    lines.push(`## Inconclusive Passages (${inconclusiveChunks.length})`, "");
    for (const chunk of inconclusiveChunks) {
      const pct = ((chunk.ai_probability ?? 0) * 100).toFixed(1);
      const sec = chunk.section ? ` [${chunk.section}]` : "";
      const excerpt =
        chunk.text.slice(0, 220).trimEnd() +
        (chunk.text.length > 220 ? "..." : "");
      lines.push(
        `- **Chunk #${chunk.id}**${sec} (${pct}%, ${chunk.word_count} words): ${excerpt}`
      );
    }
    lines.push("");
  }

  return lines.join("\n");
}

export default function HomePage() {
  const [inputMode, setInputMode] = useState<InputMode>("file");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [pastedText, setPastedText] = useState<string>("");
  const [threshold, setThreshold] = useState<number>(0.9);
  const [stripReferences, setStripReferences] = useState<boolean>(true);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [rawResult, setRawResult] = useState<AnalyzeResponse | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const fetchHealth = useCallback(async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/health`);
      if (resp.ok) {
        setHealth((await resp.json()) as HealthResponse);
      } else {
        setHealth(null);
      }
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    fetchHealth();
    const timer = setInterval(fetchHealth, 15000);
    return () => clearInterval(timer);
  }, [fetchHealth]);

  // Recalculate tier badges and flagged word % live whenever the user adjusts threshold
  const result = useMemo<AnalyzeResponse | null>(() => {
    if (!rawResult) return null;
    let flaggedWords = 0;
    const updatedChunks: ChunkResult[] = rawResult.chunks.map((chunk) => {
      if (chunk.ai_probability === null || chunk.status === "skipped") {
        return chunk;
      }
      const nextStatus = classifyClientProbability(
        chunk.ai_probability,
        threshold
      );
      if (nextStatus === "review_recommended") {
        flaggedWords += chunk.word_count;
      }
      return { ...chunk, status: nextStatus };
    });

    const flaggedPct =
      rawResult.analyzed_words > 0
        ? Math.round((flaggedWords / rawResult.analyzed_words) * 1000) / 10
        : 0;

    const updated: AnalyzeResponse = {
      ...rawResult,
      threshold,
      flagged_word_percentage: flaggedPct,
      chunks: updatedChunks,
    };
    updated.markdown_report = buildClientMarkdownReport(updated);
    return updated;
  }, [rawResult, threshold]);

  const runFileAnalysis = async (fileToAnalyze: File) => {
    setIsAnalyzing(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append("file", fileToAnalyze);
      formData.append("threshold", threshold.toFixed(2));
      formData.append("strip_references", String(stripReferences));

      const resp = await fetch(`${API_BASE}/api/analyze`, {
        method: "POST",
        body: formData,
      });

      if (!resp.ok) {
        const errBody = await resp.json().catch(() => null);
        throw new Error(
          errBody?.detail || `Server responded with status ${resp.status}`
        );
      }

      const data = (await resp.json()) as AnalyzeResponse;
      setRawResult(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to connect to local FastAPI server."
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  const runTextAnalysis = async () => {
    if (!pastedText.trim()) return;
    setIsAnalyzing(true);
    setError(null);

    try {
      const resp = await fetch(`${API_BASE}/api/analyze-text`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: pastedText,
          title: "Pasted Draft Excerpt",
          threshold: Number(threshold.toFixed(2)),
          strip_references: stripReferences,
        }),
      });

      if (!resp.ok) {
        const errBody = await resp.json().catch(() => null);
        throw new Error(
          errBody?.detail || `Server responded with status ${resp.status}`
        );
      }

      const data = (await resp.json()) as AnalyzeResponse;
      setRawResult(data);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to connect to local FastAPI server."
      );
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleAnalyze = async () => {
    if (inputMode === "file") {
      if (!selectedFile) return;
      await runFileAnalysis(selectedFile);
    } else {
      await runTextAnalysis();
    }
  };

  const handleRunDemoPaper = async () => {
    setInputMode("file");
    setError(null);
    setIsAnalyzing(true);
    try {
      const resp = await fetch("/samples/attention_2017.pdf");
      if (!resp.ok) {
        throw new Error("Could not load local demo paper PDF.");
      }
      const blob = await resp.blob();
      const demoFile = new File([blob], "attention_2017.pdf", {
        type: "application/pdf",
      });
      setSelectedFile(demoFile);
      await runFileAnalysis(demoFile);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load demo paper."
      );
      setIsAnalyzing(false);
    }
  };

  const canAnalyze =
    !isAnalyzing &&
    (inputMode === "file" ? Boolean(selectedFile) : pastedText.trim().length > 0);

  return (
    <div className="min-h-screen bg-stone-50">
      <header className="no-print border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-stone-900 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-stone-900">
                PaperCheck Local
              </h1>
              <p className="text-xs text-stone-500">
                100% Local ·{" "}
                {health?.model_id || "desklib/ai-text-detector-academic-v1.01"}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 font-medium ${
                health?.model_loaded
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : health
                    ? "border-amber-200 bg-amber-50 text-amber-800"
                    : "border-stone-200 bg-stone-100 text-stone-600"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  health?.model_loaded
                    ? "bg-emerald-500"
                    : health
                      ? "bg-amber-500"
                      : "bg-stone-400"
                }`}
              />
              {health?.model_loaded
                ? `Model Ready (${health.device})`
                : health
                  ? "Model Loading / Unavailable"
                  : "Backend Offline (@ :8000)"}
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-6 px-6 py-8">
        <section className="no-print rounded-xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="inline-flex rounded-lg bg-stone-100 p-1">
                <button
                  type="button"
                  onClick={() => {
                    setInputMode("file");
                    setError(null);
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                    inputMode === "file"
                      ? "bg-white text-stone-900 shadow-sm"
                      : "text-stone-600 hover:text-stone-900"
                  }`}
                >
                  <FileUp className="h-3.5 w-3.5" />
                  Upload File
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setInputMode("text");
                    setError(null);
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                    inputMode === "text"
                      ? "bg-white text-stone-900 shadow-sm"
                      : "text-stone-600 hover:text-stone-900"
                  }`}
                >
                  <ClipboardPaste className="h-3.5 w-3.5" />
                  Paste Text
                </button>
              </div>

              <button
                type="button"
                onClick={handleRunDemoPaper}
                disabled={isAnalyzing}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-stone-300 bg-white px-3.5 py-1.5 text-xs font-medium text-stone-700 transition-colors hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <BookOpen className="h-3.5 w-3.5" />
                Test Demo Paper (2017)
              </button>
            </div>

            {inputMode === "file" ? (
              <FileDropzone
                selectedFile={selectedFile}
                onFileSelect={(file) => {
                  setSelectedFile(file);
                  setError(null);
                }}
                disabled={isAnalyzing}
              />
            ) : (
              <div>
                <textarea
                  value={pastedText}
                  onChange={(e) => {
                    setPastedText(e.target.value);
                    setError(null);
                  }}
                  disabled={isAnalyzing}
                  rows={7}
                  placeholder="Paste an academic draft section or revised paragraph here (45+ words recommended for reliable scoring)..."
                  className="w-full rounded-xl border border-stone-300 bg-stone-50/70 p-4 text-sm text-stone-900 placeholder:text-stone-400 focus:border-stone-900 focus:bg-white focus:outline-none"
                />
                <p className="mt-1 text-right text-xs text-stone-500">
                  {pastedText.trim() ? pastedText.trim().split(/\s+/).length : 0}{" "}
                  words
                </p>
              </div>
            )}

            <div className="grid gap-6 border-t border-stone-100 pt-5 sm:grid-cols-2">
              <div>
                <div className="flex items-center justify-between text-xs font-medium text-stone-700">
                  <label htmlFor="threshold-slider">
                    AI Flagging Threshold (Default: 90% AI)
                  </label>
                  <span className="font-mono font-semibold text-stone-900">
                    {(threshold * 100).toFixed(0)}% AI ({threshold.toFixed(2)})
                  </span>
                </div>
                <input
                  id="threshold-slider"
                  type="range"
                  min={0.5}
                  max={0.99}
                  step={0.01}
                  value={threshold}
                  onChange={(e) => setThreshold(parseFloat(e.target.value))}
                  disabled={isAnalyzing}
                  className="mt-2 w-full accent-stone-900"
                />
                <p className="mt-1 text-xs text-stone-500">
                  {rawResult
                    ? "Adjusting updates passage labels below immediately."
                    : "Higher thresholds reduce false alarms on formal academic prose."}
                </p>
              </div>

              <div className="flex flex-col justify-between gap-3 sm:items-end">
                <label className="flex cursor-pointer items-center gap-2.5 text-sm text-stone-700">
                  <input
                    type="checkbox"
                    checked={stripReferences}
                    onChange={(e) => setStripReferences(e.target.checked)}
                    disabled={isAnalyzing}
                    className="h-4 w-4 rounded border-stone-300 accent-stone-900"
                  />
                  <span>Strip References / Acknowledgements</span>
                </label>

                <button
                  type="button"
                  onClick={handleAnalyze}
                  disabled={!canAnalyze}
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-stone-900 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-stone-800 disabled:cursor-not-allowed disabled:bg-stone-300"
                >
                  {isAnalyzing ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Analyzing Locally...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4" />
                      {inputMode === "file" ? "Analyze Draft" : "Analyze Text"}
                    </>
                  )}
                </button>
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <p>{error}</p>
              </div>
            )}
          </div>
        </section>

        {result && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold text-stone-900">
                  Analysis Results — {result.filename}
                </h2>
                <p className="text-xs text-stone-500">
                  Processed locally on <code>{result.device}</code>
                </p>
              </div>
              <ExportButton result={result} />
            </div>

            <ScoreSummary result={result} />
            <DocumentViewer
              chunks={result.chunks}
              threshold={result.threshold}
            />
          </div>
        )}
      </main>
    </div>
  );
}
