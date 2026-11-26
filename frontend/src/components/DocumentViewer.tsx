"use client";

import { useState } from "react";
import type { ChunkResult, ChunkStatus } from "@/types/analysis";

interface DocumentViewerProps {
  chunks: ChunkResult[];
  threshold: number;
}

type FilterOption = "all" | ChunkStatus;

const STATUS_STYLES: Record<
  ChunkStatus,
  { border: string; badge: string; label: string }
> = {
  review_recommended: {
    border: "border-l-4 border-l-rose-500 border-rose-200 bg-rose-50/50",
    badge: "bg-rose-100 text-rose-800 border-rose-200",
    label: "Most Likely AI",
  },
  inconclusive: {
    border: "border-l-4 border-l-amber-400 border-amber-200 bg-amber-50/40",
    badge: "bg-amber-100 text-amber-800 border-amber-200",
    label: "Uncertain / Mixed",
  },
  low_signal: {
    border: "border-l-4 border-l-emerald-500 border-stone-200 bg-white",
    badge: "bg-emerald-50 text-emerald-800 border-emerald-200",
    label: "Likely Human",
  },
  skipped: {
    border: "border-dashed border-stone-300 bg-stone-50",
    badge: "bg-stone-200 text-stone-600 border-stone-300",
    label: "Too Short (<45 words)",
  },
};

export function DocumentViewer({ chunks, threshold }: DocumentViewerProps) {
  const [filter, setFilter] = useState<FilterOption>("all");

  const filtered =
    filter === "all" ? chunks : chunks.filter((c) => c.status === filter);

  const tabs: { key: FilterOption; label: string }[] = [
    { key: "all", label: `All (${chunks.length})` },
    {
      key: "review_recommended",
      label: `Most Likely AI (${chunks.filter((c) => c.status === "review_recommended").length})`,
    },
    {
      key: "inconclusive",
      label: `Uncertain (${chunks.filter((c) => c.status === "inconclusive").length})`,
    },
    {
      key: "low_signal",
      label: `Likely Human (${chunks.filter((c) => c.status === "low_signal").length})`,
    },
  ];

  return (
    <section className="rounded-xl border border-stone-200 bg-white p-6 shadow-sm">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-stone-100 pb-4">
        <div>
          <h2 className="text-base font-semibold text-stone-900">
            Passage-by-Passage Review
          </h2>
          <p className="text-xs text-stone-500">
            Sentence-aware 220–300 word windows · Review threshold:{" "}
            {threshold.toFixed(2)}
          </p>
        </div>

        <div className="no-print flex flex-wrap gap-1.5">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setFilter(tab.key)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                filter === tab.key
                  ? "bg-stone-900 text-white"
                  : "bg-stone-100 text-stone-600 hover:bg-stone-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="py-8 text-center text-sm text-stone-500">
          No chunks match the selected filter.
        </p>
      ) : (
        <div className="space-y-4">
          {filtered.map((chunk) => {
            const style = STATUS_STYLES[chunk.status];
            return (
              <article
                key={chunk.id}
                className={`rounded-lg border p-4 transition-colors ${style.border}`}
              >
                <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-stone-500">
                      Chunk #{chunk.id}
                    </span>
                    {chunk.section && (
                      <>
                        <span className="text-xs text-stone-400">·</span>
                        <span className="rounded bg-stone-100 px-2 py-0.5 text-xs font-medium text-stone-600">
                          {chunk.section}
                        </span>
                      </>
                    )}
                    <span className="text-xs text-stone-400">·</span>
                    <span className="text-xs text-stone-500">
                      {chunk.word_count} words
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {chunk.ai_probability !== null && (
                      <span className="font-mono text-xs font-semibold text-stone-700">
                        {(chunk.ai_probability * 100).toFixed(1)}% AI
                      </span>
                    )}
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${style.badge}`}
                    >
                      {style.label}
                    </span>
                  </div>
                </div>
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-stone-800">
                  {chunk.text}
                </p>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
