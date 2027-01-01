from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DOCS = Path(__file__).resolve().parents[3] / "docs"


@unittest.skipUnless((DOCS / "conf.py").is_file(), "Documentation sources are not installed")
class TestDocumentationStructure(unittest.TestCase):
    def test_docs_config_sets_inline_backend_and_breakable_index_underscores(self):
        config = (DOCS / "conf.py").read_text(encoding="utf-8")
        self.assertIn("module://matplotlib_inline.backend_inline", config)
        self.assertIn(r"\renewcommand{\_}{\textunderscore\allowbreak}", config)
        self.assertIn(r"\emergencystretch=3em", config)

    def test_builders_share_cache_without_changing_document_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            index = (DOCS / "index.rst").read_text(encoding="utf-8").replace(".ipynb", "")
            index = index.replace("`on GitHub <https://github.com/1kastner/conflowgen>`_", "on GitHub")
            (source / "index.rst").write_text(index, encoding="utf-8")
            (source / "bibliography.rst").write_text(
                (DOCS / "bibliography.rst").read_text(encoding="utf-8"), encoding="utf-8"
            )
            (source / "references.bib").write_text(
                "@book{example, title={Example Reference}, author={Jane Doe}, year={2020}, publisher={Publisher}}\n",
                encoding="utf-8",
            )
            for name in (
                "imprint", "background", "notebooks/first_steps", "notebooks/input_distributions",
                "notebooks/previews", "notebooks/analyses", "notebooks/comparisons", "notebooks/in_spotlight",
                "examples", "api", "contributing",
            ):
                path = source / f"{name}.rst"
                path.parent.mkdir(parents=True, exist_ok=True)
                title = name.replace("/", " ").replace("_", " ").title()
                path.write_text(f"{title}\n{'=' * len(title)}\n\nContent for {title}.\n", encoding="utf-8")
            (source / "conf.py").write_text(
                "import sys\n"
                f"sys.path.insert(0, {str(DOCS)!r})\n"
                "from conf import setup\n"
                "project = 'ConFlowGen'\n"
                "extensions = ['sphinxcontrib.bibtex']\n"
                "bibtex_bibfiles = ['references.bib']\n",
                encoding="utf-8",
            )
            env = dict(os.environ, IS_RTD="")
            for builder in ("linkcheck", "html", "latex", "html", "latex"):
                result = subprocess.run(
                    [sys.executable, "-m", "sphinx", "-q", "-W", "-b", builder, "-d", str(root / "doctrees"),
                     str(source), str(root / builder)],
                    check=False, env=env, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                if builder == "html":
                    html = (root / "html" / "index.html").read_text(encoding="utf-8")
                    content = html.split('<div class="toctree-wrapper', 1)[1].split("</div>", 1)[0]
                    self.assertEqual(content.count('href="background.html"'), 1)
                    self.assertEqual(content.count('href="imprint.html"'), 1)
                    self.assertEqual(content.count('href="bibliography.html"'), 1)
                    self.assertLess(content.index('href="background.html"'), content.index('href="imprint.html"'))
                elif builder == "latex":
                    latex = (root / "latex" / "conflowgen.tex").read_text(encoding="utf-8")
                    self.assertEqual(latex.count(r"\chapter{Imprint}"), 1)
                    self.assertEqual(latex.count(r"\chapter{Background}"), 1)
                    self.assertLess(latex.index(r"\chapter{Imprint}"), latex.index(r"\chapter{Background}"))
                    self.assertIn("Example Reference", latex)
                    self.assertEqual(latex.count("Example Reference"), 1)
                    self.assertNotIn(r"\chapter{Bibliography}", latex)
