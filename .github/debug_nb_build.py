"""Build a notebook with markdown table outputs and run the full nbsphinx pipeline.

Dumps the nbsphinx-generated RST (via a source-read hook), the pseudoxml
doctree and the rendered HTML, so that empty-table artifacts can be
investigated.
"""

import json
import pathlib
import shutil
import subprocess
import sys

import tabulate

NOTE = "(rounding errors might exist)"


def github_table(headers, rows):
    return tabulate.tabulate(rows, headers=headers, tablefmt="github")


vehicle_head = [
    "vehicle type",
    "inbound volume (in TEU)",
    "outbound avg volume (in TEU)",
    "outbound max capacity (in TEU)",
]
vehicle_rows = [
    ["deep sea vessel", 76777.0, 76777.0, 92132.4],
    ["feeder", 36459.0, 36459.0, 43750.8],
    ["barge", 3712.0, 3712.0, 4454.4],
    ["train", 26784.0, 26784.0, 26784.0],
    ["truck", 33234.9, 33234.9, -1.0],
]
vehicle_md = github_table(vehicle_head, vehicle_rows)

wide_head = [
    "vehicle type",
    "inbound volume (in TEU) from largest vehicle type",
    "inbound volume (in TEU) from 2nd largest vehicle type",
    "outbound volume (in TEU) to largest vehicle type",
    "outbound volume (in TEU) to 2nd largest vehicle type",
    "transshipment share (in %)",
    "utilization of capacities (in %)",
]
wide_rows = [[f"vehicle type {i}", 100.0 * i, 50.0 * i, 90.0 * i, 40.0 * i, i % 7, (i * 13) % 100] for i in range(30)]
wide_md = github_table(wide_head, wide_rows)

samples = {
    "attached_note": (vehicle_md + "\n" + NOTE, vehicle_md + "\n" + NOTE),
    "blankline_note": (vehicle_md + "\n\n" + NOTE, vehicle_md + "\n\n" + NOTE),
    "table_only": (vehicle_md, vehicle_md),
    "wide_attached_note": (wide_md + "\n" + NOTE, wide_md + "\n" + NOTE),
    "wide_blankline_note": (wide_md + "\n\n" + NOTE, wide_md + "\n\n" + NOTE),
    "plain_grid_mirror": (vehicle_md + "\n\n" + NOTE, tabulate.tabulate(vehicle_rows, headers=vehicle_head, tablefmt="presto") + "\n\n" + NOTE),
}


def code_cell(name, md_text, plain_text):
    return {
        "cell_type": "code",
        "execution_count": 1,
        "metadata": {},
        "outputs": [
            {
                "output_type": "display_data",
                "data": {"text/markdown": md_text, "text/plain": plain_text},
                "metadata": {},
            }
        ],
        "source": f"# sample: {name}",
    }


def stream_cell(md_text):
    return {
        "cell_type": "code",
        "execution_count": 2,
        "metadata": {},
        "outputs": [{"output_type": "stream", "name": "stdout", "text": md_text}],
        "source": "# sample: stream_print",
    }


def md_cell(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text}


cells = []
for name, (md_text, plain_text) in samples.items():
    cells.append(md_cell(f"## Sample: {name}"))
    cells.append(code_cell(name, md_text, plain_text))
cells.append(md_cell("## Sample: stream_print"))
cells.append(stream_cell(vehicle_md + "\n\n" + NOTE))

nb = {
    "cells": cells,
    "metadata": {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.13"},
    },
    "nbformat": 4,
    "nbformat_minor": 5,
}

CONF_PY = '''extensions = ["nbsphinx"]
master_doc = "index"
exclude_patterns = ["_build"]
nbsphinx_execute = "never"

def _dump_source(app, docname, source):
    import pathlib
    out = pathlib.Path("_rst_dump")
    out.mkdir(exist_ok=True)
    (out / (docname.replace("/", "__") + ".rst.txt")).write_text(
        source[0], encoding="utf-8")

def setup(app):
    app.connect("source-read", _dump_source)
'''

INDEX_RST = """Test
====

.. toctree::

   test
"""


def main():
    base = pathlib.Path("repro")
    src = base / "src"
    shutil.rmtree(base, ignore_errors=True)
    src.mkdir(parents=True)
    (src / "conf.py").write_text(CONF_PY, encoding="utf-8")
    (src / "index.rst").write_text(INDEX_RST, encoding="utf-8")
    (src / "test.ipynb").write_text(json.dumps(nb, indent=1), encoding="utf-8")

    log_lines = []

    for builder in ("pseudoxml", "html"):
        proc = subprocess.run(
            [sys.executable, "-m", "sphinx", "-b", builder, str(src), str(base / ("out_" + builder))],
            capture_output=True, text=True,
        )
        log_lines.append("===== builder: " + builder + " (exit " + str(proc.returncode) + ") =====")
        log_lines.append(proc.stdout)
        log_lines.append(proc.stderr)

    out = pathlib.Path("debug-out2")
    out.mkdir(exist_ok=True)
    for path in sorted((src / "_rst_dump").glob("*")):
        shutil.copy2(path, out / path.name)
    for name in ("test.pseudoxml", "test.html"):
        p = base / "out_pseudoxml" / name
        if p.exists():
            shutil.copy2(p, out / name)
    p = base / "out_html" / "test.html"
    if p.exists():
        shutil.copy2(p, out / "test_html.html")
    shutil.copy2(src / "test.ipynb", out / "test_input.ipynb")

    versions = subprocess.run(
        ["bash", "-c", "pandoc --version | head -1; pip list 2>/dev/null | grep -i -E 'sphinx|nbsphinx|docutils|nbconvert|tabulate|jinja'"],
        capture_output=True, text=True,
    ).stdout
    (out / "build.log").write_text("\n".join(log_lines) + "\n\n===== versions =====\n" + versions, encoding="utf-8")
    print("done")


if __name__ == "__main__":
    main()
