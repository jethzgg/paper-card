"""Unit tests for validate_paper_cards.py (compatible with both unittest and pytest)."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validate_paper_cards import (  # noqa: E402
    CANONICAL_QUESTIONS,
    main,
    validate_paper_cards,
)


def _make_card(
    heading: str = "# 1. Sample Paper",
    source_line: str = "- **Nguồn / Mã:** `arXiv:2605.00342v2`, `DOI: 10.1162/tacl_a_00735` · Authors.",
    answers: dict[str, str] | None = None,
) -> str:
    default_answers = {
        q: f"Answer for {idx + 1} with $p(x\\|y)$."
        for idx, q in enumerate(CANONICAL_QUESTIONS)
    }
    if answers:
        default_answers.update(answers)
    rows = "\n".join(f"| {q} | {default_answers[q]} |" for q in CANONICAL_QUESTIONS)
    return (
        f"{heading}\n\n{source_line}\n\n"
        "| Question | My answer |\n| --- | --- |\n"
        f"{rows}\n"
    )


class ValidatePaperCardsTests(unittest.TestCase):
    """Behavior tests for 8-question paper card validation."""

    def test_accepts_valid_cards_and_overview_table(self) -> None:
        # Arrange
        overview = (
            "# Paper Card — Summary\n\n"
            "## Tổng quan nhanh\n\n"
            "| # | Paper | ID |\n"
            "| ---: | --- | --- |\n"
            "| 1 | Sample | `arXiv:2605.00342v2` |\n\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cards.md"
            target.write_text(overview + _make_card(), encoding="utf-8")

            # Act
            report = validate_paper_cards(target, expected_count=1, require_numbered=True)

        # Assert
        self.assertTrue(report.ok)
        self.assertEqual(report.card_count, 1)
        self.assertEqual(report.global_errors, ())
        self.assertEqual(report.cards[0].errors, ())

    def test_rejects_missing_question_row(self) -> None:
        # Arrange
        rows = "\n".join(f"| {q} | Ok |" for q in CANONICAL_QUESTIONS[:-1])
        content = (
            "# 1. Incomplete Card\n\n"
            "- **Source / ID:** `arXiv:2501.00001v1`\n\n"
            "| Question | My answer |\n"
            "| --- | --- |\n"
            f"{rows}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "missing_row.md"
            target.write_text(content, encoding="utf-8")

            # Act
            report = validate_paper_cards(target)

        # Assert
        self.assertFalse(report.ok)
        self.assertTrue(
            any("expected 8 question rows, found 7" in err for err in report.cards[0].errors)
        )

    def test_rejects_unescaped_pipe_inside_cell(self) -> None:
        # Arrange
        broken = _make_card(
            answers={
                CANONICAL_QUESTIONS[1]: "Uses conditional probability $q(x|y)$ without escaping."
            }
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "unescaped_pipe.md"
            target.write_text(broken, encoding="utf-8")

            # Act
            report = validate_paper_cards(target)

        # Assert
        self.assertFalse(report.ok)
        self.assertTrue(any("expected 2 columns" in err for err in report.global_errors))
        self.assertTrue(any("expected 2 columns" in err for err in report.cards[0].errors))

    def test_rejects_raw_multiline_cell(self) -> None:
        # Arrange
        content = (
            "# 1. Multiline Break\n\n"
            "- **Nguồn / Mã:** `arXiv:2501.00001v1`\n\n"
            "| Question | My answer |\n"
            "| --- | --- |\n"
            f"| {CANONICAL_QUESTIONS[0]} | First line\nsecond line broken |\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "multiline.md"
            target.write_text(content, encoding="utf-8")

            # Act
            report = validate_paper_cards(target)

        # Assert
        self.assertFalse(report.ok)
        self.assertTrue(
            any(
                "multiline" in err.lower() or "raw newline" in err.lower()
                for err in report.cards[0].errors
            )
        )

    def test_detects_dropped_arxiv_id_and_doi(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            source.write_text(
                "Ref 1: `arXiv:2605.00342v2`, `2505.19645v4`, DOI: 10.1162/tacl_a_00735.\n"
                "Ref 2: https://arxiv.org/abs/2406.16858v2 and 10.5555/9876543.\n",
                encoding="utf-8",
            )
            target = Path(tmp) / "target.md"
            target.write_text(
                _make_card(
                    source_line="- **Nguồn / Mã:** `arXiv:2605.00342v2`, `DOI: 10.1162/tacl_a_00735`",
                    answers={
                        CANONICAL_QUESTIONS[7]: "Compare against `arXiv:2406.16858v1`."
                    },
                ),
                encoding="utf-8",
            )

            # Act
            report = validate_paper_cards(target, source_path=source)

        # Assert
        self.assertFalse(report.ok)
        self.assertIn("2505.19645", report.missing_arxiv_ids)
        self.assertIn("10.5555/9876543", report.missing_dois)
        self.assertTrue(any("2406.16858" in item for item in report.mismatched_arxiv_versions))

    def test_passes_when_all_source_identifiers_preserved(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.md"
            source.write_text(
                "Papers: `arXiv:2605.00342v2`, `2505.19645v4`, DOI: 10.1162/tacl_a_00735.\n",
                encoding="utf-8",
            )
            target = Path(tmp) / "target.md"
            target.write_text(
                _make_card(
                    answers={CANONICAL_QUESTIONS[7]: "Also see `arXiv:2505.19645v4`."}
                ),
                encoding="utf-8",
            )

            # Act
            report = validate_paper_cards(target, source_path=source)

        # Assert
        self.assertTrue(report.ok)
        self.assertEqual(report.source_arxiv_count, 2)
        self.assertEqual(report.source_doi_count, 1)

    def test_cli_json_output_and_exit_codes(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cards.md"
            target.write_text(_make_card(), encoding="utf-8")
            stdout_buf = io.StringIO()

            # Act
            with contextlib.redirect_stdout(stdout_buf):
                code = main([str(target), "--expected-count", "1", "--json"])
            payload = json.loads(stdout_buf.getvalue())

        # Assert
        self.assertEqual(code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["card_count"], 1)


if __name__ == "__main__":
    unittest.main()
