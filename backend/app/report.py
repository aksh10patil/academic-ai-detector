"""Markdown report generator for PaperCheck Local."""

from datetime import datetime, timezone
from .schemas import AnalyzeResponse


def generate_markdown_report(result: AnalyzeResponse) -> str:
    """Generate a local, exportable Markdown pre-submission review report."""
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    review_chunks = [c for c in result.chunks if c.status == "review_recommended"]
    inconclusive_chunks = [c for c in result.chunks if c.status == "inconclusive"]

    lines = [
        "# PaperCheck Local — Pre-Submission Review Report",
        "",
        "> **Note:** This report highlights passages with strong AI-like statistical patterns for human review. "
        "It is **not** proof of authorship or misconduct.",
        "",
        "## Document Summary",
        "",
        f"- **File:** `{result.filename}`",
        f"- **Generated:** {timestamp}",
        f"- **Compute Device:** `{result.device}`",
        f"- **Total Words (cleaned):** {result.total_words:,}",
        f"- **Analyzed Words:** {result.analyzed_words:,}",
        f"- **Flagged Words (>= {result.threshold:.2f}):** {result.flagged_word_percentage:.1f}%",
        f"- **Word-Weighted Average Probability:** {result.average_probability:.3f}",
        f"- **References Stripped:** {'Yes' if result.references_stripped else 'No'}",
        "",
    ]

    if review_chunks:
        lines.extend(
            [
                f"## Passages Recommended for Review ({len(review_chunks)})",
                "",
            ]
        )
        for chunk in review_chunks:
            prob_pct = (chunk.ai_probability or 0.0) * 100
            sec = f" ({chunk.section})" if chunk.section else ""
            lines.extend(
                [
                    f"### Chunk #{chunk.id}{sec} — {prob_pct:.1f}% AI-like pattern ({chunk.word_count} words)",
                    "",
                    f"> {chunk.text}",
                    "",
                ]
            )
    else:
        lines.extend(
            [
                "## Passages Recommended for Review (0)",
                "",
                f"No chunks met or exceeded the `{result.threshold:.2f}` review threshold.",
                "",
            ]
        )

    if inconclusive_chunks:
        lines.extend(
            [
                f"## Inconclusive Passages ({len(inconclusive_chunks)})",
                "",
                "These passages scored between `0.70` and the review threshold. "
                "They often reflect formal, repetitive, or lightly edited academic prose.",
                "",
            ]
        )
        for chunk in inconclusive_chunks:
            prob_pct = (chunk.ai_probability or 0.0) * 100
            sec = f" [{chunk.section}]" if chunk.section else ""
            excerpt = chunk.text[:220].rstrip() + ("..." if len(chunk.text) > 220 else "")
            lines.append(
                f"- **Chunk #{chunk.id}**{sec} ({prob_pct:.1f}%, {chunk.word_count} words): {excerpt}"
            )
        lines.append("")

    return "\n".join(lines)
