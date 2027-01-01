# ConFlowGen Spreadsheet Interface

For convenience, ConFlowGen comes with a spreadsheet interface.
This allows to create a spreadsheet file with all input data to be easily modified in
MS Excel, LibreOffice Calc, and similar
without the need to directly use the Python API.
Once ConFlowGen is installed, the command `conflowgen` is available in your command line.
It comes with its own help function:

```
$ conflowgen -h
usage: conflowgen [-h] [--overwrite] [--analyses] {create_input_spreadsheet,create_previews,create_container_flow,create_analyses,create_comparisons} source [to]

ConFlowGen Spreadsheet Interface -- the command line tool allows to create an XLSX file with all input distributions which the user can change and then read in again to create synthetic container flows and PDF
reports.

positional arguments:
  {create_input_spreadsheet,create_previews,create_container_flow,create_analyses,create_comparisons}
                        The action to perform
  source                The path (e.g., XLSX/SQLite filepath or PostgreSQL URL) to take as input for the action
  to                    The path (e.g.,XLSX/SQLite path or PostgreSQL URL) where the results of the action shall be stored. If omitted, the source path will be used as destination and SQLite will be used as the
                        default backend.

options:
  -h, --help            show this help message and exit
  --overwrite           Whether existing files shall be overwritten
  --analyses            Whether an analysis PDF shall be created after container flow generation
```

A short explanation of the commands:
- The command `create_input_spreadsheet` creates a spreadsheet file based on the current default distributions in
  ConFlowGen.
- The command `create_previews` reads a prepared spreadsheet file, prepares its SQLite or PostgreSQL scenario, and
  writes `<name>_previews.pdf` without generating containers. Review this PDF before generation if desired.
- The command `create_container_flow` prepares the scenario from the workbook and generates the container flow and CSV
  export. Add `--analyses` to create `<name>_analyses.pdf` after generation. Previews are not required.
- The command `create_analyses` prepares the scenario from the workbook and creates `<name>_analyses.pdf` without
  generating containers. To generate the container flow and analyses together, use `create_container_flow` with
  `--analyses`.
- The command `create_comparisons` opens an existing generated SQLite or PostgreSQL scenario and creates
  `<name>_comparisons.pdf`. It reconstructs the previews from the currently stored inputs and compares them with the
  generated data. The report includes quay-side, truck gate, rail gate, yard capacity, and yard throughput time series
  and their signed differences (analysis minus preview). No container flow is regenerated.

Every action requires a source path. For actions other than `create_input_spreadsheet`, the destination is optional and
defaults to a SQLite database with the source workbook's base name. Specify a SQLite path or PostgreSQL URL as the
destination to override this default. For SQLite, output files are stored next to the destination database. For
PostgreSQL, they are stored in the current working directory and named after the scenario.
For `create_comparisons`, the optional destination instead specifies a local PDF output base path, optionally ending in
`.pdf`. The suffix `_comparisons.pdf` is appended. The `--overwrite` flag only replaces the comparison PDF.

The PDFs contain every report registered in ConFlowGen, including its description and graph. Reports are assembled as
temporary Markdown documents, converted to self-contained HTML with A4 styling by Pandoc, and printed to PDF with
Chrome/Chromium. Chrome is also required for Plotly graph rendering. Install Pandoc and, if necessary, install Chrome
with `plotly_get_chrome -y`. Each report starts on a new page, and PDFs include numbered footers. Figures are embedded
as SVG, with tight bounding boxes for Matplotlib plots. Failed Plotly figures are replaced with installation warnings in the report.
Pass `--overwrite` to replace existing output files.

## Example

The spreadsheet in this folder has been created by running the following command on the CLI:

```
$ conflowgen create_input_spreadsheet SpreadsheetInterface.xlsx
```

You can open it in your preferred spreadsheet application such as
MS Excel or LibreOffice Calc.

After modifying all input data, you can optionally create and review the previews:

```
$ conflowgen create_previews SpreadsheetInterface.xlsx
```

This prepares `SpreadsheetInterface.sqlite` and creates `SpreadsheetInterface_previews.pdf` without generating
containers. Whether or not you created previews, generate the container flow, CSV export, and analyses with:

```
$ conflowgen create_container_flow SpreadsheetInterface.xlsx --analyses
```

To compare the previews with the generated flow, run:

```
$ conflowgen create_comparisons SpreadsheetInterface.sqlite
$ conflowgen create_comparisons SpreadsheetInterface.sqlite reports/custom.pdf --overwrite
```

The first command writes `SpreadsheetInterface_comparisons.pdf`; the second writes `reports/custom_comparisons.pdf`
(the output directory must already exist). A PostgreSQL scenario URL can be used instead of the SQLite file.
Use the same inputs that were used to generate the flow: the preview is calculated anew, not loaded from a previously
exported PDF. Missing time buckets are not filled with zero, so differences are only shown where both series have data.


## Workbook structure

