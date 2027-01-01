from __future__ import annotations

from collections.abc import Callable, Iterable

from conflowgen.reporting import AbstractReport
from conflowgen.reporting.auto_reporter import AutoReporter
from conflowgen.reporting.output_style import DisplayAsMarkupLanguage

from .abstract_time_series_comparison import (
    AbstractTimeSeriesComparison,
    TimeSeriesComparisonData,
)
from .abstract_time_series_comparison_report import AbstractTimeSeriesComparisonReport
from .quay_side_throughput_comparison import QuaySideThroughputComparison
from .quay_side_throughput_comparison_report import QuaySideThroughputComparisonReport
from .rail_gate_throughput_comparison import RailGateThroughputComparison
from .rail_gate_throughput_comparison_report import RailGateThroughputComparisonReport
from .truck_gate_throughput_comparison import TruckGateThroughputComparison
from .truck_gate_throughput_comparison_report import TruckGateThroughputComparisonReport
from .yard_capacity_comparison import YardCapacityComparison
from .yard_capacity_comparison_report import YardCapacityComparisonReport
from .yard_throughput_comparison import YardThroughputComparison
from .yard_throughput_comparison_report import YardThroughputComparisonReport

__all__ = [
    "AbstractTimeSeriesComparison",
    "AbstractTimeSeriesComparisonReport",
    "QuaySideThroughputComparison",
    "QuaySideThroughputComparisonReport",
    "RailGateThroughputComparison",
    "RailGateThroughputComparisonReport",
    "TimeSeriesComparisonData",
    "TruckGateThroughputComparison",
    "TruckGateThroughputComparisonReport",
    "YardCapacityComparison",
    "YardCapacityComparisonReport",
    "YardThroughputComparison",
    "YardThroughputComparisonReport",
    "run_all_comparisons",
]

# Like the preview and analysis report registries, these classes can be instantiated without arguments.
reports: Iterable[type[AbstractReport]] = [
    QuaySideThroughputComparisonReport,
    TruckGateThroughputComparisonReport,
    RailGateThroughputComparisonReport,
    YardCapacityComparisonReport,
    YardThroughputComparisonReport,
]


def run_all_comparisons(
    as_text: bool = True,
    as_graph: bool = False,
    display_text_func: Callable | None = None,
    display_in_markup_language: DisplayAsMarkupLanguage | str | None = None,
    static_graphs: bool = False,
    display_as_ipython_svg: bool = False,
) -> None:
    """
    Runs all preview-versus-analysis comparisons in sequence after container flow generation.

    The preview is reconstructed from the schedules and input distributions in the selected database and
    compared with the generated data using the configured scenario dates and report defaults. No containers are regenerated.
    The text output is logged to the logger with the name 'conflowgen' by default.
    See :func:`setup_logger` for more details.

    Args:
        as_text: Whether to get the reports as text and log them.
        as_graph: Whether to display the reports as graphs (visualizations will pop up).
        display_text_func: The function to use to display the text. Defaults to :meth:`logger.info`.
        display_in_markup_language: The markup language to use. Currently, the options 'markdown' and 'plaintext' exist.
            Defaults to :class:`.DisplayAsPlainText` (same as 'plaintext'), users can provide their own approach with
            :class:`.DisplayAsMarkupLanguage`.
        static_graphs: Whether the graphs should be static. The current comparison reports use Matplotlib and are
            already static.
        display_as_ipython_svg: Whether to use IPython functionality for graphs. This option is accepted for
            consistency with previews and analyses; the current comparison reports use Matplotlib.
    """
    auto_reporter = AutoReporter(
        as_text=as_text,
        as_graph=as_graph,
        display_text_func=display_text_func,
        display_in_markup_language=display_in_markup_language,
        static_graphs=static_graphs,
        display_as_ipython_svg=display_as_ipython_svg,
        start_date=None,
        end_date=None,
    )

    auto_reporter.output.display_explanation(
        "Run all comparisons between the previews and the synthetically generated data."
    )
    auto_reporter.present_reports(reports)
    auto_reporter.output.display_explanation("All comparisons have been presented.")
