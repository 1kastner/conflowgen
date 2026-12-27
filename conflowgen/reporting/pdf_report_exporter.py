from __future__ import annotations

import copy
import datetime
import io
import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import typing
from collections.abc import Iterable
from contextlib import AbstractContextManager
from pathlib import Path

import matplotlib.axes
import matplotlib.figure
import matplotlib.gridspec
import matplotlib.pyplot as plt
import plotly.graph_objects
from choreographer.browsers.chromium import Chromium

from conflowgen.analyses.container_flow_by_vehicle_instance_analysis_report import (
    ContainerFlowByVehicleInstanceAnalysisReport,
)
from conflowgen.analyses.outbound_to_inbound_vehicle_capacity_utilization_analysis_report import (
    OutboundToInboundVehicleCapacityUtilizationAnalysisReport,
)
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
    """Write report descriptions and graphs to an A4 PDF via Markdown and Pandoc."""

    plotly_pixels_per_inch = 96
    page_margin = "20mm"
    page_margin_inches = 20 / 25.4
    logo_file_name = "conflowgen_logo_large.png"
    logo_width_inches = 3
    sankey_font_size = 16
    capacity_utilization_pdf_scale = 0.95
    sankey_margin: typing.ClassVar[dict[str, int]] = {
        "l": 200,
        "r": 220,
        "t": 120,
        "b": 100,
    }
    maximum_graph_width_inches = 210 / 25.4 - 2 * page_margin_inches
    maximum_graph_height_inches = 297 / 25.4 - 2 * page_margin_inches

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
        file_path = os.path.abspath(file_path)
        if os.path.exists(file_path) and not overwrite:
            raise FileExistsError(f"The file {file_path} already exists!")

        report_kwargs = cls._get_report_kwargs(start_date, end_date)
        temporary_path = cls._get_temporary_path(file_path)
        output_directory = os.path.dirname(file_path)

        with plot_backend("Agg"):
            try:
                with tempfile.TemporaryDirectory(
                    prefix=".conflowgen_report_", dir=output_directory
                ) as workspace:
                    markdown_path = Path(workspace) / "report.md"
                    cls._write_markdown(
                        markdown_path,
                        reports,
                        title,
                        scenario_name,
                        start_date,
                        end_date,
                        report_kwargs,
                    )
                    cls._compile_report(markdown_path, Path(temporary_path))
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
    def _write_markdown(
        cls,
        markdown_path: Path,
        reports: Iterable[type[AbstractReport]],
        title: str,
        scenario_name: str | None,
        start_date: datetime.datetime | None,
        end_date: datetime.datetime | None,
        report_kwargs: dict[str, datetime.datetime],
    ) -> None:
        (markdown_path.parent / "figures").mkdir()
        logo_path = markdown_path.parent / cls.logo_file_name
        shutil.copyfile(
            Path(__file__).resolve().parents[1] / "data" / cls.logo_file_name,
            logo_path,
        )
        lines = [
            "---",
            f"title: {json.dumps(title)}",
            "papersize: a4",
            f"geometry: {json.dumps(f'a4paper,margin={cls.page_margin}')}",
            "---",
            "",
            f"![]({cls.logo_file_name}){{width={cls.logo_width_inches}in .logo}}",
            "",
        ]
        lines.extend(["", ""])
        if scenario_name:
            lines.extend([f"**Scenario:** {scenario_name}", ""])
        lines.extend([f"**ConFlowGen version:** {__version__}", ""])
        lines.extend([f"**Report generation date:** {datetime.datetime.now().isoformat()}", ""])
        if start_date is not None or end_date is not None:
            date_filter = (
                f"**Analysis filter:** {cls._format_date(start_date)} to "
                f"{cls._format_date(end_date)}"
            )
            lines.extend([date_filter, ""])

        for report_index, report_class in enumerate(reports, start=1):
            cls._write_report(
                markdown_path, lines, report_index, report_class, report_kwargs
            )
        markdown_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    @classmethod
    def _compile_report(cls, markdown_path: Path, output_path: Path) -> None:
        html_path = markdown_path.with_suffix(".html")
        content_pdf_path = markdown_path.parent / "content.pdf"
        cls._write_html(markdown_path, html_path)
        cls._print_html_to_pdf(html_path, content_pdf_path)
        cls._add_page_numbers(content_pdf_path, output_path)

    @classmethod
    def _write_html(cls, markdown_path: Path, html_path: Path) -> None:
        pandoc = shutil.which("pandoc")
        if pandoc is None:
            raise RuntimeError("Creating PDF reports requires Pandoc. Install it and try again.")
        style_path = markdown_path.parent / "report.css"
        style_path.write_text(
            f"@page {{ size: A4; margin: {cls.page_margin}; }}\n"
            "body { margin: 0; font-family: sans-serif; }\n"
            "img { max-width: 100%; height: auto; }\n"
            "img.logo { display: block; margin-left: auto; margin-right: auto; }\n"
            "section.level2 { break-before: page; }\n",
            encoding="utf-8",
        )
        command = [
            pandoc,
            markdown_path.name,
            "--from=markdown",
            "--to=html5",
            "--standalone",
            "--section-divs",
            "--embed-resources",
            f"--css={style_path.name}",
            "--resource-path=.",
            f"--output={html_path.name}",
        ]
        cls._run_command(command, markdown_path.parent, "Pandoc HTML generation")

    @classmethod
    def _print_html_to_pdf(cls, html_path: Path, output_path: Path) -> None:
        chrome = Chromium.find_browser(skip_local=False)
        if chrome is None:
            raise RuntimeError(
                "Creating PDF reports requires Chrome or Chromium. Install it with "
                "'plotly_get_chrome -y' and try again."
            )
        command = [
            chrome,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={output_path}",
            html_path.resolve().as_uri(),
        ]
        cls._run_command(command, html_path.parent, "Chromium PDF printing")

    @staticmethod
    def _run_command(command: list[str], cwd: Path, description: str) -> None:
        try:
            subprocess.run(
                command,
                cwd=cwd,
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as error:
            details = error.stderr.strip() or error.stdout.strip()
            raise RuntimeError(f"{description} failed: {details}") from error

    @classmethod
    def _add_page_numbers(cls, content_pdf_path: Path, output_path: Path) -> None:
        try:
            from pypdf import PdfReader, PdfWriter
        except ImportError as error:
            raise RuntimeError(
                "Adding PDF page numbers requires the 'pypdf' package."
            ) from error

        reader = PdfReader(content_pdf_path)
        if not reader.pages:
            raise RuntimeError("The content PDF has no pages.")
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        for page_number, page in enumerate(writer.pages, start=1):
            cls._add_footer_page_number(page, page_number)
        with output_path.open("wb") as output_file:
            writer.write(output_file)

    @staticmethod
    def _add_footer_page_number(page, page_number: int) -> None:
        try:
            from pypdf import PdfReader
            from reportlab.pdfgen import canvas
        except ImportError as error:
            raise RuntimeError(
                "Adding PDF page numbers requires the 'pypdf' and 'reportlab' packages."
            ) from error

        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        buffer = io.BytesIO()
        overlay = canvas.Canvas(buffer, pagesize=(width, height))
        overlay.setFont("Helvetica", 9)
        overlay.drawCentredString(width / 2, 30, str(page_number))
        overlay.save()
        buffer.seek(0)
        page.merge_page(PdfReader(buffer).pages[0])

    @classmethod
    def _format_date(cls, date: datetime.datetime | None) -> str:
        return date.isoformat() if date is not None else "unbounded"

    @classmethod
    def _write_report(
        cls,
        markdown_path: Path,
        lines: list[str],
        report_index: int,
        report_class: type[AbstractReport],
        report_kwargs: dict[str, typing.Any],
    ) -> str:
        report = report_class()
        report_name = cls._get_report_name(report)
        if report_name == "Truck Gate Throughput Preview Report":
            report_kwargs["figsize"] = (cls.maximum_graph_width_inches, cls.maximum_graph_height_inches/5)
        lines.extend(
            [
                f"## {report_name}",
                "",
                textwrap.dedent(report.report_description).strip(),
                "",
            ]
        )
        try:
            graph = report.get_report_as_graph(
                **report_kwargs
            )
        except NotImplementedError:
            lines.extend(["*No graph version of this report is implemented.*", ""])
            return report_name
        if graph is not None:
            cls._write_graph(markdown_path, lines, report_index, graph, report_class)
        return report_name

    @classmethod
    def _get_report_name(cls, report: object) -> str:
        class_name = report.__class__.__name__
        return "".join(
            character if character.islower() else " " + character
            for character in class_name
        ).strip()

    @classmethod
    def _write_graph(
        cls,
        markdown_path: Path,
        lines: list[str],
        report_index: int,
        graph: object,
        report_class: type[AbstractReport],
    ) -> None:
        for figure_index, normalized_graph in enumerate(
            cls._normalize_graphs(graph), start=1
        ):
            if isinstance(normalized_graph, matplotlib.figure.Figure):
                if issubclass(
                    report_class, ContainerFlowByVehicleInstanceAnalysisReport
                ):
                    cls._arrange_vehicle_instance_subplots(normalized_graph)
                elif issubclass(
                    report_class,
                    OutboundToInboundVehicleCapacityUtilizationAnalysisReport,
                ):
                    cls._reduce_capacity_utilization_figure_size(normalized_graph)
            figure_path = (
                markdown_path.parent
                / "figures"
                / f"report_{report_index:03d}_figure_{figure_index:03d}.svg"
            )
            if isinstance(normalized_graph, plotly.graph_objects.Figure):
                try:
                    cls._write_plotly_graph(figure_path, normalized_graph)
                except RuntimeError as error:
                    lines.extend([f"*Warning: {error}*", ""])
                    continue
                width_inches, height_inches = cls._get_plotly_size(normalized_graph)
            else:
                width_inches, height_inches = cls._get_matplotlib_size(
                    normalized_graph
                )
                normalized_graph.savefig(
                    figure_path, format="svg", bbox_inches="tight"
                )
                plt.close(normalized_graph)
            width_inches, height_inches = cls._fit_graph_to_page(
                width_inches, height_inches
            )
            relative_path = figure_path.relative_to(markdown_path.parent).as_posix()
            lines.extend(
                [
                    f"![]({relative_path}){{width={width_inches:.3f}in height={height_inches:.3f}in}}",
                    "",
                ]
            )

    @classmethod
    def _reduce_capacity_utilization_figure_size(
        cls, figure: matplotlib.figure.Figure
    ) -> None:
        figure.set_size_inches(
            figure.get_size_inches() * cls.capacity_utilization_pdf_scale
        )
        figure.tight_layout()

    @staticmethod
    def _arrange_vehicle_instance_subplots(
        figure: matplotlib.figure.Figure,
    ) -> None:
        number_rows = (len(figure.axes) + 1) // 2
        grid = matplotlib.gridspec.GridSpec(number_rows, 2, figure=figure)
        for index, axis in enumerate(figure.axes):
            axis.set_subplotspec(grid[index])
        figure.set_size_inches(8, 10)
        figure.tight_layout()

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
        cls, figure_path: Path, graph: plotly.graph_objects.Figure
    ) -> None:
        width, height = cls._get_plotly_pixel_size(graph)
        if any(isinstance(trace, plotly.graph_objects.Sankey) for trace in graph.data):
            graph = copy.deepcopy(graph)
            title = graph.layout.title.text
            if title:
                wrapped_title = "<br>".join(
                    textwrap.wrap(
                        title.replace("<br>", ""),
                        width=80,
                        break_long_words=False,
                        break_on_hyphens=False,
                    )
                )
                graph.update_layout(title_text=wrapped_title)
            graph.update_layout(
                font_size=cls.sankey_font_size, margin=cls.sankey_margin
            )
        try:
            svg = graph.to_image(format="svg", width=width, height=height, scale=1)
        except Exception as error:  # pylint: disable=broad-exception-caught
            raise RuntimeError(
                "Static Plotly export failed. Install Chrome with "
                "'plotly_get_chrome -y' and try again."
            ) from error
        figure_path.write_bytes(svg)

    @staticmethod
    def _get_matplotlib_size(
        graph: matplotlib.figure.Figure,
    ) -> tuple[float, float]:
        bounding_box = graph.get_tightbbox(graph.canvas.get_renderer())
        return bounding_box.width, bounding_box.height

    @staticmethod
    def _get_plotly_pixel_size(graph: plotly.graph_objects.Figure) -> tuple[float, float]:
        return graph.layout.width or 800, graph.layout.height or 500

    @classmethod
    def _get_plotly_size(
        cls, graph: plotly.graph_objects.Figure
    ) -> tuple[float, float]:
        width, height = cls._get_plotly_pixel_size(graph)
        return width / cls.plotly_pixels_per_inch, height / cls.plotly_pixels_per_inch

    @classmethod
    def _fit_graph_to_page(
        cls, width_inches: float, height_inches: float
    ) -> tuple[float, float]:
        scale = min(
            1,
            cls.maximum_graph_width_inches / width_inches,
            cls.maximum_graph_height_inches / height_inches,
        )
        return width_inches * scale, height_inches * scale
