"use client";

import { AlertTriangle, CheckCircle2, Cpu, Info } from "lucide-react";
import type { AnalyzeResponse } from "@/types/analysis";

interface ScoreSummaryProps {
  result: AnalyzeResponse;
}

export function ScoreSummary({ result }: ScoreSummaryProps) {
  const reviewCount = result.chunks.filter(
    (c) => c.status === "review_recommended"
  ).length;
  const inconclusiveCount = result.chunks.filter(
    (c) => c.status === "inconclusive"
  ).length;
  const lowSignalCount = result.chunks.filter(
    (c) => c.status === "low_signal"
  ).length;
  const skippedCount = result.chunks.filter(
    (c) => c.status === "skipped"
  ).length;

  const isClean = result.flagged_word_percentage < 5;
  const avgPct = result.average_probability * 100;

  let verdictTitle = "Likely Human-Written";
  let verdictSubtitle = "No passages crossed the high-confidence AI threshold.";
  let verdictStyle = "border-emerald-200 bg-emerald-50 text-emerald-900";

  if (result.flagged_word_percentage >= 40) {
    verdictTitle = "Most Likely AI-Generated";
    verdictSubtitle = `${result.flagged_word_percentage.toFixed(1)}% of analyzed words show strong AI writing patterns.`;
    verdictStyle = "border-rose-200 bg-rose-50 text-rose-900";
  } else if (result.flagged_word_percentage >= 15) {
    verdictTitle = "Mixed / Partially AI-Like";
    verdictSubtitle = `${result.flagged_word_percentage.toFixed(1)}% of analyzed words look strongly AI-written.`;
    verdictStyle = "border-amber-200 bg-amber-50 text-amber-900";
  } else if (result.flagged_word_percentage > 0) {
    verdictTitle = "Mostly Human-Written";
    verdictSubtitle = `Only ${result.flagged_word_percentage.toFixed(1)}% of analyzed words were flagged for review.`;
    verdictStyle = "border-emerald-200 bg-emerald-50 text-emerald-900";
  }

  return (
    <section className="space-y-4">
      <div className={`rounded-xl border px-5 py-4 ${verdictStyle}`}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider opacity-75">
              Overall Verdict
            </p>
            <h3 className="text-lg font-semibold">{verdictTitle}</h3>
            <p className="text-xs opacity-90">{verdictSubtitle}</p>
          </div>
          <div className="text-right">
            <p className="text-xs uppercase tracking-wider opacity-75">
              Overall AI Score
            </p>
            <p className="text-2xl font-bold">{avgPct.toFixed(1)}% AI</p>
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-stone-500">
            <span>AI-Flagged Text</span>
            {isClean ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            ) : (
              <AlertTriangle className="h-4 w-4 text-rose-600" />
            )}
          </div>
          <p className="mt-2 text-3xl font-semibold tracking-tight text-stone-900">
            {result.flagged_word_percentage.toFixed(1)}%
          </p>
          <p className="mt-1 text-xs text-stone-500">
            Words scoring &ge; {(result.threshold * 100).toFixed(0)}% AI
          </p>
        </div>

        <div className="rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
          <span className="text-xs font-medium uppercase tracking-wider text-stone-500">
            Words Checked
          </span>
          <p className="mt-2 text-3xl font-semibold tracking-tight text-stone-900">
            {result.analyzed_words.toLocaleString()}
          </p>
          <p className="mt-1 text-xs text-stone-500">
            of {result.total_words.toLocaleString()} cleaned words
            {result.references_stripped ? " (refs stripped)" : ""}
          </p>
        </div>

        <div className="rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
          <span className="text-xs font-medium uppercase tracking-wider text-stone-500">
            Avg. AI Percentage
          </span>
          <p className="mt-2 text-3xl font-semibold tracking-tight text-stone-900">
            {avgPct.toFixed(1)}%
          </p>
          <p className="mt-1 text-xs text-stone-500">
            Across {result.chunks.length - skippedCount} scored passages
          </p>
        </div>

        <div className="rounded-xl border border-stone-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-stone-500">
            <span>Passage Breakdown</span>
            <Cpu className="h-4 w-4 text-stone-400" />
          </div>
          <div className="mt-2 space-y-1 text-xs text-stone-700">
            <div className="flex justify-between">
              <span className="font-medium text-rose-700">Most Likely AI</span>
              <span className="font-semibold">{reviewCount}</span>
            </div>
            <div className="flex justify-between">
              <span className="font-medium text-amber-700">
                Uncertain / Mixed
              </span>
              <span className="font-semibold">{inconclusiveCount}</span>
            </div>
            <div className="flex justify-between">
              <span className="font-medium text-emerald-700">Likely Human</span>
              <span className="font-semibold">{lowSignalCount}</span>
            </div>
            {skippedCount > 0 && (
              <div className="flex justify-between text-stone-400">
                <span>Too Short (&lt;45w)</span>
                <span>{skippedCount}</span>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-start gap-2.5 rounded-xl border border-stone-200 bg-stone-100/80 px-4 py-3 text-xs text-stone-700">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-stone-500" />
        <p>
          <strong>Pre-submission review aid only:</strong> A high score
          indicates strong statistical similarity to AI-generated academic
          prose—worth reviewing for overly formulaic phrasing—not proof of
          authorship or misconduct.
        </p>
      </div>
    </section>
  );
}
