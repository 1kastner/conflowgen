# Copilot code review instructions

These instructions apply to code reviews across the ConFlowGen repository. Read the root `AGENTS.md` for the project overview, architecture, coding conventions, development commands, testing strategy, and security context. Treat it as the primary source of repository-specific context; do not restate or override it unnecessarily.

## Review priorities

Prioritize actionable defects introduced by the pull request. Report findings only when there is a concrete, explainable risk and a clear remediation. Focus on:

1. **Correctness and domain invariants**
   - Check container-flow generation, vehicle scheduling, inbound/outbound container assignment, time windows, capacities, and transport-mode relationships against the existing domain model.
   - Look for boundary-condition errors, invalid state transitions, incorrect date/time handling, and mishandling of empty or unusual inputs.
   - Check that validation is performed at the appropriate API, service, repository, or domain boundary.

2. **Database and persistence**
   - Preserve the shared Peewee `database_proxy` lifecycle and ensure models use the established `BaseModel` conventions.
   - For new Peewee models or tables, check registration in `conflowgen/database_connection/create_tables.py` and whether database initialization/seeding is updated.
   - Consider both SQLite and PostgreSQL behavior where relevant. Do not assume SQLite-specific SQL or types work unchanged on PostgreSQL.
   - Remember that the project has no database migration mechanism: schema changes can require recreating prepared databases and updating affected fixtures or documentation.
   - Check transaction boundaries, foreign-key behavior, query efficiency, and database-switching behavior.

3. **Randomness and reproducibility**
   - Generation logic must use the project's persisted/seeded random-number facilities, not the global `random` module or untracked random state.
   - Verify that changes do not break repeatability for a given scenario and stored seed.

4. **Caching and derived data**
   - Check whether changes to database selection, generated data, or source records require invalidating `DataSummariesCache`.
   - Ensure cached aggregations cannot return stale or cross-database results.

5. **Public API and compatibility**
   - Check whether new public classes, functions, enums, or result types need re-exporting from `conflowgen/__init__.py` and documenting in `docs/api.rst`.
   - Avoid accidental breaking changes to existing public APIs, exported column names, file formats, or documented behavior.
   - Check that exported metadata remains consistent with Peewee field definitions and existing export conventions.

6. **Tests and documentation**
   - New behavior and bug fixes should have focused regression tests; tests should follow the existing pytest/unittest structure.
   - Prefer isolated in-memory SQLite tests using the repository's database test helpers. Add or adapt PostgreSQL coverage when database-specific behavior is affected.
   - Check relevant edge cases, failure paths, and deterministic behavior, not only the happy path.
   - Update user-facing documentation and examples when public behavior, configuration, or outputs change.

7. **Security and data handling**
   - Flag credentials, tokens, private data, unsafe deserialization, path traversal, injection risks, or unsafe handling of user-controlled file paths.
   - Preserve the library's local/offline execution model unless a change explicitly and intentionally introduces network access.
   - Do not weaken the existing dependency security floor or add dependencies without a clear need.

## Project conventions

- Follow the existing Python 3.11+ compatibility requirement and established style in the touched modules.
- Follow the existing logging convention: use the `conflowgen` logger; library code must not configure handlers or call `setup_logger()`.
- Keep dependency constraints as loose as practical; justify new constraints by a demonstrated compatibility or security need.
- Keep comments focused on domain rationale and non-obvious implementation details.
- Keep all code, comments, docstrings, documentation, and commit messages in English.

## Review discipline

- Review the diff in the context of surrounding code and the relevant guidance in `AGENTS.md`; do not infer defects from isolated snippets.
- Do not report pre-existing issues unless the pull request materially worsens them.
- Do not flag purely stylistic preferences, formatting already handled by Ruff/Flake8/Pylint, speculative risks, or missing tests when the behavior is trivial and adequately covered elsewhere.
- Do not request broad refactoring or unrelated cleanup as part of a focused change.
- Avoid duplicate findings. For each finding, explain the affected scenario, the consequence, and (where useful) a concise fix.
- If no actionable issue is found, say so plainly rather than inventing findings.
- Do not claim that tests, linters, or documentation builds passed unless their results are available in the pull request checks or have actually been run.
