# AGENTS.md

Guidance for AI coding agents working on **ConFlowGen**. All code, comments, docstrings, documentation, and commit messages are written in **English**.

## Quick Reference

```bash
pip install .                                            # User installation from a checkout
pip install -e .[dev]                                    # Contributor installation
conflowgen -h                                            # CLI smoke test
MPLBACKEND=agg python -m pytest -x --failed-first        # Full test suite (dev extra required)
flake8 && ruff check && pylint conflowgen                # Lint (all must pass; dev extra required)
MPLBACKEND=agg python examples/Python_Script/demo_poc.py # End-to-end smoke test
```

For a new user, install ConFlowGen first, then choose the CLI spreadsheet workflow or the Python API.

Command examples use Git Bash syntax. In Windows PowerShell, replace `MPLBACKEND=agg <cmd>` with `$env:MPLBACKEND="agg"; <cmd>`, and build the docs with `.\make.bat html` instead of `make html`.

## Project Overview

**ConFlowGen** (Python package `conflowgen`) is the **Con**tainer **Flow** **Gen**erator: a Python library that generates synthetic container flows typical for maritime seaport container terminals, with a focus on yard operations. It is developed at the Institute of Maritime Logistics, Hamburg University of Technology (TUHH), and published under the MIT license.

- **Current version:** Defined in `conflowgen/metadata.py` and mirrored in `CITATION.cff`; bump both together when releasing.
- **Distribution:** PyPI (`pip install conflowgen`) and conda-forge (`conda install conda-forge::conflowgen`).
- **Usage model:** ConFlowGen is a **stateful Python library** with a **`conflowgen` CLI** for its spreadsheet interface. Users can import `conflowgen` for custom workflows or use the CLI actions `create_input_spreadsheet`, `create_previews`, `create_container_flow`, `create_analyses`, and `create_comparisons`. SQLite is the default database; PostgreSQL is also supported. Generated data can be exported as tabular data (CSV/XLS/XLSX) for downstream simulation or optimization models (e.g., Siemens Plant Simulation).
- **Supported Python:** `>=3.11` (`pyproject.toml`), while CI runs tests, linting, docs, and demos on Python 3.11, 3.13, and 3.15. Write code compatible with 3.11+ and use `from __future__ import annotations` for new-style type hints.

## Technology Stack

- **Packaging:** `setuptools` via `pyproject.toml` (dependencies and metadata) plus a thin `setup.py` that dynamically loads version/license/author/description from `conflowgen/metadata.py` and `Readme.md`. `requirements.txt` only contains `.` (installs the local package).
- **Database / ORM:** `peewee >=3` with SQLite (`journal_mode=wal`, `foreign_keys=1`) and PostgreSQL support (install the `postgres` extra). Models share a `peewee.DatabaseProxy` (`conflowgen/domain_models/base_model.py`).
- **Statistics & numerics:** `scipy >=1.10.0-rc1` (minimum pinned for CVE-2023-25399; continuous distributions), `numpy`.
- **Export:** `pandas >=1`, `openpyxl` (Excel), `PyYAML` (column/scenario metadata export), `pypdf` + `reportlab` (PDF page numbers); report figures are embedded as SVG.
- **Plotting:** `matplotlib` (static charts), `plotly` + `kaleido>=1.0` (interactive Sankey diagrams and static image export). Kaleido 1.x requires a local Chrome installation (`plotly_get_chrome -y`).
- **Documentation tooling:** Local `enum_autodoc` Sphinx extension (`docs/enum_autodoc.py`) documents enum members alongside `autodoc`.
- **Dev tooling (`pip install -e .[dev]`):** `pytest`, `pytest-cov`, `pytest-xdist`, `pytest-github-actions-annotate-failures`, `parameterized`, `seaborn`, `nbconvert`, `nbformat`, `sphinx >=6.2`, `sphinx-rtd-theme`, `sphinx-toolbox >=3`, `myst-parser`, `sphinxcontrib-bibtex >=2.4`, `sphinxcontrib-svg2pdfconverter[CairoSVG]`, `sphinx-last-updated-by-git`, `nbsphinx`, `ipython`, `ipykernel`, `docutils`, `sphinx_simplepdf`, `pylint`, `flake8`, `ruff`, `setuptools`, `build`, `twine`, `sphinx-tabs`.
- **External tools:** `pandoc` (Markdown-to-HTML reports and documentation), `git-lfs` (tracks `*.sqlite`, `*.xlsx`, `*.spp`), Google Chrome/Chromium (HTML-to-PDF reports and static Plotly rendering), and LaTeX/TeX Live (PDF documentation).

