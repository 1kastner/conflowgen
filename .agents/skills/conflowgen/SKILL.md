---
name: conflowgen
description: Use when creating, configuring, running, validating, or exporting ConFlowGen synthetic container-flow scenarios; covers the stateful Python API, SQLite workflows, previews, analyses, and reproducibility.
user-invocable: true
---

# ConFlowGen

Use this skill for tasks involving ConFlowGen scenarios, databases, distributions, schedules, generation, previews, analyses, or exports.

## Core model

- ConFlowGen is a **stateful Python library**, not a CLI application or web service. There are no console entry points; use the public Python API.
- Inputs and random seeds are persisted in SQLite to make scenarios reproducible.
- Python 3.11 or newer is required.
- Read the repository `AGENTS.md` and the relevant API documentation before implementing a workflow.

## Recommended workflow

1. Clarify the scenario, database, time range, transport modes, input distributions, and desired export format.
2. Install the development package from the repository root when needed:

   ```bash
   pip install -e .[dev]
   ```

3. Use `examples/Python_Script/demo_poc.py` as the canonical minimal end-to-end example. Do not invent a ConFlowGen CLI.
4. Select or create a database with `DatabaseChooser`, then configure the scenario with `ContainerFlowGenerationManager.set_properties`.
5. Configure vehicle services with `PortCallManager` and input distributions with the public `*DistributionManager` classes.
6. Run `run_all_previews()` before generation and review capacity, utilization, and other warnings.
7. Generate flows with `ContainerFlowGenerationManager.generate()`, then run `run_all_analyses()`.
8. Export results with `ExportContainerFlowManager` when downstream simulation or optimization needs tabular data.
9. Close the database connection with `database_chooser.close_current_connection()` when finished.

## Safety and reproducibility

- Do not overwrite an existing user database or regenerate an existing scenario without explicit confirmation. Generation clears prior flow data.
- Prefer a new temporary database for experiments and use the public seeded-random APIs; do not use the global `random` module for generation logic.
- Keep scenario inputs in the database rather than relying only on ephemeral script state.
- Do not commit generated SQLite databases, exports, logs, or other runtime artifacts.

## Verification

For an end-to-end smoke test, run from the repository root:

```bash
MPLBACKEND=agg python examples/Python_Script/demo_poc.py
```

Run focused tests for affected APIs when changing code. On Windows PowerShell, set `$env:MPLBACKEND="agg"` instead of prefixing the command.

## References

- `examples/Python_Script/demo_poc.py`
- `conflowgen/__init__.py` for the public API facade
- `docs/` for background, API documentation, and notebooks
