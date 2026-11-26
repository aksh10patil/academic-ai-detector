"""Local calibration and sanity-check benchmark for PaperCheck Local.

Usage:
    python eval/benchmark.py --human-dir ./data/human_pre2022 --ai-dir ./data/ai_samples
"""

import argparse
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.chunker import aggregate_chunk_probabilities, build_scoring_plan  # noqa: E402
from app.cleaner import clean_document  # noqa: E402
from app.detector import AcademicDetector, classify_probability  # noqa: E402
from app.parser import SUPPORTED_EXTENSIONS, parse_document  # noqa: E402


def evaluate_directory(
    directory: Path,
    detector: AcademicDetector,
    threshold: float,
    strip_references: bool,
) -> list[dict]:
    results = []
    files = sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    for file_path in files:
        raw_text = parse_document(file_path.read_bytes(), file_path.name)
        cleaned, _ = clean_document(raw_text, strip_references=strip_references)
        plan = build_scoring_plan(cleaned)
        analyzable = [c for c in plan.chunks if not c.is_skipped]
        if not analyzable:
            continue

        window_probs = detector.predict_probabilities([w.text for w in plan.windows])
        prob_by_id = aggregate_chunk_probabilities(plan, window_probs)
        analyzed_words = sum(c.word_count for c in analyzable)
        flagged_words = sum(
            c.word_count
            for c in analyzable
            if classify_probability(prob_by_id[c.id], threshold=threshold)
            == "review_recommended"
        )
        flagged_pct = (flagged_words / analyzed_words) * 100 if analyzed_words else 0.0
        results.append(
            {
                "file": file_path.name,
                "analyzed_words": analyzed_words,
                "flagged_pct": flagged_pct,
            }
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="PaperCheck Local sanity-check benchmark")
    parser.add_argument("--human-dir", type=Path, help="Directory of pre-2022 human papers")
    parser.add_argument("--ai-dir", type=Path, help="Directory of AI-generated academic drafts")
    parser.add_argument("--threshold", type=float, default=0.90)
    parser.add_argument("--no-strip-references", action="store_true")
    args = parser.parse_args()

    if not args.human_dir and not args.ai_dir:
        parser.error("Provide at least one of --human-dir or --ai-dir.")

    detector = AcademicDetector()
    print(f"Loading {detector.model_id} on {detector.device}...")
    detector.load()

    for label, target_dir in [("Human (pre-2022)", args.human_dir), ("AI Samples", args.ai_dir)]:
        if not target_dir:
            continue
        if not target_dir.is_dir():
            print(f"[WARN] Directory not found: {target_dir}")
            continue
        rows = evaluate_directory(
            target_dir,
            detector,
            threshold=args.threshold,
            strip_references=not args.no_strip_references,
        )
        print(f"\n=== {label} ({len(rows)} files @ threshold {args.threshold:.2f}) ===")
        for row in rows:
            print(
                f"  {row['file']:<40} {row['analyzed_words']:>6} words | "
                f"{row['flagged_pct']:>5.1f}% flagged"
            )
        if rows:
            avg_flagged = sum(r["flagged_pct"] for r in rows) / len(rows)
            print(f"  Mean flagged word %: {avg_flagged:.2f}%")


if __name__ == "__main__":
    main()
