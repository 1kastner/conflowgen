#!/bin/sh
set -e

SCRIPT_DIR=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
cd "$SCRIPT_DIR"

# Set OPEN_BROWSER=true to open reports in a browser (default: false).
OPEN_BROWSER=${OPEN_BROWSER:-false}

open_in_browser() {
    if [ "$OPEN_BROWSER" != "true" ]; then
        return 0
    fi
    python -c 'import sys, webbrowser; from pathlib import Path; webbrowser.open(Path(sys.argv[1]).resolve().as_uri())' "$1"
}

cat <<'EOF'

Please run this shell script as a substitute of the GitHub workflows before creating a pull request. This light
version does not run the following CI pipelines:
- CodeQL analysis (only used by GitHub)
- Installing ConFlowGen from source in a fresh conda environment (not suitable for repeated invocation)

This script needs to be invoked in the development environment, e.g., a virtual environment or a conda
environment.

EOF

printf 'The following Python interpreter is used:\n'
python -c "import sys; print(sys.base_prefix)"
printf '\nThe following sys.prefix is used (typically overwritten by the isolated environment you operate in):\n'
python -c "import sys; print(sys.prefix)"
printf '\n'

if [ -n "${VIRTUAL_ENV:-}" ]; then
    printf 'Operating inside the virtual environment %s\n' "$VIRTUAL_ENV"
elif [ -n "${CONDA_PREFIX:-}" ]; then
    printf 'Operating inside the conda environment %s\n' "$CONDA_PREFIX"
else
    cat <<'EOF'
It seems like you are not in an isolated development environment. In a later step, the current version of
ConFlowGen will be installed as a library. Please abort if you do not want to clutter your Python installation.
If you actually are in an isolated development environment, feel free to improve this check.

EOF
    while :; do
        printf '\nContinue anyway (Y/N)? '
        IFS= read -r answer || exit 1
        case $answer in
            [Yy]*) break ;;
            [Nn]*) exit 0 ;;
            *) printf 'Please type Y for Yes or N for No\n' ;;
        esac
    done
fi

# Try the installation process - as a developer this is the default installation anyway.
# This also ships the commands that are used in the latter stages of the pipeline.
python -m pip install -e '.[dev]' || {
    printf 'Installation failed!\n' >&2
    exit 1
}

# Check code quality before running tests.
flake8 || {
    printf 'While linting, flake8 failed!\n' >&2
    exit 1
}

ruff check || {
    printf 'While linting, ruff failed!\n' >&2
    exit 1
}

printf 'Linting ConFlowGen main library\n'
pylint conflowgen || {
    printf 'While linting the conflowgen module, pylint failed!\n' >&2
    exit 1
}

printf 'Linting ConFlowGen setup.py\n'
pylint setup.py || {
    printf 'While linting setup.py, pylint failed!\n' >&2
    exit 1
}

printf 'Linting ConFlowGen tests\n'
pylint conflowgen.tests || {
    printf 'While linting the conflowgen tests, pylint failed!\n' >&2
    exit 1
}

printf 'Linting ConFlowGen spreadsheet interface\n'
pylint conflowgen.cli.spreadsheet || {
    printf 'While linting the conflowgen spreadsheet interface, pylint failed!\n' >&2
    exit 1
}

# Run tests; conftest.py suppresses Plotly figure display.
export MPLBACKEND=agg
python -m pytest --exitfirst --verbose --failed-first --cov="./conflowgen" --cov-report html || {
    printf 'Tests failed!\n' >&2
    exit 1
}

# Please check the code coverage.
open_in_browser ./htmlcov/index.html || true

# Build docs. The Makefile is the shell equivalent of docs/make.bat.
make -C docs clean || {
    printf 'Cleaning up the last built of the documentation failed!\n' >&2
    exit 1
}

make -C docs html || {
    printf 'Building the documentation failed!\n' >&2
    printf 'If you have issues with the SQLITE databases, consider running ./docs/download_prepared_sqlite_databases.sh\n' >&2
    printf 'If the issues remain, consider using your own up-to-date databases created by the demo scripts. You just need\n' >&2
    printf 'to copy those to the directories as indicated in the download script.\n' >&2
    exit 1
}

# Please check the docs.
open_in_browser ./docs/_build/html/index.html || true

# Check the links in the docs.
python -m sphinx -W --keep-going ./docs/ ./docs/_build/linkcheck/ -b linkcheck || {
    printf 'The linkcheck has spotted an issue, please check!\n' >&2
    exit 1
}

python ./examples/Python_Script/demo_poc.py || {
    printf 'The proof-of-concept demo did not work, please check!\n' >&2
    exit 1
}

cat <<'EOF'
All steps were executed successfully. Please consider also checking the skipped CI steps manually if you changed
related files. Please also consider running ./examples/Python_Script/demo_DEHAM_CTA.py after major changes.
EOF
