"""Section-aware academic text chunker with overlapping scoring windows."""

from dataclasses import dataclass
import re

_ABBREV_ENDINGS = (
    "e.g.",
    "i.e.",
    "et al.",
    "fig.",
    "figs.",
    "eq.",
    "eqs.",
    "dr.",
    "prof.",
    "vs.",
    "cf.",
    "no.",
    "vol.",
    "pp.",
    "mr.",
    "ms.",
    "mrs.",
    "st.",
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(\[])")

_SECTION_HEADING_RE = re.compile(
    r"^(?:(?:\d+(?:\.\d+)*\.?\s+[A-Z][^\n]{1,75})|"
    r"(?:abstract|introduction|background|related\s+work|methodology|methods|"
    r"results|discussion|conclusion|conclusions))$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TextChunk:
    id: int
    text: str
    word_count: int
    is_skipped: bool
    section: str | None = None
    sentence_span: tuple[int, int] = (0, 0)  # [start_sent_idx, end_sent_idx)


@dataclass(frozen=True)
class ScoringWindow:
    text: str
    sentence_indices: tuple[int, ...]


@dataclass(frozen=True)
class ChunkingPlan:
    chunks: list[TextChunk]
    windows: list[ScoringWindow]
    sentence_word_counts: list[int]


def count_words(text: str) -> int:
    return len(text.split())


def split_sentences(text: str) -> list[str]:
    """Split normalized text into sentences while respecting paragraph boundaries."""
    sentences: list[str] = []
    for paragraph in text.split("\n\n"):
        para = paragraph.strip()
        if not para:
            continue
        parts = _SENTENCE_SPLIT_RE.split(para)
        for part in parts:
            stripped = part.strip()
            if not stripped:
                continue
            if sentences and sentences[-1].lower().endswith(_ABBREV_ENDINGS):
                sentences[-1] = f"{sentences[-1]} {stripped}"
            else:
                sentences.append(stripped)
    return sentences


def _split_oversized_sentence(sentence: str, max_words: int) -> list[str]:
    words = sentence.split()
    return [
        " ".join(words[i : i + max_words])
        for i in range(0, len(words), max_words)
    ]


_TOP_SECTION_RE = re.compile(
    r"^(?:(?:\d+\.?\s+[A-Z][^\n]{1,75})|"
    r"(?:abstract|introduction|background|related\s+work|methodology|methods|"
    r"results|discussion|conclusion|conclusions))$",
    re.IGNORECASE,
)


def _split_into_sections(text: str) -> list[tuple[str | None, str]]:
    """Split text on top-level sections, merging small subsections (<150w) for stable context."""
    raw_sections: list[tuple[str | None, str]] = []
    current_title: str | None = None
    current_paras: list[str] = []

    for para in text.split("\n\n"):
        cleaned = para.strip()
        if not cleaned:
            continue
        if _SECTION_HEADING_RE.match(cleaned) and not cleaned.endswith("."):
            if current_paras:
                raw_sections.append((current_title, "\n\n".join(current_paras)))
                current_paras = []
            current_title = cleaned
        else:
            current_paras.append(cleaned)

    if current_paras:
        raw_sections.append((current_title, "\n\n".join(current_paras)))

    # Merge tiny subsections (< 150 words) back into the previous section when the new
    # heading is a subsection (e.g. 5.1, 3.2.1) or when the parent section is still small (< 150w).
    merged: list[tuple[str | None, str]] = []
    for title, body in raw_sections:
        is_top_level = title is None or bool(_TOP_SECTION_RE.match(title))
        if (
            merged
            and not is_top_level
            and (count_words(body) < 150 or count_words(merged[-1][1]) < 150)
        ):
            prev_title, prev_body = merged[-1]
            merged[-1] = (prev_title, f"{prev_body}\n\n{body}")
        elif merged and count_words(merged[-1][1]) < 45 and title and not is_top_level:
            prev_title, prev_body = merged[-1]
            merged[-1] = (prev_title, f"{prev_body}\n\n{body}")
        else:
            merged.append((title, body))

    # Also fold a tiny intro/stub section like '5 Training (9w)' into the immediately following subsection
    final_sections: list[tuple[str | None, str]] = []
    i = 0
    while i < len(merged):
        title, body = merged[i]
        if count_words(body) < 45 and i + 1 < len(merged):
            next_title, next_body = merged[i + 1]
            combined_title = title or next_title
            final_sections.append((combined_title, f"{body}\n\n{next_body}"))
            i += 2
        else:
            final_sections.append((title, body))
            i += 1

    return final_sections


def _build_section_chunks(
    sentences: list[str],
    global_sent_offset: int,
    section_title: str | None,
    target_min_words: int,
    target_max_words: int,
    min_analyzable_words: int,
) -> list[tuple[str, int, int, int, str | None]]:
    """Return list of (text, word_count, sent_start, sent_end, section_title)."""
    groups: list[tuple[int, int]] = []
    start = 0
    current_words = 0

    for idx, sentence in enumerate(sentences):
        s_words = count_words(sentence)
        if idx > start and current_words + s_words > target_max_words:
            if current_words >= target_min_words or current_words >= min_analyzable_words:
                groups.append((start, idx))
                start = idx
                current_words = s_words
                continue
        current_words += s_words
        if current_words >= target_min_words:
            groups.append((start, idx + 1))
            start = idx + 1
            current_words = 0

    if start < len(sentences):
        trailing_words = sum(count_words(s) for s in sentences[start:])
        if (
            groups
            and trailing_words < min_analyzable_words
            and sum(count_words(s) for s in sentences[groups[-1][0] : len(sentences)])
            <= target_max_words + 45
        ):
            prev_start, _ = groups.pop()
            groups.append((prev_start, len(sentences)))
        else:
            groups.append((start, len(sentences)))

    out: list[tuple[str, int, int, int, str | None]] = []
    for g_start, g_end in groups:
        chunk_str = " ".join(sentences[g_start:g_end])
        out.append(
            (
                chunk_str,
                count_words(chunk_str),
                global_sent_offset + g_start,
                global_sent_offset + g_end,
                section_title,
            )
        )
    return out


def _build_overlapping_windows(
    sentences: list[str],
    global_sent_offset: int,
    target_words: int = 240,
    max_words: int = 300,
    stride_words: int = 120,
) -> list[ScoringWindow]:
    """Create ~50% overlapping sentence-aligned scoring windows across a section."""
    if not sentences:
        return []

    sent_wc = [count_words(s) for s in sentences]
    total_words = sum(sent_wc)
    if total_words <= max_words:
        return [
            ScoringWindow(
                text=" ".join(sentences),
                sentence_indices=tuple(
                    range(global_sent_offset, global_sent_offset + len(sentences))
                ),
            )
        ]

    windows: list[ScoringWindow] = []
    start = 0
    while start < len(sentences):
        end = start
        acc = 0
        while end < len(sentences) and (acc < target_words or end == start):
            if end > start and acc + sent_wc[end] > max_words:
                break
            acc += sent_wc[end]
            end += 1

        windows.append(
            ScoringWindow(
                text=" ".join(sentences[start:end]),
                sentence_indices=tuple(
                    range(global_sent_offset + start, global_sent_offset + end)
                ),
            )
        )
        if end >= len(sentences):
            break

        # Advance by at least ~stride_words (and at least 1 sentence)
        step_words = 0
        next_start = start
        while next_start < end and step_words < stride_words:
            step_words += sent_wc[next_start]
            next_start += 1
        start = max(next_start, start + 1)

    return windows


def build_scoring_plan(
    text: str,
    target_min_words: int = 220,
    target_max_words: int = 300,
    min_analyzable_words: int = 45,
) -> ChunkingPlan:
    """Build section-aware display chunks and overlapping scoring windows."""
    if not text.strip():
        return ChunkingPlan(chunks=[], windows=[], sentence_word_counts=[])

    raw_sections = _split_into_sections(text)
    all_sent_wc: list[int] = []
    raw_chunks: list[tuple[str, int, int, int, str | None]] = []
    all_windows: list[ScoringWindow] = []

    for section_title, section_body in raw_sections:
        raw_sents = split_sentences(section_body)
        sents: list[str] = []
        for s in raw_sents:
            if count_words(s) > target_max_words:
                sents.extend(_split_oversized_sentence(s, target_max_words))
            else:
                sents.append(s)
        if not sents:
            continue

        offset = len(all_sent_wc)
        all_sent_wc.extend(count_words(s) for s in sents)

        sec_chunks = _build_section_chunks(
            sents,
            global_sent_offset=offset,
            section_title=section_title,
            target_min_words=target_min_words,
            target_max_words=target_max_words,
            min_analyzable_words=min_analyzable_words,
        )
        raw_chunks.extend(sec_chunks)

        # Only score sections that contain at least one analyzable chunk
        if any(wc >= min_analyzable_words for _, wc, _, _, _ in sec_chunks):
            all_windows.extend(_build_overlapping_windows(sents, global_sent_offset=offset))

    chunks = [
        TextChunk(
            id=idx,
            text=chunk_str,
            word_count=wc,
            is_skipped=wc < min_analyzable_words,
            section=sec_title,
            sentence_span=(s_start, s_end),
        )
        for idx, (chunk_str, wc, s_start, s_end, sec_title) in enumerate(
            raw_chunks, start=1
        )
    ]
    return ChunkingPlan(
        chunks=chunks,
        windows=all_windows,
        sentence_word_counts=all_sent_wc,
    )


def aggregate_chunk_probabilities(
    plan: ChunkingPlan,
    window_probabilities: list[float],
) -> dict[int, float]:
    """Compute smoothed word-weighted AI probability for each analyzable display chunk."""
    sent_scores: dict[int, list[float]] = {}
    for window, prob in zip(plan.windows, window_probabilities):
        for sent_idx in window.sentence_indices:
            sent_scores.setdefault(sent_idx, []).append(prob)

    prob_by_chunk_id: dict[int, float] = {}
    for chunk in plan.chunks:
        if chunk.is_skipped:
            continue
        start, end = chunk.sentence_span
        weighted_sum = 0.0
        weight_total = 0
        for sent_idx in range(start, end):
            scores = sent_scores.get(sent_idx)
            if not scores:
                continue
            sent_prob = sum(scores) / len(scores)
            wc = plan.sentence_word_counts[sent_idx]
            weighted_sum += sent_prob * wc
            weight_total += wc
        if weight_total > 0:
            prob_by_chunk_id[chunk.id] = round(weighted_sum / weight_total, 4)
        else:
            prob_by_chunk_id[chunk.id] = 0.0

    return prob_by_chunk_id


def chunk_text(
    text: str,
    target_min_words: int = 220,
    target_max_words: int = 300,
    min_analyzable_words: int = 45,
) -> list[TextChunk]:
    """Convenience wrapper returning display chunks."""
    return build_scoring_plan(
        text,
        target_min_words=target_min_words,
        target_max_words=target_max_words,
        min_analyzable_words=min_analyzable_words,
    ).chunks
