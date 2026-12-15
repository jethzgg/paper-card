#!/usr/bin/env python3
"""Validate standardized 8-question Markdown paper cards and identifier preservation."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

CANONICAL_QUESTIONS: tuple[str, ...] = (
    "What did the authors try to accomplish?",
    "What were the key elements of the approach?",
    "What are the method's strengths?",
    "What limitations do the authors acknowledge?",
    "Under what conditions was the method tested?",
    "What remains unresolved?",
    "What can I use myself?",
    "What other references do I want to follow?",
)

HEADING_RE = re.compile(r"^(#{1,2})\s+(.+?)\s*$")
NUMBERED_TITLE_RE = re.compile(r"^\d+\.\s+.+$")
SOURCE_LINE_RE = re.compile(
    r"^-\s+\*\*(?:Nguồn\s*/\s*Mã|Source(?:\s*/\s*ID)?):\*\*\s+(.+?)\s*$"
)
SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")
UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")
ARXIV_PREFIXED_RE = re.compile(
    r"(?i)(?:arXiv:\s*|arxiv\.org/(?:abs|pdf)/)(\d{4}\.\d{4,5})(v\d+)?"
)
ARXIV_VERSIONED_RE = re.compile(r"\b(\d{4}\.\d{4,5})(v\d+)\b")
DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s`\"'<>),;\]]+)")
OVERVIEW_HEADING_RE = re.compile(
    r"(?i)^(?:tổng\s+quan|overview|summary\s+table|comparison\s+matrix|phần\s+)"
)


@dataclass(frozen=True)
class IdentifierSet:
    """Extracted arXiv identifiers and DOIs from a Markdown document."""

    arxiv_versions: dict[str, set[str]]
    dois: set[str]


@dataclass(frozen=True)
class CardValidationResult:
    """Validation summary for a single paper card."""

    index: int
    title: str
    line_number: int
    errors: tuple[str, ...]


@dataclass(frozen=True)
class ValidationReport:
    """Full validation report for a paper-card Markdown file."""

    target_path: str
    card_count: int
    cards: tuple[CardValidationResult, ...]
    global_errors: tuple[str, ...]
    missing_arxiv_ids: tuple[str, ...]
    mismatched_arxiv_versions: tuple[str, ...]
    missing_dois: tuple[str, ...]
    source_arxiv_count: int
    source_doi_count: int

    @property
    def ok(self) -> bool:
        """Return True when no errors or missing identifiers exist."""
        return (
            not self.global_errors
            and not self.missing_arxiv_ids
            and not self.mismatched_arxiv_versions
            and not self.missing_dois
            and all(not card.errors for card in self.cards)
        )


def split_markdown_row(line: str) -> list[str] | None:
    """Split a Markdown table row on unescaped pipes; return None if malformed."""
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return None
    parts = UNESCAPED_PIPE_RE.split(stripped)
    # A valid `| c1 | c2 |` row splits into ["", " c1 ", " c2 ", ""].
    if len(parts) < 3:
        return None
    return [cell.strip() for cell in parts[1:-1]]


def is_separator_row(cells: list[str]) -> bool:
    """Check whether parsed cells form a valid Markdown table separator row."""
    return bool(cells) and all(SEPARATOR_CELL_RE.match(cell) for cell in cells)


def extract_identifiers(text: str) -> IdentifierSet:
    """Extract normalized arXiv IDs (with versions) and DOIs from text."""
    arxiv_versions: dict[str, set[str]] = {}

    for match in ARXIV_PREFIXED_RE.finditer(text):
        base_id = match.group(1)
        version = match.group(2) or ""
        arxiv_versions.setdefault(base_id, set())
        if version:
            arxiv_versions[base_id].add(version)

    for match in ARXIV_VERSIONED_RE.finditer(text):
        base_id, version = match.group(1), match.group(2)
        arxiv_versions.setdefault(base_id, set()).add(version)

    dois: set[str] = set()
    for match in DOI_RE.finditer(text):
        cleaned = match.group(1).rstrip(".,;:)`\"'")
        if cleaned:
            dois.add(cleaned.lower())

    return IdentifierSet(arxiv_versions=arxiv_versions, dois=dois)


def validate_all_markdown_tables(lines: list[str]) -> list[str]:
    """Validate structural integrity of every Markdown table block in the file."""
    errors: list[str] = []
    in_fence = False
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue

        if stripped.startswith("|"):
            block_start = i
            header_cells = split_markdown_row(stripped)
            if header_cells is None:
                errors.append(
                    f"Line {i + 1}: malformed Markdown table row (missing closing '|' or bad pipes)."
                )
                i += 1
                continue

            if i + 1 >= len(lines) or not lines[i + 1].strip().startswith("|"):
                # Could be a stray single pipe line, still flag if it looks like a table row.
                errors.append(
                    f"Line {i + 1}: table header is not followed by a separator row."
                )
                i += 1
                continue

            sep_cells = split_markdown_row(lines[i + 1].strip())
            if sep_cells is None or not is_separator_row(sep_cells):
                errors.append(
                    f"Line {i + 2}: invalid Markdown table separator row."
                )
                i += 1
                continue

            expected_cols = len(header_cells)
            if len(sep_cells) != expected_cols:
                errors.append(
                    f"Line {i + 2}: separator column count ({len(sep_cells)}) "
                    f"does not match header ({expected_cols})."
                )

            j = i + 2
            while j < len(lines):
                row_stripped = lines[j].strip()
                if not row_stripped:
                    break
                if not row_stripped.startswith("|"):
                    errors.append(
                        f"Line {j + 1}: non-table line inside table block starting at line "
                        f"{block_start + 1} (possible broken multiline table cell)."
                    )
                    break
                row_cells = split_markdown_row(row_stripped)
                if row_cells is None:
                    errors.append(
                        f"Line {j + 1}: malformed table row (missing trailing '|' or bad syntax)."
                    )
                elif len(row_cells) != expected_cols:
                    errors.append(
                        f"Line {j + 1}: expected {expected_cols} columns, found {len(row_cells)} "
                        "(check for unescaped '|' inside math/text)."
                    )
                j += 1
            i = j
            continue
        i += 1
    return errors


def _split_card_sections(
    lines: list[str],
) -> list[tuple[int, str, list[tuple[int, str]]]]:
    """Split document into candidate card sections: (start_line, title, body_lines)."""
    headings: list[tuple[int, int, str]] = []
    in_fence = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            headings.append((idx + 1, level, title))

    if not headings:
        return []

    has_numbered_h1 = any(
        lvl == 1 and NUMBERED_TITLE_RE.match(title) for _, lvl, title in headings
    )

    sections: list[tuple[int, str, list[tuple[int, str]]]] = []
    for pos, (line_no, lvl, title) in enumerate(headings):
        next_line = (
            headings[pos + 1][0] - 1 if pos + 1 < len(headings) else len(lines)
        )
        body = [
            (k + 1, lines[k])
            for k in range(line_no, next_line)
        ]

        has_card_markers = any(
            SOURCE_LINE_RE.match(line.strip())
            or line.strip().startswith("| Question |")
            for _, line in body
        )
        is_doc_banner = (
            lvl == 1
            and pos == 0
            and not NUMBERED_TITLE_RE.match(title)
            and len(headings) > 1
            and not has_card_markers
        )
        if is_doc_banner or (OVERVIEW_HEADING_RE.match(title) and not NUMBERED_TITLE_RE.match(title)):
            continue

        if has_numbered_h1:
            if lvl != 1:
                continue
        else:
            if lvl == 2 and any(
                h_lvl == 1 and NUMBERED_TITLE_RE.match(h_title)
                for _, h_lvl, h_title in headings
            ):
                continue

        sections.append((line_no, title, body))

    return sections


def _validate_single_card(
    index: int,
    start_line: int,
    title: str,
    body: list[tuple[int, str]],
    require_numbered: bool,
) -> CardValidationResult:
    """Validate metadata line and 8-question table inside one card section."""
    errors: list[str] = []

    if require_numbered and not NUMBERED_TITLE_RE.match(title):
        errors.append(
            f"Line {start_line}: card heading '{title}' must start with '<N>. '."
        )

    has_source_line = any(SOURCE_LINE_RE.match(line.strip()) for _, line in body)
    if not has_source_line:
        errors.append(
            f"Line {start_line}: missing source metadata bullet "
            "('- **Nguồn / Mã:** ...' or '- **Source / ID:** ...')."
        )

    table_start_idx: int | None = None
    for idx, (_, line) in enumerate(body):
        if line.strip().startswith("|"):
            table_start_idx = idx
            break

    if table_start_idx is None:
        errors.append(f"Line {start_line}: missing 8-question Markdown table.")
        return CardValidationResult(
            index=index,
            title=title,
            line_number=start_line,
            errors=tuple(errors),
        )

    header_line_no, header_line = body[table_start_idx]
    header_cells = split_markdown_row(header_line)
    if header_cells != ["Question", "My answer"]:
        errors.append(
            f"Line {header_line_no}: expected table header '| Question | My answer |', "
            f"found '{header_line.strip()}'."
        )

    if table_start_idx + 1 >= len(body):
        errors.append(f"Line {header_line_no}: missing table separator row.")
        return CardValidationResult(
            index=index,
            title=title,
            line_number=start_line,
            errors=tuple(errors),
        )

    sep_line_no, sep_line = body[table_start_idx + 1]
    sep_cells = split_markdown_row(sep_line)
    if sep_cells is None or len(sep_cells) != 2 or not is_separator_row(sep_cells):
        errors.append(
            f"Line {sep_line_no}: invalid 2-column separator row '{sep_line.strip()}'."
        )

    parsed_rows: list[tuple[int, str, str]] = []
    for row_line_no, row_line in body[table_start_idx + 2 :]:
        stripped = row_line.strip()
        if not stripped:
            break
        if not stripped.startswith("|"):
            errors.append(
                f"Line {row_line_no}: non-table content inside card table "
                "(raw newline inside cell)."
            )
            break
        cells = split_markdown_row(stripped)
        if cells is None or len(cells) != 2:
            errors.append(
                f"Line {row_line_no}: expected 2 columns, got "
                f"{0 if cells is None else len(cells)}."
            )
            continue
        parsed_rows.append((row_line_no, cells[0], cells[1]))

    if len(parsed_rows) != len(CANONICAL_QUESTIONS):
        errors.append(
            f"Line {header_line_no}: expected {len(CANONICAL_QUESTIONS)} question rows, "
            f"found {len(parsed_rows)}."
        )

    for q_idx, expected_q in enumerate(CANONICAL_QUESTIONS):
        if q_idx >= len(parsed_rows):
            break
        row_line_no, actual_q, actual_ans = parsed_rows[q_idx]
        if actual_q != expected_q:
            errors.append(
                f"Line {row_line_no}: question {q_idx + 1} mismatch: "
                f"expected '{expected_q}', found '{actual_q}'."
            )
        if not actual_ans:
            errors.append(
                f"Line {row_line_no}: answer for '{expected_q}' is empty."
            )

    return CardValidationResult(
        index=index,
        title=title,
        line_number=start_line,
        errors=tuple(errors),
    )


def validate_paper_cards(
    target_path: Path,
    source_path: Path | None = None,
    expected_count: int | None = None,
    require_numbered: bool = False,
) -> ValidationReport:
    """Validate a paper-card Markdown file and optionally diff identifiers against source."""
    target_text = target_path.read_text(encoding="utf-8")
    lines = target_text.splitlines()

    global_errors = validate_all_markdown_tables(lines)
    sections = _split_card_sections(lines)
    cards = tuple(
        _validate_single_card(idx + 1, start_line, title, body, require_numbered)
        for idx, (start_line, title, body) in enumerate(sections)
    )

    if not cards:
        global_errors.append("No paper card sections found in document.")
    if expected_count is not None and len(cards) != expected_count:
        global_errors.append(
            f"Expected {expected_count} paper cards, found {len(cards)}."
        )

    missing_arxiv: list[str] = []
    mismatched_versions: list[str] = []
    missing_dois: list[str] = []
    source_arxiv_count = 0
    source_doi_count = 0

    if source_path is not None:
        source_text = source_path.read_text(encoding="utf-8")
        src_ids = extract_identifiers(source_text)
        dst_ids = extract_identifiers(target_text)
        source_arxiv_count = len(src_ids.arxiv_versions)
        source_doi_count = len(src_ids.dois)

        for base_id, src_versions in sorted(src_ids.arxiv_versions.items()):
            if base_id not in dst_ids.arxiv_versions:
                missing_arxiv.append(base_id)
                continue
            dst_versions = dst_ids.arxiv_versions[base_id]
            if src_versions and dst_versions and not (src_versions & dst_versions):
                mismatched_versions.append(
                    f"{base_id} (source {sorted(src_versions)} vs target {sorted(dst_versions)})"
                )

        missing_dois = sorted(src_ids.dois - dst_ids.dois)

    return ValidationReport(
        target_path=str(target_path),
        card_count=len(cards),
        cards=cards,
        global_errors=tuple(global_errors),
        missing_arxiv_ids=tuple(missing_arxiv),
        mismatched_arxiv_versions=tuple(mismatched_versions),
        missing_dois=tuple(missing_dois),
        source_arxiv_count=source_arxiv_count,
        source_doi_count=source_doi_count,
    )


def _format_text_report(report: ValidationReport) -> str:
    """Format a human-readable validation report."""
    lines: list[str] = []
    status = "PASS" if report.ok else "FAIL"
    lines.append(
        f"[{status}] {report.target_path}: {report.card_count} card(s) checked."
    )

    for err in report.global_errors:
        lines.append(f"  - GLOBAL ERROR: {err}")

    for card in report.cards:
        for err in card.errors:
            lines.append(f"  - Card #{card.index} ({card.title}): {err}")

    if report.source_arxiv_count or report.source_doi_count:
        lines.append(
            f"  Identifiers checked against source: "
            f"{report.source_arxiv_count} arXiv ID(s), {report.source_doi_count} DOI(s)."
        )
    if report.missing_arxiv_ids:
        lines.append(
            "  - MISSING arXiv IDs: " + ", ".join(report.missing_arxiv_ids)
        )
    if report.mismatched_arxiv_versions:
        lines.append(
            "  - VERSION MISMATCH arXiv IDs: "
            + ", ".join(report.mismatched_arxiv_versions)
        )
    if report.missing_dois:
        lines.append("  - MISSING DOIs: " + ", ".join(report.missing_dois))

    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Validate 8-question Markdown paper cards, table integrity, "
            "and arXiv/DOI preservation."
        )
    )
    parser.add_argument("target", type=Path, help="Path to the paper-card Markdown file.")
    parser.add_argument(
        "--source",
        type=Path,
        default=None,
        help="Optional source note file to verify arXiv ID / DOI preservation.",
    )
    parser.add_argument(
        "--expected-count",
        type=int,
        default=None,
        help="Expected number of paper cards.",
    )
    parser.add_argument(
        "--require-numbered",
        action="store_true",
        help="Require every card heading to start with '<N>. '.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output machine-readable JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = _build_parser().parse_args(argv)
    if not args.target.is_file():
        print(f"Error: target file not found: {args.target}", file=sys.stderr)
        return 2
    if args.source is not None and not args.source.is_file():
        print(f"Error: source file not found: {args.source}", file=sys.stderr)
        return 2

    report = validate_paper_cards(
        target_path=args.target,
        source_path=args.source,
        expected_count=args.expected_count,
        require_numbered=args.require_numbered,
    )

    if args.json:
        payload = {
            "ok": report.ok,
            "target_path": report.target_path,
            "card_count": report.card_count,
            "global_errors": list(report.global_errors),
            "cards": [
                {
                    "index": c.index,
                    "title": c.title,
                    "line_number": c.line_number,
                    "errors": list(c.errors),
                }
                for c in report.cards
            ],
            "missing_arxiv_ids": list(report.missing_arxiv_ids),
            "mismatched_arxiv_versions": list(report.mismatched_arxiv_versions),
            "missing_dois": list(report.missing_dois),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(_format_text_report(report))

    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
