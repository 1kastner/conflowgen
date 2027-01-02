import datetime
import unittest
from unittest import mock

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


class TestAutoReporter(unittest.TestCase):
    def test_markdown_uses_ipython_display_without_separate_display_function(self):
        markdown = mock.Mock()
        markdown_instance = object()
        markdown.side_effect = lambda text: markdown_instance
        with mock.patch("IPython.display.Markdown", markdown), mock.patch(
            "IPython.display.display"
        ) as display:
            reporter = AutoReporter(
                as_text=True,
                as_graph=False,
                display_text_func=None,
                display_in_markup_language="markdown",
                static_graphs=False,
                display_as_ipython_svg=False,
                start_date=None,
                end_date=None,
            )
            reporter.present_reports([DateAwareReport])

        display.assert_any_call(markdown_instance)
        markdown.assert_any_call("A date-aware test report.")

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
