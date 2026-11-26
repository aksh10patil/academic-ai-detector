"""Academic text normalization and bibliography/back-matter stripping."""

import re

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}

_PUNCTUATION_MAP = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201a": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u201e": '"',
        "\u2013": "-",
        "\u2014": " - ",
        "\u2212": "-",
        "\u00a0": " ",
    }
)

_INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\xad]")
_HYPHEN_LINEBREAK_RE = re.compile(r"([A-Za-z]+)-\s*\n\s*([A-Za-z]+(?:-[A-Za-z]+)*)")

# Compound prefixes/suffixes where a line-break hyphen belongs in the final word
_COMPOUND_LEFT = {
    "self",
    "multi",
    "pre",
    "post",
    "non",
    "sub",
    "inter",
    "cross",
    "high",
    "low",
    "long",
    "short",
    "full",
    "half",
    "real",
    "open",
    "end",
    "byte",
    "word",
    "fine",
    "well",
    "sequence",
    "attention",
    "position",
    "single",
    "two",
    "three",
    "state",
    "large",
    "small",
}
_COMPOUND_RIGHT_PREFIXES = ("aligned", "based", "weighted", "level", "free", "scale", "like", "style")

_BACK_MATTER_HEADING_RE = re.compile(
    r"^\s*(?:\d+\.?\s*)?(?:references|bibliography|works\s+cited|literature\s+cited|"
    r"acknowledg(?:e)?ments?|funding|author\s+contributions?)\s*:?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_REF_ONLY_HEADING_RE = re.compile(
    r"^\s*(?:\d+\.?\s*)?(?:references|bibliography|works\s+cited|literature\s+cited)\s*:?\s*$",
    re.IGNORECASE | re.MULTILINE,
)

# Standalone numbered section heading or Abstract/Introduction/Conclusion line
_SECTION_HEADING_LINE_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*\.?\s+[A-Z][^\n]{1,75})|"
    r"(?:abstract|introduction|background|related\s+work|methodology|methods|"
    r"results|discussion|conclusion|conclusions))\s*$",
    re.IGNORECASE,
)


def _join_hyphenated_linebreak(match: re.Match[str]) -> str:
    left, right = match.group(1), match.group(2)
    # Keep the hyphen for capitalized compounds ("English-to-German"), chained hyphens,
    # or obvious compound modifiers ("sequence-aligned").
    if (
        left[0].isupper()
        or "-" in right
        or left.lower() in _COMPOUND_LEFT
        or right.lower().startswith(_COMPOUND_RIGHT_PREFIXES)
    ):
        return f"{left}-{right}"
    return f"{left}{right}"


def normalize_academic_text(text: str) -> str:
    """Clean PDF line-break hyphens, ligatures, curly quotes, and preserve section breaks."""
    cleaned = _INVISIBLE_CHARS_RE.sub("", text)
    for ligature, replacement in _LIGATURES.items():
        cleaned = cleaned.replace(ligature, replacement)
    cleaned = cleaned.translate(_PUNCTUATION_MAP)
    cleaned = re.sub(r"\r\n?", "\n", cleaned)
    cleaned = _HYPHEN_LINEBREAK_RE.sub(_join_hyphenated_linebreak, cleaned)

    # Isolate standalone section headings onto their own paragraph blocks
    lines = cleaned.split("\n")
    spaced_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and _SECTION_HEADING_LINE_RE.match(stripped) and not stripped.endswith("."):
            spaced_lines.extend(["", stripped, ""])
        else:
            spaced_lines.append(line)
    cleaned = "\n".join(spaced_lines)

    # Collapse single newlines inside paragraphs into spaces, keep paragraph breaks
    cleaned = re.sub(r"(?<!\n)\n(?!\n)", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    return cleaned.strip()


def strip_references_section(text: str) -> tuple[str, bool]:
    """Truncate text at References/Bibliography or back-matter Acknowledgements."""
    min_ref_offset = int(len(text) * 0.25)
    min_ack_offset = int(len(text) * 0.55)

    earliest_pos: int | None = None
    for match in _REF_ONLY_HEADING_RE.finditer(text):
        if match.start() >= min_ref_offset:
            earliest_pos = match.start()
            break

    for match in _BACK_MATTER_HEADING_RE.finditer(text):
        if match.start() >= min_ack_offset:
            if earliest_pos is None or match.start() < earliest_pos:
                earliest_pos = match.start()
            break

    if earliest_pos is not None:
        truncated = text[:earliest_pos].strip()
        if truncated:
            return truncated, True
    return text, False


def clean_document(text: str, strip_references: bool = True) -> tuple[str, bool]:
    """Run full cleaning pipeline and optionally strip references/back-matter."""
    refs_stripped = False
    working = text
    if strip_references:
        working, refs_stripped = strip_references_section(working)
    normalized = normalize_academic_text(working)
    return normalized, refs_stripped