Generated workbooks protect their worksheet structure and lock headings and metadata against accidental changes. The
distribution tables, container flow generation properties, and scheduled-vehicle data remain editable. Protection is
not password-protected. The `Container flow generation` worksheet includes an explanation for every property, including
the accepted date formats and the alternative duration/date inputs for the ramp-up and ramp-down periods.
The `ConFlowGen metadata` worksheet records the package version and description, along with the latest source commit's
short hash, date, and subject when Git metadata is available. Commit details are marked unavailable for installations
without Git history. It also includes a template format version, which identifies the workbook structure independently
of the package version.

The workbook opens on the `How to use` worksheet. This first worksheet summarizes the complete configuration,
preview, generation, CSV export, and PDF reporting workflows, including example commands and a reference to this README.

The generated workbook contains separate worksheets for each input distribution, i.e., the container length, container
weight, empty-container weight classes, storage requirement, mode of transport, truck arrival, and container dwell time
distributions, as well as a `Scheduled Vehicles` worksheet. The `Empty Container Weight` worksheet assigns one fixed
weight category to each container length; edit these values to change the weight class used for empty containers.

Each distribution sheet includes a native Excel visualization:
- Container lengths use a horizontal bar chart.
- Container weights use a clustered bar chart grouped by container length.
- Empty-container weight classes are configured directly by container length and do not have a percentage chart.
- Storage requirements use a 100% stacked bar chart for each container length.
- Modes of transport use a color-scaled delivered-by/picked-up-by matrix.
- Truck arrivals use a line chart across the 168 hours of the week.
- Container dwell times use a selectable probability curve. Choose the delivery vehicle, pickup vehicle, and storage
  requirement in the dropdown cells next to the chart.

Each visualization starts in the second row next to the populated data, with one empty column in between. Their formulas
and sample points are stored in the hidden `_chart_data` worksheet. The visualizations recalculate when the workbook is
opened and after input cells are edited.

Starting in row 30, the distribution sheets show live sums of the entered percentages. Container lengths and truck
arrivals have one total each; container weights, storage requirements, and modes of transport have one total per
conditional group. A sum below 95% or above 105% is highlighted yellow, and a warning appears in the adjacent cell.

The `Scheduled Vehicles` worksheet starts with five example services across deep-sea vessels, feeders, barges, and
trains. Edit or remove them as needed, and add scheduled services before running `create_container_flow`.

In `Scheduled Vehicles`, enter one row for each destination of a service and repeat the service details on each row.
For a service without destination-specific assignments, enter one row and leave `Next destination` and
`Destination percentage` blank. Destination percentages for a service must sum to 100%. Arrival intervals are in days; use
`-1` for a one-time arrival. Supported vehicle types are `train`, `barge`, `feeder`, and `deep_sea_vessel`. Trucks are
not scheduled through this worksheet; their arrivals are controlled by the truck arrival distribution.


## PostgreSQL support

If you want to have your ConFlowGen scenarios on a proper SQL server and not a local SQLite file, you may want to switch to PostgreSQL.
Install the PostgreSQL extra with `pip install conflowgen[postgres]`. Pass the connection URL instead of the filepath.
Credentials omitted from the URL are read from the standard PostgreSQL environment variables.

For a scenario stored in its own schema, append the schema name as a URL fragment:

```
$ conflowgen create_previews SpreadsheetInterface.xlsx "postgresql://localhost/conflowgen#demo_poc"
```

For a scenario stored in its own PostgreSQL database, use the database name as the final URL path segment without a
fragment:

```
$ conflowgen create_previews SpreadsheetInterface.xlsx "postgresql://localhost/demo_poc"
```

These commands create `demo_poc_previews.pdf` in the current directory. Pass the same destination to
`create_container_flow` with `--analyses` to generate the container flow, CSV export, and `demo_poc_analyses.pdf`.


## Complete pipeline automation

To frequently test whether the command line interface (still) works, there are dedicated GitHub Action workflows.
These are only relevant for contributors to this project.

The GitHub Actions workflow `.github/workflows/spreadsheet_interface.yaml` creates a fresh workbook, sets the scenario
from today through 30 days later, runs previews, and generates the container flow, CSV export, and analyses. The
resulting workbook and PDFs are uploaded as workflow artifacts.

The workflow `.github/workflows/spreadsheet_interface_postgresql.yaml` runs the same process with a PostgreSQL 16
service. It stores the scenario in the `spreadsheet_interface_pipeline` schema, verifies that containers were generated,
and uploads the workbook, PDFs, and CSV files.

The workflow `.github/workflows/spreadsheet_interface_powershell.yaml` runs `run_pipeline.ps1` on Windows and uploads
the workbook, SQLite database, PDFs, and CSV files.

For local execution, the PowerShell and Bash scripts provide the same pipeline and replace existing files with the
same names:

```powershell
.\run_pipeline.ps1
.\run_pipeline.ps1 -StartDate 2027-01-01 -EndDate 2027-01-31
```

```bash
bash run_pipeline.sh
START_DATE=2027-01-01 END_DATE=2027-01-31 bash run_pipeline.sh
```

Pass a workbook path as the first Bash argument or use `-WorkbookPath` in PowerShell. The `PYTHON` and `CONFLOWGEN`
environment variables can override the executable names.