## Repository & Module Organization

```text
conflowgen/                  # Main Python package
├── __init__.py              # Public API facade: re-exports managers, previews, analyses, comparisons, reports, enums, named tuples
├── metadata.py              # Single source of truth for __version__, __license__, __author__, __description__
├── api/                     # User-facing stateful managers (DatabaseChooser, ContainerFlowGenerationManager,
│                            #   PortCallManager, ExportContainerFlowManager, *DistributionManager)
├── cli/                     # Spreadsheet command-line interface and pipeline actions
├── application/             # Application layer
│   ├── models/              #   Peewee models: ContainerFlowGenerationProperties, RandomSeedStore
│   ├── repositories/        #   DB access & random seed persistence (RandomSeedStoreRepository)
│   ├── services/            #   ExportContainerFlowService, VehicleCapacityManager, dwell-time/volume calculators
│   ├── reports/             #   ContainerFlowStatisticsReport (logged during generation)
│   └── data_types/          #   Application enums (ExportFileFormat)
├── domain_models/           # Domain layer
│   ├── base_model.py        #   BaseModel + database_proxy
│   ├── container.py         #   Container entity (weight, length, storage requirement, inbound/outbound links)
│   ├── vehicle.py           #   LargeScheduledVehicle, DeepSeaVessel, Feeder, Barge, Train, Truck
│   ├── large_vehicle_schedule.py  # Schedule and Destination entities
│   ├── arrival_information.py     # Truck delivery/pickup time windows
│   ├── data_types/          #   Enums: ModeOfTransport, ContainerLength (TEU mapping), StorageRequirement
│   ├── field_types/         #   Custom Peewee fields persisting enums as strings
│   ├── distribution_models/       # Peewee tables storing input distributions
│   ├── distribution_repositories/ # Normalization of discrete probability distributions
│   ├── distribution_seeders/      # Default distribution values seeded into new databases
│   ├── distribution_validators.py # Validation of user-supplied distributions
│   ├── factories/           # VehicleFactory, ContainerFactory, FleetFactory, ScheduleFactory (domain invariants)
│   └── repositories/        # ScheduleRepository, LargeScheduledVehicleRepository
├── flow_generator/          # Core generation pipeline (ContainerFlowGenerationService and step managers/services)
├── database_connection/     # SQLite and PostgreSQL connections, schema setup, and table creation
├── previews/                # Pre-generation KPI checks (from schedules + input distributions) + *_report.py classes
├── analyses/                # Post-generation KPI analyses (from generated data) + *_report.py classes
├── comparisons/             # Preview-versus-analysis comparisons and comparison reports
├── reporting/               # AbstractReport (Matplotlib/Plotly variants), AutoReporter, PlainText/Markdown formatters
├── data_summaries/          # DataSummariesCache (in-memory query cache for previews/analyses)
├── descriptive_datatypes/   # Public NamedTuple result types and FlowDirection enum
├── tools/                   # ContinuousDistribution (ClippedLogNormal, Uniform), DistributionApproximator,
│                            #   WeeklyDistribution, docstring_parameter, hashable
├── logger/                  # setup_logger for the "conflowgen" logger
├── data/                    # Default runtime folders plus packaged resources such as the report title-page logo
└── tests/                   # Test suite mirroring the package layout (unittest.TestCase classes run by pytest)
docs/                        # Sphinx docs (conf.py, api.rst, background.rst, references.bib, notebooks/*.ipynb)
examples/
├── Python_Script/           # demo_poc.py (fast end-to-end smoke test), demo_DEHAM_CTA.py, demo_continental_gateway.py, demo_Salalah.py, etc.
├── Jupyter_Notebook/        # Example notebooks + conda environment.yml / Windows env scripts
├── Spreadsheet_Interface/   # CLI workbook workflow and pipeline scripts
└── Plant_Simulation/        # Plant Simulation v16 .spp template model and sample Excel exports
.working-library-versions/   # Snapshot of known-good dependency versions (requirements.txt)
.github/workflows/           # GitHub Actions CI pipelines
```

