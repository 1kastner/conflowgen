"""Generate reports for one 24,000 TEU vessel with an approximately 6,000 TEU call.

The call consists of approximately 3,000 TEU unloaded and 3,000 TEU loaded.
Trucks handle all landside flows, and vessel-to-vessel transshipment is disabled.
Each run creates a new output directory.
Creating the PDFs requires Pandoc and Chrome or Chromium.
"""

import datetime
import tempfile
from pathlib import Path

import conflowgen
from conflowgen.analyses import reports as analysis_reports
from conflowgen.comparisons import reports as comparison_reports
from conflowgen.previews import reports as preview_reports


def main() -> None:
    output_root = Path(__file__).resolve().parent / "export" / (
        "single_vessel_output_" + str(datetime.datetime.now()).replace(":", "-").replace(" ", "--").split(".")[0]
    )
    output_root.mkdir(parents=True, exist_ok=True)
    output_dir = Path(tempfile.mkdtemp(prefix="run_", dir=output_root))
    print(f"Output directory: {output_dir}", flush=True)

    conflowgen.setup_logger()
    database = conflowgen.DatabaseChooser(sqlite_databases_directory=str(output_dir))
    database.create_new_sqlite_database("single_vessel.sqlite", assume_tas=True)
    try:
        generation = conflowgen.ContainerFlowGenerationManager()
        generation.set_properties(
            name="Single 24,000 TEU vessel",
            start_date=datetime.date(2024, 1, 1),
            end_date=datetime.date(2024, 1, 22),
            transportation_buffer=0.01,
        )

        mode = conflowgen.ModeOfTransport
        distribution_manager = conflowgen.ModeOfTransportDistributionManager()
        distribution = distribution_manager.get_mode_of_transport_distribution()
        for vessel_mode in (mode.deep_sea_vessel, mode.feeder):
            distribution[vessel_mode] = {
                pickup: float(pickup == mode.truck) for pickup in mode
            }
        distribution[mode.truck] = {
            pickup: float(pickup == mode.deep_sea_vessel) for pickup in mode
        }
        distribution_manager.set_mode_of_transport_distribution(distribution)

        conflowgen.PortCallManager().add_vehicle(
            vehicle_type=mode.deep_sea_vessel,
            service_name="Single vessel",
            vehicle_arrives_at=datetime.date(2024, 1, 11),
            vehicle_arrives_at_time=datetime.time(12),
            vehicle_capacity=24000,
            inbound_container_volume=3000,
        )

        conflowgen.PdfReportExporter.export(
            preview_reports,
            str(output_dir / "previews.pdf"),
            title="Single vessel previews",
            scenario_name="24,000 TEU vessel; approximately 6,000 TEU call",
        )
        generation.generate(seed=42)
        conflowgen.PdfReportExporter.export(
            analysis_reports,
            str(output_dir / "analyses.pdf"),
            title="Single vessel analyses",
            scenario_name="24,000 TEU vessel; approximately 6,000 TEU call",
        )
        conflowgen.PdfReportExporter.export(
            comparison_reports,
            str(output_dir / "comparisons.pdf"),
            title="Single vessel comparisons",
            scenario_name="24,000 TEU vessel; approximately 6,000 TEU call",
        )
    finally:
        database.close_current_connection()

    print(f"Reports and scenario database saved in {output_dir}")


if __name__ == "__main__":
    main()
