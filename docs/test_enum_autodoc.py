"""Tests for the local enum autodoc extension."""

from __future__ import annotations

import enum
import unittest

from enum_autodoc import add_enum_member_docs, get_member_docs


class ExampleEnum(enum.Enum):
    first = "first"  # doc: Description from an inline comment.

    second = "second"
    """Description from an adjacent member docstring.
    """


class TestEnumAutodoc(unittest.TestCase):
    def test_extracts_inline_comments_and_adjacent_docstrings(self) -> None:
        self.assertEqual(
            get_member_docs(ExampleEnum),
            {
                "first": "Description from an inline comment.",
                "second": "Description from an adjacent member docstring.",
            },
        )

    def test_appends_member_names_values_and_descriptions(self) -> None:
        lines: list[str] = []

        add_enum_member_docs(None, "class", "ExampleEnum", ExampleEnum, {}, lines)

        rendered = "\n".join(lines)
        self.assertIn("``first`` = ``'first'``", rendered)
        self.assertIn("Description from an inline comment.", rendered)
        self.assertIn("``second`` = ``'second'``", rendered)
        self.assertIn("Description from an adjacent member docstring.", rendered)