## Runtime Architecture & Data Flow

1. **Database selection:** `DatabaseChooser` opens or creates a SQLite file (default directory: `conflowgen/data/databases/`) or a PostgreSQL database/schema and initializes `database_proxy`. Creating a new scenario creates all tables (`database_connection/create_tables.py`) and seeds default input distributions (`domain_models/distribution_seeders/`). There are no schema migrations — schema changes require recreating scenarios.
2. **Input configuration:** Users set distributions via `*DistributionManager` classes (normalized and validated in `api/__init__.py`), add vessel/train/barge services via `PortCallManager`, and set scenario dates, `transportation_buffer`, and ramp-up/ramp-down periods via `ContainerFlowGenerationManager.set_properties`. All inputs and random seeds are persisted in the selected SQL database for reproducibility.
3. **Previews (optional):** `run_all_previews()` evaluates expected terminal KPIs from the schedules and input distributions before any containers are generated.
4. **Generation:** `ContainerFlowGenerationManager.generate(overwrite=True, seed=None)` runs `ContainerFlowGenerationService.generate()`. By default, prior flow data is cleared; `overwrite=False` skips generation when data already exists. `seed` overrides random seeds for one invocation. Freshness can be checked with `container_flow_data_exists()`, `container_flow_data_is_up_to_date()`, `get_modified_input_tables()`, `get_input_table_last_modified()`, and `get_last_successful_generation()`. The service executes the multi-step pipeline: create scheduled vehicle instances and their inbound containers, assign containers to outbound scheduled vehicles, generate trucks picking up import containers, allocate export containers delivered by trucks to outbound vehicles, generate trucks delivering export containers, and assign next destinations.
5. **Analyses:** `run_all_analyses()` computes post-hoc KPIs on the generated data. Shared database aggregations are memoized with `@DataSummariesCache.cache_result`; the cache is automatically cleared on database switches or regeneration.
6. **Comparisons (when available):** On branches that expose the comparisons API (for example, `docs/comparisons-api-notebook`), `run_all_comparisons()` reconstructs previews from the schedules and input distributions in the selected database and compares them with generated data; it does not regenerate the container flow. The CLI `create_comparisons` action provides the corresponding spreadsheet workflow. Check API availability before calling the Python function on other branches.
7. **Export:** `ExportContainerFlowManager.export()` converts Peewee tables to flattened pandas DataFrames (resolving 1:1 foreign keys, dropping/renaming internal columns) and writes `containers`, `trucks`, `deep_sea_vessels`, `feeders`, `barges`, and `trains` files plus `metadata.yaml` (generated from Peewee field `help_text`).

## Setup, Build, and Test Commands

Run commands from the repository root unless noted otherwise.

### User installation

From a local checkout:

```bash
pip install .
```

From PyPI:

```bash
pip install conflowgen
```

For PostgreSQL, use `pip install '.[postgres]'` from a checkout or `pip install 'conflowgen[postgres]'` from PyPI. The `dev` extra is only for contributors.

### Development installation

```bash
python -m venv .venv
pip install -e .[dev]
```

Also install `pandoc` (for HTML reports and docs), Chrome/Chromium (for PDF reports and Plotly), `git-lfs` (for `.sqlite`, `.xlsx`, `.spp` files), and LaTeX/TeX Live (for PDF documentation).

### Prepared SQLite databases

Documentation builds and notebook tests use prepared SQLite databases in `docs/notebooks/data/prepared_dbs/`. The docs and linkcheck workflows currently download `demo_poc.sqlite` and `demo_deham_cta.sqlite`; Read the Docs and `docs/download_prepared_sqlite_databases.ps1` additionally download `demo_continental_gateway.sqlite`.

- Download the databases with PowerShell: `docs/download_prepared_sqlite_databases.ps1` (fetches all three from `https://media.tuhh.de/mls/software/conflowgen/docs/data/prepared_dbs/`).
- If you change the database schema, regenerate the affected databases with your updated code using `examples/Python_Script/demo_poc.py`, `demo_DEHAM_CTA.py`, and `demo_continental_gateway.py`, and copy the resulting `.sqlite` files into `docs/notebooks/data/prepared_dbs/`.

### Running tests

