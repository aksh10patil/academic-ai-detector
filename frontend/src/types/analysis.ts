export type ChunkStatus =
  | "low_signal"
  | "inconclusive"
  | "review_recommended"
  | "skipped";

export interface ChunkResult {
  id: number;
  text: string;
  word_count: number;
  ai_probability: number | null;
  status: ChunkStatus;
  section?: string | null;
}

export interface AnalyzeResponse {
  filename: string;
  device: string;
  total_words: number;
  analyzed_words: number;
  flagged_word_percentage: number;
  average_probability: number;
  threshold: number;
  references_stripped: boolean;
  chunks: ChunkResult[];
  markdown_report: string;
}

export interface HealthResponse {
  status: string;
  model_loaded: boolean;
  model_id: string;
  device: string;
  error?: string | null;
}
