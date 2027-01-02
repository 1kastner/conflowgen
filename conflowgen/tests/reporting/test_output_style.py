import unittest

from conflowgen.reporting.output_style import (
    DisplayAsMarkdown,
    DisplayAsMarkupLanguage,
    DisplayAsPlainText,
)


class TestDisplayAsMarkupLanguage(unittest.TestCase):
    def test_default_table_format_is_psql(self):
        self.assertEqual(DisplayAsMarkupLanguage.table_format, "psql")

    def test_plain_text_uses_psql_tables(self):
        self.assertEqual(DisplayAsPlainText.table_format, "psql")

    def test_markdown_uses_github_tables(self):
        self.assertEqual(DisplayAsMarkdown.table_format, "github")


class TestDisplayAsPlainText(unittest.TestCase):
    def test_display_verbatim_passes_text_through(self):
        displayed_text = []
        style = DisplayAsPlainText(displayed_text.append)
        style.display_verbatim("some text")
        self.assertEqual(displayed_text, ["some text"])


class TestDisplayAsMarkdown(unittest.TestCase):
    def test_display_verbatim_wraps_plain_text_in_code_block(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        style.display_verbatim("some text")
        self.assertEqual(displayed_text, ["\n```\nsome text\n```\n"])

    def test_display_verbatim_passes_markdown_tables_through(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        markdown_table = "| vehicle type |\n|-------------|\n| feeder      |"
        style.display_verbatim(markdown_table)
        self.assertEqual(displayed_text, [f"\n\n{markdown_table}\n\n"])

    def test_display_verbatim_adds_missing_trailing_blank_line(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        style.display_verbatim("| heading |\n|---|\n| value |\n")
        self.assertEqual(displayed_text, ["\n\n| heading |\n|---|\n| value |\n\n"])

    def test_display_verbatim_separates_table_from_preamble(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        report_text = "\nvehicle type = all\n| vehicle type | capacity |\n|---|---|\n| feeder | 42 |"
        style.display_verbatim(report_text)
        self.assertEqual(
            displayed_text,
            ["\nvehicle type = all\n\n| vehicle type | capacity |\n|---|---|\n| feeder | 42 |\n\n"],
        )

    def test_display_verbatim_separates_table_from_text_before_and_after(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        report_text = (
            "\n(all numbers are reported in TEU)\n"
            "| vehicle type | inbound volume |\n"
            "|---|---|\n"
            "| feeder | 42.0 |\n"
            "(rounding errors might exist)"
        )
        style.display_verbatim(report_text)
        self.assertEqual(
            displayed_text,
            [
                (
                    "\n(all numbers are reported in TEU)\n\n"
                    "| vehicle type | inbound volume |\n"
                    "|---|---|\n"
                    "| feeder | 42.0 |\n\n"
                    "(rounding errors might exist)"
                )
            ],
        )

    def test_display_verbatim_removes_borders_around_tables(self):
        # As created by the tabulate library with the table format "github", e.g., used by
        # InboundAndOutboundVehicleCapacityPreviewReport.
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        report_text = (
            "\n"
            "+-----------------+---------------------------+\n"
            "| vehicle type    |   inbound volume (in TEU) |\n"
            "|-----------------+---------------------------|\n"
            "| deep sea vessel |                   76777.0 |\n"
            "| feeder          |                   36459.0 |\n"
            "+-----------------+---------------------------+\n"
            "(rounding errors might exist)"
        )
        style.display_verbatim(report_text)
        self.assertEqual(
            displayed_text,
            [
                (
                    "\n"
                    "| vehicle type    |   inbound volume (in TEU) |\n"
                    "|-----------------+---------------------------|\n"
                    "| deep sea vessel |                   76777.0 |\n"
                    "| feeder          |                   36459.0 |\n"
                    "\n"
                    "(rounding errors might exist)"
                )
            ],
        )

    def test_display_verbatim_removes_borders_and_separates_table_from_surrounding_text(self):
        # As created by the tabulate library with the table format "github", e.g., used by
        # TruckGateThroughputForecastPreviewReport.
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        report_text = (
            "Expected daily truck gate throughput:\n"
            "+---------------------+----------+\n"
            "\n"
            "| date                |   Trucks |\n"
            "|---------------------+----------|\n"
            "| 2021-07-01 00:00:00 |  1831.95 |\n"
            "\n"
            "+---------------------+----------+\n"
            "(rounding errors might exist)"
        )
        style.display_verbatim(report_text)
        self.assertEqual(
            displayed_text,
            [
                (
                    "Expected daily truck gate throughput:\n"
                    "\n"
                    "| date                |   Trucks |\n"
                    "|---------------------+----------|\n"
                    "| 2021-07-01 00:00:00 |  1831.95 |\n"
                    "\n"
                    "(rounding errors might exist)"
                )
            ],
        )

    def test_display_verbatim_keeps_existing_blank_lines_around_tables(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        report_text = "\n(all numbers are reported in TEU)\n\n| vehicle type |\n|---|\n| feeder | 42 |\n\n(rounding errors might exist)"
        style.display_verbatim(report_text)
        self.assertEqual(displayed_text, [report_text])

    def test_display_headline_uses_markdown_heading(self):
        displayed_text = []
        style = DisplayAsMarkdown(displayed_text.append)
        style.display_headline("Some headline")
        self.assertEqual(displayed_text, ["#### Some headline\n"])
