#!/usr/bin/env bash
set -ux
export MPLBACKEND=module://matplotlib_inline.backend_inline

cp -r docs debug-docs
cd debug-docs
rm -rf _build

cat > index.rst <<'EOF'
ConFlowGen
==========

.. toctree::

   notebooks/previews
EOF

cat >> conf.py <<'PYEOF'

def _dump_source(app, docname, source):
    import pathlib
    out = pathlib.Path("../debug-out3")
    out.mkdir(exist_ok=True)
    (out / (docname.replace("/", "__") + ".rst.txt")).write_text(source[0], encoding="utf-8")

def _dump_doctree_raw(app, doctree):
    import pathlib
    out = pathlib.Path("../debug-out3")
    out.mkdir(exist_ok=True)
    (out / (app.env.docname.replace("/", "__") + ".raw.pseudoxml.txt")).write_text(doctree.pformat(), encoding="utf-8")

def _dump_doctree_fixed(app, doctree):
    import pathlib
    out = pathlib.Path("../debug-out3")
    out.mkdir(exist_ok=True)
    (out / (app.env.docname.replace("/", "__") + ".fixed.pseudoxml.txt")).write_text(doctree.pformat(), encoding="utf-8")

_original_setup = setup
def setup(app):
    _original_setup(app)
    app.connect("source-read", _dump_source)
    app.connect("doctree-read", _dump_doctree_raw, priority=100)
    app.connect("doctree-read", _dump_doctree_fixed, priority=1000)
PYEOF

python -m sphinx -b html . ../debug-html 2>&1 | tail -200