```bash
# Full suite (headless matplotlib) as run in CI / run_ci_light.bat
MPLBACKEND=agg python -m pytest --exitfirst --verbose --failed-first --cov="./conflowgen" --cov-report html

# Run a specific test file or test case
python -m pytest conflowgen/tests/api/test_database_chooser.py
python -m pytest -k test_happy_path_no_mocking
```

- HTML coverage report: `htmlcov/index.html` (note: `htmlcov/` is not in `.gitignore`; `.coverage` is).
- `pytest.ini` disables `pytest-xdist` by default (`addopts = -p no:xdist`) and filters known Jupyter/`zmq` event-loop warnings (benign on Windows).
- The full suite includes slow notebook tests (600s timeout per notebook). For fast feedback, run only affected paths (e.g., `python -m pytest conflowgen/tests/api/`); to parallelize despite the disabled-by-default xdist, run `python -m pytest -o addopts="" -n auto`.

### Linting and code quality

The lint commands used across `.github/workflows/linting.yml` and `run_ci_light.bat` are:

```bash
flake8
ruff check
pylint conflowgen
pylint setup.py
pylint conflowgen.tests
pylint conflowgen.cli
pylint conflowgen.cli.spreadsheet
```

The GitHub Actions workflow checks `conflowgen.cli`; the batch script checks `setup.py` and `conflowgen.cli.spreadsheet`.

`.flake8` excludes `.venv`, `.venv-*`, `venv`, and `build` — keep extra virtualenvs outside these patterns or add them to the exclude list.

### Building documentation

From `docs/` (requires the prepared SQLite databases):

```bash
cd docs
make html SPHINXOPTS="-W --keep-going"        # Windows CMD/PowerShell: .\make.bat html
cd ..
python -m sphinx -W --keep-going ./docs/ ./docs/_build/linkcheck/ -b linkcheck
```

Output landing page: `docs/_build/html/index.html`. Notebooks in `docs/notebooks/` are executed on every build (`nbsphinx_execute = "always"`).

To generate the PDF documentation from the repository root, run:

```bash
cd docs
make latexpdf SPHINXOPTS="-W --keep-going"       # Windows CMD/PowerShell: .\make.bat latexpdf
cd ..
```

The PDF is written to `docs/_build/latex/conflowgen.pdf`. PDF generation requires a LaTeX installation; the CI workflow installs the required TeX Live packages.

### End-to-end smoke test

```bash
MPLBACKEND=agg python examples/Python_Script/demo_poc.py
```

For the spreadsheet CLI, run `conflowgen -h` and follow `examples/Spreadsheet_Interface/Readme.md`.

Run `examples/Python_Script/demo_DEHAM_CTA.py` as well after major changes. On Windows, `run_ci_light.bat` executes installation, tests with coverage, all linters, docs build, linkcheck, and `demo_poc.py` in one step (it skips CodeQL and fresh conda installation).

### Troubleshooting

- **Docs build or notebook tests fail:** The prepared SQLite databases are missing — download them as described in "Prepared SQLite databases". Notebooks in `docs/notebooks/` are executed on every docs build.
- **Plotly static image export fails:** Kaleido 1.x requires a local Chrome installation — run `plotly_get_chrome -y`.
- **PDF report generation fails:** Install `pandoc` and Chrome/Chromium. The exporter builds temporary Markdown and A4-styled HTML, prints it with headless Chromium, and uses `pypdf`/`reportlab` for the TOC and page numbers. Failed Plotly figures are replaced with installation warnings so the remaining report is still produced.
- **`zmq` event-loop / `setDaemon` warnings during tests:** Known benign noise on Windows, filtered in `pytest.ini`.

## Code Style Guidelines & Conventions

