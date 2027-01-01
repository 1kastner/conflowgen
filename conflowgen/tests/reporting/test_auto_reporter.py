import datetime
import unittest

from conflowgen.reporting.auto_reporter import AutoReporter


class DateAwareReport:
    report_description = "A date-aware test report."
    received_text_kwargs = None
    received_graph_kwargs = None

    def get_report_as_text(self, **kwargs):
        type(self).received_text_kwargs = kwargs
        return "Report text"

    def show_report_as_graph(self, **kwargs):
        type(self).received_graph_kwargs = kwargs


class ReportWithoutGraph:
    report_description = "A report without a graph."

    def show_report_as_graph(self, **_kwargs):
        raise NotImplementedError


class TableFormattingReport:
    report_description = "A report that records its table format."

    table_format = "psql"
    observed_table_format = None

    def get_report_as_text(self, **kwargs):
        type(self).observed_table_format = self.table_format
        if self.table_format == "github":
            return "| vehicle type |\n|-------------|\n| feeder      |"
        return "+---------------+\n| vehicle type  |\n| feeder        |"

    def show_report_as_graph(self, **_kwargs):
        pass


class TestAutoReporter(unittest.TestCase):
    def test_forwards_date_filters_to_text_and_graph_reports(self):
        displayed_text = []
        start_date = datetime.datetime(2025, 1, 1)
        end_date = datetime.datetime(2025, 1, 31)
        DateAwareReport.received_text_kwargs = None
        DateAwareReport.received_graph_kwargs = None
        reporter = AutoReporter(
            as_text=True,
            as_graph=True,
            display_text_func=displayed_text.append,
            display_in_markup_language=None,
            static_graphs=True,
            display_as_ipython_svg=False,
            start_date=start_date,
            end_date=end_date,
        )

        reporter.present_reports([DateAwareReport])

        self.assertEqual(
            DateAwareReport.received_text_kwargs,
            {"start_date": start_date, "end_date": end_date},
        )
        self.assertEqual(
            DateAwareReport.received_graph_kwargs,
            {
                "static": True,
                "display_as_ipython_svg": False,
                "start_date": start_date,
                "end_date": end_date,
            },
        )
        self.assertIn("Report text", displayed_text)

    def test_skips_reports_without_graph_implementation(self):
        displayed_text = []
        reporter = AutoReporter(
            as_text=False,
            as_graph=True,
            display_text_func=displayed_text.append,
            display_in_markup_language="markdown",
            static_graphs=False,
            display_as_ipython_svg=False,
            start_date=None,
            end_date=None,
        )

        reporter.present_reports([ReportWithoutGraph])

        self.assertTrue(
            any(
                "Skipping" in text and "no graph version" in text
                for text in displayed_text
            )
        )

    def test_plain_text_style_keeps_psql_table_format(self):
        TableFormattingReport.observed_table_format = None
        displayed_text = []
        reporter = AutoReporter(
            as_text=True,
            as_graph=False,
            display_text_func=displayed_text.append,
            display_in_markup_language=None,
            static_graphs=False,
            display_as_ipython_svg=False,
            start_date=None,
            end_date=None,
        )

        reporter.present_reports([TableFormattingReport])

        self.assertEqual(TableFormattingReport.observed_table_format, "psql")
        self.assertTrue(any("| feeder        |" in text for text in displayed_text))

    def test_markdown_style_uses_github_table_format(self):
        TableFormattingReport.observed_table_format = None
        displayed_text = []
        reporter = AutoReporter(
            as_text=True,
            as_graph=False,
            display_text_func=displayed_text.append,
            display_in_markup_language="markdown",
            static_graphs=False,
            display_as_ipython_svg=False,
            start_date=None,
            end_date=None,
        )

        reporter.present_reports([TableFormattingReport])

        self.assertEqual(TableFormattingReport.observed_table_format, "github")
        # the Markdown table is handed over as-is so that it is rendered, i.e., it is not wrapped in a code block
        self.assertTrue(
            any("| feeder      |" in text and "```" not in text for text in displayed_text)
        )
