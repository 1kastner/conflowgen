import unittest
from unittest import mock

from conflowgen.reporting.output_style import DisplayAsMarkdown, DisplayAsPlainText


class TestDisplayAsPlainText(unittest.TestCase):
    def test_formats_headline_verbatim_and_wrapped_explanation(self):
        displayed_text = []
        display = DisplayAsPlainText(displayed_text.append)

        with mock.patch.object(DisplayAsPlainText, "DESIRED_LINE_LENGTH", 10):
            display.display_headline("Summary")
            display.display_verbatim("unchanged")
            display.display_explanation("  one two\n    three four  ")

        self.assertEqual(
            displayed_text,
            ["\nSummary\n", "unchanged", "one two\nthree four"],
        )


class TestDisplayAsMarkdown(unittest.TestCase):
    def test_formats_headline_verbatim_and_trimmed_explanation(self):
        displayed_text = []
        display = DisplayAsMarkdown(displayed_text.append)

        display.display_headline("Summary", level=2)
        display.display_verbatim("unchanged")
        display.display_explanation("  First paragraph\n  continues.  ")

        self.assertEqual(
            displayed_text,
            ["## Summary\n", "\n```\nunchanged\n```\n", "First paragraph\ncontinues."],
        )