- **Formatting:** 4-space indentation. Maximum line length is `150` for flake8 and pylint (bare URLs exempt), and unchecked (`E501` ignored) in ruff. Pylint caps modules at 1000 lines (`C0302`).
- **Naming (enforced by `.pylintrc`):** `snake_case` for modules, functions, methods, variables, and arguments; `PascalCase` for classes; `UPPER_CASE` for constants. Allowed short names: `i`, `j`, `k`, `_`, `df`, `ax`, `gs`, `x`, `xs`, `mu`, `sd`. Placeholder/unused variables match `_*`, `dummy`, `ignored_*`, or `unused_*`.
- **Docstrings:** Google style (rendered by Sphinx Napoleon with `napoleon_preprocess_types = True`). Only public API modules, classes, and functions are required to have docstrings (`C0114`/`C0115`/`C0116` are disabled globally). Use `@docstring_parameter` (`conflowgen.tools`) to inject shared values into docstrings. Document public enums with `# doc: ...` comments or adjacent string literals; the local `enum_autodoc` extension includes them in Sphinx autodoc output.
- **Type hints:** Use standard Python type hints. Annotate Peewee model fields with their Python types (e.g., `weight: int = IntegerField(...)`) because Peewee descriptors otherwise hide types from static analysis. Newer modules use `from __future__ import annotations`.
- **Assertions & exceptions:** Internal invariants and parameter sanity checks commonly use `assert` with descriptive messages. Domain errors use explicit `Exception` subclasses defined in the module where they are raised (e.g., `MissingInformationException` in `vehicle_factory.py`).
- **Logging:** Always obtain `logging.getLogger("conflowgen")`. Library code must never call `setup_logger()` or add handlers; that is left to user scripts.
- **Randomness & reproducibility:** Do not use the global `random` module for generation logic. Obtain a seeded generator via `get_initialised_random_object(self.__class__.__name__)` (`application/repositories/random_seed_store_repository.py`) or use `DistributionApproximator`, so seeds are recorded in `RandomSeedStore` and scenarios remain reproducible.
- **Comments:** Keep comments minimal and focused on domain rationale, non-obvious workarounds, or external references. `# pylint: disable=...` and `# noinspection ...` are used sparingly for known false positives (e.g., Peewee internals).
- **Dependencies:** Keep version constraints as loose as possible (`Contributing.md`); only pin upper/lower bounds for known breakages or CVEs. Record known-good environments in `.working-library-versions/requirements.txt`.

### Common change recipes

- **New public API symbol:** Re-export it in `conflowgen/__init__.py` and add it to `docs/api.rst`.
- **New Peewee model/table:** Subclass `BaseModel`, register it in `conflowgen/database_connection/create_tables.py`, and regenerate the prepared SQLite databases in `docs/notebooks/data/prepared_dbs/`.
- **New preview, analysis, or comparison:** Implement the computation or comparison class and a paired `*_report.py` subclass of `AbstractReport` (use `AbstractReportWithMatplotlib` or `AbstractReportWithPlotly` for graphs), then register the report class in the appropriate `reports` list (`conflowgen/previews/__init__.py`, `conflowgen/analyses/__init__.py`, or `conflowgen/comparisons/__init__.py`). Expose any public runner through `conflowgen/__init__.py` and `docs/api.rst`.

## Testing Instructions & Strategy

- **Framework:** Standard-library `unittest.TestCase` classes discovered and run by `pytest`, using `unittest.mock` and `parameterized` where appropriate. The root `conftest.py` suppresses Plotly figure display during tests.
- **Placement:** Tests live in `conflowgen/tests/` and mirror the source tree (`tests/api/`, `tests/cli/`, `tests/comparisons/`, `tests/domain_models/`, `tests/flow_generator/`, `tests/analyses/`, `tests/previews/`, etc.).
- **Database isolation:** Use an in-memory SQLite database so tests have no filesystem side effects:
  - Call `setup_sqlite_in_memory_db()` from `conflowgen/tests/substitute_peewee_database.py` in `setUp`, create only the required tables, and seed needed distributions.
  - Always reset `DataSummariesCache` when swapping databases (the helper above does this).
- **Plots:** Set `MPLBACKEND=agg` for headless runs. Test classes that create matplotlib figures can inherit from `UnitTestCaseWithMatplotlib` (`conflowgen/tests/autoclose_matplotlib.py`) to close all figures in `tearDown`.
- **Notebooks:** `conflowgen/tests/notebooks/test_run_notebooks.py` executes selected `.ipynb` files via `nbconvert.ExecutePreprocessor` (600s timeout per notebook).
- **Coverage:** `.coveragerc` omits `conflowgen/tests/*`, `demo/*`, `docs/conf.py`, `setup.py`, and `conflowgen/logger/logger.py`, and excludes `@abstract`, `@abc.abstract`, `raise NotImplementedError`, and `pragma: no cover`. Codecov project/patch checks are informational (`codecov.yml`). Every new feature should include tests (`Contributing.md`).

