from __future__ import annotations

import datetime
import io
import os
import tempfile
import textwrap
import typing
from collections.abc import Iterable
from contextlib import AbstractContextManager

import matplotlib.axes
import matplotlib.figure
import matplotlib.pyplot as plt
import plotly.graph_objects
from matplotlib.backends.backend_pdf import PdfPages

from conflowgen.metadata import __version__
from conflowgen.reporting import AbstractReport


class plot_backend(AbstractContextManager):
    """Context manager for switching matplotlib backends"""

    backend: str
    current_backend: str

    def __init__(self, backend: str) -> None:
        self.backend = backend
        self.current_backend = plt.get_backend()

    def __enter__(self):
        plt.switch_backend(self.backend)

    def __exit__(self, *args):
        plt.switch_backend(self.current_backend)


class PdfReportExporter:
    """Write report descriptions and static graphs to a PDF."""

    page_size = (11.69, 8.27)
    text_lines_per_page = 42
    description_line_width = 130

    @classmethod
    def export(
        cls,
        reports: Iterable[type[AbstractReport]],
        file_path: str,
        title: str,
        scenario_name: str | None = None,
        start_date: datetime.datetime | None = None,
        end_date: datetime.datetime | None = None,
        overwrite: bool = False,
    ) -> None:
        """
        Args:
            reports: The reports to include in the PDF.
            file_path: The path to the PDF file to create.
            title: The title of the report.
            scenario_name: The name of the scenario to include in the report.
            start_date: The start date of the analysis period.
            end_date: The end date of the analysis period.
            overwrite: Whether to overwrite the file if it already exists.

        Export all supplied reports to one PDF.
        """
        with plot_backend("Agg"):
            file_path = os.path.abspath(file_path)
            if os.path.exists(file_path) and not overwrite:
                raise FileExistsError(f"The file {file_path} already exists!")

            report_kwargs = cls._get_report_kwargs(start_date, end_date)
            temporary_path = cls._get_temporary_path(file_path)
            try:
                with PdfPages(temporary_path) as pdf:
                    cls._write_cover_page(
                        pdf, title, scenario_name, start_date, end_date
                    )
                    for report_class in reports:
                        cls._write_report(pdf, report_class, report_kwargs)
                    metadata = pdf.infodict()
                    metadata["Title"] = title
                    metadata["Author"] = "ConFlowGen"
                    metadata["Subject"] = f"ConFlowGen {__version__} report on {scenario_name or 'unknown scenario'}"
                    metadata["CreationDate"] = datetime.datetime.now()
                os.replace(temporary_path, file_path)
            finally:
                if os.path.exists(temporary_path):
                    os.remove(temporary_path)

    @staticmethod
    def _get_report_kwargs(
        start_date: datetime.datetime | None,
        end_date: datetime.datetime | None,
    ) -> dict[str, datetime.datetime]:
        report_kwargs = {}
        if start_date is not None:
            report_kwargs["start_date"] = start_date
        if end_date is not None:
            report_kwargs["end_date"] = end_date
        return report_kwargs

    @staticmethod
    def _get_temporary_path(file_path: str) -> str:
        output_directory = os.path.dirname(file_path)
        with tempfile.NamedTemporaryFile(
            dir=output_directory, suffix=".pdf", delete=False
        ) as temporary_file:
            return temporary_file.name

    @classmethod
    def _write_cover_page(
        cls,
        pdf: PdfPages,
        title: str,
        scenario_name: str | None,
        start_date: datetime.datetime | None,
        end_date: datetime.datetime | None,
    ) -> None:
        figure = plt.figure(figsize=cls.page_size)
        figure.text(0.5, 0.72, title, ha="center", fontsize=24, weight="bold")
        vertical_position = 0.62
        if scenario_name:
            figure.text(
                0.5,
                vertical_position,
                f"Scenario: {scenario_name}",
                ha="center",
                fontsize=14,
            )
            vertical_position -= 0.08
        figure.text(
            0.5,
            vertical_position,
            f"ConFlowGen {__version__}",
            ha="center",
            fontsize=12,
        )
        if start_date is not None or end_date is not None:
            date_filter = (
                f"Analysis filter: {cls._format_date(start_date)} to "
                f"{cls._format_date(end_date)}"
            )
            figure.text(0.5, 0.42, date_filter, ha="center", fontsize=11)
        pdf.savefig(figure)
        plt.close(figure)

    @classmethod
    def _format_date(cls, date: datetime.datetime | None) -> str:
        return date.isoformat() if date is not None else "unbounded"

    @classmethod
    def _write_report(
        cls,
        pdf: PdfPages,
        report_class: type[AbstractReport],
        report_kwargs: dict[str, datetime.datetime],
    ) -> None:
        report = report_class()
        report_name = cls._get_report_name(report)
        graph = None
        graph_note = None
        try:
            graph = report.get_report_as_graph(**report_kwargs)
        except NotImplementedError:
            graph_note = "No graph version of this report is implemented."
        cls._write_text_pages(
            pdf,
            report_name,
            report.report_description,
            graph_note,
        )
        if graph is not None:
            cls._write_graph(pdf, graph)

    @classmethod
    def _get_report_name(cls, report: object) -> str:
        class_name = report.__class__.__name__
        return "".join(
            character if character.islower() else " " + character
            for character in class_name
        ).strip()

    @classmethod
    def _write_text_pages(
        cls,
        pdf: PdfPages,
        report_name: str,
        description: str,
        graph_note: str | None,
    ) -> None:
        description_lines = []
        for paragraph in textwrap.dedent(description).strip().splitlines():
            if paragraph.strip():
                description_lines.extend(
                    textwrap.wrap(
                        paragraph.strip(), width=cls.description_line_width
                    )
                )
            else:
                description_lines.append("")
        lines = description_lines
        if graph_note:
            lines.extend(["", graph_note])

        for first_line in range(0, len(lines), cls.text_lines_per_page):
            page_lines = lines[first_line:first_line + cls.text_lines_per_page]
            figure = plt.figure(figsize=cls.page_size)
            page_title = report_name
            if first_line:
                page_title += " (continued)"
            figure.text(
                0.05, 0.95, page_title, va="top", fontsize=16, weight="bold"
            )
            figure.text(
                0.05,
                0.89,
                "\n".join(page_lines),
                va="top",
                fontsize=8,
                family="monospace",
                linespacing=1.25,
            )
            pdf.savefig(figure)
            plt.close(figure)

    @classmethod
    def _write_graph(cls, pdf: PdfPages, graph: object) -> None:
        for normalized_graph in cls._normalize_graphs(graph):
            if isinstance(normalized_graph, plotly.graph_objects.Figure):
                cls._write_plotly_graph(pdf, normalized_graph)
            else:
                try:
                    pdf.savefig(normalized_graph, bbox_inches="tight")
                finally:
                    plt.close(normalized_graph)

    @classmethod
    def _normalize_graphs(cls, graph: object) -> list[typing.Any]:
        if isinstance(
            graph, (matplotlib.figure.Figure, plotly.graph_objects.Figure)
        ):
            return [graph]
        if isinstance(graph, matplotlib.axes.Axes):
            return [graph.figure]
        if isinstance(graph, Iterable):
            normalized_graphs = []
            for item in graph:
                for normalized_graph in cls._normalize_graphs(item):
                    if not any(
                        normalized_graph is existing_graph
                        for existing_graph in normalized_graphs
                    ):
                        normalized_graphs.append(normalized_graph)
            return normalized_graphs
        raise TypeError(f"Unsupported graph type: {type(graph).__name__}")

    @classmethod
    def _write_plotly_graph(
        cls, pdf: PdfPages, graph: plotly.graph_objects.Figure
    ) -> None:
        try:
            png = graph.to_image(format="png", width=800, height=500, scale=2)
        except Exception as error:  # pylint: disable=broad-exception-caught
            raise RuntimeError(
                "Static Plotly export failed. Install Chrome with "
                "'plotly_get_chrome -y' and try again."
            ) from error
        image = plt.imread(io.BytesIO(png), format="png")
        figure = plt.figure(figsize=cls.page_size)
        axis = figure.add_axes([0, 0, 1, 1])
        axis.imshow(image)
        axis.axis("off")
        pdf.savefig(figure)
        plt.close(figure)
