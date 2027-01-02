import json
import pathlib
import subprocess

import docutils.core

OUT = pathlib.Path("debug-out")
OUT.mkdir(exist_ok=True)

with open(".github/debug_samples.json") as f:
    SAMPLES = json.load(f)

PANDOCS = {
    "apt": "pandoc",
    "v360": "/tmp/pandocs/pandoc-3.6/bin/pandoc",
    "v219": "/tmp/pandocs/pandoc-2.19.2/bin/pandoc",
}

FMT = "markdown-implicit_figures+lists_without_preceding_blankline-native_divs+raw_html-smart"


def run_pandoc(name, pandoc, text):
    version = subprocess.run([pandoc, "--version"], capture_output=True).stdout.decode().splitlines()[0]
    try:
        p1 = subprocess.run(
            [pandoc, "--eol", "lf", "--from", FMT, "--to", "json"],
            input=text.encode(), capture_output=True, check=True,
        )
    except subprocess.CalledProcessError as e:
        # older pandoc may not know some extension; fall back to plain markdown
        p1 = subprocess.run(
            [pandoc, "--from", "markdown+lists_without_preceding_blankline", "--to", "json"],
            input=text.encode(), capture_output=True, check=True,
        )
    p2 = subprocess.run(
        [pandoc, "--eol", "lf", "--from", "json", "--to", "rst", "--columns=500"],
        input=p1.stdout, capture_output=True, check=True,
    )
    return version, p2.stdout.decode()


def indent4(s):
    return "\n".join("    " + line for line in s.split("\n"))


summary = []
for pandoc_name, pandoc in PANDOCS.items():
    for sample_name, md in SAMPLES.items():
        try:
            version, rst = run_pandoc(pandoc_name, pandoc, md)
        except Exception as e:  # noqa: BLE001
            summary.append(f"{pandoc_name}/{sample_name}: FAILED {e}")
            continue
        doc = "Test\n====\n\n.. container::\n\n" + indent4(rst) + "\n"
        pseudoxml = docutils.core.publish_string(
            doc,
            writer_name="pseudoxml",
            settings_overrides={"report_level": 1, "halt_level": 6, "warning_stream": False},
        ).decode()
        base = OUT / f"{pandoc_name}__{sample_name}"
        (base.with_suffix(".md")).write_text(md)
        (base.with_suffix(".rst")).write_text(rst)
        (base.with_suffix(".pseudoxml")).write_text(pseudoxml)
        n_tables = pseudoxml.count("<table")
        n_rows = pseudoxml.count("<row")
        summary.append(f"{pandoc_name} ({version}) / {sample_name}: tables={n_tables} rows={n_rows}")

(OUT / "summary.txt").write_text("\n".join(summary) + "\n")
print("\n".join(summary))
