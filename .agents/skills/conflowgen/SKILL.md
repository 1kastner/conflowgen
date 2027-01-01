---
name: conflowgen
description: Use when creating, configuring, running, validating, comparing, or exporting ConFlowGen synthetic container-flow scenarios; covers the stateful Python API, the conflowgen CLI, SQLite and PostgreSQL workflows, previews, analyses, comparisons, and reproducibility.
user-invocable: true
---

# ConFlowGen

Use this skill for tasks involving ConFlowGen scenarios, databases, distributions, schedules, generation, previews, analyses, or exports.

## Core model

- ConFlowGen provides both a **stateful Python API** and a **`conflowgen` CLI** for its spreadsheet interface. Use the Python API for custom scripts and the CLI for spreadsheet-based workflows.
- Inputs and random seeds are persisted in the selected SQL database to make scenarios reproducible. SQLite is the default; PostgreSQL is also supported.
- Python 3.11 or newer is required.
- Read the repository `AGENTS.md` and the relevant API documentation before implementing a workflow.

## Recommended workflow

1. Install ConFlowGen for normal use:
   - From a local checkout: `pip install .`
   - From PyPI: `pip install conflowgen`

   For PostgreSQL, use `pip install '.[postgres]'` for a local checkout or `pip install 'conflowgen[postgres]'` from PyPI. The `dev` extra is only for contributors running tests and development tools; do not install it for normal use.
2. Choose the interface: use the CLI for spreadsheet-based workflows or the Python API for custom scripts. Clarify the scenario, database, time range, transport modes, input distributions, and desired export format.

3. For the CLI, run `conflowgen -h` and follow `examples/Spreadsheet_Interface/Readme.md`. The available actions are `create_input_spreadsheet`, `create_previews`, `create_container_flow`, `create_analyses`, and `create_comparisons`.

   ```bash
   conflowgen create_input_spreadsheet SpreadsheetInterface.xlsx
   conflowgen create_previews SpreadsheetInterface.xlsx
   conflowgen create_container_flow SpreadsheetInterface.xlsx --analyses
   conflowgen create_comparisons SpreadsheetInterface.sqlite
   ```

   PostgreSQL URLs can be used as source or destination instead of SQLite file paths; see the README for the URL formats.

4. For the Python API, use `examples/Python_Script/demo_poc.py` as the canonical minimal end-to-end example. Select or create a database with `DatabaseChooser`, using `DatabaseType.POSTGRESQL` with `PostgresConnectionConfig` for PostgreSQL, then configure the scenario with `ContainerFlowGenerationManager.set_properties`.
5. Configure vehicle services with `PortCallManager` and input distributions with the public `*DistributionManager` classes when using the Python API.
6. Run previews before generation: use the CLI `create_previews` action or `run_all_previews()` with the Python API, and review capacity, utilization, and other warnings.
7. Generate flows with the CLI `create_container_flow` action or `ContainerFlowGenerationManager.generate()` with the Python API. Then run analyses with the CLI `create_analyses` action, `--analyses`, or `run_all_analyses()` as appropriate.
8. For comparisons, use the CLI `create_comparisons` action or, in versions that expose the comparisons API, `run_all_comparisons()` with the Python API. It compares reconstructed previews with generated data and does not regenerate the container flow.
9. Export results with `ExportContainerFlowManager` when downstream simulation or optimization needs tabular data; the CLI generation action also provides CSV export.
10. Close the database connection with `database_chooser.close_current_connection()` when finished using the Python API.

## Safety and reproducibility

- Do not overwrite an existing user database or regenerate an existing scenario without explicit confirmation. Generation clears prior flow data.
- Prefer a new temporary database for experiments and use the public seeded-random APIs; do not use the global `random` module for generation logic.
- Keep scenario inputs in the database rather than relying only on ephemeral script state.
- Do not commit generated databases, exports, logs, or other runtime artifacts.

## Verification

For an end-to-end smoke test from a source checkout, run from the repository root:

```bash
MPLBACKEND=agg python examples/Python_Script/demo_poc.py
```

For a CLI smoke test, run:

```bash
conflowgen -h
```

Contributors changing code can install the `dev` extra and run focused tests for affected APIs. On Windows PowerShell, set `$env:MPLBACKEND="agg"` instead of prefixing the command.

## References

- `examples/Python_Script/demo_poc.py`
- `examples/Spreadsheet_Interface/Readme.md` for the CLI workflow
- `conflowgen/cli/spreadsheet/__init__.py` for CLI argument handling
- `conflowgen/comparisons/__init__.py` for comparison reports and API availability
- `conflowgen/__init__.py` for the public API facade
- `conflowgen/api/database_chooser.py` and `conflowgen/database_connection/postgres_database_connection.py` for database selection and PostgreSQL configuration
- `docs/` for background, API documentation, and notebooks