## CI, Release, and Deployment Processes

- **Pre-push requirement:** From the repository root, run `./run_ci_light.sh` successfully (exit code 0) before pushing any changes. Resolve all failures and rerun it; do not push until it passes.

- **GitHub Actions (`.github/workflows/`):**
  - `unittests.yaml`: Python 3.11/3.13/3.15 matrix on Ubuntu with a PostgreSQL 16 service; installs `.[dev,postgres]`, downloads `demo_poc.sqlite`, runs SQLite and PostgreSQL tests with coverage and JUnit XML, uploads to Codecov.
  - `linting.yml`: Python 3.11/3.13/3.15 matrix; runs `pylint conflowgen`, `pylint conflowgen.tests`, `pylint conflowgen.cli`, `flake8`, and `ruff check`.
  - `docs.yaml`: Python 3.11/3.13/3.15; installs Pandoc and TeX Live, downloads prepared DBs, builds HTML and PDF docs with `-W --keep-going`, and uploads artifacts.
  - `docs-linkcheck.yaml`: Python 3.11; downloads prepared DBs and runs Sphinx `linkcheck` with `-W --keep-going`.
  - `copilot-code-review.yml`: Prepares the Copilot review environment on Python 3.13 with PostgreSQL and `demo_poc.sqlite`.
  - `demo.yaml`: Python 3.11/3.13/3.15 × editable/non-editable pip install; runs `demo_poc.py`.
  - `demo_postgresql.yaml`: Python 3.11/3.13/3.15 × editable/non-editable pip install with a PostgreSQL 16 service; installs `.[postgres]` and runs `demo_poc_postgresql.py`.
  - `installation-from-remote.yaml`: Weekly and on PRs; installs the published `conflowgen` package from conda-forge (Linux/Windows) and PyPI (Ubuntu/Windows) and runs `python -m pytest --pyargs conflowgen`.
  - `conda-installation.yaml` / `conda-installation-not-in-path.yaml`: Verify Windows conda environment setup from `examples/Jupyter_Notebook/`.
  - `citation.yml`: Validates `CITATION.cff` with `cffconvert` on Python 3.11.
  - `codeql-analysis.yml`: GitHub CodeQL analysis for Python 3.11.
  - `spreadsheet_interface*.yaml`: Python 3.11/3.13/3.15 matrices running the spreadsheet pipelines, with versioned artifact names.
- **Read the Docs (`.readthedocs.yaml`):** Ubuntu with latest Python; installs `.[dev]` and builds `docs/conf.py`. When `IS_RTD` is set, `docs/conf.py` downloads all three prepared databases and installs Chrome via `plotly_get_chrome -y` for Kaleido.
- **Publishing a release:**
  1. Manually bump `__version__` in `conflowgen/metadata.py` and `version` in `CITATION.cff`.
  2. Clean previous artifacts, build sdist/wheel, and validate with `prepare_publish.bat` (or `python -m build` and `python -m twine check dist/*`).
  3. Upload to TestPyPI (`twine upload -r testpypi dist/*`) for verification, then to PyPI (`twine upload dist/*`).
  4. Update the conda recipe separately in the `conda-forge/conflowgen-feedstock` repository.
  5. Create a GitHub Release (GitHub and Zenodo archiving are triggered from git tags/releases).

## Security Considerations

- **Execution model:** ConFlowGen does not expose a network service; PostgreSQL scenarios use the configured database server. `.pylintrc` intentionally disables `W0122` (`exec-used`) because `setup.py` executes `conflowgen/metadata.py` locally to read package metadata.
- **Vulnerable dependency floor:** Keep `scipy >=1.10.0-rc1` — the lower bound was introduced specifically to exclude CVE-2023-25399.
- **Credentials:** `.pypirc` (PyPI upload tokens) is gitignored. Never commit credentials or `.env` files.
- **Generated artifacts & large files:** Runtime databases (`conflowgen/data/databases/*.sqlite`), exports (`conflowgen/data/exports/`), logs (`*.log`), and example outputs are gitignored. Binary `.sqlite`, `.xlsx`, and `.spp` files are tracked via Git LFS (`.gitattributes`); do not commit large generated binaries outside LFS.
